# Implementation Spec — Multi-Asset Skewness Trading

**File:** `strategy_skewtrade.py` (class `SkewTrade`)
**Source:** Radovan Vojtko & Marek Lievaj, Quantpedia, "Multi-Asset Skewness
Trading Strategy" (~2025). Explores the skewness effect beyond commodities:
assets with the LOWEST trailing skewness outperform assets with the HIGHEST
trailing skewness. Reported at 7.67% annual return when leveraged to 15%
volatility (Sharpe 0.49, yearly vol 15.57%).
**Replication status:** LABELED RECONSTRUCTION — the article's DIRECTION is
verified from the source text (long lowest-skewness / short highest-skewness;
the lottery-preference direction is REJECTED by the source). Construction
details (trailing window, sort breakpoints, universe, rebalance cadence,
vol-targeting mechanics) were NOT retrievable at build time (article page
fetch failed 2026-10-13) and are spec choices — do not attribute them to
Vojtko/Lievaj.
**Spec scope:** the single mode `skewtrade`.

## 1. Modes

| Mode | Construction |
|---|---|
| `skewtrade` | Monthly-rebalanced, dollar-neutral cross-sectional sort on trailing 60-trading-day daily-return skewness over an 8-ETF universe: long bottom tercile (lowest skew, equal-weighted, 100% gross), short top tercile (highest skew, equal-weighted, 100% gross); net zero. Unlevered (gross 200%). |

Per-mode parameters: `skew_window_days = 60`, `legs = "tercile"`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Sleeve |
|---|---|---|
| `us_equity` | SPY | US equities |
| `dm_equity` | EFA | developed-markets equities |
| `em_equity` | EEM | emerging-markets equities |
| `lt_bond` | TLT | long Treasuries |
| `it_bond` | IEF | intermediate Treasuries |
| `gold` | GLD | gold |
| `commod` | DBC | commodities |
| `usd` | UUP | US dollar |

The universe is our 8-liquid-ETF choice, not the article's (unknown to us).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 8 tickers from the runner's panel (Yahoo;
  standalone `main()` reads `data/taa_prices.csv`).
- **Skewness:** sample skewness (`scipy.stats.skew`, `bias=False`) of the
  last `skew_window_days = 60` daily returns through the signal date
  inclusive — causal, no lookahead. Assets with < 60 observations or zero
  variance → NaN and are excluded from the sort.
- **Sort:** per month-end, rank valid assets by skewness ascending; long the
  bottom `k = floor(n/3)` (2 of 8) at `+1/k` each; short the top `k` at
  `−1/k` each; others 0. Requires n ≥ 3.

## 4. Execution timing

**Convention A:** B[t] holds the month-end-t decision; the 1-day execution
lag is applied via `B.shift(1)` (as the library runner does). The strategy
is long/short per sleeve with fixed 200% gross; the article's 15%-vol
leveraging is noted but NOT replicated (our deviation 4).

## 5. Warmup

`min_history_months = 4` on the class (60 trading days ≈ 3 calendar months,
+1 month margin). Additionally, each month-end requires a full 60-day
window ending at the signal date (`len(hist) < 61` → skip the month).

## 6. Panel contract

**Runner default panel.** `run()` calls `self.strip_until_all_tickers_valid(S)`
(trim to the common valid period for all 8 tickers) before computing —
the runner's default panel contract. No `prepare_panel` override, no
self-loading.

## 7. Reference results (for validation, not for fitting)

Measured 2026-10-13, our spec, Yahoo universe, **2007-05-31 → 2026-10-13**
(docstring SOURCE block; written by `main()` to
`data/skewtrade_validation.csv`):

- `skewtrade`: **−0.48% CAGR / −0.03 Sharpe / −67.55% MaxDD** at 16.40% vol.

**Verdict (from docstring):** does NOT replicate the article — kept as a
documented negative. Leg attribution (100%-gross each): long low-skew leg
+6.58% / 0.52 / −33.34%; high-skew assets (the short leg's holdings, signed
long) +5.23% / 0.41 / −57.70% — i.e. the DIRECTION is correct (low-skew
beat high-skew by ~1.3pp), but the spread mean is far too weak to survive
16% vol drag at 200% gross. Sign-flipped (long high-skew) is worse:
−2.92% CAGR. The gap is most plausibly the unknown construction parameters
(window/breakpoints/universe) and our narrow 8-ETF cross-section vs the
authors' broader one.

## 8. Known deviations / ambiguity flags

1. Universe (8 liquid ETFs) is ours (article's unknown).
2. 60-trading-day skewness window is ours.
3. Tercile split with `floor(N/3)` names per leg (2 long / 2 short of 8) is
   ours.
4. Unlevered; the article scales to 15% vol (our gross exposure is fixed
   at 200%).
5. Monthly rebalance cadence is ours (article cadence unknown).

## 9. Pseudocode

```
INPUT: daily closes for SPY, EFA, EEM, TLT, IEF, GLD, DBC, UUP (runner panel)
for each month-end signal date t:
    hist = daily returns through t (inclusive)
    if len(hist) < 61: skip (no full 60d window)
    for each asset with >= 60 obs and nonzero variance:
        sk = sample_skewness(last 60 daily returns)
    drop NaN; if fewer than 3 assets: skip
    k = floor(n / 3)
    longs = k lowest-skew assets; shorts = k highest-skew assets
    B[t, longs] = +1/k; B[t, shorts] = -1/k
# Runner B.shift(1): positions effective next trading day; ffilled between month-ends.
```
