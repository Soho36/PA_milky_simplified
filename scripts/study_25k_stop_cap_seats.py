"""Does a smaller stop cap keep more seats alive in the one-seat-a-month plan?

The monthly-seat study's plan (scripts/study_25k_2026_monthly_seats.py): a fresh 25K seat on the 1st of
each month, RR 1.00 (RTL) at one MNQ, January 1 to December 4 of each year 2020-2026, no withdrawals.
Signals whose one-MNQ stop would risk more than the cap are skipped: $100, $150, $200, $250, $300 or
the live $450. Copy to all is run with seats on schedule only, topped up on the 1st, and replaced at
the next midnight; two routed seats replaced at the next midnight are the low-seat comparison.
"""
import csv
from datetime import datetime
from itertools import product
from pathlib import Path

import study_25k_2026_monthly_seats as monthly

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/legacy_25k/stop_cap_seats"
CAPS = (100, 150, 200, 250, 300, 450)
ARMS = (("blocked_copy_to_all", "scheduled_only", 12), ("blocked_copy_to_all", "top_up_monthly", 12),
        ("blocked_copy_to_all", "replace_next_midnight", 12), ("routed_max_headroom", "replace_next_midnight", 2))
HOLDOUT = datetime(2026, 7, 14)


def main():
    monthly.sizing.initialize()
    tape = monthly.load_trades(monthly.TAPE_DIR)
    fee = monthly.sizing.BASE.commission_per_copy_usd
    strategy, rows = [], []
    for year, cap in product(range(2020, 2027), CAPS):
        kept = [t for t in tape if datetime(year, 1, 1) <= t.entry_at and t.exit_at < datetime(year, 12, 5)
                and 2 * t.candle_range <= cap]
        gross = sum(t.gross_pnl_usd for t in kept)
        strategy.append(dict(year=year, stop_cap_usd=cap, trades=len(kept), pnl_before_commission_usd=round(gross, 2),
                             pnl_net_usd=round(gross - fee * len(kept), 2)))
    for year, cap, (routing, replacement, seat_cap) in product(range(2020, 2027), CAPS, ARMS):
        row, _ = monthly.run(tape, year, routing, "no_withdrawals", replacement, seat_cap, limit_usd=cap)
        deaths = row["death_dates"].split()
        row = dict(stop_cap_usd=cap, **row,
                   deaths_in_holdout=sum(d >= HOLDOUT.strftime("%Y-%m-%d") for d in deaths) if year == 2026 else None)
        rows.append(row)
        print(*(row[k] for k in ("year", "stop_cap_usd", "routing", "replacement", "seat_cap", "signals",
                                 "copies_filled", "seats_bought", "deaths", "deaths_in_holdout",
                                 "net_cash_plus_live_equity_usd")), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("summary.csv", rows), ("strategy.csv", strategy)):
        with (OUT / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=data[0])
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    main()
