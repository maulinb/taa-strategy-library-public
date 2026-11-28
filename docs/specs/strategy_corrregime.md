# Implementation Spec — Correlation Regime TAA

**File:** `strategy_corrregime.py` (class `CorrelationRegime`)
**Source:** Original research (Oct 2026) — "Cross-asset correlation
regime TAA" (Maulin's systemic-vs-dispersion concept; thresholds
calibrated in-sample on 2000–2026, flagged A1–A4).
**Replication status:** original research (not a replication).
**Spec scope:** the single registry mode `corr_regime`.

## 1. Modes

| Mode | Regimes (priority order) | Normal leg | Trend leg |
|---|---|---|---|
| `corr_regime` | XCORR_OVERRIDE → SYSTEMIC → HIGH_DISPERSION → TREND_ROTATION → NORMAL | 60% SPY / 40% IEF | top-3 sectors by 126d momentum, 1/3 each |

`CORRREGIME_MODE_REGISTRY = {"corr_regime": {...}}` — one mode.
Parameters (all in the registry entry): `corr_window=63`,
`sys_thresh=0.85`, `trend_thresh=0.55`, `disp_hi_q=0.80`,
`disp_lo_q=0.50`, `xcorr_thresh=0.30`.

## 2. Universe (exact tickers and roles)

**Full 17-ticker universe** (registry `"universe"`, in this order):
`SPY, QQQ, EFA, EEM, VNQ, TLT, IEF, BIL, XLK, XLF, XLE, XLV, XLI, XLP,
XLU, XLY, XLB`.

**Roles** (registry `"tickers"`):
- `equity` = `SPY` — 60% default holding; XCORR signal leg
- `bond` = `IEF` — 40% default holding
- `bond_long` = `TLT` — XCORR signal leg (equity vs bond_long)
- `cash` = `BIL` — defensive parking (systemic/dispersion/XCORR)

**Signal groups (fixed in code):**
- `EQUITY_SET = [SPY, QQQ, EFA, EEM, VNQ]` — CORR estimation
- `SECTORS = [XLK, XLF, XLE, XLV, XLI, XLP, XLU, XLY, XLB]` — dispersion
  and rotation

`run()` strips the input frame to the first date on which all 17
tickers are valid; the binding (youngest) ticker is **BIL** (incepted
2007-05-30).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 17 tickers, forward-filled
  (`px = prices_daily[self.funds].ffill()`) before signal computation.
- **Signal calendar:** actual last trading day of each calendar month.
  At each month-end `date`, signals are read at `d` = the last daily
  bar with index ≤ `date` (causal; equals the month-end bar itself in
  practice).
- All rolling inputs are trailing-only (§4).

## 4. Signal computation (per signal month-end T, read at daily bar d ≤ T)

Let `rets` = daily simple returns, `w = 63`.

**CORR** (systemic gauge): average pairwise Pearson correlation of the
5 `EQUITY_SET` series over the trailing 63 trading days. Computed in an
explicit loop: `corr_ts[i] = nanmean(corr(win[a], win[b]))` over the 10
pairs, with `win = rets[EQUITY_SET].iloc[i−63:i]`. **Code observation:**
the window stamped at day i covers returns through day i−1's close —
CORR is one trading day stale relative to the other signals (§12.3).

**XCORR** (2022 guard): `rets[SPY].rolling(63).corr(rets[TLT])` —
63-day rolling SPY-vs-TLT correlation, current through d.

**Dispersion:** `r63 = rets[SECTORS].rolling(63).sum()` (63-day sector
returns); `disp = r63.std(axis=1)` (cross-sectional std);
`disp_hi = disp.rolling(252).quantile(0.80)`,
`disp_lo = disp.rolling(252).quantile(0.50)` (trailing-252-day
quantiles of dispersion).

**mom6** (rotation ranking): `px[SECTORS].pct_change(126)` — 126-trading-day
total return per sector, current through d.

**Regime decision (first match wins):**

```
c  = CORR(d);  xc = XCORR(d);  dp = disp(d)
if d is None or CORR(d) is NaN:                     100% BIL            # WARMUP
elif not-naN(xc) and xc > 0.30:                     100% BIL            # XCORR_OVERRIDE
elif c > 0.85:                                      100% BIL            # SYSTEMIC
elif not-naN(dp, disp_hi(d)) and dp > disp_hi(d):    100% BIL            # HIGH_DISPERSION
elif c < 0.55 and not-naN(dp, disp_lo(d)) and dp < disp_lo(d):
    top3 = 3 sectors with largest mom6(d) (dropna first)
    if ≥3 valid:  1/3 each                               # TREND_ROTATION
    else:         60% SPY / 40% IEF                       # fallback
else:                                               60% SPY / 40% IEF   # NORMAL
```

All thresholds strict (`>`, `<`). `c == 0.85` exactly is NOT systemic;
`c == 0.55` exactly is NOT trend.

## 5. Portfolio construction (per signal date T)

- One of: 100% BIL / 60% SPY + 40% IEF / 1/3 each in the top-3
  momentum sectors. Weights sum to 1.0 (asserted within 1e-10,
  `RuntimeError` otherwise).
- Monthly target weights forward-filled to daily between signals.
- The per-month regime label is stored as `self._regime_history`
  (diagnostic only).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Regime priority | XCORR_OVERRIDE > SYSTEMIC > HIGH_DISPERSION > TREND_ROTATION > NORMAL (first match wins) |
| Threshold equality | Strict: `c = 0.85` → not systemic; `xc = 0.30` → no override |
| Top-3 momentum ties | `nlargest(3)` — ties broken by column order = `SECTORS` order (XLK first) |
| `< 3` valid mom6 sectors in TREND branch | Falls back to 60/40 (does not hold cash) |
| NaN dispersion/quantile | That branch is skipped (falls through to NORMAL) |
| Warmup (CORR NaN) | 100% BIL, labeled `WARMUP` |

## 7. Gates/filters

The regime tree itself is the gate: SYSTEMIC / HIGH_DISPERSION /
XCORR_OVERRIDE are defensive (100% BIL) states entered from trailing
correlation/dispersion levels. There is no separate confirmation
indicator and no partial defensive sizing — defensive is binary.

## 8. Warmup, validity, and start of track record

- **Warmup:** `compute_valid_start_date` requires
  `corr_window + 252 + 30 = 345` trading days of SPY history on the
  stripped panel (63d CORR + 252d dispersion quantiles + 30d slack).
  With the strip at BIL inception (2007-05-30), the first valid signal
  lands ~2008-09 (2008-09-23 in the reference data).
- Month-ends before the warmup completes emit 100% BIL (`WARMUP`
  rows); these are dropped from the reported track record by the
  `loc[start_date:]` trim (the first tracked day forward-fills from
  the first valid signal month-end).
- **Panel contract (Oct 18, 2026): DEFAULT — runner pre-trim to the
  common valid period is benign.** Rationale: the defensive regimes
  require BIL, which starts at the trim date, so the track record
  cannot begin earlier regardless; and every signal evaluated at a
  track-record date needs only post-trim history (63d CORR, the 252d
  dispersion quantile ending ≥ ~2007-09, 126d momentum). The code's
  own `strip_until_all_tickers_valid` in `run()` reproduces the
  runner trim. No usable warmup history is destroyed. **No code
  follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the month-end close. The full
  regime tree is re-evaluated every month (no hysteresis on exit
  except through the thresholds themselves).
- **Signal → execution:** Convention A — month-end-T weights are
  decision-aligned and take effect on the next trading day (T+1) via
  the runner's `B.shift(1)`. No lookahead (all inputs trailing-only;
  see §12.3 for the 1-day CORR staleness, which is conservative).
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

At month-end T, suppose: CORR = 0.88, XCORR = −0.10,
disp = 0.045 vs `disp_hi` = 0.052, mom6 top = XLK/XLF/XLY.

- XCORR −0.10 ≯ 0.30 → no override. CORR 0.88 > 0.85 → **SYSTEMIC** →
  100% BIL effective the next trading day.

At a later month-end T′: CORR = 0.50, XCORR = −0.25,
disp = 0.020 vs `disp_lo` = 0.028, mom6 top-3 = XLK (+18%), XLF
(+15%), XLY (+12%).

- No override; 0.50 ≯ 0.85; disp < hi; 0.50 < 0.55 and
  0.020 < 0.028 → **TREND_ROTATION** → XLK/XLF/XLY at 1/3 each.

At T″: CORR = 0.70, disp = 0.035 (between the quantiles) →
**NORMAL** → 60% SPY / 40% IEF.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `corr_regime`: **8.41% CAGR / 1.126 Sharpe / −15.79% MaxDD**
  (2008-09-23 → 2026-10-16)

**History:** the docstring's standalone validation (7.82% / 1.07 /
−16.99%, 2008-10 → 2026-10) is from the `main()` harness; the figure
above is the library-run reference.

## 12. Known deviations / code observations

1. **Original research; thresholds are in-sample.** The 0.85/0.55/
   80th/50th/0.30 levels were calibrated on 2000–2026 data (A2) —
   treat as fitted, not universal. The author's own finding:
   correlation is coincident, not predictive.
2. **CORR is one trading day stale:** the explicit 63-day loop stamps
   `corr_ts[i]` from `rets.iloc[i−63:i]` (returns through day i−1's
   close), while XCORR/dispersion/mom6 are current through d. At a
   month-end the CORR read uses data through the prior trading day.
   Conservative (no lookahead); a builder must replicate the loop as
   written, not "fix" it to `iloc[i−62:i+1]`.
3. **No lookahead elsewhere:** `d` = last bar ≤ month-end; all
   rolling windows trailing-only.
4. **BIL is holding-only:** BIL never enters any signal computation;
   it is purely the defensive parking asset.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 17 tickers (stripped to first all-valid)
px = P.ffill(); rets = px.pct_change(); w = 63
pairs = all 10 pairs of [SPY, QQQ, EFA, EEM, VNQ]
for i in w..len(px)-1:
    corr_ts[i] = mean over pairs of corr(rets[set].iloc[i-w:i])   # stamped 1 day stale (§12.2)
xcorr = rets[SPY].rolling(63).corr(rets[TLT])
r63   = rets[SECTORS].rolling(63).sum()
disp  = r63.std(axis=1)
disp_hi = disp.rolling(252).quantile(0.80); disp_lo = disp.rolling(252).quantile(0.50)
mom6  = px[SECTORS].pct_change(126)
M = actual last trading day of each calendar month in px
for each month-end T in M (chronological):
    d = last daily bar ≤ T
    if d is None or isnan(corr_ts[d]):            w = {BIL: 1.0}; regime = WARMUP; continue
    c, xc, dp = corr_ts[d], xcorr[d], disp[d]
    if notna(xc) and xc > 0.30:                   w = {BIL: 1.0}; regime = XCORR_OVERRIDE
    elif c > 0.85:                                w = {BIL: 1.0}; regime = SYSTEMIC
    elif notna(dp, disp_hi[d]) and dp > disp_hi[d]: w = {BIL: 1.0}; regime = HIGH_DISPERSION
    elif c < 0.55 and notna(dp, disp_lo[d]) and dp < disp_lo[d]:
        m = mom6[d].dropna()
        if len(m) >= 3:  w = 1/3 each in nlargest(3) of m; regime = TREND_ROTATION
        else:            w = {SPY: 0.6, IEF: 0.4}
    else:                                         w = {SPY: 0.6, IEF: 0.4}; regime = NORMAL
    assert sum(w) == 1.0 (tol 1e-10)
    emit w as target weights for signal date T
trim daily track record to start_date (345 trading days after strip); ffill monthly → daily
runner shifts B by 1 trading day (T+1 execution)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
