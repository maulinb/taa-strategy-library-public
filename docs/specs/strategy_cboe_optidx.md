# Implementation Spec — CBOE Options-Strategy Index Sleeves & TAA Overlays

**File:** `strategy_cboe_optidx.py` (class `CBOEOptIdx`)
**Source:** CBOE (index methodologies; daily total-return histories from
the public CBOE CDN via `data/pull_cboe_optidx.py` → cached in
`data/cboe_optidx_cache.csv`) + Keller & Keuning (2023) HAA-Simple (gate
rule for the overlay modes only).
**Replication status:** LABELED REPLICATION of CBOE-published index
methodologies (sleeves) / ORIGINAL CONSTRUCTION (overlays).
**Spec scope:** the `CBOEOptIdx` class and its 19 registry modes (16
buy-and-hold sleeves + 3 timing overlays).

## 1. Modes

**Sleeves** (each holds one CBOE index 100%; no option chains needed — the
index IS the strategy):

| Mode | Index | Index construction (per CBOE) |
|---|---|---|
| `optidx_bxm` | BXM | S&P 500 + short 1-mo slightly-OTM SPX calls |
| `optidx_bxmc` | BXMC | Conditional buy-write: full ATM call when VIX ≥ 20, HALF call when VIX < 20 |
| `optidx_bxmd` | BXMD | S&P 500 + short 30-delta SPX calls |
| `optidx_bxy` | BXY | S&P 500 + short 2%-OTM SPX calls |
| `optidx_put` | PUT | Short ATM SPX puts, fully T-bill collateralized |
| `optidx_wput` | WPUT | Weekly ATM put-write |
| `optidx_puty` | PUTY | Short 2%-OTM SPX puts + T-bills |
| `optidx_pput` | PPUT | S&P 500 + long 1-mo 5%-OTM SPX puts |
| `optidx_collar` | CLLZ | S&P + 2.5–5% put spread funded by short calls (zero upfront cost) |
| `optidx_vxth` | VXTH | S&P 500 TR + long 30-delta VIX calls (tail hedge) |
| `optidx_lovol` | LOVOL | 40% BXM + 60% VXTH blend |
| `optidx_condor` | CNDR | Short 20-delta SPX strangle + long 5-delta wings, over T-bills |
| `optidx_smile` | SMILE | Short 25-delta SPX puts; call leg flips on the put/call PRICE ratio |
| `optidx_butterfly` | BFLY | Short ATM SPX straddle + long 5%-OTM wings, over T-bills |
| `optidx_riskrev` | RXM | Long 25-delta calls / short 25-delta puts + T-bills |
| `optidx_combo` | CMBO | 50/50 BXY + PUT blend |

**Overlays** (original TAA constructions on published timing gates):

| Mode | Index leg | Gate rule |
|---|---|---|
| `optidx_haa_pput` | PPUT | HAA-Simple gate (§4); defensive leg = PPUT instead of cash/IEF |
| `optidx_haa_collar` | CLLZ | HAA-Simple gate (§4); defensive leg = CLLZ instead of cash/IEF |
| `optidx_vxth_gate` | VXTH | 100% SPY normally; 100% VXTH when month-end VIX > trailing-252d 80th percentile |

Index inception dates in the cache (PIT — no weights before these):
BXM 2002-03-22, BXMD/CLLZ/CNDR/BFLY/RXM 1986-06-20, PUTY/PPUT/SMILE/CMBO
1986-06-30, BXMC 1990-02-01, PUT 1991-03-04, WPUT 2006-01-31,
LOVOL 2006-03-21, VXTH 2006-03-31. (CLL 2008-08-26 is in the inception map
but has no registry mode.)

## 2. Universe (exact tickers and roles)

Per-algorithm roles: `equity` = **SPY** (overlays' risk-on leg),
`canary` = **TIP** (HAA overlays), `cash` = **BIL** (fallback defensive),
`spot` = **^VIX** (VXTH-gate trigger); `index` = the mode's CBOE ticker.
`required_tickers()` returns **only** `["SPY", "TIP", "BIL", "^VIX"]` — the
CBOE indexes come from the local cache, never Yahoo (prevents the runner
downloading junk for "CMBO"/"BFLY").

## 3. Data inputs and point-in-time timing

- **CBOE histories:** `data/cboe_optidx_cache.csv` (official daily
  total-return histories) via `ensure_cache`; **overwrites** any same-named
  runner-panel columns on join (`_with_data`).
- **VIX:** `data/vix_cache.csv` (first column), joined if `^VIX` absent.
- **Yahoo:** SPY/TIP/BIL from `data/taa_prices.csv` (standalone
  `_load_prices` also joins VIX + CBOE cache and keeps weekday rows only —
  `taa_prices` carries weekend rows whose NaNs would poison rolling windows).
- **Signal calendar:** month-ends as the **last VALID observation** of each
  month (`_month_end`: dropna → groupby month → tail(1), deduped).
- **PIT discipline:** sleeve modes emit no weights before the index's
  inception; HAA overlays need 12 months of TIP/SPY history (TIP ETF from
  2003-12); the VXTH gate needs 252 trading days of VIX plus VXTH history.

## 4. Signal computation (per signal date T = month-end)

- **Sleeve** (`kind="sleeve"`): `w_index(T) = 1.0` on every month-end with a
  valid index print; no weights before inception. Pure buy-and-hold.
- **HAA overlay** (`optidx_haa_pput`, `optidx_haa_collar`): Keller &
  Keuning (2023) HAA-Simple gate with the library's 13612U momentum
  convention (shared with `strategy_haa3.py`):
  `mom_13612U = (r1 + r3 + r6 + r12)/4` on month-end closes (r1/r3/r6/r12 =
  1/3/6/12-month total returns). If `mom_TIP(T) ≤ 0` **or** `mom_SPY(T) ≤ 0`
  → 100% the option index (PPUT/CLLZ); else 100% SPY. Months with NaN
  momentum (12m warmup) or a missing index print emit no weights.
- **VXTH gate** (`optidx_vxth_gate`): daily VIX (dropna first — the panel
  may carry NaN VIX rows) → trailing-252-trading-day 80th percentile
  (`rolling(252, min_periods=252).quantile(0.80)`); both VIX and threshold
  sampled at month-end. If `VIX_m(T) > pct80_m(T)` → 100% VXTH, else 100%
  SPY (SPY print must be valid). Warmup: 252 trading days of VIX.

## 5. Portfolio construction (per signal date T)

Single-asset 100% positions: sleeves hold the CBOE index; overlays hold
100% SPY or 100% the option index — binary switches, never blends. (The
LOVOL/CMBO "blends" are inside the CBOE index values themselves.)

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| HAA gate | `≤ 0` on either momentum → defensive (zero momentum is defensive) |
| VXTH gate | Strict `>` VIX vs 80th percentile; equal → SPY |
| Missing inputs | No weights emitted (PIT) — never defaulted to either leg |

## 7. Gates/filters

Index-inception gates (all modes), the 12m-momentum gate (HAA overlays),
the VIX-percentile gate (VXTH gate). No other filters.

## 8. Warmup, validity, and start of track record

- **Warmup:** sleeves — none beyond the index's own inception (buy-and-hold
  from the first valid print). HAA overlays — 12 months of TIP/SPY history.
  VXTH gate — 252 trading days of VIX.
- **Execution detail:** `run_daily_direct` **ffills prices BEFORE
  `pct_change`** — sparse early CBOE histories carry NaN gaps; without this,
  jumps across gaps would be lost (`fillna(1.0)` would zero them) and CAGR
  massively understated.
- **Panel contract:** DEFAULT — benign. The runner trims to the common valid
  period of the mode's tickers (BIL's 2007-05-30 inception binds). Sleeve
  modes have **no rolling lookback**, so the trim truncates pre-2007 history
  but changes no signal values (buy-and-hold from 2007-05-31 instead of the
  honest inception — see §11). The overlays' lookbacks (12m momentum, 252d
  VIX percentile) sit entirely after the trim date (first overlay signals
  2008-05-30). No `prepare_panel` override needed; the strategy PIT-gates
  every mode on its own inception/warmup regardless of the panel handed in.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the §3 signal calendar (sleeves trade
  only via the index's internal rolls; overlays switch legs at month-ends).
- **Signal → execution:** Convention A — monthly signal-date weights,
  forward-filled daily; the runner's `B.shift(1)` executes from the next
  trading day. (The standalone `main()` applies the same shift explicitly.)

## 10. Worked example

`optidx_haa_pput` at month-end T: TIP 13612U = −1.2% (≤ 0), SPY 13612U =
+6.4%. The TIP canary is negative → defensive: **100% PPUT** (put-protected
equity instead of cash), effective next trading day, held until the next
signal. If both momentums were positive → **100% SPY**. `optidx_vxth_gate`
at T: month-end VIX = 32, trailing-252d 80th percentile = 24 → 32 > 24 →
**100% VXTH** (tail hedge held only in stress); VIX = 18 → 100% SPY.

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`).
Sleeves (window 2007-05-31 → 2026-10-16 — truncated by the runner's
BIL-bound trim, NOT the honest index inceptions):

| Mode | CAGR | Sharpe | MaxDD | Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|---|---|
| `optidx_bxm` | 6.01% | 0.43 | −40.14% | `optidx_lovol` | 8.64% | 0.44 | −40.92% |
| `optidx_bxmc` | 7.31% | 0.50 | −42.40% | `optidx_condor` | 1.06% | 0.14 | −19.72% |
| `optidx_bxmd` | 8.38% | 0.51 | −47.01% | `optidx_smile` | 4.56% | 0.39 | −31.63% |
| `optidx_bxy` | 8.06% | 0.44 | −44.83% | `optidx_butterfly` | −1.98% | −0.17 | −54.92% |
| `optidx_put` | 7.20% | 0.53 | −37.09% | `optidx_riskrev` | 7.00% | 0.57 | −30.91% |
| `optidx_wput` | 4.30% | 0.35 | −28.62% | `optidx_combo` | 6.78% | 0.46 | −42.67% |
| `optidx_puty` | 5.33% | 0.45 | −33.04% | | | | |
| `optidx_pput` | 8.04% | 0.59 | −41.96% | | | | |
| `optidx_collar` | 7.22% | 0.48 | −47.22% | | | | |
| `optidx_vxth` | 9.60% | 0.58 | −43.30% | | | | |

Overlays (window 2008-05-30 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `optidx_haa_pput` | 12.28% | 0.83 | −33.77% |
| `optidx_haa_collar` | 11.59% | 0.69 | −43.78% |
| `optidx_vxth_gate` | 15.65% | 0.90 | −37.04% |

Validation context: PUT 7.20% here (2007→) vs Bondarenko (2016) 10.13%
(1986–2015) — different windows; the sleeve backtests were validated
against Maulin's independently scraped CBOE figures (see file docstring).

## 12. Known deviations from the source

1. **Sleeves are pure index replication** — no deviation is possible beyond
   data handling (§8 ffill-before-pct_change).
2. **HAA overlays substitute the defensive leg** (PPUT/CLLZ for cash/IEF) —
   the substitution is OUR construction; the gate rule is Keller & Keuning
   (2023).
3. **The VXTH-gate trigger** (VIX > 252d 80th percentile) is OUR
   construction; the VXTH payoff is the CBOE index.
4. Published sleeve windows are truncated to 2007-05-31 by the runner's
   panel trim, not by the indexes' inceptions (§8).

## 13. Pseudocode

```
INPUT: runner panel S (SPY, TIP, BIL, ^VIX) + CBOE cache + vix_cache
S = S.join(CBOE cache (overwrites), vix_cache if ^VIX missing)   # _with_data
M_idx = last VALID index print per calendar month                # _month_end
if sleeve:
    for T in M_idx: w[T, index] = 1.0                            # buy-and-hold from inception
if haa_overlay:
    spy_m, tip_m = month-end closes; mom = (r1+r3+r6+r12)/4 for each
    for T in union of month-ends:
        if index NaN at T or mom NaN: continue                   # PIT: no weights
        w[T] = {index: 1.0} if (mom_tip[T] <= 0 or mom_spy[T] <= 0) else {SPY: 1.0}
if vxth_gate:
    vix_d = daily VIX dropna; thr_d = rolling(252).quantile(0.80)
    vix_m, thr_m = month-end samples
    for T in union of month-ends:
        if VXTH NaN at T or vix/thr NaN: continue
        w[T] = {VXTH: 1.0} if vix_m[T] > thr_m[T] else {SPY: 1.0}
start = first month-end with non-zero weights
px = S[cols].loc[start:].ffill()          # ffill BEFORE pct_change (§8)
X_d = px.pct_change().add(1).fillna(1)
B_d = monthly weights ffilled to daily     # Convention A: runner's shift(1) executes
```
