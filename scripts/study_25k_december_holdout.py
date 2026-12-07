"""Score the fixed routed 25K policy from July 14 onward on the extended native RR tape."""
import csv
import json
from collections import Counter
from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path
from statistics import median

import study_25k_headroom_gated_sizing as sizing
from pa_milky.loader import load_trades

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "outputs/holdout_20261205"
OUT = ROOT / "results/legacy_25k/december_2026_holdout"
CUT = datetime(2026, 7, 14)
SWITCH = datetime(2026, 3, 6)  # first minute where the old tape's price file leaves the exchange data
DATA = Path("F:/DATABENTO/MNQ_16_YEARS")
OLD_BARS = DATA / "MT5_databento-ohlcv-1m.csv"  # behind the original RR exports
NEW_BARS = DATA / "NQ_extended_20261205/MT5_NQ_continuous_2010-2026_ohlcv-1m.csv"


def bars_2026(path):
    """1-minute bars from January 1 to the cut, keyed by MT5 date and time."""
    out = {}
    with path.open("rb") as f:
        f.seek(-30_000_000, 2)
        f.readline()
        for line in f:
            if b"2026.01.01" <= line[:10] < CUT.strftime("%Y.%m.%d").encode():
                p = line.split()
                out[p[0] + b" " + p[1]] = (tuple(map(float, p[2:6])), int(p[7]))
    return out


def compare_price_files():
    old, new = bars_2026(OLD_BARS), bars_2026(NEW_BARS)
    common = sorted(old.keys() & new.keys())
    differ = [k for k in common if old[k][0] != new[k][0]]
    print("2026 bars old", len(old), "new", len(new), "common", len(common), "first OHLC difference", differ[0])
    for lo, hi in ((b"2026.01", b"2026.03.06"), (b"2026.03.06", b"2026.07.14")):
        keys = [k for k in common if lo <= k[:10] < hi]
        print(lo.decode(), "to", hi.decode(), "bars", len(keys), "identical OHLC",
              sum(old[k][0] == new[k][0] for k in keys), "median volume ratio old/new",
              round(median(old[k][1] / new[k][1] for k in keys), 2),
              "mean bar-range difference", round(sum((old[k][0][1]-old[k][0][2]) - (new[k][0][1]-new[k][0][2])
                                                     for k in keys) / len(keys), 3))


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


def write_strategy_limit(tape):
    """The raw strategy at one MNQ, every signal versus the $450 stop limit, with no accounts."""
    fee = sizing.BASE.commission_per_copy_usd
    spans = [(f"{y} Jul 14-Dec 4", datetime(y,7,14), datetime(y,12,5)) for y in range(2020, 2027)]
    spans.append(("2020-01-01 to 2026-07-13", datetime(2020,1,1), CUT))
    rows = []
    for label, lo, hi in spans:
        span = sorted((t for t in tape if lo <= t.entry_at < hi), key=lambda t: t.exit_at)
        for rule, trades in (("every_signal", span), ("limit_450", [t for t in span if 2*t.candle_range <= 450]),
                             ("skipped_by_limit", [t for t in span if 2*t.candle_range > 450])):
            equity = peak = drawdown = 0.0
            for t in trades:
                equity += t.gross_pnl_usd - fee
                peak = max(peak, equity)
                drawdown = min(drawdown, equity - peak)
            gross = sum(t.gross_pnl_usd for t in trades)
            rows.append(dict(span=label, rule=rule, trades=len(trades), pnl_before_commission_usd=round(gross, 2),
                             pnl_net_usd=round(gross - fee*len(trades), 2),
                             win_rate_pct=round(100*sum(t.gross_pnl_usd > 0 for t in trades)/len(trades), 1) if trades else None,
                             max_drawdown_net_usd=round(drawdown, 2)))
            print(*rows[-1].values())
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT/"strategy_limit.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    skipped = sorted((t for t in tape if t.entry_at >= CUT and 2*t.candle_range > 450), key=lambda t: t.entry_at)
    for t in skipped:
        print("holdout skipped", t.entry_at, t.window_id, "stop", 2*t.candle_range, "P&L", t.gross_pnl_usd)


def main():
    sizing.initialize()
    tape = load_trades(RUN / "tape")
    assert max(t.exit_at for t in tape).date().isoformat() == "2026-12-04"
    assert all(not (t.entry_at < CUT <= t.exit_at) for t in tape)
    pre = [t for t in tape if t.exit_at < CUT]
    post = [t for t in tape if t.entry_at >= CUT]
    assert len({t.window_id for t in post}) == 23

    def signatures(trades, since, until):
        return Counter((t.window_id,t.entry_at,t.exit_at,t.mae_usd,t.mfe_usd,t.gross_pnl_usd,t.candle_range)
                       for t in trades if since <= t.entry_at < until)

    for since, until in ((datetime(2020,1,1), CUT), (datetime(2026,1,1), SWITCH), (SWITCH, CUT)):
        old, new = signatures(sizing.TAPE, since, until), signatures(pre, since, until)
        print("overlap", since.date(), "to", until.date(), "old", old.total(), "new", new.total(),
              "exact trade matches", (old & new).total())
    old_months = Counter(s[1].month for s in (signatures(sizing.TAPE, datetime(2020,1,1), datetime(2026,1,1))
                                                     - signatures(pre, datetime(2020,1,1), datetime(2026,1,1))).elements())
    print("pre-2026 unmatched old trades by calendar month", dict(sorted(old_months.items())))
    for since in (datetime(2020,1,1), SWITCH):
        print("one-MNQ P&L before commissions", since.date(), "to", CUT.date(),
              *[(name, round(sum(t.gross_pnl_usd for t in trades
                                 if since <= t.entry_at and t.exit_at < CUT and 2*t.candle_range <= 450), 2))
                for name, trades in (("old", sizing.TAPE), ("new", pre))])
    compare_price_files()
    print("holdout",len(post), min(t.entry_at for t in post), max(t.exit_at for t in post),
          "eligible",sum(2*t.candle_range<=450 for t in post))
    write_strategy_limit(tape)
    rows =[replay(tape,y,a,f) for y in sizing.STARTS for f in (0,1) for a in (sizing.LIVE,"gate_3000")]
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
