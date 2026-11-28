# Implementation Spec — Regime-Aware Strategies v2

**File:** `strategy_regimev2.py` (class `RegimeV2`)
**Source:** labeled "Regime v2 (2026), Guidolin-Timmermann 4-state" in the
docstring; no URL is given. The file implements six regime-aware algorithms
from literature: Guidolin–Timmermann 4-state; Ang & Bekaert (2003)
persistent bear; Chow et al. (1999) FAJ turbulence (Kritzman); a QMDP-style
bear rotation (citing a takakhoo.com QMDP paper); per-regime objectives
(novel); and a 5-state HMM-style vol model (citing az9713/hmm-regime-trader).
**Replication status:** VERIFIED REPLICATION (docstring claim).
**Spec scope:** all six registry modes (`gt_4state`, `ab_persistent`,
`kritzman_turb`, `qmdp_rotate`, `regime_objective`, `hmm_5state`).
**Panel contract note:** the strategy does NOT override `Algo.prepare_panel`;
`run()` applies its own `strip_until_all_tickers_valid(S)` before computing
signals — equivalent to the runner's default trim (warmup is trim-relative).

## 1. Modes

| Mode | Key parameters | Description |
|---|---|---|
| `gt_4state` | 200d SMA; 63d vol ann. vs 75th pctile of trailing 252d; 12m return > 10% bull gate | Guidolin–Timmermann 4-state proxy: crash / slow growth / bull / recovery with per-state allocation; crash → 100% T-bills |
| `ab_persistent` | 10-month SMA; 3 consecutive months below trend | Ang–Bekaert persistent bear: cash only after 3 consecutive below-trend months (whipsaw fix) |
| `kritzman_turb` | 252d rolling mean/cov; 21d mean return vector; turbulence threshold 7.81 (χ² 95%, df=3) | Kritzman turbulence: Mahalanobis distance on SPY/TLT/GLD; defensive blend when turbulent |
| `qmdp_rotate` | 200d SMA bear proxy | QMDP-style: rotate to bonds in bear regime |
| `regime_objective` | crisis = 20d vol > 2× 60d vol | Per-regime OBJECTIVES: crisis → min-vol-style mix; normal → max-Sharpe-style mix |
| `hmm_5state` | 63d vol ann.; 3-yr (756d) percentile; 5 states | 5 vol states by percentile; immediate switching (no persistence filter) |
| `gt_4state_ext` | 200d SMA; 63d vol ann. vs 75th pctile of trailing 252d; 12m return > 10% bull gate | Same as `gt_4state`; cash → TBILL (DTB3-accrued), TLT → VUSTX |
| `qmdp_rotate_ext` | 200d SMA bear proxy | Same as `qmdp_rotate`; cash → TBILL (DTB3-accrued), AGG → VBMFX |
| `regime_objective_ext_gcf` | crisis = 20d vol > 2× 60d vol | Same as `regime_objective`; cash → TBILL, TLT → VUSTX, GLD → GOLD (GC=F→GLD chain-link, seam 2004-11-18) |

`MODE_REGISTRY = {k: RegimeV2 for k in MODE_PARAMS}` — modes map to the class;
per-mode parameters come from `MODE_PARAMS` (tickers + roles; signal
parameters are hard-coded per method).

## 2. Universe (exact tickers and roles)

Roles are per-algorithm (`roles` in `MODE_PARAMS`):

| Mode | risk | bond | cash | gold |
|---|---|---|---|---|
| `gt_4state` | SPY | TLT | BIL | — |
| `ab_persistent` | SPY | — | BIL | — |
| `kritzman_turb` | SPY | TLT | BIL | GLD |
| `qmdp_rotate` | SPY | AGG | BIL | — |
| `regime_objective` | SPY | TLT | BIL | GLD |
| `hmm_5state` | SPY | — | BIL | — |

Roles absent from a mode are simply unused (e.g. `qmdp_rotate` has no gold;
`ab_persistent` has no bond). Gold is declared for `kritzman_turb` and
`regime_objective` (TLT + GLD turbulence set) but the allocations below
never actually assign weight to GLD — see §14 note 5.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo). All signals are computed from
  causal trailing windows (rolling means, SMA, percentiles); no forward
  data is used. (The one caveat is §14 note 5.)
- **Signal calendar:** the last trading day of each calendar month (group
  daily rows by calendar month, take the last row).
- `run_daily_direct` takes the price panel as an argument; `run()` strips it
  to the first date on which all mode tickers are valid first.
- Monthly weights are forward-filled to daily (`_monthly_to_daily`); the
  runner's `B.shift(1)` (Convention A) applies the 1-day execution lag.
  **Ambiguity:** the file's standalone `main()` computes
  `(res.B * (res.X - 1))` with NO shift — i.e. `main()`'s printed figures
  do not apply the Convention-A lag, unlike the runner path. Do not mix
  the two.

## 4. Signal computation (per month-end signal date T)

Notation: `sma200` = SPY 200d SMA; `vol63` = 63d SPY vol (ann.);
`vol_pct` = `vol63`'s percentile rank over trailing 252d;
`ret12` = SPY 252d total return; `spy_m` = month-end SPY closes.

### gt_4state (observable proxies, not an estimated Markov model)
- Crash: SPY(T) < sma200(T) AND vol_pct(T) > 0.75 → 100% BIL
- Recovery: SPY(T) < sma200(T) AND vol_pct(T) ≤ 0.75 → 60% SPY / 40% BIL
- Bull: SPY(T) ≥ sma200(T) AND ret12(T) > 0.10 → 100% SPY
- Slow growth: otherwise → 40% SPY / 60% TLT
- sma200 NaN at T (warmup) → 100% BIL.

### ab_persistent
- Monthly SPY closes; 10-month SMA; `below = spy_m < sma10`.
- Persistent bear = 3 consecutive months below (`below.rolling(3).sum()==3`).
- Persistent bear at T → 100% BIL, else 100% SPY. (The month-end T is
  matched against the monthly index; the code checks both the exact
  timestamp and the calendar-month key.)

### kritzman_turb
- Turbulence assets = SPY, TLT, GLD (roles present in panel; needs ≥2).
- On 252 trailing trading days of daily returns through T: mean μ,
  covariance Σ. `y` = last-21d mean return vector.
- Turbulence = (y − μ)ᵀ (Σ + 1e-6 I)⁻¹ (y − μ). On linear-algebra failure,
  turbulence = 0 (logged warning).
- Turbulent iff turbulence > 7.81 (χ² 0.95, df=3) → 70% BIL / 30% SPY.
- Not turbulent → 70% SPY / 30% TLT (roles have a bond; else 30% BIL).
- <252 days of history at T → 60% SPY / 40% BIL.

### qmdp_rotate
- Bear proxy: SPY(T) < sma200(T) → 80% AGG / 20% BIL; bull → 80% SPY /
  20% AGG. sma200 NaN → 60% SPY / 40% AGG.

### regime_objective
- Crisis: 20d SPY vol > 2 × 60d SPY vol at T.
- Crisis → 20% SPY / 50% TLT / 30% BIL ("min-vol objective" realized as a
  fixed low-vol mix — the objective change is implemented as a fixed
  allocation, not an optimizer switch; see §14 note 6).
- Normal → 60% SPY / 40% TLT ("max-Sharpe objective" realized as 60/40).
- Crisis indicator NaN → 60% SPY / 40% bond.

### hmm_5state
- `vol63` annualized; 3-year (756d) percentile `p` at T:
  p < 0.20 → 100% SPY; 0.20–0.50 → 80%; 0.50–0.80 → 60%; 0.80–0.95 → 30%;
  > 0.95 → 0% SPY (rest BIL). NaN percentile → mid state (60%).
- Switches immediately on state change. (Oct 2026 audit: the docstring's
  old "2-bar persistence" claim was corrected; the code has a stale
  "Stability filter: 2-bar persistence / Simplified: switch immediately"
  comment — behavior is immediate switching.)

## 5. Portfolio construction

- Target weights per §4 are fully invested across the mode's tickers except
  that "cash" sleeves are explicit BIL weights; in `gt_4state`/`ab_persistent`/
  `hmm_5state` crash states the book is 100% BIL.
- `_monthly_to_daily`: monthly weights reindexed onto the union of
  month-ends and daily dates, forward-filled, then restricted to the daily
  index with leading NaN → 0.0. No intra-month trading; fully rebalanced
  monthly. Initial weights (pre-first-signal) are zeros (uninvested) per
  `init_weights`.

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| `gt_4state` boundary vol_pct == 0.75 | `>` required → recovery, not crash |
| `gt_4state` ret12 == 0.10 | `>` required → slow growth, not bull |
| `kritzman_turb` turbulence == 7.81 | `>` required → not turbulent |
| `regime_objective` vol20 == 2·vol60 | `>` required → normal |
| `hmm_5state` percentile boundaries | strict `<` bands; exactly 0.20/0.50/0.80/0.95 falls into the higher-vol (more defensive) band |
| NaN signal inputs | per-mode cash/neutral fallbacks listed in §4 |
| Singular turbulence covariance | turbulence = 0 (not turbulent); logged |

## 7. Warmup, validity, and start of track record

- No class-level `min_history_months` is set (default). Effective warmups
  are signal-driven: 200d for SMA modes, 252d+ for turbulence, ~756d+ for
  the 3-yr percentile mode; each mode emits its own cash/neutral fallback
  while indicators warm up rather than emitting zeros.
- **Panel contract:** no `prepare_panel` override — the runner default
  (trim to common valid period) applies, and `run()` additionally strips
  via `strip_until_all_tickers_valid`. Warmup is therefore trim-relative:
  all rolling windows start counting at the first all-tickers-valid date.
- Execution: Convention A — B decided at month-end T, effective T+1 via the
  runner's shift (per the Oct 12, 2026 docstring note).

## 8. Rebalance schedule

Monthly, at the last trading day of each calendar month; weights held
constant (forward-filled) between signals; daily returns r(d) =
Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1).

## 9. Worked example (`gt_4state`)

At month-end T: SPY = 480, 200d SMA = 470 (above trend), 63d vol percentile
= 0.40 (≤ 0.75), 12m return = +18% (> 10%) → bull → 100% SPY, effective
T+1, held all month. If instead SPY = 460 (< 470) and vol percentile = 0.85
→ crash → 100% BIL.

## 10. Reference results (for validation, not for fitting)

- Docstring records: **Ours: 9.68% CAGR / 0.81 Sharpe / −23.41%** — but does
  NOT say which mode these belong to (most plausibly `gt_4state`, the
  flagship mode; the number is unassigned in the file). **The docstring
  itself states these figures pre-date the Oct 12, 2026 Convention-A
  timing fix — re-run before quoting.**
- Paper-side target recorded for one mode: `qmdp_rotate` "Target: 11.96% /
  1.18 / −14.2%" — this is the source paper's (takakhoo.com QMDP) claimed
  target, not our measured result.
- Docstring PAPER-UNIQUE ITEMS line "Key parameters from source: 96%, 2%"
  is unexplained — see §14 note 7.

## 11. Known deviations from the sources

The docstring claims "Our deviations: none" and "No documented deviations —
implemented per source spec." Caveats a builder should know: the
Guidolin–Timmermann states are classified by observable proxies, not an
estimated Markov-switching model; the QMDP mode is a 200d-SMA bear proxy,
not a solved POMDP; the HMM mode is vol-percentile bucketing, not an
estimated HMM; the "per-regime objective" mode implements the objective
change as fixed allocation mixes. These are architecture-level deviations
regardless of the docstring's "none" claim.

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P; mode m with tickers/roles
P = strip to first date all mode tickers valid
M = last trading day of each calendar month in P
for each T in M:
    w = per-mode rule (§4) using only trailing data through T
    emit w as target weights for T          # runner applies T+1 execution lag
B_d = monthly weights ffilled to daily index (leading → 0)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 13. Data sources

Yahoo: `SPY, BIL, TLT, GLD, AGG` (per `DATA_SOURCES`; each mode uses its
subset). No FRED/FMP/parquet inputs. The standalone `main()` downloads
from yfinance starting 2005-01-01.

## 14. Notes / ambiguities

1. **Unassigned validation figure:** "Ours: 9.68% / 0.81 / −23.41%" names
   no mode — treat as provisional and unassigned; follow the code for
   per-mode behavior.
2. **Stale timing in `main()`:** the module `main()` does not apply the
   Convention-A lag (no `B.shift(1)`), so its printed stats are not
   comparable with runner-path stats; use the runner.
3. **`hmm_5state` stale comment:** the code comment still says "Stability
   filter: 2-bar persistence" while the method docstring (corrected Oct
   2026) and the code both implement immediate switching. Behavior =
   immediate switching (follow the code).
4. **qmdp_rotate target:** 11.96% / 1.18 / −14.2% is the source's claimed
   target, not a measured library result.
5. **GLD is never allocated:** `kritzman_turb` and `regime_objective`
   declare a `gold` role and use GLD in the turbulence computation, but
   every allocation branch assigns weight only to risk/bond/cash —
   GLD's weight is always 0. A builder reimplementing from the spec
   should reproduce this (gold as signal input only), not "fix" it.
6. **`regime_objective` is allocation-switched, not optimizer-switched:**
   the docstring frames it as "regime changes the OPTIMIZER"; the code
   implements it as a fixed 20/50/30 crisis mix vs a fixed 60/40 normal
   mix. Spec follows the code.
7. **Unexplained parameter line:** "Key parameters from source: 96%, 2%"
   (PAPER-UNIQUE ITEMS) is not defined anywhere in the file — flagged,
   not interpreted.
8. The docstring's DRAWDOWN ANATOMY episodes are generic/inferred for the
   strategy family, not measured per mode.

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `gt_4state_ext` | 1993-01-29->2026-11-23 | 9.52% / 0.7794 / -24.69% | -0.47pp (+0.04pp post-warmup) | KNOWN DISCREPANCY: original warmup cash flatters the overlap; post-warmup match +0.04pp. |
| `qmdp_rotate_ext` | 1993-01-29->2026-11-23 | 10.10% / 0.9947 / -23.89% | +0.21pp | No discrepancy. |
| `regime_objective_ext_gcf` | 2000-08-31->2026-11-23 | 7.20% / 0.6553 / -31.30% | -0.04pp (MaxDD -1.74pp post-warmup) | KNOWN DISCREPANCY: MaxDD gap is the honest TLT->VUSTX leg-swap cost, not a bug. |
