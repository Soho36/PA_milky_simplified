"""Even-risk sizing in the routed book: dollar-ceiling copies against one MNQ per copy.

Live routes each signal to one copy on the free seat with the most headroom,
one MNQ per copy, and skips a signal whose one-MNQ planned loss exceeds $450.
Here every signal is sized before routing instead: as many MNQ as fit within a
dollar ceiling (the sizing of study_25k_fixed_mae_targets.py), and a signal is
skipped when one MNQ already exceeds the ceiling. The book is the saved fixed
routing pool: R=1 copy per signal, K=5 seats to start, max-headroom allocation,
a replacement bought only when no seat is free, at most 20 live.

Sizing is applied to the tape, so src/ is untouched. A copy of k MNQ carries k
times the excursions and gross P&L. The engine charges one MNQ commission per
copy, so the other k-1 commissions (plus any stress cost) come out of gross
P&L. Net P&L is exact; the per-account gross/commission split is not. Every
seat uses the 20 MNQ pre-safety-net cap.
"""
import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from pa_milky.config import load_config, to_payload  # noqa: E402
from pa_milky.loader import load_tape  # noqa: E402
from pa_milky.policy import WithdrawalPolicy  # noqa: E402
from pa_milky.provenance import engine_digest, input_digest, sha256_file  # noqa: E402
from pa_milky.routing_study import fixed_pool_run, funding_requirements, measure  # noqa: E402

OUT = ROOT / 'results/legacy_25k/even_risk_routing'
SCENARIO = ROOT / 'config/scenarios/full_rulebook_monthly_500.json'
POOL_PROFILE = ROOT / 'config/studies/legacy_25k_fixed_pool.json'
SAVED_POOL = ROOT / 'results/legacy_25k/routing_fixed_pool/comparison.csv'
CAP = 20
SEATS = 5
STARTS = (2020, 2021, 2022, 2023, 2024, 2025)
ARMS = ('one_mnq', 'one_mnq_skip_450', 'ceiling_100', 'ceiling_150', 'ceiling_250', 'ceiling_450',
        'one_mnq_skip_100', 'extra_only_100', 'two_mnq_within_450', 'three_mnq_within_450')
STRESS_ARMS = ('one_mnq_skip_450', 'ceiling_100', 'extra_only_100', 'two_mnq_within_450')
STRESS_FEE_USD = 1.0  # about one MNQ tick of slippage per side

BASE = TAPE = WITHDRAWALS = None


def initialize():
    global BASE, TAPE, WITHDRAWALS
    BASE = load_config(SCENARIO)
    TAPE = load_tape(BASE)
    WITHDRAWALS = json.loads(POOL_PROFILE.read_text(encoding='utf-8'))['withdrawals']


def contracts(arm, stop):
    """MNQ for one copy of a signal whose one-MNQ stop costs `stop` dollars; 0 skips it."""
    if arm == 'one_mnq':  # the saved pool study, which predates the 30% rule
        return 1
    if arm == 'one_mnq_skip_450':  # live today: a flat $450 planned-loss limit
        return int(stop <= 450)
    if arm == 'one_mnq_skip_100':  # the skip half of the $100 ceiling
        return int(stop <= 100)
    if arm == 'extra_only_100':  # the sizing half of the $100 ceiling
        return min(CAP, int(100 // stop)) if stop <= 100 else int(stop <= 450)
    if arm == 'two_mnq_within_450':  # more size everywhere, planned loss still within $450
        return 2 if stop <= 225 else int(stop <= 450)
    if arm == 'three_mnq_within_450':
        return 3 if stop <= 150 else 2 if stop <= 225 else int(stop <= 450)
    if arm.startswith('ceiling_'):
        return min(CAP, int(int(arm.split('_')[1]) // stop))
    raise ValueError(f'Unknown arm {arm!r}')


def sized_tape(tape, arm, extra_fee):
    fee = BASE.commission_usd_per_mnq_round_turn
    sized = []
    for trade in tape:
        stop = 2 * trade.candle_range  # USD at the strategy stop on one MNQ
        if stop <= 0:
            raise ValueError(f'Invalid source stop for {trade.trade_key}')
        k = contracts(arm, stop)
        if k:
            sized.append(replace(trade, mae_usd=trade.mae_usd * k, mfe_usd=trade.mfe_usd * k,
                                 gross_pnl_usd=trade.gross_pnl_usd * k - (k * (fee + extra_fee) - fee)))
    return sized


def run_case(job):
    arm, extra_fee, year, withdrawal = job
    tape = sized_tape([t for t in TAPE if t.entry_at.year >= year], arm, extra_fee)
    config = replace(BASE, expected_trades=len(tape), policy=WithdrawalPolicy(
        name=f"{withdrawal['amount_rule']}_{withdrawal['cadence']}_{withdrawal['retained_balance_usd']}",
        amount_rule=withdrawal['amount_rule'], cadence=withdrawal['cadence'],
        min_retained_balance_usd=withdrawal['retained_balance_usd'],
        quantize_to_amount=False, terminal_withdrawal='firm_permitted'))
    result, plan = fixed_pool_run(tape, config, copies=1, allocation='max_headroom',
                                  initial_seats=SEATS, max_live_accounts=20)
    assert result.copies_filled == len(tape) and result.routing['copy_coverage'] == 1
    assert plan.peak_live <= 20
    start = datetime.fromisoformat(plan.purchase_events[0]['at'])
    financing = funding_requirements(result, plan, [(start, SEATS * config.purchase_fee_usd)])
    row = measure(result, plan.peak_live)
    # How fast replacements were needed: the most bought within any 30 days.
    bought = sorted(datetime.fromisoformat(e['at']) for e in plan.purchase_events if e['emergency']
                    for _ in range(e['count']))
    busiest = max((sum(0 <= (b - a).days < 30 for b in bought) for a in bought), default=0)
    contracts_used = sum(contracts(arm, 2 * t.candle_range) for t in TAPE if t.entry_at.year >= year)
    return {'arm': arm, 'extra_fee_usd': extra_fee, 'start_year': year, 'withdrawal': config.policy.name,
            'signals': len(tape), 'mean_contracts': round(contracts_used / len(tape), 3),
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
    """The one-MNQ arm must reproduce the saved routing_fixed_pool R=1 max-headroom rows."""
    with SAVED_POOL.open(encoding='utf-8', newline='') as handle:
        saved = {(int(r['start_year']), r['withdrawal']): float(r['total_net_usd'])
                 for r in csv.DictReader(handle) if r['R'] == '1' and r['arm'] == 'max_headroom'}
    checked = 0
    for row in rows:
        key = (row['start_year'], row['withdrawal'])
        if row['arm'] == 'one_mnq' and row['extra_fee_usd'] == 0 and key in saved:
            assert round(row['total_net_usd'] - saved[key], 2) == 0, (key, row['total_net_usd'], saved[key])
            checked += 1
    assert checked == len(saved), (checked, len(saved))
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--workers', type=int, default=6)
    args = parser.parse_args()
    initialize()
    jobs = [(arm, 0.0, year, w) for arm, year, w in product(ARMS, STARTS, WITHDRAWALS)]
    jobs += [(arm, STRESS_FEE_USD, year, w) for arm, year, w in product(STRESS_ARMS, STARTS, WITHDRAWALS)]
    with ProcessPoolExecutor(max_workers=args.workers, initializer=initialize) as pool:
        rows = list(pool.map(run_case, jobs))
    checked = validate(rows)
    print(f'One-MNQ arm reproduces {checked} saved routing_fixed_pool totals to the cent')
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'comparison.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    payload = {'schema': 'pa_milky.even_risk_routing.v1', 'design': __doc__,
               'generated_utc': datetime.now(timezone.utc).isoformat(),
               'arms': ARMS, 'stress_arms': STRESS_ARMS, 'stress_fee_usd': STRESS_FEE_USD,
               'starts': STARTS, 'seats': SEATS, 'contract_cap': CAP, 'withdrawals': WITHDRAWALS,
               'validated_saved_rows': checked, 'base_config': to_payload(BASE),
               'inputs': input_digest(BASE), 'engine': engine_digest(),
               'runner_sha256': sha256_file(Path(__file__)), 'rows': rows}
    (OUT / 'study.json').write_text(json.dumps(payload, indent=2, default=str), encoding='utf-8')
    print(f'Wrote {OUT}')


if __name__ == '__main__':
    main()
