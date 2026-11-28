# Implementation Spec — Conditional Currency Momentum (Iwanaga & Sakemoto)

**File:** `strategy_fxcondmom.py` (class `FXCondMom`)
**Source:** Yasuhiro Iwanaga & Ryuta Sakemoto, "Conditional currency
momentum portfolios," International Review of Financial Analysis (2025).
DOI: https://doi.org/10.1016/j.irfa.2025.103964 (methodology read from
the full working-paper text, SSRN 4411616, revised Jan 2025).
**Replication status:** LABELED RECONSTRUCTION (implementable-proxy) —
the paper uses Datastream daily spot + 1-month forward bid/ask quotes,
which we do not have; forwards → FRED 3m rate differentials via CIP,
spot → FRED DEX daily. Direction-of-effect check only: our sample,
data, and cost assumptions differ, so matching the paper's point
estimates is not expected.

## 1. Modes

| Mode | Gates | Position rule |
|---|---|---|
| `fxcondmom_unconditional` | (none) | always long 1m P5−P1 momentum |
| `fxcondmom_conditional` | `["afd","ord","vol"]` | long MOM iff AFD>0 AND ORD low AND VOL low; else SHORT MOM |
| `fxcondmom_fd` | `["afd"]` | long MOM iff avg forward discount > 0; else short |
| `fxcondmom_fxvol` | `["vol"]` | long MOM iff FX vol below 90th pct of trailing 36m; else short |
| `fxcondmom_dispersion` | `["ord"]` | long MOM iff dispersion below 90th pct of trailing 36m; else short |

`MODE_REGISTRY = {mode: FXCondMom}` (mode → class); parameters live in
`MODE_PARAMS`. The position is **always ±MOM, never flat** — this is the
paper's construction: bad states flip the book SHORT, not to cash.
`PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

`_TICKERS` (each mode gets `dict(_TICKERS)`):

- `currencies`: 10 Yahoo FX symbols (declared form; the strategy maps
  each back to its ISO code with `_ccy()` — no inversion is applied
  anywhere):
  `EURUSD=X, JPY=X, GBPUSD=X, AUDUSD=X, NZDUSD=X, CAD=X, CHF=X, SEK=X,
  NOK=X, DKK=X` → ISO codes EUR, JPY, GBP, AUD, NZD, CAD, CHF, SEK, NOK, DKK.
- `us_rate`: `"USA"` — the FRED rates-cache column for the US 3m rate
  (not a ticker).

**Universe guard:** if fewer than **8** of the 10 currencies are present
in the cache, `_monthly_panel` raises `RuntimeError` (refuses to run on
a partial universe).

## 3. Data inputs and point-in-time timing

Self-loaded from `data/` via `ensure_cache` (registered in
`data/ensure_cache.py`):

- `fx_g10_spot_daily.csv` — FRED DEX daily spot, log-transformed to
  log-USD-per-foreign (`e_d`); month-end rows via `resample("ME").last()`.
- `fx_g10_rates3m.csv` — FRED 3m interbank rates (monthly % p.a.).
  Monthly observations are stamped month-start; the code moves them to
  month-end so month t's rate lines up with month t's month-end signal.
  Isolated release gaps are forward-filled up to **one month**,
  strictly PIT; longer gaps fail loudly (no interpolation).
- Common window: sliced to the first month where ALL currencies have
  valid spot AND 3m rates — binds on JPY 3m rates (2002-04). Any
  interior NaN after slicing → `RuntimeError` (fail loudly).
- **Forward-discount proxy (CIP):** `fd = (r_foreign − r_US)/100`
  (decimal p.a.). 3m rates stand in for 1m forwards; sign (the only thing
  the AFD gate uses) is unaffected. Post-GFC CIP violations add noise
  (documented).
- **Monthly excess return (PIT):** `rx_m = de_m + fd_m.shift(1)/12` —
  the spot move plus the carry **known at t−1**; `fill_value=0.0`.

## 4. Signal computation (per signal month-end t)

**Momentum leg (1-month formation, paper's headline case):**

- Rank by the past 1-month cumulative currency excess return `rx_m`:
  `ranks = rx_m.rank(axis=1, method="first")` (ascending 1..N; ties →
  column order).
- `is_p5` = rank > N − 2 (top 2 winners); `is_p1` = rank ≤ 2 (bottom 2
  losers). With N = 10, quintiles of 2 per leg.

**Three conditioning signals (all PIT at month-end t):**

- **(a) AFD:** `afd = fd_m.mean(axis=1)` (average forward discount).
  Gate: `afd > 0` → +MOM else −MOM. No percentile cutoff (paper fn. 14).
- **(b) ORD (orthogonalized dispersion):** `rd` = cross-sectional std of
  `rx_m` (ddof=1); `vol` = monthly mean of mean-|daily log spot return|
  (Menkhoff et al. 2012b convention). `ord_t` = residual of RD_t vs an
  **expanding** OLS of RD on VOL fit on strictly-prior history
  (min **24** obs — our spec; the paper gives no regression window).
  High-ORD state: `ord_t` > 90th percentile of trailing 36m
  (min 24 obs), the percentile series shifted by 1 (PIT). ORD high →
  −MOM else +MOM.
- **(c) VOL:** high-VOL state: `vol_t` > 90th percentile of trailing 36m
  (min 24, shifted by 1). VOL high → −MOM else +MOM (Mulder & Tims 2018
  cutoff).

**Position assembly (`_position_sign`):**

- Start at +1.0 for every month; apply each active gate
  multiplicatively (AFD: `where(afd>0, −1)`; ORD/VOL: map
  `{True: −1, False: +1}`).
- **Headline rule** (all three gates): long **only if** `afd>0 AND NOT
  high_ord AND NOT high_vol`; otherwise **short**. Unknown gate state
  (NaN) → position NaN — the code **never defaults to short on missing
  data**.
- AFD-only mode: NaN `afd` → position NaN.
- **Warmup:** the first **WARMUP_MONTHS = 49** rows are forced NaN —
  24 for the ORD regression + 24 for the 36m percentile windows
  (min obs) + 1. All five modes share the identical window.
- `pos.where(rx.notna().all(axis=1), NaN)` — no signal without full
  excess-return coverage.

## 5. Portfolio construction (per signal month-end t)

- Winners (P5): **+$0.50 each**; losers (P1): **−$0.50 each**;
  everything multiplied by the position sign — dollar-neutral, net
  weight 0, gross 1.0.
- `w[t]` = weights decided at month-end t, held during month t+1.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum rank ties | `rank(method="first")` → earlier column wins |
| AFD gate | Strict `afd > 0`; exactly 0 → short |
| ORD/VOL high state | Strict `>` the 90th percentile |
| Missing gate data | NaN position (never default to short) |
| Partial universe | < 8 of 10 currencies → hard error |

## 7. Costs

**None modeled** — no free bid/ask history exists (documented gap; the
paper nets transaction costs, ours does not). Turnover is tracked
(`res.daily_turnover = B_d.diff().abs().sum(axis=1)`) but not charged.

## 8. Warmup, validity, and start of track record

- No weights before month 49 of the panel (see §4); common
  full-coverage window starts 2002-04, **first positions 2006-06**.
- Daily panel is trimmed to the first nonzero-weight day
  (`B_d.ne(0).any(axis=1).idxmax()`).
- **Panel contract:** the strategy **self-loads** from the FRED FX
  caches and ignores the runner's panel (its `run(S=None)` takes no
  panel argument). `required_tickers()` returns `["SPY"]` only so the
  runner supplies a non-empty frame. No `prepare_panel` override and no
  `PIT_MANAGED_UNIVERSE`/`SELF_LOADING` flag is declared — effective
  behavior is self-loading (like fko_voltime/fxhedge). Note for the
  reviewer: the code's comment says "one-day execution lag is applied
  via `B_d.shift(1)` below" (Convention A), and the signal panel
  construction (percentile `.shift(1)`, expanding OLS on prior history,
  carry from t−1) is PIT-safe. The comment's Convention-A claim is true
  since the 2026-11-14 Pattern-B fix removed the monthly
  `hold_m = B_m.shift(1)`; before the fix the signal traded a month
  late (see §9).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the 1m-formation quintile sort.
- **Signal → execution:** `B_m[t]` (decided at month-end t) → held during
  month t+1 (forward-filled to daily, decision-date aligned, Convention
  A). The monthly `hold_m = B_m.shift(1)` was removed 2026-11-14
  (Pattern-B double-lag fix, cf. #81/PR #83): it had pushed the decision
  to the month-(t+1) label, so the runner held it from month t+2 — every
  signal traded a month late. The standalone `run()` additionally computes
  `res.equity_net = (1 + (B_d.shift(1) × (X_d − 1))).sum()).cumprod()`
  — i.e. a one-day execution lag on the daily grid (Convention A).
- **Return construction (daily):** `X_d = exp(de_d + carry_d)` where
  `de_d` = daily log-spot change (NaN-filled 0) and `carry_d` =
  `fd_m.shift(1)/12` reindexed to daily, ffilled, divided evenly by the
  number of trading days in the month. Note: **log-based gross excess-
  return factors**, not simple total-return factors — the backtest
  measures the excess-return P&L of the currency overlay (spot +
  carry), not a funded portfolio.

## 10. Worked example

At month-end t: `rx_m` ranks JPY, CHF top-2 (P5) and AUD, NZD bottom-2
(P1); `afd = +0.4% > 0`, ORD at the 30th pct of its 36m window, VOL at
the 20th pct → all gates agree → position +1. Weights for month t+1:
+0.50 JPY, +0.50 CHF, −0.50 AUD, −0.50 NZD (dollar-neutral). If instead
VOL were at the 95th pct → position −1: −0.50 JPY, −0.50 CHF, +0.50
AUD, +0.50 NZD (short the momentum portfolio).

## 11. Reference results (for validation, not for fitting)

From the post-fix runner trial 2026-11-14 (data asof 2026-11-13;
window 2006-06 → 2026-02-27); pre-fix figures in parentheses, same
vintage trial:

- `fxcondmom_conditional`: **2.11% CAGR / 0.22 Sharpe / −18.69% MaxDD**
  vs unconditional **−2.49%/−0.25/−51.26%** (was 2.51%/0.25/−21.83%
  vs −2.52%/−0.25/−54.58%); **dSR +0.47** on the trial Sharpes (paper
  +0.69), perf fee (Fleming et al., γ=2) **needs re-measurement
  post-fix** (was +5.02%/yr pre-fix; paper +6.6%/yr) — direction
  replicated at ~80% of magnitude. MaxDD episode: GFC, peak 2008-05-01
  → trough 2008-12-30 (long MOM 58.3% of 2008-09 before the
  backward-looking 36m gates flipped short; was 62.5% pre-fix).
- `fxcondmom_fd`: **1.10%/0.11/−24.16%** (was 2.69%/0.35/−28.00%);
  dSR +0.36 (was +0.60) — still the strongest single gate in our
  window, but the month of lag had flattered its absolute return.
- `fxcondmom_fxvol`: **−1.21%/−0.12/−42.26%** (was −2.97%/−0.31/
  −54.84%); dSR +0.13 (was −0.05) — the gate now helps vs
  unconditional on Sharpe, reversing the pre-fix "NOT replicated"
  verdict; the absolute return is still negative, so the gate
  mitigates rather than rescues FX momentum. [needs review]
- `fxcondmom_dispersion`: **−0.33%/−0.03/−30.68%** (was −3.11%/−0.32/
  −58.40%); dSR +0.22 (was −0.07) — same reversal as fxvol: the ORD
  gate now helps vs unconditional on Sharpe, but the absolute return
  is still negative. [needs review]
- Unconditional: 18-year grinding −51.3% drawdown (peak 2007-08-16 →
  trough 2025-08-19, unrecovered) — the paper's "no positive returns
  after the GFC" in the flesh.
- Economic validation mirrors the paper: delta-SR, delta-CER
  (γ=2), and the Fleming et al. performance fee (solved via `brentq`
  on (−0.05, 0.05) monthly; NaN if unsolvable).

## 12. Known deviations from the paper

1. Forwards → FRED 3m rate differentials via CIP (sign-only for AFD).
2. Spot → FRED DEX daily (free), not Datastream.
3. No transaction costs (no free bid/ask history); the paper nets costs.
4. Monthly-average 3m rates vs the paper's month-end 1m forwards.
5. ORD orthogonalization: expanding OLS, min 24 obs, PIT (paper gives
   no regression window).
6. Execution: month-end signal, one-day execution lag (Convention A);
   the paper assumes month-end close execution. The §9 double-lag
   (monthly shift) was fixed 2026-11-14.
7. Sample: 2002-04 → 2026-01 (paper: Nov 1983 → Jul 2022).

## 13. Pseudocode

```
INPUT: FRED G10 daily spot S (USD/foreign), monthly 3m rates R (% p.a.)
R.index -> month-end; ffill(limit=1) for isolated gaps
slice to first month with full spot+rate coverage (binds 2002-04)
e_m = month-end log spot; de_m = diff; fd_m = (R[ccy] - R[USA])/100
rx_m = de_m + fd_m.shift(1)/12                        # carry known at t-1
ranks = rx_m.rank(axis=1, method="first")
P5 = top-2, P1 = bottom-2
rd = cross-sectional std(rx_m, ddof=1)
vol = monthly mean of mean(|daily log-spot change|)
ord_t = residual of expanding OLS(RD ~ VOL) on strictly-prior history (min 24 obs)
afd = mean(fd_m, axis=1)
high_ord = ord_t > 90th pct of trailing 36m (min 24, shifted 1)
high_vol = vol_t > 90th pct of trailing 36m (min 24, shifted 1)
pos[t] = +1/-1 per §4; NaN for first 49 months or missing gate data
w[t]: +0.50 P5, -0.50 P1, × pos[t]                     # dollar-neutral
hold in month t+1; daily: X_d = exp(d_spot + carry/ndays), ffill w
apply one-day execution lag (Convention A)
```
