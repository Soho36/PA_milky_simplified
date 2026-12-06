"""When a growing seat should add a contract: headroom gates for both live strategies, with extra cost.

Follows study_25k_headroom_gated_sizing.py, which ran the red-candle tape only. Here the same
routed 25K book trades either strategy that runs live: RR (red candle) or GG (green candle), each
at R:R 1.00 in every window, as live is set. The payout policy is the one chosen for live: on the
1st of each calendar month, ask for the $500 minimum if the balance stays at $30,000 or more.
Starts are every quarter from January 2020 to October 2025, all ending July 13, 2026.

Sizing per copy, from the headroom the chosen seat had at entry:
  one_mnq_skip_450     one MNQ (live today)
  two_mnq_within_450   two MNQ whenever two plan to lose $450 or less, else one
  gate_N               two MNQ at N or more of headroom when two fit $450, else one
  ladder_1500          one MNQ per full $1,500 of headroom (at least one), as many as fit $450
Every arm skips a signal whose one-MNQ stop is over $450. Each arm also runs with $1 more per
contract. Books: five fresh seats with at most 20 live, three fresh seats with at most 3 live, and
one seat at a time (a single account, replaced when it fails).

Sizing goes through run_book's router_factory, so src/ is untouched. A copy of k MNQ carries k
times the excursions and gross P&L; the other k-1 commissions (plus any stress cost) come out of
gross P&L, so net P&L is exact.
"""
import argparse
import csv
import json
import statistics
from collections import Counter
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

OUT = ROOT / 'results/legacy_25k/headroom_gate_levels'
SCENARIO = ROOT / 'config/scenarios/full_rulebook_monthly_500.json'
POOL_PROFILE = ROOT / 'config/studies/legacy_25k_fixed_pool.json'
GATED = ROOT / 'results/legacy_25k/headroom_gated_sizing/comparison.csv'
STRATEGY_TRADES = {'RR': 12658, 'GG': 21563}  # R:R 1.00 tapes, all 23 windows
STARTS = tuple(datetime(year, month, 1) for year in range(2020, 2026) for month in (1, 4, 7, 10))
BOOKS = {'five_seats': (5, 20), 'three_seats': (3, 3), 'one_seat': (1, 1)}  # initial seats, most live at once
LIMIT_USD = 450.0  # the 30% rule on a 25K: 30% of the $1,500 drawdown
WITHDRAWAL = {'amount_rule': 'minimum', 'cadence': 'calendar_month', 'retained_balance_usd': 30000}
LIVE = 'one_mnq_skip_450'
ARMS = (LIVE, 'two_mnq_within_450', 'gate_2000', 'gate_2500', 'gate_3000', 'gate_3500', 'gate_4500',
        'gate_6000', 'ladder_1500')
EXTRA_FEES_USD = (0.0, 1.0)  # $1 is about one MNQ tick of slippage per side
STOP_EDGES = (0, 50, 100, 150, 225, 450, float('inf'))
DENIALS = ('consistency', 'minimum_payout', 'minimum_balance')  # the rest are counted as other

CONFIGS = TAPES = None


def initialize():
    global CONFIGS, TAPES
    base = load_config(SCENARIO)
    CONFIGS = {name: replace(base, strategy=name, risk_reward='1.00', expected_trades=count)
               for name, count in STRATEGY_TRADES.items()}
    TAPES = {name: load_tape(config) for name, config in CONFIGS.items()}


def contracts(arm, stop, headroom):
    """MNQ for one copy whose one-MNQ stop costs `stop` dollars, on a seat with `headroom` at entry."""
    if not 0 < stop <= LIMIT_USD:
        raise ValueError(f'Stop ${stop} should have been skipped before routing')
    two_fit = 2 * stop <= LIMIT_USD
    if arm == LIVE:
        return 1
    if arm == 'two_mnq_within_450':
        return 2 if two_fit else 1
    if arm == 'ladder_1500':
        return max(1, min(int(headroom // 1500), int(LIMIT_USD // stop)))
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
                self.log.append((trade.entry_at, k))
                cost = k * (self.fee + self.extra_fee) - self.fee
                account.apply(replace(trade, mae_usd=trade.mae_usd * k, mfe_usd=trade.mfe_usd * k,
                                      gross_pnl_usd=trade.gross_pnl_usd * k - cost),
                              commission_usd=commission, path_order=path_order)
        return len(selected)


def run_case(job):
    strategy, arm, book, extra_fee, start_at = job
    seats, max_live = BOOKS[book]
    base = CONFIGS[strategy]
    tape = [t for t in TAPES[strategy] if t.entry_at >= start_at and 2 * t.candle_range <= LIMIT_USD]
    config = replace(base, expected_trades=len(tape), policy=WithdrawalPolicy(
        name=f"{WITHDRAWAL['amount_rule']}_{WITHDRAWAL['cadence']}_{WITHDRAWAL['retained_balance_usd']}",
        amount_rule=WITHDRAWAL['amount_rule'], cadence=WITHDRAWAL['cadence'],
        min_retained_balance_usd=WITHDRAWAL['retained_balance_usd'],
        quantize_to_amount=False, terminal_withdrawal='firm_permitted'))
    first = min(t.entry_at for t in tape)
    start = datetime(first.year, first.month, 1)
    horizon = datetime.combine(max(t.exit_at for t in TAPES[strategy]).date(), time())
    plan = ReplayPlan([1] * len(tape), {start: seats}, procurement='fixed_pool', max_live_accounts=max_live)
    log = []
    result = run_book(tape, config, routing=RoutingPolicy(copies=1, allocation='max_headroom'), replay=plan,
                      router_factory=partial(HeadroomSizedRouter, arm=arm,
                                             fee=config.commission_usd_per_mnq_round_turn,
                                             extra_fee=extra_fee, log=log))
    assert plan.peak_live <= max_live
    financing = funding_requirements(result, plan, [(start, seats * config.purchase_fee_usd)])
    row = measure(result, plan.peak_live)
    bought = sorted(datetime.fromisoformat(e['at']) for e in plan.purchase_events if e['emergency']
                    for _ in range(e['count']))
    busiest = max((sum(0 <= (b - a).days < 30 for b in bought) for a in bought), default=0)
    larger = [entry for entry in log if entry[1] >= 2]
    blocked = Counter(d.blocked_by for d in result.denials)
    denials = {f'denied_{reason}': blocked.pop(reason, 0) for reason in DENIALS}
    denials['denied_other'] = sum(blocked.values())
    return {'strategy': strategy, 'arm': arm, 'book': book, 'initial_seats': seats, 'max_live': max_live,
            'extra_fee_usd': extra_fee, 'start': start_at.date().isoformat(), 'withdrawal': config.policy.name,
            'years': round((horizon - start).days / 365.25, 4), 'signals': len(tape),
            'copies_filled': result.copies_filled, 'copies_above_one_mnq': len(larger),
            'mean_contracts': round(sum(entry[1] for entry in log) / len(log), 4),
            'days_to_first_larger_copy': (larger[0][0] - start).days if larger else None,
            'seats_bought': row['accounts'], 'replacements': len(bought),
            'most_replacements_in_30_days': busiest, 'deaths': row['deaths'],
            'alive_at_end': row['alive'], 'peak_live': row['peak_live'],
            'payouts': len(result.payouts) - len(result.terminal_payouts), **denials,
            'received_usd': result.total_received_usd, 'purchase_cost_usd': row['purchase_cost_usd'],
            'ongoing_net_usd': row['ongoing_net_usd'], 'terminal_received_usd': row['terminal_received_usd'],
            'total_net_usd': row['total_net_usd'], 'equity_at_end_usd': result.equity_at_horizon_usd,
            'extra_funding_usd': financing['additional_external_funding_usd'],
            'economic_residual_usd': row['economics']['residual_usd']}


def validate(rows):
    """RR rows that repeat headroom_gated_sizing (January starts, same policy) must match it to the cent."""
    policy = f"{WITHDRAWAL['amount_rule']}_{WITHDRAWAL['cadence']}_{WITHDRAWAL['retained_balance_usd']}"
    with GATED.open(encoding='utf-8', newline='') as handle:
        saved = {(r['arm'], r['book'], float(r['extra_fee_usd']), int(r['start_year'])): float(r['total_net_usd'])
                 for r in csv.DictReader(handle) if r['withdrawal'] == policy and r['arm'] in ARMS}
    checked = 0
    for row in rows:
        start = datetime.fromisoformat(row['start'])
        key = (row['arm'], row['book'], row['extra_fee_usd'], start.year)
        if row['strategy'] == 'RR' and start.month == 1 and key in saved:
            assert round(row['total_net_usd'] - saved[key], 2) == 0, (key, row['total_net_usd'], saved[key])
            checked += 1
    assert checked == len(saved), (checked, len(saved))
    return checked


def stop_distribution(strategy):
    """Signals by one-MNQ stop, and what one MNQ earned in each bucket (base commission and +$1)."""
    trades = [t for t in TAPES[strategy] if t.entry_at >= STARTS[0]]
    stops = [2 * t.candle_range for t in trades]
    fee = CONFIGS[strategy].commission_usd_per_mnq_round_turn
    buckets = []
    for lo, hi in zip(STOP_EDGES, STOP_EDGES[1:]):
        inside = [t for t in trades if lo < 2 * t.candle_range <= hi]
        net = sum(t.gross_pnl_usd - fee for t in inside)
        buckets.append({'over_usd': lo, 'up_to_usd': None if hi == float('inf') else hi, 'signals': len(inside),
                        'net_per_trade_usd': round(net / len(inside), 2),
                        'net_per_trade_plus_1_usd': round(net / len(inside) - 1, 2),
                        'net_per_dollar_of_stop': round(net / sum(2 * t.candle_range for t in inside), 4)})
    return {'signals': len(stops), 'median_usd': statistics.median(stops),
            'mean_usd': round(statistics.mean(stops), 2), 'buckets': buckets,
            # What a $430 cap would change: one-MNQ stops it skips, and stops it moves from two MNQ to one.
            'skipped_at_430_not_450': sum(430 < s <= 450 for s in stops),
            'one_not_two_at_430': sum(215 < s <= 225 for s in stops)}


def summarize(rows):
    by = {(r['strategy'], r['arm'], r['book'], r['extra_fee_usd'], r['start']): r for r in rows}
    starts = sorted({r['start'] for r in rows})
    summary = []
    for strategy, book, extra, arm in product(STRATEGY_TRADES, BOOKS, EXTRA_FEES_USD, ARMS):
        paths = [(by[(strategy, arm, book, extra, s)], by[(strategy, LIVE, book, extra, s)]) for s in starts]
        years = sum(a['years'] for a, _ in paths)
        firsts = [a['days_to_first_larger_copy'] for a, _ in paths if a['days_to_first_larger_copy'] is not None]
        summary.append({
            'strategy': strategy, 'book': book, 'extra_fee_usd': extra, 'arm': arm, 'paths': len(paths),
            'beats_live': sum(a['total_net_usd'] > b['total_net_usd'] for a, b in paths),
            'change_per_year_usd': round(statistics.mean(
                (a['total_net_usd'] - b['total_net_usd']) / a['years'] for a, b in paths)),
            # Every start weighted by its length, so short late paths cannot swing the sign.
            'pooled_change_per_year_usd': round(sum(a['total_net_usd'] - b['total_net_usd'] for a, b in paths) / years),
            'net_per_year_usd': round(statistics.mean(a['total_net_usd'] / a['years'] for a, _ in paths)),
            'ongoing_net_per_year_usd': round(statistics.mean(a['ongoing_net_usd'] / a['years'] for a, _ in paths)),
            # A ratio means nothing when live itself made no money on the path.
            'median_ratio': round(statistics.median([a['total_net_usd'] / b['total_net_usd'] for a, b in paths
                                                     if b['total_net_usd'] > 0] or [float('nan')]), 2),
            'deaths_per_year': round(sum(a['deaths'] for a, _ in paths) / years, 2),
            'payouts_per_year': round(sum(a['payouts'] for a, _ in paths) / years, 1),
            'consistency_denials_per_year': round(sum(a['denied_consistency'] for a, _ in paths) / years, 1),
            'most_replacements_in_30_days': max(a['most_replacements_in_30_days'] for a, _ in paths),
            'mean_contracts': round(statistics.mean(a['mean_contracts'] for a, _ in paths), 2),
            'share_above_one_mnq': round(sum(a['copies_above_one_mnq'] for a, _ in paths)
                                         / sum(a['copies_filled'] for a, _ in paths), 3),
            'median_days_to_first_larger_copy': statistics.median(firsts) if firsts else None,
            'fill_rate': round(statistics.mean(a['copies_filled'] / a['signals'] for a, _ in paths), 4)})
    return summary


def show(summary):
    for strategy, book, extra in product(STRATEGY_TRADES, BOOKS, EXTRA_FEES_USD):
        print(f'== {strategy}, {book}, extra cost ${extra:.0f} per contract ==')
        print(f"{'arm':20s} {'beats':>6s} {'chg/yr':>7s} {'pooled':>7s} {'net/yr':>7s} {'ongoing':>7s} {'ratio':>5s} "
              f"{'deaths/yr':>9s} {'30d':>3s} {'MNQ':>4s} {'>1':>4s} {'days':>5s} {'pay/yr':>6s} {'cons/yr':>7s} {'fill':>6s}")
        for s in summary:
            if (s['strategy'], s['book'], s['extra_fee_usd']) != (strategy, book, extra):
                continue
            beats = '' if s['arm'] == LIVE else f"{s['beats_live']}/{s['paths']}"
            days = s['median_days_to_first_larger_copy']
            print(f"{s['arm']:20s} {beats:>6s} {s['change_per_year_usd']:+7,d} {s['pooled_change_per_year_usd']:+7,d} "
                  f"{s['net_per_year_usd']:7,d} "
                  f"{s['ongoing_net_per_year_usd']:7,d} {s['median_ratio']:5.2f} {s['deaths_per_year']:9.2f} "
                  f"{s['most_replacements_in_30_days']:3d} {s['mean_contracts']:4.2f} {s['share_above_one_mnq']:4.0%} "
                  f"{'' if days is None else f'{days:.0f}':>5s} {s['payouts_per_year']:6.1f} "
                  f"{s['consistency_denials_per_year']:7.1f} {s['fill_rate']:6.1%}")
        print()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=6)
    args = parser.parse_args()
    initialize()
    pool_policies = json.loads(POOL_PROFILE.read_text(encoding='utf-8'))['withdrawals']
    assert WITHDRAWAL in pool_policies, 'the live payout policy should be one of the saved pool policies'
    jobs = list(product(STRATEGY_TRADES, ARMS, BOOKS, EXTRA_FEES_USD, STARTS))
    with ProcessPoolExecutor(max_workers=args.workers, initializer=initialize) as pool:
        rows = list(pool.map(run_case, jobs, chunksize=4))
    checked = validate(rows)
    print(f'RR rows reproduce {checked} headroom_gated_sizing totals to the cent\n')
    stops = {name: stop_distribution(name) for name in STRATEGY_TRADES}
    for name, dist in stops.items():
        print(f"{name}: {dist['signals']} signals since {STARTS[0].date()}, one-MNQ stop median "
              f"${dist['median_usd']:.0f}, mean ${dist['mean_usd']:.0f}")
        for bucket in dist['buckets']:
            top = 'any' if bucket['up_to_usd'] is None else f"${bucket['up_to_usd']:.0f}"
            print(f"  over ${bucket['over_usd']:.0f} up to {top}: {bucket['signals']} "
                  f"({bucket['signals'] / dist['signals']:.1%}), one MNQ nets ${bucket['net_per_trade_usd']:+.2f} "
                  f"a trade (${bucket['net_per_trade_plus_1_usd']:+.2f} with $1 more), "
                  f"{bucket['net_per_dollar_of_stop']:+.3f} per dollar of stop")
        print(f"  a $430 cap would skip {dist['skipped_at_430_not_450']} more and trade "
              f"{dist['one_not_two_at_430']} at one MNQ instead of two")
    print()
    summary = summarize(rows)
    show(summary)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'comparison.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    payload = {'schema': 'pa_milky.headroom_gate_levels.v1', 'design': __doc__,
               'generated_utc': datetime.now(timezone.utc).isoformat(),
               'arms': ARMS, 'extra_fees_usd': EXTRA_FEES_USD, 'books': BOOKS,
               'starts': [s.date().isoformat() for s in STARTS], 'limit_usd': LIMIT_USD,
               'withdrawal': WITHDRAWAL, 'strategy_trades': STRATEGY_TRADES,
               'validated_gated_sizing_rows': checked, 'stop_distribution': stops, 'summary': summary,
               'configs': {name: to_payload(config) for name, config in CONFIGS.items()},
               'inputs': {name: input_digest(config) for name, config in CONFIGS.items()},
               'engine': engine_digest(), 'runner_sha256': sha256_file(Path(__file__)), 'rows': rows}
    (OUT / 'study.json').write_text(json.dumps(payload, indent=2, default=str), encoding='utf-8')
    print(f'Wrote {OUT}')


if __name__ == '__main__':
    main()
