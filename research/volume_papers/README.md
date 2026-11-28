# Volume-Based Papers — Research Report

**Date:** 2026-10-12
**Trigger:** `strategy_volume.py` claims Lee & Swaminathan (2000) replication but uses 63-day price volatility as a "volume proxy" (explicit code comment: "High vol ~ high volume in practice"). This hunt finds the actual volume literature.

## Papers Found

### 1. Lee & Swaminathan (2000) — "Price Momentum and Trading Volume"
- **Journal of Finance** 55(5), 2017–2069. **Downloaded:** `lee-swaminathan-2000.pdf` (June 1998 working draft, 9 pp.)
- **Volume measure:** Average daily **turnover** = shares traded ÷ shares outstanding, in percent, over the formation period.
- **Design:** Sort stocks into deciles on past 3/6/9/12-month returns; 1-week lag between formation and holding; K = 3/6/9/12-month holding periods.
- **Key findings:**
  - Intermediate term: buying past **high-volume winners** + selling past **high-volume losers** beats pure price momentum by **2–7%/yr**.
  - Long term: buying **low-volume winners** + selling **high-volume losers** → continuation up to 3 years; buying high-volume winners + selling low-volume losers → **reversals in years 2–3**.
  - The long-short volume-conditioned strategy beats pure momentum by **4–8.5%/yr over each of the next 3 years**.
  - Robust to size, price, Fama-French 3-factor.
  - Interpretation: volume proxies for investor interest/glamour vs neglect; high volume = closer to top of expectation cycle.
- **Implementability:** Needs turnover → requires shares-outstanding data (not in our OHLCV cache). Raw volume z-scored cross-sectionally is a workable proxy.

### 2. Llorente, Michaely, Saar & Wang (2002) — "Dynamic Volume-Return Relation of Individual Stocks"
- **Review of Financial Studies** 15(4), 1005–1047. **Downloaded:** `llorente-michaely-saar-wang-2002-volume-return.pdf` (JSTOR scan; text extraction captured front matter only — full content behind scan).
- **Volume measure:** Detrended log turnover.
- **Key finding:** The volume-return relation is **conditional on information asymmetry** — high-volume stocks show return *continuation* when volume reflects informed/hedging trade, and *reversals* when it reflects speculative noise trade. Volume alone isn't a directional signal; it modulates the return autocorrelation.
- **Implementability:** Harder — needs a proxy for information asymmetry (e.g., analyst coverage, bid-ask spread). More of a refinement than a standalone strategy.

### 3. Gervais, Kaniel & Mingelgrin (2001) — "The High Volume Return Premium"
- **Journal of Finance** 56(3), 877–919. **Not downloaded** (SSRN paywalled, CiteSeerX blocked). Signal reconstructed from secondary sources.
- **Volume measure:** Abnormal trading volume — daily/weekly volume vs its own history (top percentiles).
- **Signal:** Stocks with **extremely high volume** over the past day/week **outperform over the next month**; extremely low volume stocks underperform. Attributed to the **visibility hypothesis** (attention shock → new buyers, sellers unchanged).
- **Implementability:** Simple — needs only volume history per stock. Very implementable.

### 4. HVRP Replication 2020–2024 (arXiv 2512.14134, Dec 2025)
- **Downloaded:** `hvrp-2020-2024.html` (full text).
- **Key finding:** The high-volume return premium **persists and strengthened ~22%** in 2020–2024 (event-day AAR 5.06% → 6.15%, n=26,604 events). Effect holds across market conditions; measurement choice (market-cap vs trading-value normalization) matters — nonlinearity confirmed.
- **Relevance:** The Gervais signal is not decayed; if anything it's stronger in modern markets.

### 5. Lo & Wang (2000) — "Trading Volume: Definitions, Data Analysis, and Implications"
- **RFS** 13, 257–300. **Not downloaded** — theory/survey paper, useful background on turnover definitions, not a directly implementable signal.

## Data Availability Assessment

| Need | Status |
|------|--------|
| Raw daily Volume | ✅ In OHLCV caches: `sp500_ohlcv.parquet`, `nasdaq100_ohlcv.parquet`, `dow30_ohlcv.parquet`, `sp600_ohlcv.parquet` — all 2015-01-02 → 2026-10-09, Volume populated |
| Turnover (vol ÷ shares out) | ❌ Shares outstanding **not** in cache. Would need FMP fundamentals or a shares-out cache build |
| Pre-2015 volume | ⚠️ Cache starts 2015 (OHLCV pull window). yfinance has longer history but isn't PIT-cached |
| ETF volume | ✅ Same caches cover major ETFs if in ticker list |

**Workaround for turnover:** cross-sectional z-score of log dollar-volume (price × volume) is highly correlated with turnover rank and needs no shares data. Lee & Swaminathan's sorts are cross-sectional deciles, so the z-score preserves the signal structure.

## Current `strategy_volume.py` — Confirmed Gaps

1. `_lee_swaminathan()` uses **63-day price volatility** as the volume input (code comment admits it) — not turnover, not volume.
2. Volume fetched via **live yfinance at runtime**, not from the PIT OHLCV cache → lookahead/reproducibility risk.
3. Falls back to **synthetic constant volume** (1e7) with only a print warning.
4. Uses **SPY volume as proxy for all tickers** in the L&S mode.
5. Modes `obv_ma`, `chaikin_mf`, `mfi_rev`, `vol_filter_overlay` are practitioner indicators, not paper replications — fine as-is if labeled honestly.

## Recommendations (for Maulin's build decision)

1. **Fix `_lee_swaminathan`** to use real volume from the OHLCV cache (z-scored log dollar-volume as turnover proxy). This is the paper-faithful fix.
2. **Add Gervais HVRP mode** — simplest volume signal in the literature (top-decile volume shock → long next month), validated as stronger in 2020–2024.
3. **Wire volume through `data/pull_ohlcv.py`** instead of runtime yfinance (PIT safety + reproducibility).
4. **Note the 2015 floor** — volume-based stock strategies can't extend pre-2015 without a cache rebuild or shares-out data for true turnover.
5. Llorente et al. is a refinement, not a standalone build — defer.

## Files in this directory
- `lee-swaminathan-2000.pdf` / `.txt` — working draft with abstract + methodology
- `llorente-michaely-saar-wang-2002-volume-return.pdf` — JSTOR scan
- `hvrp-2020-2024.html` — full replication paper (2020–2024 HVRP)
- `README.md` — this report
