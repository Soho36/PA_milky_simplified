# Even-risk sizing in the routed 25K book

## Question

In the single fresh-account replay behind `fixed_mae_targets`, sizing each trade to a fixed dollar risk did well. The $100 ceiling earned about three times as much per seat over 12 months as one MNQ per trade. Live trading differs: each signal goes as one copy, at one MNQ, to the free seat with the most headroom, and a signal is skipped when its one-MNQ planned loss is over $450. This study asks whether even-risk sizing still helps in that routed book.

## Design

The book is the saved fixed routing pool (`routing_fixed_pool`):
- one copy per signal and one open position per seat;
- five seats bought at the start;
- max-headroom allocation;
- a replacement bought only when no seat is free, with at most 20 live;
- $200 per seat.

The three withdrawal policies are the saved ones:
- minimum payout daily, keeping $31,900;
- maximum payout weekly, keeping $31,600;
- minimum payout monthly, keeping $30,000.

Each policy runs from six fresh starts, January 2020 through January 2025, all ending July 13, 2026. That gives 18 paired paths for every sizing. Total net is cash received minus every seat bought, and includes one firm-permitted request at the end.

Each signal's size is set before routing, so the engine in `src/` is unchanged. A ceiling arm trades as many MNQ as fit within its dollar ceiling, capped at 20. It skips a signal when one MNQ is already over the ceiling, as in `study_25k_fixed_mae_targets.py`. A copy of k MNQ carries k times the excursions and gross P&L, and the extra commissions come out of gross P&L. Net P&L is exact. No arm plans a loss over $450, so the 30% rule never removes more than each arm already skips.

The one-MNQ arm without a skip reproduces all six saved `routing_fixed_pool` totals for one copy and max-headroom allocation (2020 and 2023 starts) to the cent. Every economic ledger reconciles.

## Results

- **Change per year:** the mean over 18 paths of the arm's total net minus live's, divided by the path's length in years.
- **Median ratio:** the median of arm total net divided by live total net.
- **Mean MNQ:** contracts per traded signal.
- **Seat deaths:** per book-year.

| Sizing per copy | Mean MNQ | Beats live | Change per year | Median ratio | Seat deaths per year | Most replacements in 30 days |
|---|---:|---:|---:|---:|---:|---:|
| One MNQ, skip over $450 (live) | 1.00 | | | 1.00 | 0.4 | 2 |
| One MNQ, no skip (saved pool study) | 1.00 | 10 of 18 | -$140 | 1.03 | 0.6 | 2 |
| One MNQ, skip over $100 | 1.00 | 0 of 18 | -$3,429 | 0.46 | 0.1 | 0 |
| $100 ceiling (even risk) | 2.32 | 4 of 18 | -$1,906 | 0.73 | 1.2 | 3 |
| As many MNQ as fit in $100 when the stop is $100 or less, one MNQ above | 2.03 | 18 of 18 | +$2,206 | 1.44 | 1.3 | 3 |
| Two MNQ, one when the stop is over $225 | 1.97 | 17 of 18 | +$3,732 | 1.72 | 2.7 | 5 |
| Three MNQ, fewer above $150 and $225 | 2.87 | 14 of 18 | +$3,373 | 2.00 | 4.5 | 8 |
| $150 ceiling | 3.28 | 10 of 18 | +$702 | 1.23 | 2.5 | 3 |
| $250 ceiling | 5.32 | 14 of 18 | +$5,245 | 2.05 | 8.4 | 8 |
| $450 ceiling | 9.01 | 15 of 18 | +$12,059 | 2.55 | 16.1 | 18 |

With $1 more per contract (about one tick of slippage per side), live loses 31% of its total net on average. Against live under the same extra cost:

| With $1 more per contract | Beats live | Change per year | Median ratio |
|---|---:|---:|---:|
| $100 ceiling (even risk) | 0 of 18 | -$2,122 | 0.54 |
| As many MNQ as fit in $100 when the stop is $100 or less, one MNQ above | 11 of 18 | +$524 | 1.21 |
| Two MNQ, one when the stop is over $225 | 17 of 18 | +$2,636 | 1.69 |

## Reading

**Even-risk sizing does not carry over.** The $100 ceiling beats live in 4 of 18 paths, and in none with $1 more per contract. Its two halves pull in opposite directions:
- Skipping signals over $100 is the worst arm here. Those signals carry about half of the tape's dollar profit.
- The extra contracts on small stops add $2,206 a year on their own.

**The reason is where the trades land.** Max-headroom routing gives each signal to the seat with the most cushion, and these withdrawal policies let that seat keep $4,900 to $6,800 above its floor. A trade big enough to threaten a fresh seat's $1,500 drawdown barely dents that cushion. A skip therefore buys little safety and gives up the wide-candle profit. The single-account study started every seat fresh, which is why it rewarded the skip.

**What carries over is more size.** Two MNQ per copy (one when the stop is over $225, so the planned loss stays within $450) beats live in 17 of 18 paths. It still beats live in 17 of 18 with $1 more per contract. Seat deaths rise from 0.4 to 2.7 per book-year.

**Spreading extra size evenly beats concentrating it on small stops.** The $100 sizing on small stops averages about the same 2 MNQ. It earns about $1,500 a year less, and keeps its lead in only 11 of 18 paths under cost stress. Per-contract costs are the largest share of risk on a small stop.

**The gain flattens by three MNQ.** Three MNQ beats two in only 10 of 18 paths, at -$360 a year on average, and the result depends on the withdrawal policy. The larger ceilings earn more on paper, but they need 8 to 16 seats a year and up to 18 within 30 days.

## Limits

- **Seat supply.** Replacements are available the moment no seat is free, at $200. That price is an average measured at about one funded account a month. Arms that need more seats, or bursts of seats, depend on a spare shelf this study does not model.
- **Data.** One tape, in sample, with no slippage beyond the stress test. A later start is a shorter path, not an independent test.
- **Book shape.**
  - The pool has five seats; the live book has six.
  - The live router skips a signal whose planned loss at the chosen quantity exceeds the seat's limit. The two-MNQ arm drops to one MNQ for stops over $225 instead.
  - The 20-MNQ cap applies to every seat. It binds on 3 signals.
- **Withdrawals.** Policies that keep less in the account leave a thinner cushion on the trading seat and would tolerate less size. They are not tested.

## Reproduce

Run `python scripts/study_25k_even_risk_routing.py`, which takes about 30 seconds. It checks the one-MNQ arm against `routing_fixed_pool` before writing, then rewrites `comparison.csv` and `study.json` here.
