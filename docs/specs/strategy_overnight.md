# Implementation Spec — Overnight / Intraday Leg Strategies

**File:** `strategy_overnight.py` (class `OvernightStrategy`)
**Sources (mixed):**
1. Yang & Zhang (2000), "Drift-Independent Volatility Estimation Based on
   High, Low, Open, and Close Prices," Journal of Business 73(3) —
   volatility estimator; implemented as `_yang_zhang_vol()`; cited
   efficiency up to ~14× classical close-to-close (the paper's claim,
   not re-proven).
2. Heston, Korajczyk & Sadka (2010), J. Finance 65(4) — intraday patterns;
   **background only** (not replicated).
3. Lou, Polk & Skouras (2019), J. Financial Economics 134(1) —
   overnight/intraday tug-of-war; background for the leg decomposition.
4. Haghani, Ragulin & Dewey (2024), J. Investment Management 22(2) —
   "Night Moves" overnight drift; basis for `haghani_overnight`
   (unlevered SPY overnight-only leg).
5. MDPI Risks (2026) 14, 84 — overnight vs daytime sector-ETF study;
   basis, with our own rule choices, for the sector modes.
**Replication status:** mixed — `haghani_overnight` is a direct leg
implementation; the overnight-momentum/sector modes are labeled
adaptations inspired by the literature, not replications. Modes
`tugofwar_fade` and `spy_intraday_only` were **omitted 2026-10-09**
after an evidence screen and are not in the registry.
**Spec scope:** `MODE_PARAMS` (aliased as `MODE_REGISTRY`) and its six
retained modes.

## 1. Modes

| Mode | Rule | Leg earned |
|---|---|---|
| `yz_volmanaged` | Yang-Zhang vol-managed SPY/BIL: target 20% vol, cap 2× leverage, monthly | close-to-close |
| `overnight_momentum` | Sectors ranked by 21d compounded overnight return; top-3 equal-weight; **daily** rebalance | overnight |
| `haghani_overnight` | SPY overnight-only long (buy close, sell open) | overnight |
| `sector_overnight` | All 11 sector ETFs equal-weight (only sectors trading that day) | overnight |
| `sector_overnight_top` | Top-3 sectors by 63d compounded overnight momentum, monthly | overnight |
| `sector_overnight_ls` | Long top-3 / short bottom-3 by 63d overnight momentum, monthly | overnight |
| `overnight_momentum_ext` | Same rule as `overnight_momentum`, extended-vintage OHLC panel | overnight |
| `haghani_overnight_ext` | Same rule as `haghani_overnight`, extended-vintage OHLC panel | overnight |
| `sector_overnight_ls_ext` | Same rule as `sector_overnight_ls`, extended-vintage OHLC panel | overnight |

**Batch E2 `_ext` modes (Nov 25, 2026; low-drawdown audit §2):** the
three `_ext` modes are the same rules on the separate extended-vintage
OHLC panel `data/overnight_ohlc_ext.parquet` (builder
`data/pull_overnight_ohlc_ext.py`, 1993-01-29→2026-11-24, 8514 rows).
Per-mode panel file lives in `MODE_PARAMS`; `_load_ohlc_panel` caches
per filename; `run_daily_direct` dispatches via the explicit `_EXT_RULE`
map (the `_ext` modes share their base mode's rule exactly — only the
panel vintage differs). Inception dates verified from the parquet FILE
BYTES: SPY 1993-01-29; 9 sector ETFs 1998-12-22; XLC 2018-06-19; XLRE
2015-10-08; BIL 2007-05-30. The ext panel's 2005-01-03→2026-11-18
slice is VERBATIM from `data/overnight_ohlc.parquet` (max abs diff 0.0);
the original parquet is byte-identical. Runner-verified (FILE_FILTER
trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted), daily leg,
overnight only: `overnight_momentum_ext` 1998-12-23→2026-11-24,
16.03%/1.54/MaxDD-d −27.94% (MaxDD-m −22.54%);
`haghani_overnight_ext` 1993-01-29→2026-11-24, 10.18%/0.96/MaxDD-d
−32.79% (MaxDD-m −32.79%); `sector_overnight_ls_ext` 1998-12-22→
2026-11-24, 11.81%/1.33/MaxDD-d −18.34% (MaxDD-m −17.01%). Overlap vs
originals: +0.00pp CAGR on all three — EXACT reproduction to the digit
(CAGR and both MaxDDs identical).

### Per-mode parameter table

| Parameter | Value |
|---|---|
| `YZ_WINDOW` | 21 trading days (Yang-Zhang estimation window) |
| `MOM_WINDOW` | 63 trading days (monthly overnight-momentum lookback) |
| `TOP_N` | 3 (sectors held in top / long-short modes) |
| `ANN` | 252 (annualization) |
| vol target / cap (`yz_volmanaged`) | 20% target, 2.0 cap |
| `overnight_momentum` lookback | 21 trading days, rebalanced daily |

**Sector universe (11 Select Sector SPDRs, declared order):**
`XLK, XLF, XLE, XLV, XLY, XLP, XLI, XLB, XLU, XLRE, XLC`
(XLRE 2015 and XLC 2018 enter only when their data exists — never
backfilled, per assumption A5.)

## 2. Universe (exact tickers and roles)

| Mode | `MODE_PARAMS[mode]["tickers"]` |
|---|---|
| `yz_volmanaged` | `["SPY", "BIL"]` |
| `overnight_momentum` | the 11 sector ETFs |
| `haghani_overnight` | `["SPY"]` |
| `sector_overnight` | the 11 sector ETFs |
| `sector_overnight_top` | the 11 sector ETFs |
| `sector_overnight_ls` | the 11 sector ETFs |

No per-algorithm role dict beyond these ticker lists (the class stores
`self.tickers` from MODE_PARAMS; roles are positional: cash leg = BIL
only in `yz_volmanaged`).

## 3. Data inputs and point-in-time timing

- **OHLCV:** the frozen cached panel `data/overnight_ohlc.parquet`
  (builder `data/pull_overnight_ohlc.py`, registered in
  `data/ensure_cache.py`; (ticker, field) MultiIndex, Open/High/Low/
  Close/Volume, adjusted, 2005-01-01+; loaded once per process via
  `_load_ohlc_panel()`). Nov 2026: the file previously self-fetched per
  ticker via `yf.download` at run time, which bypassed `TAA_OFFLINE=1`
  (yfinance via curl_cffi/libcurl) and moved the End date 11-13 → 11-17
  between runs — the frozen-vintage claim did not hold for these modes.
  The panel file is tracked in git (sgtrend precedent) so the vintage is
  pinned. A ticker absent from the panel falls back, with a printed
  warning, to a flat-OHLC frame built from Close (overnight legs = 0) —
  **results from that fallback are meaningless** (assumption A7); a
  missing panel under `TAA_OFFLINE=1` raises `FileNotFoundError` naming
  the builder instead of pulling live data. Under the runner, `S` (the
  Close frame) is passed as `prices_daily` and serves the fallback path.
- **Leg decomposition (exact):**
  - overnight leg t = Open_t / Close_{t−1} (position decided at
    Close_{t−1})
  - intraday leg t = Close_t / Open_t
  - close-to-close leg = (1+overnight)(1+intraday) − 1, on the adjusted
    series (assumption A2: identity holds on the adjusted series used).
- **Cash convention (A3):** cash earns 0%; a zero weight is cash; no BIL
  leg is manufactured outside `yz_volmanaged`. Pre-inception BIL weight
  (before 2007) also earns 0%; samples are not truncated to BIL inception.

## 4. Signal computation (per mode)

- **`yz_volmanaged` (monthly):** at each month-end, compute Yang-Zhang
  vol of SPY over the trailing 21 days:
  `σ²_YZ = var(overnight) + k·var(open-to-close) + (1−k)·mean(Rogers-Satchell)`,
  `k = 0.34 / (1.34 + (n+1)/(n−1))`, n = 21, annualized ×√252.
  Leverage = 0.20/σ, clipped to [0, 2]; Bm[SPY] = lev, Bm[BIL] =
  max(0, 1−lev). (Moreira-Muir scaling rule with YZ vol instead of RV.)
- **`overnight_momentum` (daily):** 21d compounded overnight return
  `(1+on).rolling(21).prod() − 1`; rank across sectors ascending=False;
  weight 1/3 where rank ≤ 3, else 0; zero where fewer than 2·TOP_N
  sectors have non-NaN momentum. Signal formed at Close_t; **B is
  decision-aligned (no internal shift)** — the runner's B.shift(1)
  lets it earn the overnight leg into Open_{t+1}. (An extra shift would
  skip the first overnight leg after every daily signal — fixed
  2026-10-13.)
- **`sector_overnight_top` / `sector_overnight_ls` (monthly):** 63d
  compounded overnight return; at each month-end rank; require ≥ 2·TOP_N
  ranked sectors. Top: 1/3 to top-3. L/S: +1/3 to top-3, −1/3 to
  bottom-3 (dollar-neutral on the equity legs; borrow/shorting costs NOT
  modeled — gross is an upper bound, A4).
- **`sector_overnight` (daily):** equal weight over sectors actually
  trading that day (`Close.notna()`), so XLRE/XLC enter at inception.
- **`haghani_overnight` (daily):** 100% SPY weight every day; earns the
  overnight leg only (buy close, sell open).

## 5. Portfolio construction

- Overnight modes earn the leg-specific return: X stores leg gross
  returns (1 + leg simple return); B[t] is aligned to the leg it earns.
- L/S mode is long/short on the equity legs with no modeled financing.
- Track record trimmed to dates where the first ticker's panel has
  prices; leading no-position stretch trimmed.

## 6. Rebalance schedule and execution timing

- `overnight_momentum`, `haghani_overnight`, `sector_overnight`:
  **daily**. `yz_volmanaged`, `sector_overnight_top`,
  `sector_overnight_ls`: **monthly** (month-end signals, assumption A6).
- Decision-aligned (Convention A) throughout; the runner applies
  B.shift(1).

## 7. Warmup

- No `min_history_months` set. Effective warmups: 21d (YZ window,
  overnight_momentum), 63d (sector momentum modes); the 63d modes skip
  month-ends with fewer than 2·TOP_N ranked sectors.

## 8. Panel contract

- **No `prepare_panel` override.** Relies on the runner's default panel
  for the Close frame S (DATA_SOURCES yahoo: BIL + SPY + 11 sectors;
  parquet: `overnight_ohlc.parquet`).
- OHLCV comes from the **cached panel** `data/overnight_ohlc.parquet`
  via `ensure_cache` (Nov 2026; no live yfinance at run time), so the
  runner's panel supplies only the fallback Close series. The
  trim-to-common-valid contract applies to the S frame, not to the OHLCV
  the file loads.
- Under the runner, ensure the cached panel is present (it is tracked in
  git); a missing panel under `TAA_OFFLINE=1` fails loudly naming the
  builder. If a ticker is absent from the panel, the flat-OHLC fallback
  triggers and results are meaningless (warn loudly).

## 9. Reference results (for validation, not for fitting)

**Retained modes' own results: NOT recorded in the docstring** —
re-run (`python3 strategy_overnight.py`) before quoting. Full-library
numbers live in `data/final_summary_report.csv`.

**Source's figures (not ours):** Haghani et al. index-level: SPY
overnight $1 → $17.17 over ~30y vs intraday $1 → $1.21 (roughly
9–10%/yr unlevered overnight). Compare `haghani_overnight` against
that, NOT the 38%/yr stock-level long-short figure.

**Omitted modes (2026-10-09 curation, for context only):**
`tugofwar_fade`: −3.98% CAGR / −71.47% MaxDD gross (2005–2026 local run);
`spy_intraday_only`: 2.40% CAGR / −46.67% MaxDD. Omitted, not retained.

## 10. Known deviations / ambiguity flags

1. All rule parameters (21d/63d lookbacks, top-3, 20% vol target) are
   OUR choices; HKS (2010) is background only; no shorting/borrow costs
   modeled — `sector_overnight_ls` gross figures are upper bounds.
2. The two omitted modes are absent from MODE_PARAMS — do not
   re-implement them as current modes.
3. Flat-Close OHLC fallback (A7) silently zeroes overnight legs if a
   ticker is absent from the cached panel; a missing panel under
   `TAA_OFFLINE=1` fails loudly instead of pulling live data. Check for
   the fallback warning before trusting output.
4. Dividends/splits sit inside the adjusted price path; the
   overnight/intraday split of a dividend is approximate (A1).

## 11. Pseudocode

```
INPUT: OHLCV panels (cached panel data/overnight_ohlc.parquet, adjusted) for the mode's tickers
for each ticker: on_t = Open_t/Close_{t-1} - 1 ; intra_t = Close_t/Open_t - 1
yz_volmanaged (monthly):
    sigma_YZ = sqrt(var(on_21d) + k*var(log(Close/Open)_21d) + (1-k)*mean(RS_21d)) * sqrt(252)
    lev = clip(0.20/sigma_YZ, 0, 2);  B[SPY] = lev; B[BIL] = max(0, 1-lev)
overnight_momentum (daily):
    mom21 = prod(1+on over 21d) - 1; rank across sectors; w = 1/3 where rank<=3 (need >=6 ranked)
haghani_overnight: w = 100% SPY daily
sector_overnight: w = 1/(# trading sectors) to each sector trading that day
sector_overnight_top (monthly): mom63; top-3 get 1/3
sector_overnight_ls (monthly): mom63; top-3 +1/3, bottom-3 -1/3
# B decision-aligned; earns the overnight leg (close-to-close for yz_volmanaged)
```
