"""Replay the saved Legacy 25K purchase cases with a shared open-risk allowance."""
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import study_account_purchases as purchases
from study_monthly_replacements import NAMES, diagnostics
from pa_milky.acquisition import AcquisitionPolicy
from pa_milky.economics import Economics
from pa_milky.provenance import input_digest
from pa_milky.routing import RoutingPolicy, entry_key
from pa_milky.simulator import run_book


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/legacy_25k/mae_monthly_replacements"
ADVANCE = "monthly_advance_replacements"
MODES = ("control", "skip", "tighten")
TICK_USD = 0.50  # One MNQ contract


def allowance(profit):
    if profit < 1600:
        return 450.0
    percent = 50 if profit >= 3200 else 30
    # Work in whole ticks. A fractional tick of loss would exceed the limit.
    cents = round(profit * 100)
    tick_cents = int(TICK_USD * 100)
    return (cents * percent // (100 * tick_cents)) * TICK_USD


class RiskBook:
    """Reserve entry-time bracket risk individually for each live account."""

    def __init__(self, mode):
        self.mode = mode
        self.reserved = {}
        self.limit = {}
        self.assignments = {}
        self.fills = None
        self.skipped = self.tightened = self.stopped = 0

    def attach(self, trades, policy, **unused):
        self.entries = sorted(enumerate(trades), key=lambda item: entry_key(item[1]))
        self.index = 0
        return self

    @property
    def next_entry(self):
        if self.index < len(self.entries):
            return self.entries[self.index][1].entry_at

    def observe(self, at, accounts, event, trade):
        if event != "decision":
            return
        for account in accounts:
            if account.alive:
                seat = account.account_id
                self.limit[seat] = allowance(account.equity_profit_usd)
                self.reserved.setdefault(seat, 0.0)
                if self.mode != "control" and self.reserved[seat] > self.limit[seat]:
                    raise ValueError(f"Overnight risk needs repricing at {at}, seat {seat}")

    def enter(self, accounts):
        index, trade = self.entries[self.index]
        self.index += 1
        natural = 2 * trade.candle_range
        selected = []
        for account in accounts:
            if not account.alive:
                continue
            seat = account.account_id
            free = self.limit[seat] - self.reserved[seat]
            risk = natural
            if self.mode != "control" and natural > free:
                if self.mode == "skip" or free < TICK_USD:
                    self.skipped += 1
                    continue
                risk = free
                self.tightened += 1
            self.reserved[seat] += risk
            selected.append((account, risk))
        self.assignments[index] = selected

    def exit(self, index, trade, *, commission, path_order):
        copies = 0
        for account, risk in self.assignments.pop(index):
            self.reserved[account.account_id] -= risk
            if not account.alive:
                continue
            fill = trade
            if risk < 2 * trade.candle_range and trade.mae_usd <= -risk:
                # The inherited MAE-first path hits the new protective stop
                # before its MFE. Its actual hit timestamp is unavailable.
                fill = replace(trade, mae_usd=-risk, mfe_usd=0, gross_pnl_usd=-risk)
                self.stopped += 1
            account.apply(fill, commission_usd=commission, path_order=path_order)
            copies += 1
        return copies

    def summary(self):
        assert not self.assignments and all(v == 0 for v in self.reserved.values())
        return {"copies_skipped": self.skipped, "copies_tightened": self.tightened,
                "tightened_stops_hit": self.stopped}


def evaluate(job):
    mode, original = job
    name = original["purchase_policy"]
    policy = purchases.WithdrawalPolicy.from_payload(original["withdrawal_config"])
    acq = AcquisitionPolicy(**original["acquisition_config"])
    book = RiskBook(mode)
    result = run_book(purchases.T, replace(purchases.C, policy=policy), acquisition=acq,
                      routing=RoutingPolicy(), router_factory=book.attach, observer=book.observe)
    cash = result.acquisition.summary()
    assert cash["cash_identity_residual_usd"] == Economics.measure(result).residual_usd == 0
    assert result.pocket_usd == cash["net_cash_created_usd"]
    terminal = round(sum(event.received_usd for event in result.terminal_payouts), 2)
    metrics = dict(ongoing_net_cash_usd=round(result.pocket_usd - terminal, 2),
                   combined_net_cash_usd=result.pocket_usd, terminal_received_usd=terminal,
                   accounts_bought=len(result.accounts), alive_before_terminal=result.alive_at_horizon,
                   purchase_spend_usd=result.total_purchase_cost_usd,
                   ending_owner_cash_usd=cash["ending_owner_cash_usd"], **diagnostics(result))
    if mode == "control":
        for field, value in metrics.items():
            assert value == original[field], (name, policy.name, field, value, original[field])
    return dict(purchase_policy=name, withdrawal_policy=policy.name, initial_cash_usd=acq.initial_cash_usd,
                monthly_contribution_usd=acq.monthly_contribution_usd, mode=mode, **metrics,
                deaths=len(result.dead), settled_copies=result.copies_filled, **result.routing,
                ongoing_delta_usd=round(metrics["ongoing_net_cash_usd"]-original["ongoing_net_cash_usd"], 2),
                total_delta_usd=round(result.pocket_usd-original["combined_net_cash_usd"], 2))


def main():
    purchases.initialize()
    assert purchases.C.path_order == "mae_first" and purchases.C.contracts_per_copy == 1
    assert all(t.candle_range > 0 and -t.mae_usd <= 2*t.candle_range
               and t.gross_pnl_usd >= min(0, t.mae_usd) for t in purchases.T)
    sources = [(purchases.study_path(purchases.STUDY, "replacements"), NAMES),
               (ROOT / "archives/studies/monthly_replacements_future_slots", (ADVANCE,))]
    cases = []
    current = input_digest(purchases.C)["files"]
    for folder, names in sources:
        saved = json.loads((folder / "study.json").read_text(encoding="utf-8"))
        differences = {k for k in current.keys() | saved["inputs"]["files"].keys()
                       if current.get(k) != saved["inputs"]["files"].get(k)}
        assert differences <= {"RR_stats/16-17"}, differences
        if differences:
            # Only Sharpe changed in this known stats export. It is unused by
            # the simulator. Every trade export still matches byte-for-byte.
            assert current["RR_stats/16-17"]["sha256"] == (
                "aa94d8afb32421fea1a8192859cdf4c4e311be8d0605bc4cd137102485850178")
            assert saved["inputs"]["files"]["RR_stats/16-17"]["sha256"] == (
                "6d25a81cec21679f9745e4da26ad5b8ec7e83806da9fc88403319ee4660916ec")
        assert saved["config"] == purchases.to_payload(purchases.C)
        cases.extend(r for r in saved["rows"] if r["purchase_policy"] in names)
    assert len(cases) == 60
    jobs = [(mode, case) for case in cases for mode in MODES]
    with ProcessPoolExecutor(max_workers=purchases.STUDY["workers"], initializer=purchases.initialize) as pool:
        rows = []
        for i, row in enumerate(pool.map(evaluate, jobs), 1):
            rows.append(row)
            if i % 15 == 0:
                print(f"Completed {i}/{len(jobs)}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "comparisons.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(OUT, flush=True)


if __name__ == "__main__":
    main()
