# Headroom-gated sizing in the routed 25K book

## Question

In `even_risk_routing`, two MNQ per copy beat one MNQ in 17 of 18 paths. It also raised seat deaths from 0.4 to 2.7 per book-year, and it relied on every seat keeping $4,900 to $6,800 of cushion. This study gives two MNQ only to a seat that can afford it: one whose headroom is at least a gate.

It also asks how the answer changes in three situations:
- a smaller book, the size of each live book;
- payouts that leave less in the account;
- $1 more per contract.

## Design

**Shared with `even_risk_routing`:**
- the tape and the rulebook;
- the starts, 2020 to 2025, all ending July 13, 2026;
- the routing: one copy per signal and one open position per seat, with each signal going to the free seat with the most headroom.

**Seat state.** A fresh 25K seat has a $25,000 balance and a $23,500 floor, so $1,500 of headroom. The floor trails the peak until the balance reaches $26,600, then freezes at $25,100. Headroom is balance minus floor, so a seat has $3,000 of headroom at a balance of $28,100.

**Books:**
- five fresh seats, at most 20 live (the saved fixed pool, `routing_fixed_pool`);
- three fresh seats, at most 3 live (the size of each live book).

**Sizing per copy.** The contract count comes from the headroom of the chosen seat when the trade enters:
- **Live:** one MNQ.
- **Two MNQ:** two MNQ when two fit the $450 limit (a one-MNQ stop of $225, or 112.5 points, or less); otherwise one.
- **Gate $N:** two MNQ when the seat has at least $N of headroom and two fit the $450 limit; otherwise one. N is $2,000, $2,500, $3,000, $3,500 or $4,500.
- **Gate $3,000, two MNQ only up to $300 planned:** as gate $3,000, but two MNQ only on a one-MNQ stop of $150 (75 points) or less.

Every arm skips a signal whose one-MNQ stop is over $450 (225 points), as live does under the firm's 30% rule.

**Withdrawals:**
- the pool's three saved policies, which keep $30,000 to $31,900, or $4,900 to $6,800 of headroom after a payout;
- the maximum payout weekly, keeping $28,100 ($3,000 of headroom);
- the maximum payout weekly, keeping $26,600 ($1,500).

**Cost stress.** $1 more per contract, applied to live, two MNQ and gate $3,000 under the saved policies.

**Implementation.** Sizing goes through `run_book`'s `router_factory`, so `src/` is unchanged. A copy of k MNQ carries k times the excursions and gross P&L, and the extra commissions come out of gross P&L.

**Check.** On five seats, live and two-MNQ sizing reproduce all 72 `even_risk_routing` totals to the cent, with and without the cost stress. Every economic ledger reconciles.

## Results

Metrics:
- **Change per year:** the mean over paths of arm total net minus live total net, divided by the path's length in years.
- **Median ratio:** the median of arm total net divided by live total net.
- **Seat deaths:** per book-year.
- **At two MNQ:** the share of traded copies sized at two MNQ.
- **Days to two MNQ:** the median days from the start to the first two-MNQ trade.

**How often two MNQ fit (12,658 signals since 2020):**

| One-MNQ stop | Points | Share of signals | Two MNQ plan to lose |
|---|---|---:|---|
| Up to $100 | Up to 50 | 81.5% | Up to $200 |
| $100 to $150 | 50 to 75 | 10.8% | $200 to $300 |
| $150 to $225 | 75 to 112.5 | 5.2% | $300 to $450 |
| $225 to $450 | 112.5 to 225 | 2.2% | Over $450, so one MNQ |
| Over $450 | Over 225 | 0.2% | Skipped |

**Five seats, saved policies (18 paths):**

| Sizing per copy | Beats live | Change per year | Median ratio | Seat deaths per year | Most replacements in 30 days | At two MNQ | Days to two MNQ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Live: one MNQ | | | 1.00 | 0.4 | 2 | 0% | |
| Two MNQ | 17 of 18 | +$3,737 | 1.72 | 2.7 | 5 | 97% | 2 |
| Gate $2,000 | 17 of 18 | +$2,302 | 1.42 | 1.0 | 3 | 63% | 88 |
| Gate $2,500 | 16 of 18 | +$1,850 | 1.37 | 0.9 | 4 | 57% | 112 |
| Gate $3,000 | 17 of 18 | +$2,530 | 1.46 | 0.7 | 3 | 55% | 147 |
| Gate $3,500 | 17 of 18 | +$1,838 | 1.30 | 0.6 | 2 | 51% | 191 |
| Gate $4,500 | 17 of 18 | +$1,934 | 1.39 | 0.6 | 2 | 47% | 246 |
| Gate $3,000, two MNQ only up to $300 planned | 12 of 18 | +$207 | 1.18 | 0.7 | 2 | 51% | 148 |

**Three seats, saved policies (18 paths).** The three-seat book misses 0.5% of signals because all its seats are busy. The miss rate is the same in every arm.

| Sizing per copy | Beats live | Change per year | Median ratio | Seat deaths per year | Most replacements in 30 days | At two MNQ |
|---|---:|---:|---:|---:|---:|---:|
| Live: one MNQ | | | 1.00 | 0.5 | 3 | 0% |
| Two MNQ | 18 of 18 | +$3,945 | 1.72 | 2.4 | 7 | 97% |
| Gate $2,000 | 16 of 18 | +$2,081 | 1.40 | 1.3 | 3 | 62% |
| Gate $3,000 | 17 of 18 | +$2,297 | 1.43 | 0.9 | 3 | 56% |
| Gate $4,500 | 17 of 18 | +$2,046 | 1.34 | 0.7 | 3 | 47% |
| Gate $3,000, two MNQ only up to $300 planned | 11 of 18 | +$318 | 1.26 | 0.8 | 4 | 53% |

**With $1 more per contract, saved policies (18 paths).** Each arm is compared with live under the same cost.

| Book | Sizing per copy | Beats live | Change per year | Seat deaths per year | Live's seat deaths per year |
|---|---|---:|---:|---:|---:|
| Five seats | Two MNQ | 17 of 18 | +$2,639 | 4.0 | 1.0 |
| Five seats | Gate $3,000 | 14 of 18 | +$538 | 1.4 | 1.0 |
| Three seats | Two MNQ | 17 of 18 | +$2,579 | 4.0 | 1.1 |
| Three seats | Gate $3,000 | 16 of 18 | +$1,328 | 1.3 | 1.1 |

**Five seats, thinner payouts (6 paths each):**

| Payouts keep | Sizing per copy | Beats live | Change per year | Seat deaths per year | Most replacements in 30 days | At two MNQ |
|---|---|---:|---:|---:|---:|---:|
| $28,100 | Live: one MNQ | | | 1.7 | 3 | 0% |
| $28,100 | Gate $2,000 | 6 of 6 | +$3,264 | 2.7 | 6 | 42% |
| $28,100 | Gate $3,000 | 4 of 6 | +$330 | 2.1 | 6 | 19% |
| $28,100 | Two MNQ | 6 of 6 | +$6,276 | 8.1 | 9 | 97% |
| $26,600 | Live: one MNQ | | | 3.8 | 6 | 0% |
| $26,600 | Gate $2,000 | 3 of 6 | +$161 | 3.6 | 5 | 20% |
| $26,600 | Gate $3,000 | 2 of 6 | -$756 | 4.0 | 5 | 7% |
| $26,600 | Two MNQ | 6 of 6 | +$4,939 | 11.6 | 9 | 97% |

The three-seat book shows the same pattern:
- **Keeping $28,100:** gate $3,000 adds +$1,135 a year, and two MNQ loses 7.9 seats a year, with up to 11 replacements in 30 days.
- **Keeping $26,600:** gate $3,000 adds +$218 a year, and two MNQ loses 12.1 seats a year, with up to 10 in 30 days.

`study.json` holds every arm for every book, payout group and cost.

## Reading

**Gating keeps most of the gain at close to live's seat deaths, when seats keep a large cushion.** Gate $3,000 compared with two MNQ everywhere:

| Book | Gate $3,000 | Seat deaths per year, gate vs live | Two MNQ everywhere | Its seat deaths per year |
|---|---|---|---|---:|
| Five seats | +$2,530 a year, 17 of 18 | 0.7 vs 0.4 | +$3,737 | 2.7 |
| Three seats | +$2,297 a year, 17 of 18 | 0.9 vs 0.5 | +$3,945 | 2.4 |

Two MNQ everywhere earns more, but it spends seats to do it.

**The gate level matters little with the saved policies.** Gates from $2,000 to $4,500 add $1,838 to $2,530 a year on five seats and $1,991 to $2,297 on three. Higher gates lose fewer seats. $3,000 doubles a fresh seat's cushion: a typical two-MNQ trade there plans to lose $142, under 5% of the cushion. A fresh seat at one MNQ risks a similar share today, about $67 of $1,500.

**The wider two-MNQ trades carry the gain.** Two-MNQ trades planning $300 to $450 are about 8% of two-MNQ trades. Allowing two MNQ only up to $300 of planned loss leaves +$207 a year on five seats and +$318 on three. Seat deaths do not change. A planned loss near $450 is dangerous when every trade on a fresh $1,500 seat carries one (`fixed_mae_targets`). It is not dangerous on a seat with $3,000 or more of headroom, where it is rare.

**Payouts decide whether the gate fires.** A payout lowers the balance but not the frozen floor, so it takes headroom with it. The gate only fires on seats that keep more headroom than the gate after payouts:
- **Keeping $28,100 ($3,000 of headroom):** gate $3,000 trades two MNQ on 19% of copies and adds +$330 a year. Gate $2,000, which sits below what the payouts leave, adds +$3,264.
- **Keeping $26,600:** gate $3,000 trades two MNQ on 7% of copies and does no better than live.

**Payouts move seat deaths more than size does.** With five seats, live sizing loses seats as follows:

| Payouts keep | Seat deaths per year at live sizing |
|---|---:|
| $30,000 or more | 0.4 |
| $28,100 | 1.7 |
| $26,600 | 3.8 |

With thin payouts, two MNQ everywhere becomes seat churn: 7.9 to 12.1 deaths a year and up to 9 to 11 replacements within 30 days.

**Cost is the gate's weak spot.** With $1 more per contract:
- gate $3,000 keeps +$538 a year on five seats (14 of 18) and +$1,328 on three (16 of 18);
- two MNQ everywhere keeps about +$2,600 a year (17 of 18), but loses 4.0 seats a year against live's 1.0 to 1.1.

## Limits

- **Seat supply.** A replacement is available the moment it is needed, at $200. Gated sizing keeps the need close to live's; two MNQ everywhere does not.
- **Data.** One tape, the red-candle strategy at R:R 1.0, in sample. A later start is a shorter path, not an independent test. The thinner-payout groups have six paths each.
- **Book shape.** Every seat is a 25K with a flat $450 limit, the way live applies the 30% rule. The green-candle strategy and 50K seats are not tested.
- **Sizing rule.**
  - A seat's size comes from its headroom at entry. The router ranks seats by headroom alone, not by how many contracts they would trade.
  - The gate levels were chosen, not fitted. Even so, they and the stress test use the same tape.

## Reproduce

Run `python scripts/study_25k_headroom_gated_sizing.py`, which takes about a minute. Before writing, it checks live and two-MNQ sizing against `even_risk_routing`. It then rewrites `comparison.csv` and `study.json` here and prints every table.
