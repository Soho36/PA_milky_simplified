"""Twelve 25K seats split into fixed groups: each signal goes to one group and is copied inside it.

Group size 12 is copy-to-all (one group); group size 1 is plain routing (twelve groups of one). In
between, 4 x 3 means each signal is copied to the three seats of one of four groups. The chosen group is
the next free one in turn ("round robin") or the free group with the highest mean headroom. A seat
holds one position at a time; a group with an open position skips new signals.

The book holds 12 live seats from January 1: a seat that dies is replaced at the next midnight by a
fresh $200 seat, which joins the group it left. RR 1.00 (RTL) tape on the rebuilt symbol, one MNQ, the
$450 stop limit, January 1 to December 4 of each year 2020-2026, no withdrawals.
"""
import csv
from dataclasses import replace
from datetime import datetime
from itertools import product
from pathlib import Path

import study_25k_headroom_gated_sizing as sizing
from pa_milky.loader import load_trades
from pa_milky.policy import WithdrawalPolicy
from pa_milky.routing import RoutingPolicy, TradeRouter
from pa_milky.routing_study import ReplayPlan, measure
from pa_milky.simulator import run_book

ROOT = Path(__file__).resolve().parents[1]
TAPE_DIR = ROOT / "outputs/holdout_20261205/tape"
OUT = ROOT / "results/legacy_25k/seat_groups"
SEATS = 12
LIMIT_USD = 450
GROUP_SIZES = (1, 2, 3, 4, 6, 12)
ALLOCATIONS = ("round_robin", "max_headroom")


class FullBook:
    """Replay purchases: 12 seats on January 1, then any seat that died is bought back at midnight."""

    def __init__(self):
        self.accounts = None

    def get(self, boundary, default=0):
        if self.accounts is None:
            return SEATS
        return max(0, SEATS - sum(a.alive for a in self.accounts))


class GroupRouter(TradeRouter):
    """Each signal goes to one fixed group of seats and is copied to that group's free seats."""

    def __init__(self, trades, policy, *, groups, allocation, demand=None, provision=None):
        super().__init__(trades, policy)
        self.groups, self.allocation = groups, allocation
        self.member = {}       # account_id -> group index
        self.last_group = -1

    def enter(self, accounts):
        index, trade = self.entries[self.index]
        eligible = [a for a in accounts if a.alive and a.activated_at <= trade.entry_at]
        for account in sorted(eligible, key=lambda a: a.account_id):
            if account.account_id not in self.member:  # a new seat joins the group with fewest live seats
                sizes = [sum(self.member.get(a.account_id) == g for a in eligible) for g in range(self.groups)]
                self.member[account.account_id] = sizes.index(min(sizes))
        free = {g: [a for a in eligible if self.member[a.account_id] == g and a.account_id not in self.busy]
                for g in range(self.groups)}
        candidates = [g for g in range(self.groups) if free[g]]
        if not candidates:
            chosen = None
        elif self.allocation == "round_robin":
            chosen = min(candidates, key=lambda g: ((g - self.last_group - 1) % self.groups, g))
        else:
            mean = {g: sum(a.headroom_usd for a in eligible if self.member[a.account_id] == g)
                    / sum(self.member[a.account_id] == g for a in eligible) for g in candidates}
            chosen = min(candidates, key=lambda g: (-mean[g], g))
        selected = free[chosen] if chosen is not None else []
        if chosen is not None:
            self.last_group = chosen
        self.assignments[index] = selected
        self.busy.update(a.account_id for a in selected)
        self.peak_occupied = max(self.peak_occupied, len(self.busy))
        self.offered += 1
        self.requested += len(selected)
        self.filled += len(selected)
        self.missed += int(not selected)
        self.fills.append({"trade_key": trade.trade_key, "entry_at": trade.entry_at.isoformat(),
                           "group": chosen, "accounts": [a.account_id for a in selected]})
        self.index += 1


def run(tape, year, group_size, allocation):
    trades = [t for t in tape if datetime(year, 1, 1) <= t.entry_at and t.exit_at < datetime(year, 12, 5)
              and 2 * t.candle_range <= LIMIT_USD]
    cfg = replace(sizing.BASE, expected_trades=len(trades), policy=WithdrawalPolicy())
    target = FullBook()

    def observe(at, accounts, event, trade):
        target.accounts = accounts

    def router(trades, policy, *, demand=None, provision=None):
        return GroupRouter(trades, policy, groups=SEATS // group_size, allocation=allocation)

    plan = ReplayPlan([], target, procurement="reuse")
    book = run_book(trades, cfg, routing=RoutingPolicy(mode="blocked"), observer=observe, replay=plan,
                    router_factory=router)
    assert measure(book, plan.peak_live)["economics"]["residual_usd"] == 0
    assert sum(e["count"] for e in plan.purchase_events) == len(book.accounts)
    end = book.tape_last_exit
    live_days = sum(((a.died_at or end) - a.activated_at).total_seconds() / 86400 for a in book.accounts)
    alive = [a for a in book.accounts if a.alive]
    seat_cost = len(book.accounts) * cfg.purchase_fee_usd
    equity = round(sum(a.equity_profit_usd for a in alive), 2)
    trading = round(sum(a.equity_profit_usd for a in book.accounts), 2)  # dead seats keep their value at death
    signals_taken = sum(bool(f["accounts"]) for f in book.routing_fills)
    return dict(year=year, group_size=group_size, groups=SEATS // group_size, allocation=allocation,
                signals=len(trades), signals_taken=signals_taken, seat_trades=book.copies_filled,
                seat_trades_per_30_live_days=round(30 * book.copies_filled / live_days, 1),
                seats_bought=len(book.accounts), deaths=len(book.accounts) - len(alive),
                seat_cost_usd=seat_cost, ending_live_equity_usd=equity,
                cash_plus_live_equity_usd=round(equity - seat_cost, 2),
                trading_pnl_all_seats_usd=trading,
                trading_pnl_per_seat_trade_usd=round(trading / book.copies_filled, 2))


def main():
    sizing.initialize()
    tape = load_trades(TAPE_DIR)
    assert max(t.exit_at for t in tape).date().isoformat() == "2026-12-04"
    rows = [run(tape, year, g, alloc) for year, g, alloc in product(range(2020, 2027), GROUP_SIZES, ALLOCATIONS)]
    for row in rows:
        print(*row.values(), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "summary.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
