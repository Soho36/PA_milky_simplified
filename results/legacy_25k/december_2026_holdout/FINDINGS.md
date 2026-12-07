# Routed 25K holdout, July 14 through December 4, 2026

The strategy lost money during the holdout. At one MNQ, the 748 eligible trades from July 14 through December 4 lost $5,145 before commissions. The same calendar span returned between −$322.50 and $5,771.50 in each year from 2020 through 2025. This loss is measured on the rebuilt symbol, whose June and July trades did not match the old exports (see Data and verification). Both sizing rules therefore gave back retained equity. At base costs, net cash plus the change in retained equity was −$5,857 per three-seat book for the one-MNQ control and −$6,686 for the $3,000 headroom gate.

The gate's $829 deficit came mostly from costs, not from doubling the wrong trades. In five of the six starts, its 519 two-MNQ fills earned $395 before commissions. Its 227 one-MNQ fills, taken when the routed seat had less than $3,000 headroom or two contracts would risk more than $450, lost $5,450. Its trading total before commissions was $197.50 better than the control's. The January 2025 start is the exception: its 462 two-MNQ fills lost $3,529, and it finished $1,764.50 behind before commissions. Averaged over the six starts, the deficit consists of $535 of commission on extra contracts, $67 for extra replacement seats, $130 of lower trading profit, and a $97 remainder. All six starts trade the same five months of signals, so they form one test, not six.

## What earned cash during the holdout

Six January starts (2020 through 2025) traded continuously into the same holdout. Each began with three 25K seats and allowed at most three live seats. Both policies used max-headroom routing, one open position per seat, a $450 gross stop-risk limit, $200 replacements, and the minimum monthly withdrawal while retaining $30,000. The gate takes two MNQ at $3,000 headroom when the combined stop fits. All other eligible entries take one MNQ. Ordinary requests continued through the holdout. There was no terminal withdrawal or July reset.

| Per book, mean across six starts | One MNQ | $3,000 gate |
|---|---:|---:|
| Withdrawals received | $2,166.67 | $2,333.33 |
| Seats lost and replaced | 1.67 | 2.00 |
| Net cash after purchases | $1,833.33 | $1,933.33 |
| Change in retained profit on surviving seats | −$7,690.55 | −$8,619.18 |
| Net cash plus change in retained profit | −$5,857.22 | −$6,685.85 |

With an additional $1 per contract round turn, the gate produced $567 more net cash on average and finished $808 behind on cash plus change in retained equity. On that combined measure the gate trailed on four of six stressed starts. These six comparisons share the same 104 dates with entries and differ in the account states carried into July.

For the January 2020 start at base costs, both books received five $500 payouts and filled 746 of 748 eligible signals. The gate took two MNQ on 519 fills. The control replaced one seat and received $2,300 net. The gate replaced two and received $2,100 net. The July opening and December ending headrooms for each surviving seat are in the [paired results](comparison.csv). Positive cash receipts can draw on profit accumulated before July. Retained equity here is the sum of open accounts' realized profit balances, valued at face value without assuming payout eligibility.

## Data and verification

- The raw November 13 overlap matched on all 1,854 contract-minute rows. The existing November artifact matched its sealed SHA-256. The recent rebuild matched 13,800 overlapping November bars before appending 20,235 bars through December 4 at 23:59 on the research clock. The resulting CSV contains 5,576,240 bars, SHA-256 `e133444676c133404eaa0b537130f0af4df4112d9f179f4b3f29cb981b7af203`.
- MT5 imported the new symbol `MNQcontDTBNT20261205` with a 0.25-point tick worth $0.50. It read back every year and matched bar counts, time spans and OHLC sums. The RR reference exporter used M30 signals and native M1 OHLC modeling, one contract, RR 1.00, all 23 windows individually. The loader reconciled each export's count and P&L with native tester statistics.
- Through July 13, the original tape contained 12,658 trades and the rebuilt tape 12,698. They matched exactly on window, entry, exit, excursions, P&L and candle range for 11,046 trades. From June 1 through July 13, 197 trades shared window and both timestamps, but only one matched all fields. These differences prevent treating the extended symbol as an exact continuation of the old trade exports. All reported July opening states were built on the corrected symbol. Separate replays stopped on July 13 matched the opening headroom of every seat for both January 2020 base-cost policies.
- The holdout contained 761 native signals, including 13 over the $450 one-contract limit. Each of the 24 full replays reconciled its economic ledger. This is a retrospective holdout for account sizing, and other strategy research previously used part of the price history.

The [data extension](../../../scripts/extend_nq_december_2026.py), [MT5 window export](../../../scripts/export_rr_holdout_20261205.py) and [account replay](../../../scripts/study_25k_december_holdout.py) use the local research data, verified MT5 import and tagged exporter files. The [full comparison](comparison.csv) holds all six starts, both sizing rules and both cost levels, including the before-commission P&L of the one-MNQ and two-MNQ fills.
