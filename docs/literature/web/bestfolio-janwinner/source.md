# Source: BestFolio — "Last year's best funds, bought every January"

- **URL:** https://bestfolio.app/blog/last-years-best-funds-momentum-rule
- **Published:** 2026-10-22; **Updated:** 2026-10-23T05:30:04
- **Captured:** 2026-10-25 (daily research sweep; page text fetched in full)

## What it is

A member's momentum rule (from a Pomp Substack article claiming 65.9%/yr
buying the single best-performing stock of the previous year each January,
plus a 35% stop). BestFolio notes the stock claim is untestable without
survivor-free stock history and tests the fund version instead.

## The rule (complete, from the article)

- On the first trading day of January, rank the funds in the group on last
  year's total return. Put 50% of the money, split equally, into the best
  1, 2 or 3.
- If a fund closes 35% or more below its January price, sell it at the next
  close. That money waits in T-bills until January.
- The other 50% sits in Vanguard's short-term Treasury fund (VGSH; before
  it opened in 1991, Vanguard's short-term federal bond fund stands in).
- Every January both halves go back to 50/50. 10 bps/trade, dividends
  reinvested.
- Three groups: 9 US sector funds since 2000, 13 country funds incl. the
  US since 1998, 7 Fidelity sector funds back to 1988. Each result sits
  next to two plain versions with the same 50% in Treasuries: the other
  half in the S&P 500, or in every fund of the group equally.

## Published numbers (top-2 + stop, reset 50/50, prices to 2026-10-16)

| Group | Top 2 + stop | S&P-half | EW-all |
|---|---|---|---|
| US sectors 2000 | 5.8%/yr, -30.2% | 5.9%, -26.9% | 6.1%, -26.1% |
| Countries 1998 | 4.0%/yr, -30.4% | 6.4%, -26.9% | 5.9%, -30.5% |
| Fidelity sectors 1988 | 10.8%/yr, -34.7% | 7.7%, -26.9% | 9.0%, -26.3% |
| Fidelity sectors 2000 | 7.3%/yr, -34.7% | 5.9%, -26.9% | 7.2%, -26.3% |

Top-1/top-3 instead of top-2: 5.0–6.0%/yr (sectors), 3.1–4.3%/yr
(countries). No Sharpe published.

Winner persistence: best US sector fund beat the sector average the next
year 10 times in 26; best country fund 9 times in 28; Fidelity 20/38 since
1988 (12/26 since 2000). Sector winner averaged exactly 0.0 points vs its
group the next year; country winner -6.0 points/yr.

Stop: fired 2–8 times per group in 26–38 years; across groups 20 stop
sales, 12 below the 31-Dec price (sold near the low). Adding the stop to
the top-2 version cost 0.2–0.5 points/yr.

Refill-only variant (winners never trimmed; Treasury leg only refills the
risky half when below 50%): sectors 7.2%/-38.8% (risky share peaked
90.6%); countries 4.3%/-43.5% (84.0%); Fidelity 14.7%/-63.7% (99.7%).

## Author's verdict (honest negative)

"With funds, I don't see the momentum part adding anything over holding
the whole group. The Treasury half and the yearly reset do their job."

## Build

Sandbox: `research/sandbox/sandbox_strategy_janwinner.py` (8 modes).
Spec: `docs/specs/janwinner.md`. Validation: sectors top-2 5.32%/-30.19%
vs published 5.8%/-30.2%; countries top-2 4.01%/-29.44% vs 4.0%/-30.4%.
The negative replicates. HOLD — do not promote as a return engine.
