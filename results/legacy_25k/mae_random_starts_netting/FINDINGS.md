# Random Legacy 25K starts under the PropFirm open-loss rule, one trade per account

The real accounts are netting accounts, so an account in a trade ignores new signals until that trade exits. Twenty accounts opened on random days between January 1, 2020 and July 13, 2026, then traded the RR 1.00 tape that way until it ended. Nothing was withdrawn. Each dead account was replaced free of charge at the next midnight. Without the 30% open-loss rule, a book averaged 39.6 deaths and finished with $394,845 of profit across its 20 accounts. Skipping entries whose stop did not fit the rule raised deaths to 43.3 and lowered final profit to $393,592. Tightening those stops left deaths at 39.0 and lowered final profit to $393,701. Either way, the rule cost about 0.3% of final profit.

This replaces [the stacked version](../mae_random_starts/FINDINGS.md) for real accounts. That version let one account hold every overlapping signal at once.

## Random books

| Per book of 20 slots | No rule | Skip entry | Tighten stop |
|---|---:|---:|---:|
| Deaths, each replaced at once | 39.6 (27–53) | 43.3 (29–58) | 39.0 (26–52) |
| Live accounts at the end | 20 | 20 | 20 |
| Final profit across live accounts | $394,845 | $393,592 | $393,701 |
| Final profit, 5th–95th percentile | $330,908–$455,273 | $329,075–$454,718 | $329,828–$454,730 |

Ranges cover 10,000 random books. Each book was replayed three ways with the same start days. Tightening gave fewer deaths in 48% of books, more in 2% and the same number in 50%. It lowered final profit in 80% of books, by $1,144 on average. The middle 90% of books ranged from $3,075 lower to $154 higher. Skipping gave more deaths in 85% of books and fewer in 9%. It lowered final profit in 69% of books, by $1,254 on average. The middle 90% ranged from $5,231 lower to $2,235 higher.

## When the rule acts

With one trade at a time, an account's whole allowance is free at every entry. So the rule acts only when a single trade's stop is wider than the allowance. The allowance is $450 below $1,600 of profit, 30% of profit up to $3,200 and 50% after that. Of the tape's 12,658 trades, 31 have stops over $450, and 21 of those came in 2025 and 2026.

Across every possible start day, skipping removed 1,199 copies and tightening changed 976, about 0.04% of the copies taken. Of those actions, 91% with skipping and 86% with tightening fell on accounts below $1,600 of profit. The stops involved had a median of $518, with the middle half between $478 and $570.

Tightening moved each of those stops in to the allowance, which was $450 in most cases. The median tightened stop kept 88% of its distance, with the middle half between 80% and 95%. The target stayed where it was. Of the 976 tightened copies, 278 losers were stopped sooner and lost $28,190.50 less in total. Another 46 winners hit the tighter stop and gave up $35,883. The other 652 never reached it and ended as recorded.

## Where deaths changed

| Deaths in quarter, all start days | No rule | Skip entry | Tighten stop |
|---|---:|---:|---:|
| 2020 Q1 | 147 | 71 | 72 |
| 2021 Q1 | 392 | 351 | 392 |
| 2022 Q1 | 574 | 1,224 | 574 |
| 2022 Q4 | 84 | 39 | 84 |
| All quarters | 4,728 | 5,169 | 4,651 |

Each count adds the deaths in all 2,386 possible slots. Replacements opened on the same night are identical, so one account's death can count many times. The table lists the quarters where either version moved by 40 or more.

Skipping's net rise in deaths traces to a single trade. On January 24, 2022, a signal had a $456 stop, $6 over the $450 allowance, and won $482. Forty-five accounts opened between June 2021 and January 2022 skipped it. All 45 died the next day on trades that the same accounts without the rule also took. Without the rule, those accounts had banked the $482 and survived January 25. Tightening kept that trade, because its worst dip was only $69.50.

Over every possible start day, the first account died 1,826 times without the rule, 1,808 times with skipping and 1,824 times with tightening. Tightening saved 2 first accounts and lost none. Skipping saved 55 and lost 37. Tightening's lower death count comes from early 2020. Deaths in that quarter fell from 147 to 72, and the first accounts' share barely moved, from 76 to 72. Nearly all of the drop came from replacements opened during the crash.

## Where profit changed

Accounts opened between October 2024 and March 2025 carry most of the cost. They were still young when the wide stops of 2025 arrived. Across those 182 start days, final profit fell by $127,923 with tightening, 94% of tightening's total of $136,229. With skipping it fell by $225,305, more than skipping's total of $148,169, because skipping gained in other periods. Where the first account lived to the end either way, tightening cost $61 per account across 560 start days, and skipping cost $109 across 523.

## Compared with stacked trades and the MT5 stop tests

In [the stacked replays](../mae_random_starts/FINDINGS.md), every account took every overlapping signal. There the rule acted on about 0.10% of copies. Other positions had already used part of the allowance in 81% of the copies skipping removed and 86% of those tightening acted on. The median stop involved was under $200, so stacked positions, not wide candles, set off most of it. Those replays showed 7–9% fewer deaths and a 0.7–1.4% profit cost. With one trade per account, most of that activity disappears.

Tighter stops did far more damage in the MT5_Redgreen_tester stop studies. Those tightened every trade, or every unusually large candle, by a quarter to a half, and shrank the target with the stop. Here the rule tightens about 0.04% of copies by a median 12% and keeps the target. That project's PropFirm Legacy MAE replay of a 50K account, one position at a time with the target kept, also found that the rule almost never binds.

## How the replay worked

- Start days are drawn uniformly from the 2,386 midnights between January 1, 2020 and July 13, 2026: 20 different days per book, 10,000 books, seed 20261203.
- Accounts use the Legacy 25K settings of the earlier studies. That means a $1,500 trailing drawdown frozen at $100 of profit, one MNQ per trade, $1.05 round-turn commission and the adverse-excursion-first path, on the 12,658-trade RR 1.00 tape.
- An account in a trade ignores new signals until that trade exits. This is the project's blocked routing. Without the rule it passed over 995,039 of the 3,682,352 copies offered, 27%.
- A death is replaced at the first midnight decision after it, at no cost. Nothing is withdrawn and there is no closing payout. Final profit is the live accounts' balance above $25,000 at the last exit.
- The rule reuses [the purchase-policy replay's code](../../../scripts/study_25k_mae_replacements.py). The allowance is reset each midnight from that day's opening profit, and the full stop distance of the open trade is reserved. No trade held past midnight ever exceeded the next day's allowance. The replay would have stopped if one had.
- Whether a tightened stop was hit is exact. Each trade's worst move is measured from entry to exit, so a tighter stop it reached was hit before the original exit. A stopped trade is given no favourable move before the stop. Its account also stays busy until the recorded exit, because the export has no time for the worst move. In reality the account would be free sooner. That affected the 324 copies whose tighter stop was hit.
- Slots share no cash and every account sees the same signals, so slots never interact. The study opens an account at every midnight and follows each one to its death or the end. It then links each death to the account opened at the next midnight. A random book is the sum of its 20 slots.

## Verification and limits

Five random books were replayed directly in each version, replacing deaths as they happened. The five control books were also replayed through the project's own blocked router. All 20 matched the linked totals exactly, down to deaths, replacements, live accounts and final profit to the cent. Without netting, the entry logic reproduces the purchase-policy replay's rule in the unit tests. Rerunning the stacked version also reproduced its committed tables exactly.

- This is one history. Skipping's death result comes from one trade on January 24, 2022, and tightening's from early 2020. The profit cost comes almost entirely from accounts opened between October 2024 and March 2025.
- Profit without withdrawals is not cash. Payout caps would limit how much of it could be taken.
- Gaps through a stop are not modelled.

[Random-book summary](random_books.csv) · [Every start day](start_days.csv) · [By start year](start_years.csv) · [Settings, rule actions, checks and input hashes](study.json) · [Study runner](../../../scripts/study_25k_mae_random_starts.py)
