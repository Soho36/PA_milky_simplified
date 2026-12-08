"""2026 counterfactual: one new 25K seat on the 1st of every month, every signal copied to all seats.

The RR 1.00 (RTL) tape on the rebuilt symbol, one MNQ, the $450 stop limit. "Blocked" copies each
signal to every live seat without an open position; "routed" sends it to the single free seat with
the most headroom. Seats are $200 each. Either they are bought on schedule only, or every seat that
dies is also replaced, at the next midnight or on the next 1st, so the book holds one live seat per
month elapsed. Routing can only use a few seats at once, so it is also run with its live seats capped
at one to four, replaced the same two ways. Each arm runs with no withdrawals and with the $500 monthly minimum that keeps $30,000. Earlier years repeat the
same January 1 to December 4 plan for context.
"""
import csv
from collections import Counter
from itertools import product
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import study_25k_headroom_gated_sizing as sizing
from pa_milky.loader import load_trades
from pa_milky.policy import WithdrawalPolicy
from pa_milky.routing import RoutingPolicy, TradeRouter, capacity_audit
from pa_milky.routing_study import ReplayPlan, measure
from pa_milky.simulator import run_book

ROOT = Path(__file__).resolve().parents[1]
TAPE_DIR = ROOT / "outputs/holdout_20261205/tape"
OUT = ROOT / "results/legacy_25k/monthly_seats_2026"
LIMIT_USD = 450
ROUTING = {"blocked_copy_to_all": RoutingPolicy(mode="blocked"),
           "routed_max_headroom": RoutingPolicy(mode="routed", copies=1, allocation="max_headroom")}
PAYOUTS = {"no_withdrawals": WithdrawalPolicy(),
           "minimum_monthly_keep_30000": WithdrawalPolicy(
               name="minimum_calendar_month_30000", amount_rule="minimum", cadence="calendar_month",
               min_retained_balance_usd=30000, quantize_to_amount=False, terminal_withdrawal="none")}


REPLACEMENTS = ("scheduled_only", "replace_next_midnight", "top_up_monthly")


class SeatTarget:
    """Purchases at each midnight toward one live seat per month elapsed, never more than the cap.

    The engine reads replay purchases with get(boundary, 0). "scheduled_only" buys one seat on each
    1st; "replace_next_midnight" also buys back any seat that died since the last midnight;
    "top_up_monthly" buys back dead seats only on the 1st.
    """

    def __init__(self, replacement, cap):
        assert replacement in REPLACEMENTS and (replacement != "scheduled_only" or cap == 12)
        self.replacement, self.cap, self.accounts = replacement, cap, None

    def get(self, boundary, default=0):
        target = min(boundary.month, self.cap)
        if self.accounts is None:
            return target if boundary.day == 1 else default
        if self.replacement == "scheduled_only":
            return 1 if boundary.day == 1 else default
        if self.replacement == "top_up_monthly" and boundary.day != 1:
            return default
        return max(0, target - sum(a.alive for a in self.accounts))


def free_router(trades, policy, *, demand=None, provision=None):
    """The ordinary router: the replay plan supplies purchases only, never copy demand."""
    return TradeRouter(trades, policy)


def run(tape, year, routing, payout, replacement="scheduled_only", seat_cap=12, limit_usd=LIMIT_USD):
    trades = [t for t in tape if datetime(year, 1, 1) <= t.entry_at and t.exit_at < datetime(year, 12, 5)
              and 2 * t.candle_range <= limit_usd]
    cfg = replace(sizing.BASE, expected_trades=len(trades), max_accounts=12, policy=PAYOUTS[payout])
    months, peak = [], {"alive": 0}

    target = SeatTarget(replacement, seat_cap)

    def observe(at, accounts, event, trade):
        target.accounts = accounts
        alive = sum(a.alive for a in accounts)
        peak["alive"] = max(peak["alive"], alive)
        if event == "decision" and at.day == 1:
            months.append(dict(year=year, routing=routing, payouts=payout, replacement=replacement, seat_cap=seat_cap, month=at.strftime("%Y-%m"),
                               bought_so_far=len(accounts), alive=alive,
                               died_so_far=sum(not a.alive for a in accounts),
                               live_equity_usd=round(sum(a.equity_profit_usd for a in accounts if a.alive), 2),
                               received_so_far_usd=round(sum(a.received_usd for a in accounts), 2)))

    plan = ReplayPlan([], target, procurement="reuse")
    book = run_book(trades, cfg, routing=ROUTING[routing], observer=observe, replay=plan, router_factory=free_router)
    alive = [a for a in book.accounts if a.alive]
    received = round(sum(p.received_usd for p in book.payouts), 2)
    assert received == round(sum(a.received_usd for a in book.accounts), 2)
    assert not book.terminal_payouts and sum(e["count"] for e in plan.purchase_events) == len(book.accounts)
    assert measure(book, plan.peak_live)["economics"]["residual_usd"] == 0
    # One seat per 1st up to the last exit (a tighter stop cap can end the tape before December 1).
    assert replacement != "scheduled_only" or len(book.accounts) == min(12, book.tape_last_exit.month)
    paid_seats = len(book.accounts) * cfg.purchase_fee_usd
    equity = round(sum(a.equity_profit_usd for a in alive), 2)
    by_seat = Counter(a for fill in book.routing_fills for a in fill["accounts"])
    deaths = sorted(a.died_at.strftime("%Y-%m-%d") for a in book.accounts if not a.alive)
    return dict(year=year, routing=routing, payouts=payout, replacement=replacement, seat_cap=seat_cap, signals=len(trades), copies_filled=book.copies_filled,
                seats_bought=len(book.accounts), alive_at_end=len(alive), max_alive=peak["alive"],
                deaths=len(deaths), death_dates=" ".join(deaths), payouts_received=len(book.payouts),
                received_usd=received, seat_cost_usd=paid_seats, net_cash_usd=round(received - paid_seats, 2),
                ending_live_equity_usd=equity, net_cash_plus_live_equity_usd=round(received - paid_seats + equity, 2),
                trades_by_seat=" ".join(str(by_seat[a.account_id]) for a in book.accounts),
                ending_headrooms=" ".join(f"{a.headroom_usd:.0f}" for a in sorted(alive, key=lambda a: a.account_id))), months


def main():
    sizing.initialize()
    tape = load_trades(TAPE_DIR)
    assert max(t.exit_at for t in tape).date().isoformat() == "2026-12-04"
    rows, months = [], []
    signals = [t for t in tape if t.entry_at.year == 2026 and 2 * t.candle_range <= LIMIT_USD]
    audit = capacity_audit(signals)
    print("2026 signals", audit["trades"], "most positions open at once", audit["peak_positions"],
          "open positions right after each entry", dict(sorted(audit["occupancy_after_entry_counts"].items())))
    for year in range(2020, 2027):
        cases = [(r, p, x, 12) for r, p, x in product(ROUTING, PAYOUTS, REPLACEMENTS)]
        cases += [("routed_max_headroom", p, x, cap) for p, x, cap in
                  product(PAYOUTS, ("replace_next_midnight", "top_up_monthly"), (1, 2, 3, 4))]
        for routing, payout, replacement, seat_cap in cases:
            row, month_rows = run(tape, year, routing, payout, replacement, seat_cap)
            rows.append(row)
            months.extend(month_rows)
            print(*(row[k] for k in ("year", "routing", "payouts", "replacement", "seat_cap", "seats_bought", "copies_filled", "alive_at_end", "max_alive",
                                     "deaths", "received_usd", "net_cash_usd", "ending_live_equity_usd",
                                     "net_cash_plus_live_equity_usd")), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("summary.csv", rows), ("monthly.csv", months)):
        with (OUT / name).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=data[0])
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    main()
