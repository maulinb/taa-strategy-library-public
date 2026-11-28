# Implementation Spec — Volume + Price Strategies

**File:** `strategy_volume.py` (class `VolumeStrategy`)
**Source:** Lee & Swaminathan (2000), "Price Momentum and Trading Volume in
the Stock Market," Journal of Finance (SSRN abstract=92589); Chong et al.
(2011) (OBV); Chaikin Money Flow (textbook); Quong & Soudack MFI (textbook).
**Replication status:** labeled reconstruction for `ls_volmom`; standard
indicator-rule implementations for `obv_ma`, `chaikin_mf`, `mfi_rev`;
`vol_filter_overlay` is the file's own derivative construction.
**Spec scope:** all 5 registry modes of `VolumeStrategy`.

## 1. Modes

| Mode | Rule (at month-end T, on the panel) | Holding |
|---|---|---|
| `ls_volmom` | Rank SPY/QQQ/IWM/VEA by 12m total return; take the top 2 **in momentum order** with momentum > 0; each gets 1/2 (equal weight). If none qualify → BIL. | Up to 2 ETFs EW, else BIL |
| `obv_ma` | OBV (cumulative sign(daily return) × SPY volume) > its 20d MA → SPY, else BIL. | SPY or BIL |
| `chaikin_mf` | Simplified CMF(21) > 0 AND SPY > 21d SMA → SPY; CMF < −0.15 OR SPY < 21d SMA → BIL; else BIL. | SPY or BIL |
| `mfi_rev` | MFI(14) cross above 20 (with SPY > 200d SMA) → SPY; cross below 80 (or SPY < 200d SMA) → BIL; else hold rule (§4). | SPY or BIL |
| `vol_filter_overlay` | Takes the BASE strategy's daily weights (`strategy_adaptive`, `adapt_lookback` by default) and scales the SPY sleeve by a volume confirmation factor. | Scaled base weights |
| `vol_filter_overlay_ext` | Same as `vol_filter_overlay`, with base `adapt_lookback_ext` (TBILL cash) (§12). | Scaled base weights |

All five modes share the same execution convention (Convention A, §8).

## 2. Universe (exact tickers and roles)

Per-mode `tickers` (MODE_PARAMS; roles are per-algorithm):

| Mode | Tickers |
|---|---|
| `ls_volmom` | `SPY, QQQ, IWM, VEA, BIL` |
| `obv_ma` | `SPY, BIL` |
| `chaikin_mf` | `SPY, BIL` |
| `mfi_rev` | `SPY, BIL` |
| `vol_filter_overlay` | `SPY, BIL` (plus whatever the base strategy needs — see §7) |

`self.tickers` / `investable` / `all_assets` all equal the mode's ticker list.
Cash leg role: `BIL` in every mode.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo `auto_adjust=True` closes). Signals
  and returns are computed from these.
- **Volume (all modes except `ls_volmom`):** SPY daily volume fetched
  LIVE from yfinance inside `_get_volume_data` (`yf.download("SPY",
  start="2005-01-01", auto_adjust=True)`) at every run, then reindexed to
  the price panel with forward-fill. **The OHLCV for the indicator modes is
  self-loaded, not passed by the runner.**
- **If volume is unavailable:** `RuntimeError("[volume] no SPY volume data
  available")` — fail loudly; there is no synthetic-volume fallback
  (a constant-volume fallback was removed under QF-07).
- **Signal calendar:** actual last trading day of each calendar month
  (`groupby(index.to_period("M")).tail(1)`, the rows actually present in
  the panel — not calendar month-ends).

## 4. Signal computation (per month-end T)

### `ls_volmom` (Lee–Swaminathan reconstruction, deviations D1–D3)

Let `idx` be the positional index of T in the price panel; if `idx < 252`,
the month emits **100% BIL** (252-trading-day warmup).

- Momentum: `mom[a] = P_a(T) / P_a(T−252d) − 1` for each of SPY, QQQ, IWM, VEA.
- Volume proxy: `vol_proxy[a] = std(daily returns over [T−63d, T))`.
  **This is a PRICE-VOLATILITY proxy, not the paper's turnover sort (D1).**
- Selection: iterate assets in descending momentum order; take the first
  **two** with `mom > 0` (strict). Each gets weight 1/2. If none has
  positive momentum → 100% BIL.
- **CODE QUIRK:** the code computes `score = m × (1 + vol_proxy × 10)` and
  re-sorts the selected two by it, but assigns `w = 1.0/len(top)` —
  **equal weights either way, so the volume boost cannot change the
  portfolio** (it only orders two equally-weighted names). The
  "momentum × volume" selection effect exists only in the docstring, not
  in the weights. Also `vol_proxy` may be NaN (→ NaN score, unstable
  sort) when a price history is gappy.
- The docstring's "top 2 by (momentum rank + volume rank)" is
  inaccurate: the code is top-2 by momentum with positive-momentum
  gate, then equal-weighted.

### `obv_ma`

- `direction_d = sign(daily return of SPY on d)` (0 on flat days).
- `OBV = cumsum(direction × volume)` on the daily panel.
- `bullish(T) = OBV(T) > 20d MA of OBV at T` (strict).
- Month-end T: SPY 1.0 if bullish else BIL 1.0. NaN MA in warmup → the
  comparison is False → BIL.

### `chaikin_mf` (SIMPLIFIED — not canonical CMF)

- The code does **not** implement Chaikin Money Flow's
  `((close−low)−(high−close))/(high−low)` location value (the price panel
  has no high/low). It substitutes:
  `CMF_d = Σ_{21d}(sign(daily return) × volume) / Σ_{21d}(volume)`.
- `SMA21` = 21-day MA of SPY close.
- Month-end T: if `CMF(T)` is NaN → BIL. Else:
  - `CMF > 0 AND SPY(T) > SMA21(T)` → SPY 1.0.
  - `CMF < −0.15 OR SPY(T) < SMA21(T)` → BIL 1.0.
  - Else (e.g. CMF in [−0.15, 0] while above SMA) → BIL 1.0 (the
    "hold previous" branch is commented as simplified-to-BIL).
- Boundary values: `CMF == 0` and `CMF == −0.15` fall to BIL.

### `mfi_rev`

- Money flows: `pos_flow = Σ_{14d}(max(return,0) × volume)`,
  `neg_flow = Σ_{14d}(max(−return,0) × volume)`.
- `MFI = 100 − 100/(1 + pos_flow/(neg_flow + 1e−12))`.
- `SMA200` = 200-day MA of SPY close. The code reads `above_sma =
  spy > sma200` at the month-end — since the month-end is always in the
  SMA index, a NaN SMA yields a **False** comparison (not the `else True`
  fallback), so `above_sma(T)` is False during warmup and forces BIL.
- Month-end T: if `MFI(T)` NaN → BIL. First month-end (no previous MFI) →
  BIL. Otherwise, with `prev` = MFI at the previous month-end:
  - Cross-up: `prev ≤ 20 AND MFI > 20` **and** above 200d SMA → SPY 1.0.
  - Cross-down: `prev ≥ 80 AND MFI < 80`, **or** not above 200d SMA →
    BIL 1.0.
  - Else (no cross): SPY 1.0 if `MFI > 50 and above_sma`, else BIL 1.0
    (the "hold" default, which is a level rule, not true position
    persistence).
- Boundary values: exactly 20 / exactly 80 count as the cross side
  (`≤ 20`, `≥ 80` on the `prev` side).

### `vol_filter_overlay`

- Loads the base strategy: `importlib.import_module("strategy_adaptive")`,
  class `MODE_REGISTRY["adapt_lookback"]` (default), `from_registry`,
  `run_daily_direct(px)` where `px` is **this mode's panel
  (SPY/BIL only)**. The default base's universe is ["SPY", "BIL"], so
  the tickers line up and the base runs on the same panel; its own
  warmup (63d vol + 252d percentile + 252d momentum) applies.
- If the base import/run raises for any reason, the overlay raises
  `RuntimeError("[volume] base strategy ... failed")` — fail loudly;
  the old silent 100%-SPY substitute was removed under QF-07.
- **Quirk:** the docstring's example usage (`VolFilterOverlay(base_mode=
  "adapt_lookback")`) does not match the class signature
  (`VolumeStrategy(mode="vol_filter_overlay", base_mode=...)`) —
  cosmetic naming drift only.
- When the base does run, the volume filter is applied per daily row:
  `vol_ratio_d = SPY volume_d / 63d MA of volume_d`; scale factors:
  - `ratio > 1.5` → 1.0 (full weight) — docstring-accurate.
  - `1.0 < ratio ≤ 1.5` → **0.8** — **undocumented tier**; the docstring
    describes only 1.0x and 0.5x.
  - `ratio ≤ 1.0` → 0.5. NaN ratio → the `if` guard skips scaling
    entirely; base weights are retained (no scaling applied).
- The SPY weight is multiplied by the scale; the difference is added to
  BIL (`BIL += base_SPY − scaled_SPY`). Non-SPY/BIL columns of the base
  are passed through untouched (only SPY is scaled).

## 5. Portfolio construction

- Monthly target weights `B_m` on month-end dates; daily weights
  `_monthly_to_daily`: `B_m` reindexed onto `union(month-ends, px.index)`,
  forward-filled, then reindexed to `px.index`, `fillna(0)`.
- No explicit weight-sum assertion in this file (unlike volweightedmom).
  Rows always sum to 1.0 by construction (single 1.0 or two 0.5s or the
  scaled overlay rows, which preserve the base row sum).
- `vol_filter_overlay` operates on DAILY base weights directly (no
  monthly resampling).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule (code) |
|---|---|
| `ls_volmom` top-2 | Momentum order; strictly `mom > 0` required |
| `obv_ma` | Strict `OBV > MA20`; NaN → BIL |
| `chaikin_mf` | Strict `CMF > 0` to buy; `< −0.15` to sell; boundary → BIL |
| `mfi_rev` crosses | `prev ≤ 20 → > 20` buy; `prev ≥ 80 → < 80` sell; exact-20/80 on prev counts as cross |
| Overlay volume tiers | `> 1.5 → 1.0`; `> 1.0 → 0.8`; else `0.5`; NaN → no scaling (base weights retained) |

## 7. Warmup, validity, and start of track record

- `ls_volmom`: 252-trading-day warmup; earlier month-ends → 100% BIL.
- Indicator modes: warmup is implicit — OBV needs 20d of volume; CMF 21d;
  MFI 14d + one prior month-end + 200d SMA; while the SMA is NaN the
  comparison `SPY > NaN` is False, so `not above_sma` forces BIL —
  MFI effectively cannot go long before ~200 trading days); NaN comparisons → BIL.
- **No explicit valid-start trim in `run_daily_direct`:** leading BIL rows
  are part of the returned track record (the runner trims leading
  all-zero rows; these modes emit BIL weights, not zeros, during warmup).
- `PRICE_TYPE = "absolute"`.

## 8. Rebalance schedule and execution timing

- Monthly signals on actual last trading days; positions held constant
  between signals (forward-fill).
- **Convention A:** `run_daily_direct` returns decision-date weights
  (`B_d[t]` = weights decided at close t, NO internal shift); the
  runner's `B.shift(1)` applies the one-day execution lag. The class
  never shifts internally.
- **Quirk in `main()`:** the file's own `main()` computes stats as
  `(res.B * (res.X - 1))` with **no shift** — its printed figures are
  decision-day aligned (one day ahead of the runner's Convention A
  accounting). Do not compare `main()` numbers to runner numbers.
- `vol_filter_overlay` is daily (inherits the base strategy's calendar).

## 9. Panel contract

- **Runner default** — no `prepare_panel` override. The price panel comes
  from the runner (declared tickers only).
- **Self-loaded data (the exception):** SPY volume / OHLCV are downloaded
  live from yfinance inside the strategy at run time (`_get_volume_data`,
  called per run). In an offline run these modes raise RuntimeError
  instead of producing weights.
- `DATA_SOURCES` declares yahoo: BIL, IWM, QQQ, SPY, VEA.

## 10. Reference results (for validation, not for fitting)

From the docstring (measured 2026-10-12; execution timing was
standardized to Convention A (t+1) on 2026-10-12 — the figures below
**pre-date that fix**; re-run before quoting):

- `ls_volmom`: **11.18% / 0.64 / −30.86%** (window not stated in-file).
- The docstring flags these as "reported as-is; not a paper replication."

## 11. Known deviations from the source

1. **D1:** no turnover sort — 63d price volatility substitutes for the
   paper's turnover (undocumented proxy; comment in code: "High vol ~
   high volume in practice").
2. **D2:** 4-ETF universe instead of the CRSP stock universe.
3. **D3:** long-only top-2 instead of the paper's decile long-short spread.
4. CMF and MFI are simplified textbook readings (no high/low data;
   close-location value replaced by return sign; MFI "typical price"
   replaced by close).
5. The "verified replication / no deviations" claim previously in the
   file was false and has been removed.

## 12. Pseudocode

```
INPUT: daily adjusted closes P (mode tickers); SPY volume V (yfinance, live)
M = actual last trading day of each calendar month in P
ls_volmom:
    for T in M:
        if position(T) < 252 trading days: w = 100% BIL; continue
        mom[a] = P[a](T)/P[a](T-252d) - 1            # a in SPY/QQQ/IWM/VEA
        vprx[a] = std(daily rets, [T-63d, T))
        top2 = first two in desc(mom) with mom > 0
        w = 0.5 each if top2 else 100% BIL           # score computed but unused
obv_ma:      OBV = cumsum(sign(ret_SPY) * V); w = SPY iff OBV > MA20(OBV) else BIL
chaikin_mf:  CMF = sum21(sign(ret)*V)/sum21(V)
             w = SPY iff CMF > 0 and SPY > SMA21; BIL iff CMF < -0.15 or SPY < SMA21; else BIL
mfi_rev:     MFI(14) volume-weighted RSI; cross >20 (w/ 200d SMA gate) -> SPY;
             cross <80 or below SMA -> BIL; else level rule (MFI>50 & SMA -> SPY else BIL)
overlay:     B = base_strategy(SPY/BIL panel)   # base exceptions -> RuntimeError, no silent fallback
             scale = 1.0 if V/MA63(V) > 1.5 elif > 1.0: 0.8 else 0.5
             if ratio is NaN: no scaling (base weights retained)
             B[SPY] *= scale; B[BIL] += base_SPY - scaled_SPY
DAILY: ffill monthly targets to each trading day; runner applies t+1 execution lag
```

## 12. Low-drawdown `_ext` mode (Nov 25, 2026, batch D1)

Same overlay, same volume-confirmation scaling; the base mode is
`adapt_lookback_ext` (TBILL cash) instead of `adapt_lookback` (BIL
cash), so the scaled-down remainder also earns the DTB3-accrued
TBILL series (FRED DTB3, monthly rate accrued at the prior month-end
rate, spread geometrically over the month's trading days — the
`strategy_ivy.py` pattern; DTB3 in `data/fred_cache.csv` covers
1954-01-04→2026-11-06). TBILL earns 1.52%/yr vs BIL 1.41%/yr over
2007-05-30→2026-11-23 (gross). The scale-remainder block generalizes
the `"BIL"` literal to a `cash_col` (`TBILL` if present else `BIL`);
`run_daily_direct` dispatches on the base mode name
(`self.mode.removesuffix("_ext")`).

| Mode | Base | Full window (total-return leg) | Overlap window 2007-05-31→2026-11-23 |
|---|---|---|---|
| `vol_filter_overlay_ext` | `adapt_lookback_ext` | 9.10% / 0.89 / −19.03% / −16.90%, 1993-01-29→2026-11-23 | 8.35% / −12.71% / −9.25% vs original 8.54% / −12.79% / −9.34% (−0.19pp) |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted).

**Overlap gap, explained (warmup clock, not cash):** the base
`adapt_lookback` is warmup-forced into cash for its first ~12 months
on the original's truncated panel (see the adaptive spec §12) while
the `_ext` base trades live — the two are not on the same signal
clock on the literal overlap. Measured on the post-warmup window
2008-06-01→2026-11-23, both signals live, the `_ext` reproduces the
original to +0.08pp (8.91% vs 8.83%), MaxDD −12.71% vs −12.79%.
Note the original itself moved 8.57% (attempt-39/audit) → 8.54% in
this run with its window moving 2007-07-31 → 2007-05-31: the live
SPY-volume download (yfinance) is a fresh vintage, and per-mode
panel scoping (PR #288) no longer lets VEA bind the panel. The
graded window starts at the panel start (1993-01-29); the first live
base signal is ~1994-01-31, with the mode defaulting to cash before
that. Pre-2005 the volume ratio is NaN (no SPY volume history), so
no scaling is applied and the overlay equals its base — hence the
full-window MaxDD (−19.03%) equals the base mode's.
