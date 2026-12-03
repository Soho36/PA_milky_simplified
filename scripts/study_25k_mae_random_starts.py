"""Random Legacy 25K starts with free, immediate replacement and no withdrawals.

Each slot opens an account at a random midnight and trades the RR 1.00 tape to
its end. A dead account is replaced, at no cost, at the next midnight decision.
Nothing is ever withdrawn, so the book finishes holding its accounts' equity.
The same slots are replayed without the PropFirm 30% open-loss rule and with it
(skip the entry, or tighten the stop), so the rule is the only difference.

Slots never interact: every account copies every trade and no cash is shared.
One replay that opens an account at every midnight therefore gives each start
day's first life, and chaining those lives through their replacements gives
every possible slot. A random book is then a sum over random start days. Direct
replays of a few random books, replacing deaths live, must reproduce the
chained totals exactly.
"""
import csv
import json
import random
import statistics
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import study_account_purchases as purchases
from study_25k_mae_replacements import MODES, RiskBook
from pa_milky.account import Account, money
from pa_milky.policy import WithdrawalPolicy
from pa_milky.provenance import engine_digest, git_revision, input_digest
from pa_milky.routing import RoutingPolicy
from pa_milky.routing_study import ReplayPlan
from pa_milky.simulator import decision_boundaries, run_book


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/legacy_25k/mae_random_starts"
SLOTS = 20  # The live-account cap used throughout the Legacy studies
DRAWS = 10_000
CHECKS = 5
SEED = 20261203
METRICS = ("deaths", "replacements", "live_at_end", "final_equity_usd")
FEWER_IS_BETTER = {"deaths", "replacements"}


def config():
    # No withdrawals, no closing payout and free seats.
    return replace(purchases.C, policy=WithdrawalPolicy(), purchase_fee_usd=0.0)


def boundaries():
    trades = purchases.T
    return decision_boundaries(min(t.entry_at for t in trades),
                               max(t.exit_at for t in trades), "daily")


class Starts:
    """Open scheduled slots at midnight decisions and optionally replace deaths.

    ``schedule`` maps a decision's position to the number of new slots opened
    there. ``replaced_at`` records the decision that first saw each account dead,
    which is when a live replacement would open.
    """

    def __init__(self, cfg, schedule, *, replace_deaths):
        self.cfg = cfg
        self.schedule = schedule
        self.replace_deaths = replace_deaths
        self.decisions = 0
        self.slots = []
        self.replacements = 0
        self.watch = {}
        self.replaced_at = {}

    def open(self, at, accounts):
        cfg = self.cfg
        account = Account(account_id=len(accounts) + 1, cohort_month=f"{at:%Y-%m}", activated_at=at,
                          purchase_fee_usd=0.0, trailing_drawdown_usd=cfg.trailing_drawdown_usd,
                          frozen_floor_profit_usd=cfg.frozen_floor_profit_usd,
                          threshold_touch_fails=cfg.threshold_touch_fails,
                          starting_balance_usd=cfg.starting_balance_usd)
        accounts.append(account)
        self.watch[account.account_id] = account
        return account

    def __call__(self, at, accounts, event, trade):
        if event != "decision":
            return
        for seat in [seat for seat, account in self.watch.items() if not account.alive]:
            self.replaced_at[seat] = self.decisions
            del self.watch[seat]
        if self.replace_deaths:
            for slot, account in enumerate(self.slots):
                if not account.alive:
                    self.slots[slot] = self.open(at, accounts)
                    self.replacements += 1
        for _ in range(self.schedule.get(self.decisions, 0)):
            self.slots.append(self.open(at, accounts))
        self.decisions += 1


def run(mode, schedule, *, replace_deaths):
    cfg = config()
    book = RiskBook(mode)
    starts = Starts(cfg, schedule, replace_deaths=replace_deaths)

    def observe(at, accounts, event, trade):
        starts(at, accounts, event, trade)  # Open first, so new seats get a limit
        book.observe(at, accounts, event, trade)

    # The empty replay plan only switches on daily midnight decisions. Every
    # account is opened by ``starts``.
    result = run_book(purchases.T, cfg, routing=RoutingPolicy(), router_factory=book.attach,
                      replay=ReplayPlan([], {}), observer=observe)
    assert starts.decisions == len(boundaries())
    assert not result.payouts and not result.terminal_payouts
    return result, starts, book.summary()


def lifetimes(mode):
    """Open one account at every midnight and follow each first life."""
    count = len(boundaries())
    result, starts, activity = run(mode, {k: 1 for k in range(count)}, replace_deaths=False)
    assert len(result.accounts) == count
    safety = purchases.C.trailing_drawdown_usd + purchases.C.frozen_floor_profit_usd
    lives = []
    for k, account in enumerate(result.accounts):
        assert account.account_id == k + 1
        replaced_at = None if account.alive else starts.replaced_at.get(account.account_id, -1)
        lives.append(dict(replaced_at=replaced_at,
                          final=account.equity_profit_usd if account.alive else 0.0,
                          died_at=account.died_at, reason=account.death_reason,
                          peak=account.peak_profit_usd, safety=account.peak_profit_usd >= safety))
    return mode, lives, dict(activity, settled_copies=result.copies_filled)


def compose(lives):
    """Chain each start day's account into the replacements that follow it.

    ``lives[i]`` is ``(replaced_at, final_equity)`` for the account opened at
    decision ``i``. ``replaced_at`` is the decision that first saw it dead, None
    if it lived to the end, or -1 if it died after the last decision. Each chain
    is ``(deaths, replacements, live_at_end, final_equity)``.
    """
    chain = [None] * len(lives)
    for i in reversed(range(len(lives))):
        replaced_at, equity = lives[i]
        if replaced_at is None:
            chain[i] = (0, 0, True, equity)
        elif replaced_at < 0:
            chain[i] = (1, 0, False, 0.0)
        elif replaced_at <= i:
            raise ValueError("A replacement must open after the account it replaces")
        else:
            deaths, replacements, live, final = chain[replaced_at]
            chain[i] = (deaths + 1, replacements + 1, live, final)
    return chain


def book_totals(chain, starts):
    rows = [chain[i] for i in starts]
    return dict(deaths=sum(r[0] for r in rows), replacements=sum(r[1] for r in rows),
                live_at_end=sum(r[2] for r in rows),
                final_equity_usd=money(sum(r[3] for r in rows)))


def direct(job):
    mode, starts = job
    result, opened, _ = run(mode, Counter(starts), replace_deaths=True)
    return dict(deaths=len(result.dead), replacements=opened.replacements,
                live_at_end=result.alive_at_horizon, final_equity_usd=result.equity_at_horizon_usd)


def spread(values):
    cuts = statistics.quantiles(values, n=20, method="inclusive")
    return dict(mean=round(statistics.fmean(values), 2), p05=round(cuts[0], 2),
                median=round(statistics.median(values), 2), p95=round(cuts[-1], 2))


def main():
    purchases.initialize()
    days = boundaries()
    workers = max(len(MODES), purchases.STUDY["workers"])
    with ProcessPoolExecutor(max_workers=workers, initializer=purchases.initialize) as pool:
        grids = {}
        for mode, lives, activity in pool.map(lifetimes, MODES):
            grids[mode] = (lives, activity)
            print(f"Lifetimes done: {mode}", flush=True)
        chains = {mode: compose([(l["replaced_at"], l["final"]) for l in lives])
                  for mode, (lives, _) in grids.items()}
        rng = random.Random(SEED)
        books = [rng.sample(range(len(days)), SLOTS) for _ in range(DRAWS)]
        jobs = [(mode, books[i]) for i in range(CHECKS) for mode in MODES]
        checks = []
        for (mode, starts), got in zip(jobs, pool.map(direct, jobs)):
            want = book_totals(chains[mode], starts)
            assert got == want, (mode, starts, got, want)
            checks.append(dict(mode=mode, starts=[days[i].date().isoformat() for i in sorted(starts)], **got))
        print(f"Direct replays matched the chained totals: {len(checks)}", flush=True)

    # Every random book, with the same start days under each mode.
    totals = {mode: [book_totals(chains[mode], b) for b in books] for mode in MODES}
    summary = []
    for metric in METRICS:
        for mode in MODES:
            summary.append(dict(metric=metric, series=mode,
                                **spread([t[metric] for t in totals[mode]])))
        for mode in MODES[1:]:
            diffs = [a[metric] - c[metric] for a, c in zip(totals[mode], totals["control"])]
            sign = -1 if metric in FEWER_IS_BETTER else 1
            summary.append(dict(metric=metric, series=f"{mode}_minus_control", **spread(diffs),
                                share_better=round(sum(sign * d > 0 for d in diffs) / DRAWS, 4),
                                share_worse=round(sum(sign * d < 0 for d in diffs) / DRAWS, 4),
                                share_equal=round(sum(d == 0 for d in diffs) / DRAWS, 4)))

    # Every possible slot, by start day.
    start_rows = []
    for mode in MODES:
        lives, _ = grids[mode]
        for day, life, link in zip(days, lives, chains[mode]):
            start_rows.append(dict(
                start=day.date().isoformat(), mode=mode,
                first_died_at=life["died_at"].isoformat() if life["died_at"] else "",
                first_death_reason=life["reason"] or "", first_peak_profit_usd=life["peak"],
                first_reached_safety_net=life["safety"], chain_deaths=link[0],
                chain_replacements=link[1], live_at_end=link[2], final_equity_usd=link[3]))

    population = {}
    for mode in MODES:
        lives, activity = grids[mode]
        chain = chains[mode]
        died = [l["died_at"] is not None for l in lives]
        population[mode] = dict(
            start_days=len(lives),
            first_dies_before_safety_net=sum(d and not l["safety"] for d, l in zip(died, lives)),
            first_dies_after_safety_net=sum(d and l["safety"] for d, l in zip(died, lives)),
            first_alive_at_end=sum(not d for d in died),
            mean_deaths_per_slot=round(statistics.fmean(c[0] for c in chain), 4),
            mean_final_equity_per_slot_usd=round(statistics.fmean(c[3] for c in chain), 2),
            **activity)
        if mode != "control":
            base = [l["died_at"] is not None for l in grids["control"][0]]
            population[mode]["first_life_saved_by_rule"] = sum(b and not d for b, d in zip(base, died))
            population[mode]["first_life_lost_to_rule"] = sum(d and not b for b, d in zip(base, died))

    years = []
    by_year = defaultdict(list)
    for k, day in enumerate(days):
        by_year[day.year].append(k)
    for year, ks in sorted(by_year.items()):
        row = dict(start_year=year, start_days=len(ks))
        for mode in MODES:
            lives, chain = grids[mode][0], chains[mode]
            row[f"{mode}_first_dies_before_safety_net"] = sum(
                lives[k]["died_at"] is not None and not lives[k]["safety"] for k in ks)
            row[f"{mode}_mean_deaths"] = round(statistics.fmean(chain[k][0] for k in ks), 4)
            row[f"{mode}_mean_final_equity_usd"] = round(statistics.fmean(chain[k][3] for k in ks), 2)
        years.append(row)

    months = defaultdict(lambda: defaultdict(float))
    for k, day in enumerate(days):
        for mode in MODES[1:]:
            months[mode][f"{day:%Y-%m}"] += chains[mode][k][3] - chains["control"][k][3]

    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in (("random_books.csv", summary), ("start_days.csv", start_rows),
                       ("start_years.csv", years)):
        fields = list(dict.fromkeys(key for row in rows for key in row))
        with (OUT / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    cfg = config()
    payload = dict(
        study="Legacy 25K random starts, free immediate replacement, no withdrawals, 30% open-loss rule on and off",
        settings=dict(slots=SLOTS, draws=DRAWS, seed=SEED, direct_checks=len(checks), modes=MODES,
                      start_days=len(days), first_start=days[0].isoformat(), last_start=days[-1].isoformat()),
        population=population,
        equity_difference_by_start_month={mode: {m: round(v, 2) for m, v in sorted(months[mode].items())}
                                          for mode in MODES[1:]},
        checks=checks, config=purchases.to_payload(cfg), inputs=input_digest(cfg),
        engine=engine_digest(), git_revision=git_revision())
    (OUT / "study.json").write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    print(json.dumps(population, indent=2))
    for row in summary:
        print(row)
    for row in years:
        print(row)
    for mode in MODES[1:]:
        ranked = sorted(months[mode].items(), key=lambda item: item[1])
        print(mode, "worst months", [(m, round(v)) for m, v in ranked[:5]])
        print(mode, "best months", [(m, round(v)) for m, v in ranked[-5:]])
    print(OUT, flush=True)


if __name__ == "__main__":
    main()
