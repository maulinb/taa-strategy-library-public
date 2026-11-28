# Algorithm Strat — Cultural Calendars and the Gold Drift (golddrift)

**Source:** Vojtko & Dujava (Quantpedia), "Cultural Calendars and the
Gold Drift: Are Holidays Moving GLD ETF?", Jul 2025.
**Implementation:** `research/sandbox/sandbox_strategy_golddrift.py`
(sandbox-only; NOT promoted, NOT in the paper map).
**Verdict:** MIXED (leans negative) — Christmas + Lunar replicate
directionally; Eid + Diwali fail; global earns ~60% less than claimed.

## 1. The bet

Long GLD around major wealth-oriented festivals across four cultural
zones — Christmas, Eid al-Fitr, Diwali, Lunar New Year. Festival
gift-giving and wealth display concentrate gold buying into a short
window; the drift is global (visible in one U.S.-listed ETF) and
diversifying across four calendars should lift the Sharpe above any
single region.

## 2. Paper findings (article text; Tables 1/3 are images)

| Fact | Value |
|---|---|
| Simple strategy | Buy close D−2, hold D−1..D+2, exit close D+2 |
| Sample | Jan 2005 – Jul 2025, GLD (EODHD data) |
| Regional | All four positive; Sharpe "outstanding for Christmas"; modest MaxDDs |
| Global (D−1 to D+2) | Sharpe 0.71; "slightly higher annualized return than the regional averages" |
| Global annualized return | 2.3% (per QuantSeeker recap summary — secondary figure) |
| Alternative (D−2 to D+2) | Worse than the simple window (more noise, higher vol, larger MaxDDs) |

## 3. Implementation (this build)

- **Universe:** GLD (Yahoo adjusted closes, `data/taa_prices.csv`).
- **Festival dates:** Christmas Dec 25; Eid al-Fitr, Diwali, Lunar
  New Year frozen as literals in the file (from the `holidays`
  package v0.107, verified against known dates). Known 1-day
  ambiguities: Eid 2022 (May 1 vs observed May 2), Diwali 2015
  (Nov 11 vs Nov 10), Diwali 2025 (Oct 20 vs Oct 21).
- **Window:** anchor A = first trading day on/after the festival
  date; held days A−1, A, A+1, A+2 (4 trading days); entry close
  of A−2, exit close of A+2. Global = union of the four regions.
- **Modes:**

| Mode | Region(s) | Windows (article window) |
|---|---|---|
| `gold_global` | All four (headline) | 82 |
| `gold_christmas` | Christmas | 20 |
| `gold_eid` | Eid al-Fitr | 21 |
| `gold_diwali` | Diwali | 20 |
| `gold_lunar` | Lunar New Year | 21 |

- **Costs:** none modelled.

## 4. Validation (article window Jan 2005 – Jul 2025; ours vs secondary)

| Mode | CAGR (ours / claimed) | Ann. mean | Sharpe (ours / claimed) | MaxDD | Per-window mean | Win |
|---|---|---|---|---|---|---|
| `gold_global` | 0.90% / 2.3% | 0.95% | 0.29 / 0.71 | −8.58% | +0.29% | 61.0% |
| `gold_christmas` | 0.35% / — | 0.35% | 0.39 | −2.50% | +0.46% | 75.0% |
| `gold_eid` | −0.07% / — | −0.05% | −0.02 | −10.14% | −0.06% | 61.9% |
| `gold_diwali` | −0.03% / — | −0.01% | −0.01 | −8.35% | −0.02% | 45.0% |
| `gold_lunar` | 0.62% / — | 0.63% | 0.38 | −3.89% | +0.77% | 61.9% |

The article claims all four regions positive; only Christmas and
Lunar are on Yahoo data. Window sensitivity (diagnostic): D−2..D+2
gives 1.42%/0.41; D−3..D+3 gives 2.35%/0.58 — the summary's 2.3%
is closest to a D−3..D+3 window, not the headline D−1..D+2, and
wider windows outperform the simple window on our data, the
opposite of the article's claim.

Full window (to 2026-10-26): global CAGR 0.21%, Sharpe 0.10.

## 5. Drawdowns (observed, full window)

- `gold_global`: MaxDD −12.30%, peak 2024-04-11 → trough
  2026-03-20, not yet recovered. Worst windows: 2008-10-01
  (Eid, −7.79%), 2026-03-20 (Eid, −7.05%).
- `gold_eid`: MaxDD −10.14%, peak 2005-11-02 → trough 2011-08-29,
  never recovered.
- `gold_diwali`: MaxDD −8.98%, peak 2011-10-28 → trough 2025-10-21,
  not yet recovered.
- `gold_lunar`: MaxDD −3.89%, peak 2012-01-25 → trough 2014-01-30,
  recovered 2026-02-18. No window worse than −1.72% in 22 years.
- `gold_christmas`: MaxDD −2.50%, peak 2011-12-23 → trough
  2011-12-28, recovered 2018-12-27.

## 6. Risks and limits

- Half the thesis fails on Yahoo data (Eid, Diwali flat-to-negative);
  the headline underperforms the claim by ~60%.
- The 2.3%/0.71 figures are secondary (QuantSeeker recap) — the
  article's own tables are image-only, so the comparison itself is
  soft. The window sensitivity suggests the summary figure may
  describe a wider window than the article's final strategy.
- Festival-date 1-day ambiguities (Eid 2022, Diwali 2015/2025) move
  single windows, not the aggregate.
- Only the Christmas/Lunar legs are defensible; the global mode
  should not be promoted.

## 7. How to run

```bash
python3 research/sandbox/sandbox_strategy_golddrift.py
```

Prints per-mode daily-series stats and per-window stats for the
article window and the full window. Data: `data/taa_prices.csv`.
Festival dates are literals in the file (see SOURCE).
