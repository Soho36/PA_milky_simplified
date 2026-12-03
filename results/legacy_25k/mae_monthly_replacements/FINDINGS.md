# Legacy 25K account starts under the PropFirm open-loss rule

**Note added December 4, 2026.** These replays let one account hold every overlapping signal at once, but the real accounts are netting accounts that hold one trade at a time. In the random-start replays, stacked positions set off 81–86% of the rule's actions, so these results probably overstate its effect. These purchase cases have not been replayed with one trade per account. See [the netting random-start study](../mae_random_starts_netting/FINDINGS.md).

With $1,000 initially, $200 added each month and daily minimum withdrawals, monthly purchases plus death replacements earned $466,200 in the original replay. Skipping entries that exceeded the open-risk allowance raised ongoing net cash to $498,500. Tightening their stops raised it to $500,550. All three finished with 20 live accounts.

## Same funding and withdrawals

The table uses the daily $500 request with $31,900 retained per account. Ongoing net cash deducts all seat fees and excludes contributions and the final payout. Figures cover January 2020 through July 13, 2026.

| Account purchase policy | Original | Skip entry | Tighten stop |
|---|---:|---:|---:|
| One each month | $361,600 | $365,400 | $374,400 |
| One each week | $449,800 | $452,750 | $449,750 |
| Replace deaths, counting the replacement toward an unused current-month slot | $458,800 | $494,800 | $496,850 |
| Buy monthly and replace deaths separately | $466,200 | $498,500 | $500,550 |
| Archived variant, replacement consumes a future monthly slot | $334,100 | $427,150 | $397,350 |

For monthly plus replacements, both risk controls first reached 20 live accounts on November 1, 2022. The original first reached 20 on March 1, 2023. The same three cases recorded 48, 49 and 47 deaths respectively. Terminal-inclusive cash was $596,535.14 for skipping, $598,455.95 for tightening and $567,276.77 originally.

## How funding changed the result

The following are the best ongoing results among the four current purchase policies and three withdrawal settings for each budget. Every winner here used weekly maximum withdrawals with $31,600 retained.

| Owner funding | Original | Skip entry | Tighten stop |
|---|---|---|---|
| $1,000 only | Monthly, $232,440 | Monthly plus replacements, $442,974 | Monthly plus replacements, $438,091 |
| $1,000 plus $200/month | Monthly plus replacements, $478,992 | Monthly plus replacements, $510,365 | Monthly plus replacements, $509,412 |
| $5,000 only | Monthly plus replacements, $497,520 | Monthly plus replacements, $506,148 | Weekly, $460,871 |
| $5,000 plus $200/month | Monthly plus replacements, $520,206 | Current-month replacements, $518,290 | Current-month replacements, $514,843 |

With $1,000 only and daily minimum withdrawals, the original monthly-plus plan lost all five accounts by March 18, 2020. In both risk-controlled replays, the two replacement accounts purchased on March 13 survived through the end. Their first receipts came on February 22, 2022 with entry skipping and February 23 with tighter stops. Those receipts restarted purchases. Ongoing net cash changed from −$1,000 to $419,200 and $391,500 respectively. These outcomes depend heavily on the March 2020 cohort and the ability to keep trading almost two years before receiving cash.

Across the 48 current cases, skipping raised ongoing net cash in 37, reduced it in eight and left three unchanged. Tightening raised it in 33, reduced it in 12 and left three unchanged. The largest decrease with tighter stops was $50,714.43 for monthly plus replacements with $5,000 only and weekly maximum withdrawals. All cases share the same historical RR 1.00 tape.

## How the replay applied the rule

- Each 25K account starts with a $1,500 trailing drawdown. We model a $450 open-loss allowance below $1,600 of opening profit, 30% of opening profit from $1,600 to below $3,200 and the optional 50% from $3,200. The tier resets each study session, using realized profit after midnight payout decisions, with the dollar allowance rounded down to an executable MNQ tick. The $1,600 safety net equals drawdown plus $100. [PropFirm Legacy MAE rule](https://propfirm.com/help-center/legacy-helpful-items/legacy-30-negative-p-l-rule-mae/) and [PropFirm Legacy safety net](https://propfirm.com/help-center/legacy-payouts/legacy-safety-net-requirement-rule/)
- Each account reserves the full distance to each open stop, including overlapping positions. The original one-MNQ stop risk is the signal candle range in points times $2. All 12,658 trade records stay within that original risk. The skip policy declines an entry when its original stop will not fit. The tighten policy fits the new stop inside the remaining allowance, skipping only when less than one tick remains. It keeps the original exit or target if the tighter stop is never touched. Repricing checks confirmed every overnight reservation fit the next session's allowance in these replays.
- Entry decisions use only the risk available at entry. The export contains each trade's worst excursion and exit time. For a tightened stop that was touched, settlement assumes a fill at the stop, the original $1.05 round-turn commission and the project's adverse-excursion-first ordering. The reservation stays open until the recorded exit because the stop-hit time is unknown. The risk controls do not net floating gains on other positions. Real-time netting, gaps or earlier release of risk could change the results. PropFirm allows discretion on momentary exceedances. The study models preventive order handling and applies the ordinary trailing-drawdown failures.

## Verification and files

All 60 controls matched the saved cash totals, purchases, survivors and replacement diagnostics. The study covers 48 current cases and the 12 archived future-slot cases, each replayed three ways. All cash identities reconciled. All 23 trade exports match the originals byte-for-byte. The 16–17 window's summary file differs only in its unused Sharpe statistic.

The full results include ongoing and terminal-inclusive cash, ending owner cash, account counts, first date at the cap, and counts of skipped entries and touched tightened stops. [All 180 replay rows](comparisons.csv) · [Study runner](../../../scripts/study_25k_mae_replacements.py)
