"""Score the fixed routed 25K policy from July 14 onward on the extended native RR tape."""
import csv
import json
from collections import Counter
from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path

import study_25k_headroom_gated_sizing as sizing
from pa_milky.loader import load_trades

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "outputs/holdout_20261205"
OUT = ROOT / "results/legacy_25k/december_2026_holdout"
CUT = datetime(2026, 7, 14)


def snapshot(accounts):
    alive = [a for a in accounts if a.alive]
    return dict(equity=round(sum(a.equity_profit_usd for a in alive), 2),
                headrooms=[a.headroom_usd for a in alive])


class TracedRouter(sizing.HeadroomSizedRouter):
    """Also records each fill's tape P&L before commissions, at the contracts it traded."""

    def __init__(self, *args, pnl, **kwargs):
        super().__init__(*args, **kwargs)
        self.pnl = pnl

    def exit(self, index, trade, **kwargs):
        before = len(self.log)
        filled = super().exit(index, trade, **kwargs)
        self.pnl.extend((at, k, trade.gross_pnl_usd * k) for at, k, _ in self.log[before:])
        return filled


def replay(tape, year, arm, extra):
    tape = [t for t in tape if t.entry_at.year >= year and 2*t.candle_range <= 450]
    cfg = replace(sizing.BASE, expected_trades=len(tape), policy=sizing.WithdrawalPolicy(
        name="minimum_calendar_month_30000", amount_rule="minimum", cadence="calendar_month",
        min_retained_balance_usd=30000, quantize_to_amount=False, terminal_withdrawal="none"))
    plan = sizing.ReplayPlan([1]*len(tape), {datetime(year,1,1):3}, procurement="fixed_pool",
                             max_live_accounts=3)
    log, pnl, marks = [], [], {}

    def observe(at, accounts, event, trade):
        if at == CUT and event == "decision":
            marks["opening"] = snapshot(accounts)
        if event == "horizon":
            marks["ending"] = snapshot(accounts)

    router = partial(TracedRouter, arm=arm, fee=cfg.commission_per_copy_usd,
                     extra_fee=extra, log=log, pnl=pnl)
    book = sizing.run_book(tape, cfg, routing=sizing.RoutingPolicy(copies=1, allocation="max_headroom"),
                           replay=plan, router_factory=router, observer=observe)
    assert not book.terminal_payouts and sizing.measure(book, plan.peak_live)["economics"]["residual_usd"] == 0
    pays = [p for p in book.payouts if p.at >= CUT]
    purchased = sum(a.activated_at >= CUT for a in book.accounts)
    deaths = sum(a.died_at is not None and a.died_at >= CUT for a in book.accounts)
    fills = [k for at,k,_ in log if at >= CUT]
    gross = {k: round(sum(p for at,kk,p in pnl if at >= CUT and kk == k), 2) for k in (1, 2)}
    opening, ending = marks["opening"], marks["ending"]
    net = round(sum(p.received_usd for p in pays) - purchased * cfg.purchase_fee_usd, 2)
    assert len(opening["headrooms"]) + purchased - deaths == len(ending["headrooms"])
    return dict(start_year=year, arm=arm, extra_fee=extra, fills=len(fills), two_mnq=fills.count(2),
                gross_pnl_1mnq_fills_usd=gross[1], gross_pnl_2mnq_fills_usd=gross[2],
                payouts=len(pays), received_usd=round(sum(p.received_usd for p in pays),2),
                purchases=purchased, deaths=deaths, net_cash_usd=net,
                opening_live_equity=opening["equity"], ending_live_equity=ending["equity"],
                cash_plus_change_in_live_equity=round(net+ending["equity"]-opening["equity"],2),
                opening_headrooms=json.dumps(opening["headrooms"]), ending_headrooms=json.dumps(ending["headrooms"]))


def main():
    sizing.initialize()
    tape = load_trades(RUN / "tape")
    assert max(t.exit_at for t in tape).date().isoformat() == "2026-12-04"
    assert all(not (t.entry_at < CUT <= t.exit_at) for t in tape)
    pre = [t for t in tape if t.exit_at < CUT]
    post = [t for t in tape if t.entry_at >= CUT]
    assert len({t.window_id for t in post}) == 23

    def signatures(trades, since):
        return Counter((t.window_id,t.entry_at,t.exit_at,t.mae_usd,t.mfe_usd,t.gross_pnl_usd,t.candle_range)
                       for t in trades if t.entry_at >= since)

    for since in (datetime(2020,1,1),datetime(2026,6,1)):
        old, new = signatures(sizing.TAPE, since), signatures(pre, since)
        print("overlap from", since.date(), "old", old.total(), "new", new.total(),
              "exact trade matches", (old & new).total())
    print("holdout",len(post), min(t.entry_at for t in post), max(t.exit_at for t in post),
          "eligible",sum(2*t.candle_range<=450 for t in post))
    for y in range(2020, 2027):  # the tape before commissions at one MNQ, same calendar span
        span = [t for t in tape if datetime(y,7,14) <= t.entry_at < datetime(y,12,5) and 2*t.candle_range <= 450]
        print("Jul 14-Dec 4", y, "trades", len(span), "one-MNQ P&L before commissions",
              round(sum(t.gross_pnl_usd for t in span), 2))
    rows = [replay(tape,y,a,f) for y in sizing.STARTS for f in (0,1) for a in (sizing.LIVE,"gate_3000")]
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/"comparison.csv").open("w",encoding="utf-8",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for fee in (0,1):
        for year in sizing.STARTS:
            base,gate=[r for r in rows if r["start_year"]==year and r["extra_fee"]==fee]
            print(year,fee,[(r["net_cash_usd"],r["deaths"],r["two_mnq"],r["cash_plus_change_in_live_equity"])
                             for r in (base,gate)])


if __name__ == "__main__":
    main()
