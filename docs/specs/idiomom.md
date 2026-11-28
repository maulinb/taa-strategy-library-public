# Algorithm Strat: Residual (Idiosyncratic) Momentum — Blitz, Huij & Martens (2011) (idiomom)

Source: David Blitz, Joop Huij & Martin Martens, "Residual Momentum", Journal of Empirical Finance 18(3), 2011. CAPM/market-only residual variant cf. Chaves (2012) idiosyncratic momentum.
Literature: paper-map row `data/paper_algorithm_map.csv` line 982 (search "idiomom").
Build: `research/sandbox/strategy_idiomom.py` (sandbox-only; QUARANTINED, not promoted).
Status: SANDBOX, 2026-11-14. **VERIFIED RULES** — 36-month per-stock factor regression, residual signal, 1-month skip. Promotion is Maulin's call; the Nov 2026 #42 verdict is that the 1.43pp drift vs the Oct 15 baseline predates the month-end change and is data vintage (see Validation) — the gate can only close by re-baselining on a frozen snapshot (§5.5) + review.

## Data

- `data/sp500_prices.parquet` via `ensure_cache` (PIT S&P 500 daily closes, 1995+), resampled to month-end closes (last trading day).
- `data/french_ff5_monthly.parquet` via `ensure_cache` (Mkt-RF/SMB/HML/RF, 1963-07 → 2026-08, month-start stamps; aligned to month-end periods by `PeriodIndex(freq="M")`). Only the FF3 columns (Mkt-RF, SMB, HML) plus RF are used.
- PIT membership from `data/membership/sp500.csv`.
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored (`run()` loads the two caches itself; its only discovered "ticker" was the FF "RF" column, which is Regions Financial on Yahoo, so the runner gives it a SPY placeholder panel). Missing/empty cache fails loudly via `ensure_cache` (never silently degrades).
- Coverage caveat: the price panel holds ~503 tickers (survivors + current members); delisted historical constituents without price history cannot be picked, which flatters all stock-picker modes (documented data-coverage gap).

## Signals (monthly, month-end formation)

- For each stock and each formation month t, run a 36-month time-series OLS of monthly excess returns on the factors (FF3: Mkt-RF, SMB, HML; or CAPM: Mkt-RF only), over the estimation window ending at t-2 (EST_WIN = 36, SKIP = 1 — both estimation and formation windows end at t-2, dodging short-term reversal; signal uses data only through t-2, no lookahead). Per-stock OLS via stacked normal equations (NaN-aware); singular systems fall back to per-stock lstsq. Requires >= 24 valid months in the estimation window (MIN_EST).
- Formation residuals: residuals (alphas NOT subtracted — Kakushadze §3.7) over the 12 formation months ending at t-2 (FORM_WIN = 12). Requires >= 8 valid formation months (MIN_FORM).
- Signal = risk-adjusted residual return: mean / std of the 12 formation-month residuals (not raw cumulative residual).
- Rank eligible PIT members by the signal descending (highest first). Eligibility: PIT member at t with a computable signal.
- The Oct 2026 month-end conversion is a value/label no-op for this file: month-end closes were already reindexed to last-trading-day labels by period before the change, and the FF factors align by Period — pre/post code are bit-identical on the same data on all 5 modes (verified Nov 2026, #42). The other two commits since the baseline (63a70cd SELF_LOADING flag, 5fa559b DATA_SOURCES) are result-neutral by construction.
- Regression verified: vectorized per-stock OLS matches a manual lstsq recomputation exactly (AAPL, 2020-01-31).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `idiomom_top10_ff3` | Residual momentum (FF3), long top decile (~50 stocks), monthly rebalance | factors = ff3, n_long = decile, longshort = False |
| `idiomom_top30_ff3` | Residual momentum (FF3), long top 30, monthly rebalance (concentrated long-only) | factors = ff3, n_long = 30, longshort = False |
| `idiomom_top10_capm` | Idiosyncratic momentum (CAPM/market-only residual), long top decile, monthly rebalance | factors = capm, n_long = decile, longshort = False |
| `idiomom_top30_capm` | Idiosyncratic momentum (CAPM), long top 30, monthly rebalance | factors = capm, n_long = 30, longshort = False |
| `idiomom_longshort_ff3` | Residual momentum long/short (FF3): top decile long / bottom decile short, dollar-neutral — the paper's headline construction | factors = ff3, n_long = decile, longshort = True (legs +0.5 / -0.5) |

Each mode carries its own `"tickers"` dict (cash role: none — long-only with uninvested weight in 0, or dollar-neutral long/short); logic reads config, never literals.

## Portfolio construction

- Monthly rebalance at month-end closes; equal-weight within each leg; no leverage beyond the 50/50 long-short in `idiomom_longshort_ff3`.
- Gross of transaction costs.
- First position 1998-03-31 (after the 36-month estimation + 12-month formation warmup); last close 2026-10-09. `compute_valid_start_date` binds on EST_WIN + SKIP + 1 months of monthly returns.

## Validation (runner path, 1998-03-31 → 2026-10-09, re-measured Oct 15 2026 after the #102 fix, confirmed Nov 2026)

| Mode | Ours CAGR / Sharpe / MaxDD | Oct 15 baseline | Δ vs baseline |
|---|---|---|---|
| `idiomom_top10_ff3` | 14.32% / 0.69 / -53.02% | 13.17% / 0.622 / -51.63% | +1.15pp — vintage, gate NOT closed |
| `idiomom_top30_ff3` | 14.59% / 0.71 / -50.35% | 13.71% / 0.666 / -46.73% | +0.88pp — vintage, gate NOT closed |
| `idiomom_top10_capm` | 16.70% / 0.78 / -52.98% | 15.14% / 0.696 / -53.51% | +1.56pp — vintage, gate NOT closed |
| `idiomom_top30_capm` | 15.57% / 0.75 / -52.89% | 15.31% / 0.749 / -50.54% | +0.26pp — vintage, gate NOT closed |
| `idiomom_longshort_ff3` | 0.70% / 0.10 / -28.60% | 0.18% / 0.024 / -36.76% | +0.52pp — vintage, gate NOT closed |

Published (1926-2009 CRSP, long-short): residual momentum ~2x the Sharpe of total-return momentum, ~half the vol, lower crash drawdowns.

What validates (relative claims, re-measured Nov 2026): residual vol 7.16% vs total-momentum 13.64% (~half, as claimed), Sharpe 0.10 vs -0.18, MaxDD -28.60% vs -79.02% (same-universe 12-1 total-momentum long-short ablation: -2.47% / -0.18 / -79.02%). What does NOT validate: the ABSOLUTE premium is ~zero on this universe/window — the residual spread peaked 2000-09-29, never recovered (0.89x of peak in Oct 2026), positive in only 49% of rolling 12m windows. Cross-sectional momentum long-short is essentially dead money on S&P 500 PIT large-caps post-1998; the residual construction loses less, it does not win. Long-only legs are strong stock pickers (15-16.5% CAGR) but carry full market beta.

The drift vs the baseline is data vintage, not code: all three commits since the baseline are proven result-neutral (see Signals), the Oct 15 23:41 panel pull gives top10_ff3 14.19% vs the baseline's 13.17%, and the Oct 16 rerun on snapshot data gave 13.87% — the baseline's exact pull is not among the survivors. A double-lag simulation explains only part of the gap (top30_capm matches at 15.32% vs baseline 15.31%; the other modes do not), so no code mechanism reproduces the baseline.

Drawdowns (`longshort_ff3`, re-measured Nov 2026): Episode 1 (MaxDD) peak 2000-09-29 → trough 2020-11-10, -28.60%, NEVER recovered (0.89x of peak) — a 20-year grind, not a crash; the premium decayed to ~zero after 2000. (On the Oct 12 data vintage this read peak 2008-01-09, trough 2022-01-14, -27.45%, 0.96x — the early-2000s peak is vintage-sensitive; the grind is not.) Episode 2 peak 1999-01-28 → trough 1999-09-13, -10.15%, recovered 2000-02-15 (1999 growth melt-up). COVID-2020: from the Jan-2020 level the spread dipped at most -5.3% in 2020 — far shallower than the -14.02% measured on the Oct 12 vintage. Long-only modes' drawdowns mirror the market (GFC -47-54%, COVID -30-33% — full beta, no hedge).

## Flags owed

- The paper's RELATIVE claims replicate; the ABSOLUTE long-short premium does not exist on this universe/window. Do not present `longshort_ff3` as alpha — it is capital preservation vs total momentum.
- The early-2000s peak (and hence the MaxDD episode dates) is panel-vintage-sensitive; the grind and the 0.89x recovery ratio are the stable facts.
- The 49%-of-rolling-12m-windows figure was measured Oct 12 and has not been re-measured on the current panel.
- The total-momentum ablation is diagnostic-only (computed in `main()`, not a mode); its numbers (-2.47%/-0.18/-79.02%) were re-measured Nov 2026.
