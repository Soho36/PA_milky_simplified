# When a growing seat should add a contract: headroom gates for both live strategies

## Question

`headroom_gated_sizing` tested a rule on the red-candle strategy (RR): trade two MNQ only on a seat with at least $3,000 of headroom. The rule kept most of the gain of two MNQ, with seat deaths close to live's. This study asks three follow-up questions:
- Does the same rule work on the green-candle strategy (GG), which also runs live?
- At what balance should a growing seat add a contract, including on a single account? And should it keep adding contracts as the balance grows?
- How do the answers change with $1 more per contract?

## Design

**Shared with `headroom_gated_sizing`:**
- **The rulebook and the 25K seat.**
  - A fresh seat has a $25,000 balance and a $23,500 floor, so $1,500 of headroom.
  - The floor trails the peak until the balance reaches $26,600, then freezes at $25,100.
  - Headroom is balance minus floor.
- **Routing.** Each signal sends one copy to the free seat with the most headroom. A seat holds one position at a time.
- **Sizing.** It goes through `run_book`'s `router_factory`, so `src/` is unchanged.

**What is new:**
- **Strategies.**
  - Both RR and GG run at R:R 1.00 in all 23 windows, as live is set.
  - Since 2020, RR has 12,658 signals and GG has 21,563.
- **Starts.** There are 24, one every quarter from January 2020 to October 2025. Every path ends on July 13, 2026.
- **Payouts.**
  - This is the plan chosen for live. On the 1st of each month, a seat asks for $500 if its balance stays at $30,000 or more after the payout.
  - When the tape ends, each live seat makes one request for whatever the firm's rules allow. Every study here values what is left this way.
- **Books:**
  - five fresh seats, at most 20 live;
  - three fresh seats, at most 3 live (the size of each live book);
  - one seat at a time, replaced when it fails (a single account).

**Sizing per copy.** The contract count comes from the chosen seat's headroom when the trade enters.

| Arm | Contracts |
|---|---|
| Live | One MNQ |
| Two MNQ | Two when two fit the $450 limit, otherwise one |
| Gate $N | Two when the seat has at least $N of headroom and two fit $450, otherwise one |
| Ladder | One per full $1,500 of headroom (at least one), as many as fit $450 |

The gates and the balances where they start:

| Gate (headroom) | $2,000 | $2,500 | $3,000 | $3,500 | $4,500 | $6,000 |
|---|---|---|---|---|---|---|
| Balance | $27,100 | $27,600 | $28,100 | $28,600 | $29,600 | $31,100 |

Two MNQ fit the limit when the one-MNQ stop is $225 (112.5 points) or less. Every arm skips a signal whose one-MNQ stop is over $450 (225 points), as live does under the firm's 30% rule.

**Cost.** Every arm runs twice:
- at the base commission;
- with $1 more per contract, about one tick of slippage per side.

**Check.** RR rows with a January start repeat 120 totals of `headroom_gated_sizing`, with the same payout plan, books, arms and costs. All 120 match to the cent.

## Results

Metrics:
- **Change per year.** For each start, take the arm's total net minus live's, divided by the path's length in years. The table shows the mean over the 24 starts.
  - Total net is payouts plus the end-of-tape request, minus seat purchases.
  - The number in brackets is how many of the 24 paths beat live.
- **Pooled change** (in `study.json`). The total difference divided by the total years, so long paths weigh more. It has the same sign as the change per year except in four results near zero, all within $550.
- **Seat deaths.** Per book-year.
- **Cash per year.** Payouts during the run minus seat purchases, per year. It leaves out the end-of-tape request.

**Signals and what one MNQ earned, by one-MNQ stop.** Since 2020, at the base commission:

| One-MNQ stop | Points | RR share | RR net per trade | GG share | GG net per trade |
|---|---|---:|---:|---:|---:|
| Up to $50 | Up to 25 | 50.6% | +$1.60 | 43.9% | +$1.42 |
| $50 to $100 | 25 to 50 | 31.0% | +$2.14 | 32.2% | +$3.64 |
| $100 to $150 | 50 to 75 | 10.8% | -$0.36 | 12.5% | +$3.39 |
| $150 to $225 | 75 to 112.5 | 5.2% | +$11.66 | 6.9% | -$3.24 |
| $225 to $450 | 112.5 to 225 | 2.2% | +$34.47 | 4.1% | +$9.27 |
| Over $450, skipped | Over 225 | 0.2% | -$34.63 | 0.4% | -$2.57 |

$1 more per contract takes $1 off every net figure.

On the stops a gate can double ($225 or less), the two strategies earn about the same per dollar of stop:

| | RR | GG |
|---|---:|---:|
| Base commission | 3.4 cents | 3.1 cents |
| With $1 more | 1.8 cents | 1.6 cents |

Over every traded stop, RR earns 4.3 cents and GG 3.1, because RR's widest stops earn the most.

**RR: change per year against live** (paths that beat live, of 24)

| Sizing per copy | Five seats | Three seats | One seat | Five, +$1 | Three, +$1 | One, +$1 |
|---|---|---|---|---|---|---|
| Two MNQ | +$3,774 (22) | +$3,834 (22) | +$2,770 (21) | +$2,059 (19) | +$2,412 (20) | +$2,262 (21) |
| Gate $2,000 | +$2,058 (21) | +$2,250 (22) | +$1,809 (19) | +$1,484 (22) | +$1,698 (21) | +$1,006 (18) |
| Gate $2,500 | +$1,743 (20) | +$1,983 (21) | +$1,713 (19) | +$1,422 (20) | +$1,937 (23) | +$783 (18) |
| Gate $3,000 | +$2,068 (22) | +$1,820 (21) | +$1,753 (20) | +$1,093 (19) | +$1,798 (22) | +$916 (18) |
| Gate $3,500 | +$1,708 (20) | +$1,871 (22) | +$2,089 (22) | +$1,283 (21) | +$1,250 (20) | +$808 (18) |
| Gate $4,500 | +$1,893 (23) | +$2,122 (22) | +$1,652 (21) | +$451 (17) | +$1,040 (19) | +$924 (18) |
| Gate $6,000 | +$1,086 (19) | +$1,045 (19) | +$1,420 (19) | -$186 (14) | +$401 (14) | -$133 (13) |
| Ladder | -$3,108 (0) | -$2,901 (0) | -$2,968 (0) | -$2,382 (0) | -$1,886 (1) | -$2,054 (0) |

**RR: seat deaths per year**

| Sizing per copy | Five seats | Three seats | One seat | Five, +$1 | Three, +$1 | One, +$1 |
|---|---:|---:|---:|---:|---:|---:|
| Live: one MNQ | 0.60 | 0.66 | 0.43 | 1.16 | 1.12 | 0.79 |
| Two MNQ | 2.42 | 2.03 | 1.42 | 3.33 | 3.07 | 2.27 |
| Gate $2,000 | 0.95 | 1.03 | 0.83 | 1.74 | 1.71 | 1.00 |
| Gate $2,500 | 0.80 | 0.82 | 0.70 | 1.39 | 1.47 | 0.98 |
| Gate $3,000 | 0.66 | 0.74 | 0.64 | 1.24 | 1.19 | 0.84 |
| Gate $3,500 | 0.64 | 0.70 | 0.46 | 1.14 | 1.19 | 0.82 |
| Gate $4,500 | 0.62 | 0.65 | 0.44 | 1.14 | 1.16 | 0.82 |
| Gate $6,000 | 0.60 | 0.67 | 0.43 | 1.16 | 1.16 | 0.84 |
| Ladder | 0.68 | 0.81 | 0.67 | 1.45 | 1.34 | 0.93 |

**GG: change per year against live** (paths that beat live, of 24)

| Sizing per copy | Five seats | Three seats | One seat | Five, +$1 | Three, +$1 | One, +$1 |
|---|---|---|---|---|---|---|
| Two MNQ | +$5,345 (24) | +$5,632 (24) | +$3,759 (24) | +$4,279 (24) | +$4,104 (23) | +$3,093 (24) |
| Gate $2,000 | +$2,640 (23) | +$1,839 (22) | +$2,844 (24) | +$890 (18) | +$686 (19) | +$1,618 (22) |
| Gate $2,500 | +$1,941 (21) | +$1,489 (19) | +$1,874 (21) | -$387 (14) | -$443 (13) | -$724 (14) |
| Gate $3,000 | +$1,019 (19) | +$1,671 (20) | +$1,760 (19) | -$345 (12) | -$1,173 (13) | -$830 (14) |
| Gate $3,500 | +$1,029 (20) | +$1,182 (18) | +$1,518 (18) | -$1,166 (8) | -$1,442 (2) | -$1,890 (0) |
| Gate $4,500 | +$774 (17) | +$735 (16) | +$94 (13) | -$1,977 (3) | -$2,250 (1) | -$2,765 (0) |
| Gate $6,000 | +$281 (14) | +$613 (16) | -$161 (12) | -$2,037 (1) | -$2,095 (0) | -$2,311 (0) |
| Ladder | +$6,620 (17) | +$6,829 (16) | +$9,582 (23) | +$1,481 (15) | +$1,125 (13) | +$1,149 (14) |

**GG: seat deaths per year**

| Sizing per copy | Five seats | Three seats | One seat | Five, +$1 | Three, +$1 | One, +$1 |
|---|---:|---:|---:|---:|---:|---:|
| Live: one MNQ | 2.02 | 1.91 | 0.67 | 3.41 | 3.33 | 1.28 |
| Two MNQ | 5.32 | 4.73 | 1.49 | 8.18 | 8.26 | 2.48 |
| Gate $2,000 | 3.58 | 2.97 | 1.03 | 5.53 | 5.43 | 1.86 |
| Gate $2,500 | 3.18 | 2.91 | 0.96 | 5.39 | 5.17 | 2.10 |
| Gate $3,000 | 2.76 | 2.66 | 0.85 | 4.75 | 5.09 | 1.72 |
| Gate $3,500 | 2.44 | 2.44 | 0.80 | 4.41 | 4.37 | 1.65 |
| Gate $4,500 | 2.21 | 2.22 | 0.76 | 3.99 | 3.89 | 1.89 |
| Gate $6,000 | 1.97 | 1.91 | 0.64 | 3.56 | 3.62 | 1.46 |
| Ladder | 3.04 | 3.07 | 0.96 | 5.16 | 5.04 | 2.11 |

**Cash per year** (payouts during the run minus seat purchases)

| Strategy | Sizing per copy | Five seats | Three seats | One seat | Five, +$1 | Three, +$1 | One, +$1 |
|---|---|---:|---:|---:|---:|---:|---:|
| RR | Live: one MNQ | $2,874 | $2,941 | $2,956 | $2,154 | $2,141 | $2,319 |
| RR | Gate $3,000 | $3,323 | $3,372 | $3,263 | $2,282 | $2,501 | $2,545 |
| RR | Two MNQ | $4,212 | $4,412 | $3,859 | $3,037 | $3,018 | $3,225 |
| RR | Ladder | $2,616 | $2,801 | $2,624 | $1,600 | $1,746 | $2,009 |
| GG | Live: one MNQ | $2,569 | $2,950 | $2,672 | $729 | $1,154 | $1,413 |
| GG | Gate $2,000 | $3,633 | $3,495 | $3,433 | $1,086 | $1,187 | $2,137 |
| GG | Gate $3,000 | $2,866 | $3,087 | $2,939 | $655 | $500 | $1,156 |
| GG | Two MNQ | $5,227 | $5,682 | $3,844 | $2,949 | $2,990 | $2,903 |
| GG | Ladder | $1,908 | $2,312 | $2,527 | $387 | $493 | $1,078 |

**Other figures:**
- **Missed signals.** Some signals arrive while every seat is busy. The share missed is the same in every arm.

  | Book | RR missed | GG missed |
  |---|---:|---:|
  | Three seats | 0.5% | 4.2% |
  | One seat | 26.8% | 49.5% |

- **Median days to the first two-MNQ trade:**
  - RR, gate $3,000: 164 to 194 days.
  - GG, gate $3,000: 112 to 156 days.
  - GG, gate $2,000: 58 to 84 days.

## Reading

**RR: the $3,000 gate holds up.** In every book and at both costs, it beats live in 18 to 22 of 24 paths. It adds:
- $1,753 to $2,068 a year at the base commission;
- $916 to $1,798 a year with $1 more.

Its seat deaths are 0.05 to 0.21 a year above live's.

**When to add the second contract on RR:**
- **$2,000 to $3,500 of headroom** (a balance of $27,100 to $28,600). These gates add about the same money. They differ in seat deaths, compared with live:

  | Gate | Extra seat deaths per year |
  |---|---|
  | $2,000 | 0.21 to 0.59 |
  | $3,000 | 0.05 to 0.21 |
  | $3,500 | -0.02 to 0.07 |

- **Later gates give up money once slippage counts.** With $1 more:
  - Gate $4,500 (a balance of $29,600) adds $451 to $1,040 a year.
  - Gate $6,000 ($31,100) is about break-even: -$186 to +$401 a year (pooled, +$216 to +$823).
- **So add it at about $3,000 to $3,500 of headroom.** Earlier costs seats. Later loses most of the gain once there is slippage.
- **A single account gives the same answer.** At the base commission its best gate was $3,500: +$2,089 a year, 22 of 24 paths, with 0.46 seat deaths a year against live's 0.43.

**A third contract does not pay under the $500 plan.** The ladder adds one MNQ per $1,500 of headroom.
- **On RR**, it never beats live: 0 or 1 of 24 paths in every book.
- **On GG**, its total looks good: +$1,125 to +$9,582 a year.
- **Its cash per year is below live's in all twelve RR and GG results.** Its extra profit stays in the accounts.
- **RR, five seats, base commission.** Summed over the 24 paths, the ladder ends with $1.22 million of profit still in the accounts, against live's $0.26 million. The firm's rules let only $538 of it out in the end-of-tape request.
- **GG.** The end-of-tape request lets most of that profit out (83% on five seats at the base commission). That request accounts for all of GG's ladder gain.

Under this plan a seat takes out at most $500 a month, however much it earns. More contracts only grow the balance that is at risk.

**Most of the gate's gain is balance, too.** On RR, gate $3,000 raises cash per year by $128 to $449. That is 12% to 25% of its gain. The rest is a larger balance at the end of the tape. That balance is only worth something once it comes out, and the $500 plan takes it out slowly. This study does not test taking more out of a growing balance.

**GG: do not add a contract yet.**
- **At the base commission**, gates up to $3,500 beat live in 18 to 24 of 24 paths.
- **With $1 more**, only gate $2,000 still clearly adds money: +$686 to +$1,618 a year, beating live in 18 to 22 of 24 paths.
- **Gate $2,500 with $1 more** is about break-even: -$724 to -$387 a year (pooled, -$73 to +$121).
- **Gate $3,000 with $1 more** loses $345 to $1,173 a year, beating live in only 12 to 14 of 24 paths. Higher gates lose more.
- **Every gate costs more seats on GG than on RR.** In the three-seat book, gate $2,000 loses:
  - 2.97 seats a year against live's 1.91 at the base commission;
  - 5.43 against 3.33 with $1 more.

The trades a gate doubles earn about as much per dollar on GG as on RR, so the difference is in the seats. At one MNQ, GG already loses more seats than RR:
- about three times as many in the three- and five-seat books;
- 1.6 times as many on one seat.

Doubling size on those seats adds deaths faster than profit.

At the highest gate the payouts change as well. On five seats with $1 more, gate $6,000:
- gets 2.7 payouts a year against live's 5.1;
- has 2.1 requests a year refused by the consistency rule, against 1.0.

These are totals; no single seat was traced.

**Two MNQ everywhere earns the most on both strategies, but it spends seats to do it.**
- It beats live in 19 to 24 of 24 paths.
- It loses about 2 to 4 times as many seats as live.
- On GG it needs up to 12 replacements within 30 days.

That requires replacement seats on demand at $200 each, which live does not have.

**The live cap of $430.** Live will:
- skip one-MNQ stops over $430 (215 points);
- trade two MNQ only on one-MNQ stops up to $215 (107.5 points).

This study keeps $450 so it lines up with the earlier ones. Since 2020, the lower cap changes:

| | RR | GG |
|---|---:|---:|
| More signals skipped | 6 | 28 |
| Signals at one MNQ instead of two | 43 | 134 |
| All signals | 12,658 | 21,563 |

## Limits

- **Data.** One tape per strategy, in sample. Later starts are shorter paths over the same months, not independent tests.
- **Seat supply.** A replacement is ready at once, at $200. The arms that lose the most seats rely on this most: two MNQ everywhere, and the low gates on GG.
- **End of tape.** Each total includes one end-of-tape request. The firm's rules decide how much of the balance it takes, so the totals swing for arms that end with large balances, such as the ladder. Cash per year leaves the request out.
- **Payout plan.** Fixed at $500 a month, keeping $30,000. Faster or larger payouts would leave less headroom. `headroom_gated_sizing` found that the gate then fires less often.
- **Book shape.** 25K seats only, at a flat $450 limit. The 50K seat in the live RR book is not tested.
- **GG payouts.** The payout and refusal counts are totals. No seat was traced through the rules.

## Reproduce

Run `python scripts/study_25k_headroom_gate_levels.py`. It takes about five minutes on six workers.
1. It checks the RR rows against `headroom_gated_sizing`.
2. It rewrites `comparison.csv` and `study.json` here.
3. It prints every table.
