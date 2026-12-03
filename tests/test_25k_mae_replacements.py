from datetime import datetime
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from study_25k_mae_replacements import RiskBook, allowance
from pa_milky.account import Account
from pa_milky.loader import Trade


class SharedRiskTests(unittest.TestCase):
    def test_profit_tiers_and_whole_ticks(self):
        for profit, cap in [(-900, 450), (1599.99, 450), (1600, 480),
                            (1601, 480), (3199.99, 959.5), (3200, 1600)]:
            self.assertEqual(allowance(profit), cap)

    def overlap(self, mode):
        start = datetime(2020, 1, 1)
        first = Trade("a", "1-2", 1, 1, 1, start.replace(hour=1), start.replace(hour=4),
                      -50, 20, -50, 150)
        second = Trade("b", "2-3", 2, 1, 2, start.replace(hour=2), start.replace(hour=3),
                       -150, 500, 300, 100)
        book = RiskBook(mode)
        book.attach([second, first], None)
        account = Account(1, "2020-01", start, 200, 1500, 100, True)
        book.observe(start, [account], "decision", None)
        book.enter([account])
        book.enter([account])
        book.exit(0, second, commission=1.05, path_order="mae_first")
        # A stopped trade previously exported as a winner must lose the
        # tightened amount, pay commission, and never ratchet the peak.
        self.assertEqual(account.peak_profit_usd, 0)
        book.exit(1, first, commission=1.05, path_order="mae_first")
        return account, book.summary()

    def test_tight_stop_touches_shared_limit(self):
        account, counts = self.overlap("tighten")
        self.assertEqual((account.equity_profit_usd, counts["tightened_stops_hit"]), (-202.10, 1))

    def test_skip_preserves_existing_trade(self):
        account, counts = self.overlap("skip")
        self.assertEqual((account.equity_profit_usd, counts["copies_skipped"]), (-51.05, 1))
