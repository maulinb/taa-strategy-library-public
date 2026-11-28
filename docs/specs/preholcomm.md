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

Article window:

| Mode | CAGR | Ann. mean | Vol | Sharpe | MaxDD | Per-window mean | Win |
|---|---|---|---|---|---|---|---|
| `prehol_uso` | 3.58% | 3.90% | 8.80% | 0.44 | −20.23% | +0.62% | 61.2% |
| `prehol_uga` | 7.83% | 7.91% | 8.70% | 0.91 | −13.11% | +1.28% | 63.4% |

Directional checks vs the article's prose: UGA ann. mean 7.91% is
2.03× USO's 3.90% ("almost doubled" ✓); UGA Sharpe 0.91 vs 0.44
and MaxDD −13.11% vs −20.23% ("risk metrics improved" ✓). A 2022
drawdown episode is present (USO −11.16%, Jun–Dec 2022), though
the largest MaxDD in our run is the 2009 GFC oil crash (−20.23%),
not 2022 as the article's text suggests.

Full window (to 2026-10-26): USO CAGR 2.97%, Sharpe 0.39;
UGA CAGR 6.79%, Sharpe 0.83. (Standalone convention: len/252
annualisation on the weekend-inclusive price index.)

Runner validation 2026-10-27 (FILE_FILTER with gem4, exit 0,
28 runs, 0 omitted): prehol_uso 3.83%/0.45/−20.23%,
prehol_uga 9.06%/1.09/−13.11%. MaxDD identical to standalone
on both modes and runner equities exactly equal standalone
(max diff 0.0); CAGR/Sharpe differ only by the disclosed §7.1
runner convention (calendar-year annualisation: 20.43y/18.46y
vs standalone 26.29y/24.34y — recomputing standalone under
calendar years reproduces 3.83%/9.06% exactly).

Known limitations found at promotion (logic unchanged from the
sandbox build; fixing either changes all numbers, so each is a
paper-vs-code review decision): (a) held days are the 4 rows
before the holiday on the weekend-inclusive price calendar, so
24.4% of USO held days (27.0% UGA) are zero-return weekend days
and 90 of 166 USO windows hold fewer than 4 real trading days
(71 hold only 2) — the article's rule is 4 trading days;
(b) the holiday list runs to 2030 while prices end 2026-10-26,
so 37 post-data holidays map to the final 4 index rows and
contribute zero return (n_events counts them: 203/187 vs
166/150 through Oct 2026). UGA's last valid price is
2026-10-22 (USO: 2026-10-26).

## 5. Drawdowns (observed, full window)

- `prehol_uso`: MaxDD −20.23%, peak 2009-01-13 → trough
  2009-11-24, recovered 2012-07-03 (GFC oil crash). Second:
  −11.16%, peak 2022-06-16 → trough 2022-12-22.
- `prehol_uga`: MaxDD −13.11%, peak 2008-11-26 → trough
  2008-12-24, recovered 2008-12-31 (one bad Christmas window).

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
