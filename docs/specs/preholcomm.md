# Algorithm Strat — Pre-Holiday Effect in Commodities (preholcomm)

**Source:** Dujava, Cyril (Quantpedia), "Pre-Holiday Effect in
Commodities", Oct 2024.
**Implementation:** `strategy_preholcomm.py`
(promoted to the library 2026-10-27; modes `prehol_uso`,
`prehol_uga`).
**Verdict:** VALIDATED-STRUCTURAL — rule implemented as specified;
published numbers are image-only, so no numeric validation is
possible. Directional prose claims check out (UGA ≈ 2× USO).

## 1. The bet

Long crude-oil / gasoline ETFs for the four trading days before
major U.S. holidays (D−4 to D−1). Holiday travel lifts fuel demand
and traders pre-position for it; the D−4 to D−1 stretch is the most
profitable part of the D−5 to D+5 histogram, and D+1 shows a
sell-off / profit-taking reversal that the strategy does not trade.

## 2. Paper findings (article text; tables are images)

| Fact | Value |
|---|---|
| Rule | Enter close D−5, hold D−4..D−1, exit close D−1 |
| Universe | USO (from 2006-04-10), UGA (from 2008-02-26) |
| Sample | To 2024-08-30 |
| Holidays | 9 major U.S. holidays (see §3) |
| USO curve | "Steadily rising with acceptable volatility" |
| Worst drawdown | "In the months leading to the 2022 Russian invasion of Ukraine, but surged afterwards" |
| UGA vs USO | "Performance almost doubled, while risk metrics improved slightly" |

## 3. Implementation (this build)

- **Universe:** USO, UGA (Yahoo adjusted closes, `data/taa_prices.csv`).
- **Holidays:** the 9 listed — New Year's Day, MLK Day,
  Presidents' Day, Memorial Day, Juneteenth, Independence Day,
  Labor Day, Thanksgiving Day, Christmas Day. Sourced from the
  repo's `data/nyse_scheduled_holidays.csv` (actual NYSE
  full-closure dates) minus Good Friday, which the article's list
  omits. Juneteenth enters with the NYSE's first observance (2022).
- **Held days:** the 4 trading days before the holiday (D−4..D−1);
  entry at the close of D−5, exit at the close of D−1.
- **Panel contract (§4.4):** SELF_LOADING — the strategy self-loads USO/UGA prices and NYSE holiday dates from its own CSVs (`data/taa_prices.csv`, `data/nyse_scheduled_holidays.csv`); the runner panel is ignored. No indicator warmup applies.
- **Modes:**

| Mode | ETF | Article window |
|---|---|---|
| `prehol_uso` | USO | 2006-04-10 → 2024-08-30 |
| `prehol_uga` | UGA | 2008-02-26 → 2024-08-30 |

- **Costs:** none modelled.

## 4. This build's numbers (no published numbers to compare)

Article window (re-measured 2026-11-14 after the trading-day held-window
fix):

| Mode | CAGR | Ann. mean | Vol | Sharpe | MaxDD | Per-window mean | Win |
|---|---|---|---|---|---|---|---|
| `prehol_uso` | 3.99% | 4.41% | 9.98% | 0.44 | −20.76% | +0.73% | 61.9% |
| `prehol_uga` | 8.56% | 8.71% | 10.02% | 0.87 | −19.48% | +1.45% | 66.4% |

Directional checks vs the article's prose: UGA ann. mean 8.71% is
1.98× USO's 4.41% ("almost doubled" ✓); UGA Sharpe 0.87 vs 0.44
and MaxDD −19.48% vs −20.76% ("risk metrics improved" ✓). The
largest MaxDD in our run is now the 2022 episode (USO −20.76%, peak
2022-05-27 → trough 2022-11-23, recovered 2023-08-31), matching the
article's text that 2022 holds the most significant drawdown; the
2009 GFC oil crash is second (−20.23%). Before the fix the order was
reversed (2009 −20.23% worst, 2022 −11.16% second).

Full window (to 2026-11-10): USO CAGR 3.63%, Sharpe 0.41, MaxDD
−20.76% (n=166 windows); UGA CAGR 7.34%, Sharpe 0.78, MaxDD −19.48%
(n=150). (Standalone convention: len/252 annualisation on the
weekend-inclusive price index.)

Runner validation (trial 2026-11-14, 9 modes, 0 omitted):
`prehol_uso` 4.70% / 0.48 / −20.76%, `prehol_uga` 9.81% / 1.01 /
−19.48% (full window to 2026-11-14; runner Start 2006-05-22 /
2008-05-19). Before the fix (Nov 11 run): USO 3.59% / 0.42 /
−20.23%, UGA 8.97% / 1.08 / −13.11%. The move is entirely the
fix (no holiday events Nov 11–14). Runner equities are exactly
the standalone equities; CAGR differs only by the calendar-year
annualization convention (§7.1).

Fixed 2026-11-14 (forensic audit batch 2; previously known limitations
found at promotion, left for a paper-vs-code review decision):
(a) held days are now the 4 TRADING days before each holiday (index
positions on the trading-day index, as preelection/prerefund do) —
every window now holds exactly 4 trading days and zero weekend days
(before: 24.4% of USO held days / 27.0% UGA were zero-return weekend
days and 90 of 166 USO windows held fewer than 4 real trading days);
(b) holidays after the last trading day are now skipped instead of
mapping to the final 4 index rows — n_events is the honest count
(166 USO / 150 UGA through 2026-11-10; before, 203/187 counted).

## 5. Drawdowns (observed, full window; re-measured 2026-11-14)

- `prehol_uso`: MaxDD −20.76%, peak 2022-05-27 → trough
  2022-11-23, recovered 2023-08-31 (post-invasion oil give-back).
  Second: −20.23%, peak 2009-01-13 → trough 2009-11-24, recovered
  2012-07-03 (GFC oil crash). Third: −17.82%, peak 2026-01-13 →
  trough 2026-07-01, not yet recovered. Worst single window:
  Christmas 2008, −11.34%.
- `prehol_uga`: MaxDD −19.48%, peak 2022-05-27 → trough
  2022-09-01, recovered 2023-01-13 (same 2022 give-back, sharper
  and shorter). Second: −15.19%, peak 2025-07-03 → trough
  2026-06-17, not yet recovered. Third: −13.11%, peak 2008-11-26
  → trough 2008-12-24, recovered 2008-12-31 (one bad Christmas
  window). Worst single window: Christmas 2008, −13.11%.

## 6. Risks and limits

- Oil-price shocks overwhelm the calendar: a secular crude
  collapse costs years of edge.
- Low-driving holidays (MLK, Presidents' Day, Juneteenth) are
  mostly noise; the edge concentrates in Thanksgiving/Christmas/
  Memorial/Labor Day.
- UGA is thinner and wider-spread than USO; the "almost doubled"
  performance is gross of that.
- Distinct from the equity pre-holiday effect
  (`strategy_preholiday.py`, Ariel 1990, SPY, 1-day window).

## 7. How to run

```bash
python3 strategy_preholcomm.py
```

Prints per-mode daily-series stats and per-window stats for the
article window and the full window. Data: `data/taa_prices.csv`,
`data/nyse_scheduled_holidays.csv`.
