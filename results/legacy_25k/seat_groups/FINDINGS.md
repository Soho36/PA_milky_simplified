# Twelve seats in groups: route each signal to one group, copy it inside the group

With 12 seats, the layout decides how many trades the seats take: from one per signal (12 groups of one) to twelve per signal (one group of twelve, copy to all). Over 2020–2026, every layout earned about the same per trade, $2.48 to $2.79 per seat-trade before seat costs. The total therefore grows with the number of seat-trades. Copying to all takes about three times as many as four groups of three. That puts it far ahead at $200 a seat, and it stays ahead at any seat price up to several thousand dollars. Smaller groups trade less but had steadier years. Every layout from two to six seats per group, with signals given to the groups in turn, was positive in all seven years, while copying to all lost $9,600 in 2021.

## The test

- **Strategy:** the RR 1.00 (RTL) tape on the rebuilt symbol, at one MNQ, with the $450 stop limit. January 1 to December 4 of each year from 2020 to 2026, each year starting fresh.
- **Book:** 12 live 25K seats from January 1. A seat that dies is replaced at the next midnight by a fresh $200 seat, which joins the group it left. No withdrawals.
- **Groups:** the 12 seats are split into fixed groups of 1, 2, 3, 4, 6 or 12. Each signal goes to one group and is copied to that group's seats. A seat holds one position at a time, so a group already in a trade skips new signals.
- **Choosing the group:** either the next free group in turn ("round robin") or the free group with the highest mean headroom.
- **Checks:** groups of 12 reproduce the engine's copy-to-all mode exactly, and groups of one with highest headroom reproduce its routing mode, in 2024 and 2026. Every run reconciles the engine's ledger.

## 2020–2026 totals

| Layout | Groups chosen | Signals taken | Seat-trades | Seats bought | Seats lost | Trading P&L per seat-trade | Cash plus retained profit | Positive years | Worst year |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 12 × 1 | in turn | 100% | 12,614 | 116 | 33 | $2.59 | $33,028 | 6 | −$1,020 |
| 12 × 1 | highest headroom | 100% | 12,614 | 86 | 2 | $2.48 | $15,265 | 5 | −$3,612 |
| 6 × 2 | in turn | 100% | 25,228 | 144 | 62 | $2.74 | $81,131 | 7 | $1,922 |
| 6 × 2 | highest headroom | 100% | 25,228 | 96 | 12 | $2.53 | $49,758 | 5 | −$3,532 |
| 4 × 3 | in turn | 100% | 37,827 | 168 | 84 | $2.50 | $105,428 | 7 | $2,712 |
| 4 × 3 | highest headroom | 100% | 37,824 | 126 | 42 | $2.50 | $91,108 | 6 | −$3,264 |
| 3 × 4 | in turn | 99.6% | 50,236 | 196 | 112 | $2.72 | $147,981 | 7 | $1,568 |
| 3 × 4 | highest headroom | 99.6% | 50,232 | 140 | 56 | $2.61 | $136,622 | 7 | $1,962 |
| 2 × 6 | in turn | 95.9% | 72,576 | 180 | 96 | $2.78 | $216,350 | 7 | $2,504 |
| 2 × 6 | highest headroom | 95.8% | 72,540 | 174 | 90 | $2.79 | $210,763 | 7 | $1,294 |
| 1 × 12 (copy to all) | — | 74.3% | 112,392 | 228 | 156 | $2.78 | $352,933 | 6 | −$9,600 |

"Trading P&L per seat-trade" is the realized profit or loss of every seat, dead ones included, divided by all their trades. It leaves out seat costs. "Cash plus retained profit" is the surviving seats' profit minus every seat bought.

## What the numbers show

**A trade is worth about the same whichever layout takes it.** Over seven years, P&L per seat-trade stays between $2.48 and $2.79 in every layout. This fits the earlier result that no candle shape or size picks better trades. Copying to all skips a quarter of the signals, the ones that arrive while a position is already open, and still earns the same per trade as the layouts that take nearly all of them. No layout picks better trades; they only spread the same kind of trade across the seats differently.

**So the total follows the number of seat-trades.** With one position per seat, groups of g seats take about g × 12,600 seat-trades over the seven years (slightly fewer for groups of six, which miss 4% of signals). Copying to all takes 112,392, three times as many as four groups of three. It is not twelve times as many, because it skips a quarter of the signals. Copying to all is the layout that keeps the 12 seats busiest. A seat sits idle only when no signal is open, whereas a seat in a group also sits idle while other groups trade. Four groups of three therefore carry about a third of copying's exposure, not the same exposure.

**Copying to all also needs fewer replacements per trade.** It loses 1.4 seats per 1,000 seat-trades, against 2.2 to 2.6 for small groups given signals in turn. Its seats trade about 120 times a month, so a winning seat moves away from its floor faster. Per seat bought, copying buys about 60 more seats than four groups of three for three times the trades. Its lead over four groups of three therefore lasts up to a seat price of about $4,300. Its lead over two groups of six lasts up to about $3,000.

**Smaller groups are steadier.** Every layout from 6 × 2 to 2 × 6, with groups chosen in turn, was positive in all seven years. Copying to all lost $9,600 in 2021, because all 12 seats take the same trades and win or lose together. Splitting the seats into groups spreads each seat over different trades. That smooths the year without changing the expected profit per trade.

**Groups in turn beat highest headroom for small groups.** Choosing the highest-headroom group sends most signals to the leading group and starves the rest. With groups of one, it kept seats alive (2 deaths) but earned less than half as much as taking turns. From groups of four upward the two methods are close.

## 2026

| 2026 layout | Groups chosen | Seat-trades | Seats bought | Seats lost | Trading P&L per seat-trade | Cash plus retained profit |
|---|---|---:|---:|---:|---:|---:|
| 12 × 1 | in turn | 1,804 | 28 | 17 | −$0.57 | $4,350 |
| 12 × 1 | highest headroom | 1,804 | 14 | 2 | −$1.14 | −$3,612 |
| 6 × 2 | in turn | 3,608 | 42 | 32 | −$0.36 | $12,034 |
| 4 × 3 | in turn | 5,409 | 48 | 36 | −$1.19 | $6,256 |
| 4 × 3 | highest headroom | 5,406 | 39 | 27 | −$1.06 | −$3,264 |
| 3 × 4 | in turn | 7,184 | 76 | 64 | −$0.52 | $10,070 |
| 2 × 6 | in turn | 10,344 | 66 | 54 | −$0.68 | $2,504 |
| 1 × 12 (copy to all) | — | 16,224 | 84 | 72 | +$0.92 | $44,942 |

2026 is the one year where the choice of signals mattered. The signals copying skipped lost money, so the 1,352 signals it took earned +$0.92 per seat-trade, while layouts that took nearly every signal lost $0.36 to $1.19 per seat-trade. Over the other years the per-trade results converge, so this is most likely chance rather than an edge of copying.

Several layouts end 2026 positive despite losing per trade. A dead seat costs $200 while survivors keep their gains, so frequent replacement turns a losing year into paper profit. That depends on fresh seats always being available at $200, as in the earlier monthly-seat study.

## Not modelled

- Evaluation time and failure: replacements arrive the next midnight at $200. Copying to all bought about 33 seats a year, and four groups of three about 24, well above the one-a-month pace behind the $200 average.
- Withdrawals: retained profit is valued at face value. None of it is assumed paid out.
- Groups larger than one share every trade, so a group can lose all its seats on the same day.

[Script](../../../scripts/study_25k_seat_groups.py) · [summary](summary.csv) (every year, group size and choice rule)
