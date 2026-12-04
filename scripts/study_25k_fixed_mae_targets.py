"""Size whole MNQ contracts within a stop-risk ceiling until a fresh 25K PA reaches its target."""
import argparse
import csv
import sys
from bisect import bisect_left
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pa_milky.account import Account
from pa_milky.config import load_config
from pa_milky.loader import load_tape
from pa_milky.payouts import build_context
from pa_milky.policy import UNBOUNDED_REQUEST_USD
from pa_milky.routing import entry_key
from pa_milky.simulator import decision_boundaries


OUT = ROOT / "results/legacy_25k/fixed_mae_targets"
SAFETY_NET = 1600
INITIAL_CONTRACT_CAP = 20  # Half the 25K plan's 40 MNQ before the safety net


def size_trade(trade, risk, unit_fee, cap):
    stop = 2 * trade.candle_range  # USD at the strategy stop on one MNQ
    if stop <= 0 or trade.mae_usd < -stop or trade.gross_pnl_usd < -stop:
        raise ValueError(f"Invalid source stop for {trade.trade_key}")
    size = min(cap, int(risk // stop))
    if size == 0:
        return None
    return replace(trade, mae_usd=trade.mae_usd * size, mfe_usd=trade.mfe_usd * size,
                   gross_pnl_usd=trade.gross_pnl_usd * size), unit_fee * size


def replay(start, config, initial_fills, full_fills, entry_times, next_free, target,
           *, first_payout=False):
    account = Account(1, start.strftime("%Y-%m"), start, 0, config.trailing_drawdown_usd,
                      config.frozen_floor_profit_usd, config.threshold_touch_fails,
                      starting_balance_usd=config.starting_balance_usd)
    index = bisect_left(entry_times, start)
    fills = initial_fills
    last_settlement_day = start.date()
    while index < len(fills) and account.alive:
        # A qualifying end-of-day balance unlocks the full size next session.
        if entry_times[index].date() > last_settlement_day and account.equity_profit_usd > SAFETY_NET:
            fills = full_fills
        if fills[index] is None:
            index += 1
            continue
        trade, fee = fills[index]
        account.apply(trade, commission_usd=fee, path_order=config.path_order)
        if account.alive and account.equity_profit_usd >= target:
            if not first_payout:
                break
            context = build_context(account, trade.exit_at, UNBOUNDED_REQUEST_USD, config)
            decision = config.rulebook.decide(context)
            if decision.approved:
                account.pay_out(decision.gross_usd, decision.received_usd, trade.exit_at)
                break
        last_settlement_day = trade.exit_at.date()
        index = next_free[index]
    return account


def outcome(reached, alive):
    if reached:
        return "reached"
    return "unresolved" if alive else "blown"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=int, choices=(SAFETY_NET, 3000), default=SAFETY_NET)
    parser.add_argument("--risk", type=int, default=450, help="Gross stop-risk ceiling in whole dollars.")
    parser.add_argument("--first-payout", action="store_true",
                        help="Continue until a close at or above target qualifies for a maximum first payout.")
    args = parser.parse_args()
    target_profit = args.target
    targets = sorted({1500, SAFETY_NET, target_profit})
    config = load_config(ROOT / "config/scenarios/full_rulebook_monthly_500.json")
    trades = sorted(load_tape(config), key=entry_key)
    entry_times = [t.entry_at for t in trades]
    # A busy account ignores new offers. At an exit it may enter immediately.
    next_free = [bisect_left(entry_times, t.exit_at, lo=i + 1) for i, t in enumerate(trades)]
    starts = decision_boundaries(entry_times[0], max(t.exit_at for t in trades), "daily")
    risk = args.risk
    if not 0 < risk <= 0.30 * config.trailing_drawdown_usd:
        parser.error("--risk must be positive and within the initial 30% MAE allowance")
    assert config.path_order == "mae_first"
    fee = config.commission_usd_per_mnq_round_turn
    fills = [size_trade(t, risk, fee, INITIAL_CONTRACT_CAP) for t in trades]
    full_fills = [size_trade(t, risk, fee, 2 * INITIAL_CONTRACT_CAP) for t in trades]
    rows = []
    for start in starts:
        account = replay(start, config, fills, full_fills, entry_times, next_free, target_profit,
                         first_payout=args.first_payout)
        row = dict(start=start.date().isoformat(), trades=account.trades_taken,
                   blown_at=account.died_at.isoformat() if account.died_at else "",
                   peak_usd=account.peak_profit_usd, best_close_usd=account.max_equity_profit_usd)
        for target in targets:
            row[f"close_{target}"] = outcome(account.max_equity_profit_usd >= target, account.alive)
            row[f"touch_{target}"] = outcome(account.peak_profit_usd >= target, account.alive)
        if args.first_payout:
            row.update(received_usd=account.received_usd,
                       first_payout_at=account.first_withdrawal_at.isoformat()
                       if account.first_withdrawal_at else "")
        rows.append(row)

    OUT.mkdir(parents=True, exist_ok=True)
    filename = "start_days.csv" if target_profit == SAFETY_NET else f"start_days_{target_profit}.csv"
    if args.first_payout:
        filename = f"first_payout_{target_profit}.csv"
        received = sum(row["received_usd"] for row in rows)
        print("First payouts:", sum(bool(row["first_payout_at"]) for row in rows),
              "received:", received, "net:", received - len(rows) * config.purchase_fee_usd)
    if risk != 450:
        filename = f"{Path(filename).stem}_risk_{risk}.csv"
    with (OUT / filename).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for key in (f"{basis}_{target}" for basis in ("close", "touch") for target in targets):
        print(key, {label: sum(r[key] == label for r in rows)
                    for label in ("reached", "blown", "unresolved")})
    print("Signals wider than budget:", fills.count(None), "of", len(fills))


if __name__ == "__main__":
    main()
