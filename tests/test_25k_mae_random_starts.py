from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from study_25k_mae_random_starts import RuleBook, Starts, book_totals, compose
from study_25k_mae_replacements import RiskBook
from pa_milky.account import Account
from pa_milky.loader import Trade


CFG = SimpleNamespace(trailing_drawdown_usd=1500.0, frozen_floor_profit_usd=100.0,
                      threshold_touch_fails=True, starting_balance_usd=25_000.0)
START = datetime(2020, 1, 1)
# Overlapping: FIRST risks $300, SECOND $200 and its worst move is -$150.
FIRST = Trade("a", "1-2", 1, 1, 1, START.replace(hour=1), START.replace(hour=4), -50, 20, -50, 150)
SECOND = Trade("b", "2-3", 2, 1, 2, START.replace(hour=2), START.replace(hour=3), -150, 500, 300, 100)
# Alone, but its $600 stop is wider than the $450 allowance; it dips $500 and wins.
WIDE = Trade("c", "5-6", 3, 1, 3, START.replace(hour=5), START.replace(hour=6), -500, 700, 600, 300)


def replay(book, trades):
    """Enter and exit ``trades`` in time order on one fresh account."""
    account = Account(1, "2020-01", START, 200, 1500, 100, True)
    book.attach(trades, None)
    book.observe(START, [account], "decision", None)
    events = sorted([(t.entry_at, 1, i) for i, t in enumerate(trades)]
                    + [(t.exit_at, 0, i) for i, t in enumerate(trades)])
    for _, is_entry, i in events:  # Exits precede entries at the same time
        if is_entry:
            book.enter([account])
        else:
            book.exit(i, trades[i], commission=1.05, path_order="mae_first")
    book.summary()
    return account


class ChainTests(unittest.TestCase):
    def test_chain_follows_each_replacement(self):
        # Start 0 is seen dead at decision 2 and continues as start 2's account.
        # Start 1 dies after the last decision, so its slot ends empty.
        lives = [(2, 0.0), (-1, 0.0), (None, 700.0), (None, 50.0)]
        chain = compose(lives)
        self.assertEqual(chain, [(1, 1, True, 700.0), (1, 0, False, 0.0),
                                 (0, 0, True, 700.0), (0, 0, True, 50.0)])
        self.assertEqual(book_totals(chain, [0, 1, 3]), dict(
            deaths=2, replacements=1, live_at_end=2, final_equity_usd=750.0))

    def test_replacement_cannot_precede_its_account(self):
        with self.assertRaises(ValueError):
            compose([(0, 0.0)])


class StartsTests(unittest.TestCase):
    def test_dead_slot_reopens_at_next_decision(self):
        starts = Starts(CFG, {0: 2}, replace_deaths=True)
        accounts = []
        starts(datetime(2020, 1, 1), accounts, "decision", None)
        self.assertEqual([a.account_id for a in starts.slots], [1, 2])
        accounts[0].alive = False
        starts(datetime(2020, 1, 2), accounts, "trade", None)  # Only decisions act
        self.assertEqual(len(accounts), 2)
        starts(datetime(2020, 1, 2), accounts, "decision", None)
        self.assertEqual([a.account_id for a in starts.slots], [3, 2])
        self.assertEqual((starts.replacements, starts.replaced_at), (1, {1: 1}))
        self.assertEqual(accounts[2].activated_at, datetime(2020, 1, 2))

    def test_grid_records_deaths_without_reopening(self):
        starts = Starts(CFG, {0: 1, 1: 1}, replace_deaths=False)
        accounts = []
        starts(datetime(2020, 1, 1), accounts, "decision", None)
        accounts[0].alive = False
        starts(datetime(2020, 1, 2), accounts, "decision", None)
        self.assertEqual((len(accounts), starts.replacements, starts.replaced_at), (2, 0, {1: 1}))


class RuleBookTests(unittest.TestCase):
    def test_stacked_matches_the_purchase_replay_rule(self):
        for mode, equity in (("control", 247.90), ("skip", -51.05), ("tighten", -202.10)):
            stacked = replay(RuleBook(mode, netting=False), [FIRST, SECOND])
            original = replay(RiskBook(mode), [FIRST, SECOND])
            self.assertEqual((stacked.equity_profit_usd, original.equity_profit_usd), (equity, equity))
        book = RuleBook("tighten", netting=False)
        replay(book, [FIRST, SECOND])
        # SECOND's $200 stop met only $150 of room, because FIRST was open.
        self.assertEqual(book.acted, [(200, 150, 450, True)])
        self.assertEqual(book.outcomes, [(200, 150, 300, True)])

    def test_netting_ignores_signals_while_in_a_trade(self):
        for mode in ("control", "skip", "tighten"):
            book = RuleBook(mode, netting=True)
            account = replay(book, [FIRST, SECOND])
            self.assertEqual((account.equity_profit_usd, account.trades_taken), (-51.05, 1))
            self.assertEqual((book.busy_skips, book.acted), (1, []))

    def test_netting_rule_acts_on_one_wide_stop(self):
        skip = RuleBook("skip", netting=True)
        self.assertEqual(replay(skip, [WIDE]).equity_profit_usd, 0)
        self.assertEqual((skip.skipped, skip.acted), (1, [(600, 450, 450, False)]))
        tighten = RuleBook("tighten", netting=True)
        # The $500 dip reaches the $450 stop, so the winner becomes a stopped loss.
        self.assertEqual(replay(tighten, [WIDE]).equity_profit_usd, -451.05)
        self.assertEqual((tighten.tightened, tighten.stopped), (1, 1))
        self.assertEqual(tighten.outcomes, [(600, 450, 600, True)])


if __name__ == "__main__":
    unittest.main()
