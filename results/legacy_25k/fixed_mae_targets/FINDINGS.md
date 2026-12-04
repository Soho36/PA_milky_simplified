# Legacy 25K PA outcomes by trade-risk ceiling

## First payout after reaching $3,000

Across the same 2,386 daily starts, a $150 gross stop-risk ceiling produced 667 first payouts and $523,300 after purchase costs. That is 216 more payouts and $324,000 more net cash than at $250. Each account cost $200, for $477,200 in total purchase costs. Each paid account received $1,500 once.

| Outcome | $450 ceiling | $250 ceiling | $150 ceiling |
|---|---:|---:|---:|
| Touched $3,000 profit during a trade | 519 | 627 | 729 |
| Closed a trade at or above $3,000 profit | 461 | 600 | 712 |
| Received a first payout | 217 (9.1%) | 451 (18.9%) | 667 (28.0%) |
| Blew before a first payout | 2,161 | 1,910 | 1,690 |
| Still open without a payout at the end | 8 | 25 | 29 |
| Median calendar days from start to payout, among paid accounts | 24 | 26 | 41 |
| Total first payouts | $325,500 | $676,500 | $1,000,500 |
| Net after purchases | −$151,700 | $199,300 | $523,300 |

The replay checks payout eligibility after each surviving trade close at or above $3,000. Accounts continue trading until their first permitted payout, failure, or the end of the data. A payout requires eight trading days, five days earning at least $50 each, and a best day within 30% of total profit. The position cap starts at 20 MNQ and rises to 40 for subsequent sessions once an account ends a day above $1,600 profit. The chosen dollar risk ceiling stays fixed.

Lowering the ceiling changes both contract size and signal selection. Of 12,658 source signals, a single contract exceeded $450 on 31, $250 on 229, and $150 on 973. The replay measures the combined effect of those changes. These daily starts overlap on the same historical trades.

Run `python scripts/study_25k_fixed_mae_targets.py --target 3000 --first-payout --risk 150` to reproduce the $150 case. [Per-start $150 payouts](first_payout_3000_risk_150.csv) · [Per-start $250 payouts](first_payout_3000_risk_250.csv) · [Per-start $450 payouts](first_payout_3000.csv)

## $1,500 and $1,600 targets with a $450 ceiling

A fresh account started at midnight on each of the 2,386 calendar days from January 1, 2020 through July 13, 2026. Each traded the same RR 1.00 history, one open position at a time, until it failed, closed a trade at or above $1,600 net profit, or ran out of history. There were no withdrawals or replacements. Nearby starts often share trades, so these frequencies describe the historical start dates.

| Net profit at a trade close | Reached | Blew before reaching | Still below target at end |
|---|---:|---:|---:|
| $1,500 | 836 (35.04%) | 1,547 (64.84%) | 3 (0.13%) |
| $1,600 | 808 (33.86%) | 1,575 (66.01%) | 3 (0.13%) |

Of the 836 accounts that closed at or above $1,500, 28 blew before closing at $1,600. Using the intratrade equity peak instead, 1,001 accounts touched $1,500 and 969 touched $1,600.

## Trade sizing and account failure

The original stop distance costs two dollars per candle-range point for one MNQ. Each entry takes the largest whole number of contracts whose combined stop risk fits within $450, capped at 20 MNQ. The cap models half of the plan's listed 40 micros during the initial PA scaling period (firm help-center page). The experiment ends by the first qualifying $1,600 trade close, before a larger next-session cap would matter. A one-contract stop over $450 leaves the account free for the next signal. Of the 12,658 source signals, 31 exceeded $450 at one contract.

The 15,413 trades taken across the replayed accounts had a median of 9 MNQ and $422.50 of planned stop risk. Each account pays $1.05 per contract at exit. The $450 ceiling applies to gross open loss. A full stop can therefore cost more than $450 after fees. The replay uses the recorded adverse excursion first, then the favorable excursion, then the close, with zero added slippage. Touching the trailing floor fails the account. The floor starts at $23,500, trails the equity peak by $1,500 and freezes at $25,100.

An independent replay using integer cents matched every start's trade count, peak, best close and failure timestamp. [Per-start results](start_days.csv) · [Replay script](../../../scripts/study_25k_fixed_mae_targets.py)
