# Random Legacy 25K starts under the PropFirm open-loss rule, stacked trades

**Superseded for real accounts on December 4, 2026.** These replays let one account hold every overlapping signal at once, but the real accounts are netting accounts that hold one trade at a time. With one trade per account, the rule acts far less often and costs about 0.3% of final profit with either method. See [the netting version](../mae_random_starts_netting/FINDINGS.md).

Twenty accounts opened on random days between January 1, 2020 and July 13, 2026, then traded the RR 1.00 tape until it ended. Nothing was withdrawn. Each dead account was replaced free of charge at the next midnight. Without the 30% open-loss rule, a book averaged 44.9 deaths and finished with $435,390 of profit across its 20 accounts. Skipping entries that did not fit the rule cut deaths to 41.1 and lowered final profit to $429,143. Tightening stops cut deaths to 41.9 and lowered final profit to $432,459.

## Random books

| Per book of 20 slots | No rule | Skip entry | Tighten stop |
|---|---:|---:|---:|
| Deaths, each replaced at once | 44.9 (30–61) | 41.1 (27–57) | 41.9 (27–58) |
| Live accounts at the end | 20 | 20 | 20 |
| Final profit across live accounts | $435,390 | $429,143 | $432,459 |
| Final profit, 5th–95th percentile | $350,945–$516,924 | $345,096–$510,114 | $347,393–$514,229 |

Ranges cover 10,000 random books. Each book was replayed three ways with the same start days. Skipping gave fewer deaths in 86% of books and more in 7%. It lowered final profit in 98% of them, by $6,247 on average (1.4%). Tightening gave fewer deaths in 88% of books and more in 4%. It lowered final profit in 88% of them, by $2,931 on average (0.7%). The middle 90% of books ranged from $7,505 lower to $892 higher.

Replacements equal deaths. No slot ever ended dead, so every book finished with 20 live accounts. At an all-in $200 per replacement, the avoided deaths would be worth $768 for skipping and $610 for tightening. Both fall well short of the profit given up.

## Where the difference comes from

The rule only constrains young accounts. The allowance is $450 below $1,600 of profit, 30% of profit up to $3,200 and 50% after that. Without withdrawals, surviving accounts soon outgrow it. Across every possible start day, skipping removed 0.10% of trade copies. Tightening changed 0.10%: it tightened 3,685 stops, skipped 1,441 entries with less than a tick of room and saw 1,717 of the tightened stops hit. Other positions on the same account had already used part of the allowance in 81% of the copies skipping removed and 86% of those tightening acted on. The median stop involved was under $200.

Across all 2,386 possible start days, the first account died almost equally often: 1,694 times without the rule, 1,686 with skipping and 1,676 with tightening. Skipping saved 66 first accounts and lost 58. Tightening saved 29 and lost 11. The rule changes which accounts die more than how many.

Book deaths fall because of replacements. A replacement opens right after a death, usually in a volatile stretch, and is young while that stretch lasts. That is exactly where the rule binds. Deaths cluster in a few quarters, and the rule helped in some and hurt in others:

| Deaths in quarter, all start days | No rule | Skip entry | Tighten stop |
|---|---:|---:|---:|
| 2020 Q1 | 226 | 71 | 72 |
| 2021 Q1 | 412 | 396 | 514 |
| 2021 Q2 | 700 | 532 | 457 |
| 2022 Q1 | 24 | 112 | 24 |
| 2024 Q3 | 118 | 51 | 82 |
| 2026 Q1 | 1,393 | 1,453 | 1,503 |
| 2026 Q2 | 302 | 245 | 203 |
| All quarters | 5,369 | 4,906 | 4,997 |

Each count adds the deaths in all 2,386 possible slots. Replacements opened on the same night are identical, so one account's death can count many times. The table lists the quarters where either version moved by 50 or more.

The rule also costs profit on accounts it never saves. Where the first account lived to the end either way, skipping cost $350 per account across 634 start days, and tightening cost $59 across 681. Final profit was lower in every start year under both versions, though only slightly in some. The largest losses came from the 182 accounts opened between October 2024 and March 2025. In April 2025 the rule raised first-account deaths among them from 59 to 78 with skipping and to 66 with tightening. Without the rule 56 of them lived to the end, against 41 with skipping and 49 with tightening.

## Compared with the purchase-policy replays

[The purchase-policy replays](../mae_monthly_replacements/FINDINGS.md) found that the rule raised ongoing net cash. Those books opened in January 2020 and paid for new accounts from their own payouts, so an account saved early kept funding purchases for years. Here the rule also removed about two thirds of early-2020 deaths. With free, immediate replacement, though, a saved account is worth only its own equity.

Whether the rule pays depends on what a death costs. With no withdrawals and free replacement, it gives up about 1.4% of final profit with skipping and 0.7% with tightening, while cutting replacements by 7–9%.

## How the replay worked

- Start days are drawn uniformly from the 2,386 midnights between January 1, 2020 and July 13, 2026: 20 different days per book, 10,000 books, seed 20261203.
- Accounts use the Legacy 25K settings of the earlier studies. That means a $1,500 trailing drawdown frozen at $100 of profit, one MNQ per trade, $1.05 round-turn commission and the adverse-excursion-first path, on the 12,658-trade RR 1.00 tape. Every account takes every trade.
- A death is replaced at the first midnight decision after it, at no cost. Nothing is withdrawn and there is no closing payout. Final profit is the live accounts' balance above $25,000 at the last exit.
- The rule reuses [the purchase-policy replay's code](../../../scripts/study_25k_mae_replacements.py) unchanged. The allowance is $450 below $1,600 of opening profit, 30% up to $3,200 and 50% above that, reset each midnight. The full stop distance of every open position is reserved. No overnight position ever exceeded the next day's allowance.
- Slots share no cash and every account copies the same trades, so slots never interact. The study opens an account at every midnight and follows each one to its death or the end. It then links each death to the account opened at the next midnight. A random book is the sum of its 20 slots.

## Verification and limits

Five random books were replayed directly in each version, replacing deaths as they happened. All 15 matched the linked totals exactly, down to deaths, replacements, live accounts and final profit to the cent.

- This is one history. The death effect comes from a few volatile quarters that all 10,000 books share, so the shares of books are not independent trials. A different run of crashes could reverse the death result. The profit cost is steadier.
- Whether a tightened stop was hit is exact, because each trade's worst move is measured from entry to exit. A stopped trade is given no favourable move before the stop, and its allowance stays reserved until the recorded exit. This line was corrected on December 4, 2026; it previously called the hit test an ordering assumption.
- Floating gains on other positions are not netted, and gaps are not modelled.
- Profit without withdrawals is not cash. Payout caps would limit how much of it could be taken.

[Random-book summary](random_books.csv) · [Every start day](start_days.csv) · [By start year](start_years.csv) · [Settings, checks and input hashes](study.json) · [Study runner](../../../scripts/study_25k_mae_random_starts.py), run with `--execution stacked`
