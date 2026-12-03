from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from study_25k_mae_random_starts import Starts, book_totals, compose


CFG = SimpleNamespace(trailing_drawdown_usd=1500.0, frozen_floor_profit_usd=100.0,
                      threshold_touch_fails=True, starting_balance_usd=25_000.0)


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


if __name__ == "__main__":
    unittest.main()
