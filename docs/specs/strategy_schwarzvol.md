# Implementation Spec — Schwarz (2025) Vol-Managed Equity Factors

**File:** `strategy_schwarzvol.py` (class `IntlVol2`)
**Source:** Patrick Schwarz (2025), "On the Performance of Volatility-Managed
Equity Factors — International and Further Evidence" (Journal of Empirical
Finance 80, 101560). SSRN 3951115 (Dec 2022 version, 8 pages + appendices).
PDF: `docs/literature/schwarz_volmanaged_international_2025.pdf`.
**Replication status:** LABELED RECONSTRUCTION of the paper's core test
design on US factor data. The paper covers 45 international markets
(1982–2021); we implement on US factors from Kenneth French's daily library
(1963–2026). The international breadth and the stock-level spread estimation
are NOT replicated — labeled as such.
**Promoted 2026-10-18** at Maulin's explicit direction (full §4.2 promotion
checklist followed). Sandbox originals stay in `research/sandbox/`
(`sandbox_strategy_intlvol2.py` promoted; `sandbox_strategy_intlvol.py`
v1 abstract-based build stays untouched).
**Spec scope:** the `IntlVol2` implementation and its 5 modes.

## 1. Modes

`INTLVOL2_MODE_REGISTRY` (aliased as `MODE_REGISTRY`). Each mode is its own
row everywhere (mode-row rule); do not collapse.

| Mode | `kind` | `vol_type` | `window` | Rule |
|---|---|---|---|---|
| `intvol2_managed` | managed | total | 1 | Headline: inverse-variance scaling from 1-month realized variance |
| `intvol2_downside` | managed | downside | 1 | Inverse-vol scaling from 1-month downside semi-variance |
| `intvol2_managed_6m` | managed | total | 6 | 6-month vol window — the paper's cost mitigation that works (§4.3) |
| `intvol2_downside_6m` | managed | downside | 6 | 6-month downside-vol window |
| `intvol2_unmanaged` | plain | total | 1 | Benchmark: equal-weight buy-and-hold of the 6 factors, no costs |

Only the vol estimator (`vol_type` × `window`) and the plain/managed flag
differ; the rest of the pipeline is identical across modes.

## 2. Universe (exact factors and roles)

No tradable tickers — the "assets" are six Fama-French factors, held
long-only in an equal-weight composite. The registry's `"tickers"` dict is
`{"universe": "french_daily"}` (a data-set pointer, not a Yahoo symbol;
declare-then-use exempt via `SELF_LOADING = True`).

| Factor | Role | Source column |
|---|---|---|
| MKT | long-only leg | `Mkt-RF` from `french_ff5_daily.parquet` |
| SMB | long-only leg | `SMB` from `french_ff5_daily.parquet` |
| HML | long-only leg | `HML` from `french_ff5_daily.parquet` |
| RMW | long-only leg | `RMW` from `french_ff5_daily.parquet` |
| CMA | long-only leg | `CMA` from `french_ff5_daily.parquet` |
| WML | long-only leg | `Mom` from `french_mom_daily.parquet` |

There are no short legs and no cash buffer: composite weight is always
100% across the six factors (equal-weight mean, `skipna`).

## 3. Data inputs and point-in-time timing

- `data/french_ff5_daily.parquet` — columns `[Mkt-RF, SMB, HML, RMW, CMA, RF]`,
  DECIMAL daily returns (French publishes percent; the builder divides by
  100), DatetimeIndex named `"Date"`, datetime64[ns], sorted, 1963-07-01 →
  latest. Missing-data sentinels (-99.99/-999) → NaN at build time.
- `data/french_mom_daily.parquet` — column `[Mom]`, same format,
  1926-11-03 → latest.
- Builder: `data/pull_french_factors_daily.py` (both files), registered in
  `data/ensure_cache.py`; the strategy calls `ensure_cache(...)` at load.
  `DATA_SOURCES` declares them under `parquet` with empty yahoo/fmp/fred
  lists; `SELF_LOADING = True` — `run()` ignores the runner's price panel
  entirely (declare-then-use exempt).
- **Point-in-time:** weights for month-end `t` use ONLY daily returns from
  strictly earlier months (prior `window` full months; see §4). No future
  information enters the signals. The `c*` normalization (see §5) is
  full-sample look-ahead but Sharpe-invariant (paper footnote 9) — it
  changes leverage, not the information set.
- Monthly factor returns are the product of (1 + daily) over each calendar
  month (`resample("ME")`); French daily data has no weekend/holiday rows,
  so the value at each month label equals the last-trading-day value.
  Labels are calendar month-ends; the values are last-trading-day values.

## 4. Signal computation (per month-end t, per factor)

Let `monthly_idx` be the month-end labels of the daily panel and
`r` the factor's daily return series (decimal).

1. **Estimation window.** For month-end `me = monthly_idx[i]`, use daily
   returns in `(monthly_idx[i-window-1], monthly_idx[i-1]]` — i.e. the
   prior `window` full calendar months (`window=1` → the single prior
   month; `window=6` → the prior six months). If `i < window+1`, skip
   (no weight for this month).
2. **Total (`vol_type="total"`).** Require ≥ 15 valid daily returns in the
   window (paper minimum). `RV² = 21 × mean(daily_r²)` over the window
   (paper Eq 2, Cederburg et al. 2020). Raw weight `w = 1 / RV²`
   (inverse-VARIANCE, paper Eq 1).
3. **Downside (`vol_type="downside"`).** Take only negative daily returns
   in the window; require ≥ 3 negative observations. `dRV =
   sqrt(mean(r² | r < 0))` (paper Eq 3, Wang & Yan 2021). Raw weight
   `w = 1 / dRV` (inverse-VOL, per paper footnote 11 — asymmetric by
   design: downside strategies scale by volatility, total strategies by
   variance).
4. Skip the month for the factor if the window is empty / below minimum
   obs / the estimator is non-positive or NaN (leave weight NaN; the
   composite mean uses `skipna`).

## 5. Portfolio construction and costs

1. **Raw managed monthly return** per factor: `r_managed_raw = w × r_month`,
   where `r_month` is the factor's monthly return and `w` the weight from
   §4 for that month-end.
2. **`c*` normalization (paper §3.1).** Per factor:
   `c* = sqrt(var(unmanaged monthly) / var(raw managed monthly))`;
   `w_scaled = c* × w`; `r_managed = w_scaled × r_month`. This matches the
   full-sample variance of the managed factor to its unmanaged twin
   (Sharpe-invariant, look-ahead — disclosed, per paper fn 9).
3. **Turnover and costs.** Turnover ≈ absolute weight change
   `|w_scaled_t − w_scaled_{t−1}|` (factor-level proxy; the paper uses
   stock-level turnover). `cost_t = turnover_t × spread_bp / 1e4`,
   `spread_bp = 10` default (one-way effective spread in bp).
   Net factor return: `r_net = r_managed − cost`.
4. **Composite.** Equal-weight mean of the six factors' net monthly
   returns (`skipna`, then `dropna`). Because WML (Mom) starts 1926-11-03
   while FF5 starts 1963-07-01, the composite before 1963 is WML-only;
   from 1963 it is the full 6-factor mean. Equity = cumprod(1 + composite).
5. **`intvol2_unmanaged` mode.** Equal-weight composite of the raw monthly
   factor returns, no weights, no costs (benchmark).
6. **Runner interface.** `IntlVol2.run()` returns an `AlgoResult`:
   `X` = 1 + net composite (single synthetic column `"SCHWARZVOL"`,
   price relatives), `B` = constant 1.0 in the same column (the strategy
   is always fully invested in its factor composite). The runner's
   `(B.shift(1) * (X - 1)).sum(axis=1)` then reproduces the validated
   composite return series exactly, minus the mechanical one-row shift
   (first composite month dropped) that applies to every strategy.

## 6. Worked example (intvol2_managed, WML)

- Daily WML returns for September 2008 feed `RV² = 21 × mean(r²)` →
  `w_raw = 1/RV²` at 2008-09-30; `c*` (full-sample) scales it;
  the October-2008 WML monthly return is multiplied by the scaled weight;
  cost = |w_Oct − w_Sep| × 10bp is subtracted. When September vol is
  high, the weight is small, so October's crash hurts less than the
  unmanaged factor.

## 7. Warmup, validity, and start of track record

- Weights begin at `monthly_idx[window+1]`: for `window=1` the composite
  starts 1927-01-31 (WML-only until 1963); for `window=6` it starts
  1927-06-30. Months skipped by the minimum-obs rules contribute via
  `skipna` (they do not zero-fill).
- `IntlVol2.__init__` sets `min_history_days=365*2`, but the strategy is
  self-loading and the runner hands it an SPY placeholder panel; the
  effective warmup is the §4 window logic above.

## 8. Rebalance schedule and execution timing

- Monthly, at month-end. The weight computed from months `t−window…t−1`
  multiplies month `t`'s factor return — i.e. the position for month `t`
  is known at the close of month `t−1` (no execution lag modeled beyond
  the 10bp cost).
- The plotting/data-availability rule is respected: no weights are emitted
  for months without sufficient daily history (min-obs guards), and the
  composite drops leading NaNs rather than zero-filling.

## 9. Panel contract

`SELF_LOADING` — the runner's price panel is ignored. The strategy loads
the two French daily parquet caches itself via `ensure_cache` at run time
(called from `_load_daily_factors()`, invoked by `run_backtest()` during
`run()`) and uses the FULL untrimmed panels: the §4 warmup needs the daily
history preceding the first composite month, so any runner-side pre-trim
would destroy the estimation window. There is no runner-provided panel
trimming in this strategy's path (compute uses the strategy's own loaders,
not `Algo.prepare_panel`).

## 10. Reference results (for validation, not for fitting)

Run: `python3 run_all_strategies.py --strategy strategy_schwarzvol`
(all 10bp one-way costs unless noted; equal-weight composite).

Per-factor Sharpe, gross (unmanaged | managed-total | managed-downside):
MKT 0.37 | 0.48 | 0.54; SMB 0.13 | 0.11 | 0.20; HML 0.29 | 0.37 | 0.54;
RMW 0.32 | 0.56 | 0.62; CMA 0.34 | 0.33 | 0.45; WML 0.46 | 0.90 | 0.80.
Downside beats total for ALL factors EXCEPT WML — exactly the paper's
stated exception. Momentum is the star (0.46 → 0.90).

Composite, net of 10bp costs:
- `intvol2_managed`: 7.44% CAGR / 0.77 Sharpe / −26.33% MaxDD
  (5.06x turnover, 0.51% annual cost)
- `intvol2_downside`: 6.71% / 0.74 / −44.18%
  (3.82x turnover, 0.38% annual cost)
- `intvol2_managed_6m`: 7.38% / 0.81 / −23.53%
  (1.26x turnover, 0.13% annual cost — turnover cut 4x vs 1m)

Cost sensitivity (`intvol2_managed` Sharpe): 0bp → 0.85, 5bp → ~0.81
(verified 0.813 by direct code run 2026-10-18; not listed in the docstring's
validation block), 10bp → 0.77, 20bp → 0.69, 50bp → 0.45. Costs erode the benefits
significantly — the paper's headline conclusion (our simplified factor-
level cost model is below the paper's 4.8%–13.1% stock-level range;
direction confirms).

## 11. Known deviations from the paper / assumptions

- **D1 — Universe:** US factors (1963–2026) instead of the paper's 45
  international markets (1982–2021). International breadth and stock-level
  spread estimation are NOT replicated (labeled).
- **D2 — Costs:** paper estimates stock-level effective spreads for every
  stock (Corwin-Schultz HL, Abdi-Ranaldo CHL, Fong VoV, aggregated). We
  model `cost = turnover × spread_bp/1e4` at the factor level. Our
  annualized costs (0.51% at 10bp) are well below the paper's 4.8%–13.1%
  because we do not model stock-level turnover. The erosion *direction*
  (Sharpe 0.85 → 0.45 at 50bp) matches the paper.
- **D3 — Leverage cap:** the paper tests a 150% leverage cap as a cost
  mitigation; we implement the 6-month vol window instead (the only
  mitigation that works per paper §4.3) and no explicit cap.
- **D4 — Composite before 1963:** WML-only (Mom starts 1926; FF5 starts
  1963) via `skipna` equal-weight mean — a data-availability artifact,
  documented, not zero-filled.
- **D5 — `c*` look-ahead:** full-sample variance matching (paper §3.1,
  fn 9). Sharpe-invariant; leverage only.

## 12. Pseudocode

```
daily = load French daily factors (decimal returns, index "Date")
monthly_rets[f] = prod(1 + daily[f]) - 1 per calendar month
monthly_idx = month-end labels of daily panel
for each factor f:
    for i, me in enumerate(monthly_idx):
        if i < window + 1: continue
        r_win = daily[f] in (monthly_idx[i-window-1], monthly_idx[i-1]]
        if len(r_win) < 15: continue
        if vol_type == "total":   w = 1 / (21 * mean(r_win^2))
        else:                     # downside
            r_neg = r_win[r_win < 0]
            if len(r_neg) < 3: continue
            w = 1 / sqrt(mean(r_neg^2))
        weights[me, f] = w
    c_star = sqrt(var(monthly_rets[f]) / var(weights[f] * monthly_rets[f]))
    w_scaled = weights[f] * c_star
    r_managed = w_scaled * monthly_rets[f]
    cost = abs(diff(w_scaled)) * spread_bp / 1e4
    net[f] = r_managed - cost
composite = mean(net, axis=1, skipna=True).dropna()
equity = cumprod(1 + composite)
```

## 13. Conventions checklist

- Modes never collapsed: 5 mode keys, each its own row.
- Ticker roles per-algorithm: `"tickers": {"universe": "french_daily"}` in
  every `MODE_REGISTRY` entry; no bare literals, no global blocklists.
- No `pd.merge_asof` in this file (no merge-asof joins to normalize).
- Plots on by default (runner handles).
- `from_registry` copies the config dict (`.copy()`).
