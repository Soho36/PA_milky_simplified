"""Headroom-gated sizing in the routed 25K book: two MNQ only on a seat with enough headroom.

Follows study_25k_even_risk_routing.py, where two MNQ per copy beat one MNQ but raised seat
deaths from 0.4 to 2.7 per book-year. Here the contract count depends on the seat that takes
the trade. The router still picks the free seat with the most headroom. That seat trades two
MNQ only when its headroom at entry is at least the gate and two MNQ keep the planned loss
within $450 (a one-MNQ stop of $225 or less); otherwise it trades one MNQ. A signal whose
one-MNQ stop is over $450 is skipped, as live does under the 30% rule.

Books: five fresh seats with at most 20 live (the saved fixed routing pool), and three fresh
seats with at most 3 live (the size of each live book). Withdrawals: the pool's three saved
policies, which keep $30,000 to $31,900, and two thinner ones that take the maximum weekly
while keeping $28,100 or $26,600. A cost stress adds $1 per contract.

Sizing is applied at exit from the headroom the chosen seat had at entry, through run_book's
router_factory, so src/ is untouched. A copy of k MNQ carries k times the excursions and gross
P&L. The engine charges one MNQ commission per copy, so the other k-1 commissions (plus any
stress cost) come out of gross P&L. Net P&L is exact.
"""
import argparse
import csv
import json
import statistics
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import datetime, time, timezone
from functools import partial
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from pa_milky.config import load_config, to_payload  # noqa: E402
from pa_milky.loader import load_tape  # noqa: E402
from pa_milky.policy import WithdrawalPolicy  # noqa: E402
from pa_milky.provenance import engine_digest, input_digest, sha256_file  # noqa: E402
from pa_milky.routing import RoutingPolicy, TradeRouter  # noqa: E402
from pa_milky.routing_study import ReplayPlan, funding_requirements, measure  # noqa: E402
from pa_milky.simulator import run_book  # noqa: E402

OUT = ROOT / 'results/legacy_25k/headroom_gated_sizing'
SCENARIO = ROOT / 'config/scenarios/full_rulebook_monthly_500.json'
POOL_PROFILE = ROOT / 'config/studies/legacy_25k_fixed_pool.json'
EVEN_RISK = ROOT / 'results/legacy_25k/even_risk_routing/comparison.csv'
STARTS = (2020, 2021, 2022, 2023, 2024, 2025)
BOOKS = {'five_seats': (5, 20), 'three_seats': (3, 3)}  # initial seats, most live at once
LIMIT_USD = 450.0  # the 30% rule on a 25K: 30% of the $1,500 drawdown
THIN_WITHDRAWALS = ({'amount_rule': 'maximum', 'cadence': 'weekly', 'retained_balance_usd': 28100},
                    {'amount_rule': 'maximum', 'cadence': 'weekly', 'retained_balance_usd': 26600})
LIVE = 'one_mnq_skip_450'
ARMS = (LIVE, 'two_mnq_within_450', 'gate_2000', 'gate_2500', 'gate_3000', 'gate_3500', 'gate_4500',
        'gate_3000_cap_300')
STRESS_ARMS = (LIVE, 'two_mnq_within_450', 'gate_3000')
STRESS_FEE_USD = 1.0  # about one MNQ tick of slippage per side
STOP_EDGES = (0, 100, 150, 225, 450, float('inf'))

BASE = TAPE = SAVED = None


def initialize():
    global BASE, TAPE, SAVED
    BASE = load_config(SCENARIO)
    TAPE = load_tape(BASE)
    SAVED = json.loads(POOL_PROFILE.read_text(encoding='utf-8'))['withdrawals']


def policy_name(withdrawal):
    return f"{withdrawal['amount_rule']}_{withdrawal['cadence']}_{withdrawal['retained_balance_usd']}"


def contracts(arm, stop, headroom):
    """MNQ for one copy whose one-MNQ stop costs `stop` dollars, on a seat with `headroom` at entry."""
    if not 0 < stop <= LIMIT_USD:
        raise ValueError(f'Stop ${stop} should have been skipped before routing')
    two_fit = 2 * stop <= LIMIT_USD
    if arm == LIVE:
        return 1
    if arm == 'two_mnq_within_450':
        return 2 if two_fit else 1
    if arm == 'gate_3000_cap_300':  # two MNQ only when they plan to lose $300 or less
        return 2 if headroom >= 3000 and 2 * stop <= 300 else 1
    if arm.startswith('gate_'):
        return 2 if two_fit and headroom >= float(arm.split('_')[1]) else 1
    raise ValueError(f'Unknown arm {arm!r}')


class HeadroomSizedRouter(TradeRouter):
    """Max-headroom routing as before; each copy is sized from its seat's headroom at entry."""

    def __init__(self, trades, policy, *, demand=None, provision=None, arm, fee, extra_fee, log):
        super().__init__(trades, policy, demand=demand, provision=provision)
        self.arm, self.fee, self.extra_fee, self.log = arm, fee, extra_fee, log
        self.entry_headroom = {}

    def enter(self, accounts):
        index = self.entries[self.index][0]
        super().enter(accounts)
        self.entry_headroom[index] = {a.account_id: a.headroom_usd for a in self.assignments[index]}

    def exit(self, index, trade, *, commission, path_order):
        selected = self.assignments.pop(index)
        headroom = self.entry_headroom.pop(index)
        stop = 2 * trade.candle_range  # USD at the strategy stop on one MNQ
        for account in selected:
            self.busy.remove(account.account_id)
            if account.alive:
                k = contracts(self.arm, stop, headroom[account.account_id])
                self.log.append((trade.entry_at, k, stop))
                cost = k * (self.fee + self.extra_fee) - self.fee
                account.apply(replace(trade, mae_usd=trade.mae_usd * k, mfe_usd=trade.mfe_usd * k,
                                      gross_pnl_usd=trade.gross_pnl_usd * k - cost),
                              commission_usd=commission, path_order=path_order)
        return len(selected)


def run_case(job):
    arm, book, extra_fee, year, withdrawal = job
    seats, max_live = BOOKS[book]
    tape = [t for t in TAPE if t.entry_at.year >= year and 2 * t.candle_range <= LIMIT_USD]
    config = replace(BASE, expected_trades=len(tape), policy=WithdrawalPolicy(
        name=policy_name(withdrawal), amount_rule=withdrawal['amount_rule'], cadence=withdrawal['cadence'],
        min_retained_balance_usd=withdrawal['retained_balance_usd'],
        quantize_to_amount=False, terminal_withdrawal='firm_permitted'))
    first = min(t.entry_at for t in tape)
    start = datetime(first.year, first.month, 1)
    horizon = datetime.combine(max(t.exit_at for t in TAPE).date(), time())
    plan = ReplayPlan([1] * len(tape), {start: seats}, procurement='fixed_pool', max_live_accounts=max_live)
    log = []
    result = run_book(tape, config, routing=RoutingPolicy(copies=1, allocation='max_headroom'), replay=plan,
                      router_factory=partial(HeadroomSizedRouter, arm=arm,
                                             fee=config.commission_usd_per_mnq_round_turn,
                                             extra_fee=extra_fee, log=log))
    assert plan.peak_live <= max_live
    financing = funding_requirements(result, plan, [(start, seats * config.purchase_fee_usd)])
    row = measure(result, plan.peak_live)
    # How fast replacements were needed: the most bought within any 30 days.
    bought = sorted(datetime.fromisoformat(e['at']) for e in plan.purchase_events if e['emergency']
                    for _ in range(e['count']))
    busiest = max((sum(0 <= (b - a).days < 30 for b in bought) for a in bought), default=0)
    two = [entry for entry in log if entry[1] == 2]
    return {'arm': arm, 'book': book, 'initial_seats': seats, 'max_live': max_live,
            'extra_fee_usd': extra_fee, 'start_year': year, 'withdrawal': config.policy.name,
            'retained_balance_usd': withdrawal['retained_balance_usd'],
            'years': round((horizon - start).days / 365.25, 4), 'signals': len(tape),
            'copies_filled': result.copies_filled, 'copies_at_two_mnq': len(two),
            'mean_contracts': round(sum(entry[1] for entry in log) / len(log), 4),
            'days_to_first_two_mnq': (two[0][0] - start).days if two else None,
            'two_mnq_mean_planned_loss_usd': round(statistics.mean(2 * e[2] for e in two), 2) if two else None,
            'two_mnq_over_300_planned': sum(2 * e[2] > 300 for e in two),
            'seats_bought': row['accounts'], 'replacements': len(bought),
            'most_replacements_in_30_days': busiest, 'deaths': row['deaths'],
            'alive_at_end': row['alive'], 'peak_live': row['peak_live'],
            'payouts': len(result.payouts) - len(result.terminal_payouts),
            'received_usd': result.total_received_usd, 'purchase_cost_usd': row['purchase_cost_usd'],
            'ongoing_net_usd': row['ongoing_net_usd'], 'terminal_received_usd': row['terminal_received_usd'],
            'total_net_usd': row['total_net_usd'], 'equity_at_end_usd': result.equity_at_horizon_usd,
            'extra_funding_usd': financing['additional_external_funding_usd'],
            'economic_residual_usd': row['economics']['residual_usd']}


def validate(rows):
    """Five seats, live and two-MNQ sizing must reproduce study_25k_even_risk_routing.py to the cent."""
    with EVEN_RISK.open(encoding='utf-8', newline='') as handle:
        saved = {(r['arm'], float(r['extra_fee_usd']), int(r['start_year']), r['withdrawal']):
                 float(r['total_net_usd']) for r in csv.DictReader(handle)
                 if r['arm'] in (LIVE, 'two_mnq_within_450')}
    checked = 0
    for row in rows:
        key = (row['arm'], row['extra_fee_usd'], row['start_year'], row['withdrawal'])
        if row['book'] == 'five_seats' and key in saved:
            assert round(row['total_net_usd'] - saved[key], 2) == 0, (key, row['total_net_usd'], saved[key])
            checked += 1
    assert checked == len(saved), (checked, len(saved))
    return checked


def stop_distribution():
    stops = [2 * t.candle_range for t in TAPE if t.entry_at.year >= min(STARTS)]
    return {'signals': len(stops), 'median_usd': statistics.median(stops),
            'mean_usd': round(statistics.mean(stops), 2),
            'buckets': [{'over_usd': lo, 'up_to_usd': None if hi == float('inf') else hi,
                         'signals': sum(lo < s <= hi for s in stops)}
                        for lo, hi in zip(STOP_EDGES, STOP_EDGES[1:])]}


def summarize(rows):
    """Each arm against live sizing on the same book, withdrawal group, cost and start."""
    groups = {'saved': [policy_name(w) for w in SAVED]}
    groups.update({f"keep_{w['retained_balance_usd']}": [policy_name(w)] for w in THIN_WITHDRAWALS})
    by = {(r['arm'], r['book'], r['extra_fee_usd'], r['start_year'], r['withdrawal']): r for r in rows}
    summary = []
    for book, (group, names), extra in product(BOOKS, groups.items(), (0.0, STRESS_FEE_USD)):
        for arm in ARMS:
            paths = [(by.get((arm, book, extra, y, p)), by.get((LIVE, book, extra, y, p)))
                     for y in STARTS for p in names]
            if any(a is None or b is None for a, b in paths):
                continue
            years = sum(a['years'] for a, _ in paths)
            copies = sum(a['copies_filled'] for a, _ in paths)
            firsts = [a['days_to_first_two_mnq'] for a, _ in paths if a['days_to_first_two_mnq'] is not None]
            planned = [a['two_mnq_mean_planned_loss_usd'] for a, _ in paths
                       if a['two_mnq_mean_planned_loss_usd'] is not None]
            twos = sum(a['copies_at_two_mnq'] for a, _ in paths)
            summary.append({
                'book': book, 'withdrawals': group, 'extra_fee_usd': extra, 'arm': arm, 'paths': len(paths),
                'beats_live': sum(a['total_net_usd'] > b['total_net_usd'] for a, b in paths),
                'change_per_year_usd': round(statistics.mean(
                    (a['total_net_usd'] - b['total_net_usd']) / a['years'] for a, b in paths)),
                'median_ratio': round(statistics.median(a['total_net_usd'] / b['total_net_usd'] for a, b in paths), 2),
                'deaths_per_year': round(sum(a['deaths'] for a, _ in paths) / years, 1),
                'replacements_per_year': round(sum(a['replacements'] for a, _ in paths) / years, 1),
                'most_replacements_in_30_days': max(a['most_replacements_in_30_days'] for a, _ in paths),
                'mean_contracts': round(statistics.mean(a['mean_contracts'] for a, _ in paths), 2),
                'share_at_two_mnq': round(twos / copies, 3),
                'median_days_to_first_two_mnq': statistics.median(firsts) if firsts else None,
                'two_mnq_mean_planned_loss_usd': round(statistics.mean(planned)) if planned else None,
                'two_mnq_share_over_300_planned': round(
                    sum(a['two_mnq_over_300_planned'] for a, _ in paths) / twos, 3) if twos else None,
                'fill_rate': round(statistics.mean(a['copies_filled'] / a['signals'] for a, _ in paths), 4)})
    return summary


def show(summary):
    keys = sorted({(s['book'], s['withdrawals'], s['extra_fee_usd']) for s in summary},
                  key=lambda k: (list(BOOKS).index(k[0]), k[2], k[1]))
    for book, group, extra in keys:
        print(f'== {book}, withdrawals {group}, extra cost ${extra:.0f} per contract ==')
        print(f"{'arm':20s} {'beats':>6s} {'chg/yr':>7s} {'ratio':>5s} {'deaths/yr':>9s} {'30d':>3s} "
              f"{'MNQ':>4s} {'at 2':>5s} {'days to 2':>9s} {'2-MNQ plan':>10s} {'fill':>6s}")
        for s in summary:
            if (s['book'], s['withdrawals'], s['extra_fee_usd']) != (book, group, extra):
                continue
            beats = '' if s['arm'] == LIVE else f"{s['beats_live']}/{s['paths']}"
            days = s['median_days_to_first_two_mnq']
            plan = s['two_mnq_mean_planned_loss_usd']
            print(f"{s['arm']:20s} {beats:>6s} {s['change_per_year_usd']:+7,d} {s['median_ratio']:5.2f} "
                  f"{s['deaths_per_year']:9.1f} {s['most_replacements_in_30_days']:3d} {s['mean_contracts']:4.2f} "
                  f"{s['share_at_two_mnq']:5.0%} {'' if days is None else f'{days:.0f}':>9s} "
                  f"{'' if plan is None else f'${plan}':>10s} {s['fill_rate']:6.1%}")
        print()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=6)
    args = parser.parse_args()
    initialize()
    withdrawals = list(SAVED) + list(THIN_WITHDRAWALS)
    jobs = [(arm, book, 0.0, year, w) for arm, book, year, w in product(ARMS, BOOKS, STARTS, withdrawals)]
    jobs += [(arm, book, STRESS_FEE_USD, year, w) for arm, book, year, w in product(STRESS_ARMS, BOOKS, STARTS, SAVED)]
    with ProcessPoolExecutor(max_workers=args.workers, initializer=initialize) as pool:
        rows = list(pool.map(run_case, jobs))
    checked = validate(rows)
    print(f'Live and two-MNQ sizing reproduce {checked} even_risk_routing totals to the cent\n')
    stops = stop_distribution()
    print(f"1-MNQ stops since {min(STARTS)}: {stops['signals']} signals, median ${stops['median_usd']:.0f}, "
          f"mean ${stops['mean_usd']:.0f}")
    for bucket in stops['buckets']:
        top = '' if bucket['up_to_usd'] is None else f"${bucket['up_to_usd']:.0f}"
        print(f"  over ${bucket['over_usd']:.0f} up to {top or 'any'}: {bucket['signals']} "
              f"({bucket['signals'] / stops['signals']:.1%})")
    print()
    summary = summarize(rows)
    show(summary)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'comparison.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    payload = {'schema': 'pa_milky.headroom_gated_sizing.v1', 'design': __doc__,
               'generated_utc': datetime.now(timezone.utc).isoformat(),
               'arms': ARMS, 'stress_arms': STRESS_ARMS, 'stress_fee_usd': STRESS_FEE_USD,
               'books': BOOKS, 'starts': STARTS, 'limit_usd': LIMIT_USD,
               'withdrawals': {'saved': SAVED, 'thin': THIN_WITHDRAWALS},
               'validated_even_risk_rows': checked, 'stop_distribution': stops, 'summary': summary,
               'base_config': to_payload(BASE), 'inputs': input_digest(BASE), 'engine': engine_digest(),
               'runner_sha256': sha256_file(Path(__file__)), 'rows': rows}
    (OUT / 'study.json').write_text(json.dumps(payload, indent=2, default=str), encoding='utf-8')
    print(f'Wrote {OUT}')


if __name__ == '__main__':
    main()
