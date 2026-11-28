# Implementation Spec — Grossman–Zhou Drawdown-Controlled Kelly

**File:** `strategy_gzkelly.py` (class `GrossmanZhouKelly`)
**Source:** Grossman & Zhou (1993), "Optimal Investment Strategies for
Controlling Drawdowns", *Mathematical Finance* 3(3).
https://doi.org/10.1111/j.1467-9965.1993.tb00038.x
**Replication status:** verified (on the honest post-fix window; paper-map
rows 207–209 still carry the stale pre-2026-10-13 figures — see §11).
**Spec scope:** all three `MODE_PARAMS` modes. The module-level
`MODE_REGISTRY = {k: GrossmanZhouKelly for k in MODE_PARAMS}` maps each
mode name to the class.

## 1. Modes

| Mode | Max-drawdown limit D |
|---|---|
| `gz_kelly_30` | 30% |
| `gz_kelly_20` | 20% |
| `gz_kelly_50` | 50% |
| `gz_kelly_30_ext` | 30% (cash TBILL; §12) |
| `gz_kelly_50_ext` | 50% (cash TBILL; §12) |

All three share the universe, Kelly estimator, and daily simulation; only
D differs.

## 2. Universe (exact tickers and roles)

Each `MODE_PARAMS` entry carries `tickers = {"stocks": "SPY", "cash": "BIL"}`:
- `stocks` → SPY
- `cash` → BIL

No other assets. The traded tickers list is exactly `[SPY, BIL]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for SPY and BIL.
- **Kelly estimate (per day i):** trailing 60-day window of SPY daily
  returns:
  - `mean_60 = rolling(60).mean() × 252`, `var_60 = rolling(60).var(ddof=1)
    × 252`
  - `kelly = mean_60 / var_60`, clipped to ≤ 2.0, NaN → 0, then clipped to
    ≥ 0 (long-only).
  - Note: the ×252 annualization cancels (`mean/var` is identical on daily
    or annualized units); the code keeps both factors.
- **Drawdown (per day i):** tracked on the *strategy's own simulated equity
  curve*, not on SPY: `d_t = 1 − equity[i−1] / hwm`, clipped to [0, D].
- All inputs to the weight decided for day i are known by close i−1
  (`kelly[i−1]`, `equity[i−1]`, `hwm` through i−1) — causal.

## 4. Signal computation (per day i, i ≥ 1)

**Step 1 — Grossman–Zhou multiplier:**

if d_t ≥ D − 1e-12:  m_t = 0
else:                 m_t = [1 − (1 − D)/(1 − d_t)] / D, clipped to [0, 1]

Check values (D=0.30): at HWM (d=0) → 1.00 × Kelly; d=0.10 → 0.74;
d=0.20 → 0.42; d=0.30 → 0.00 (fully in cash). Matches the paper's
closed form `m_t = [1 − (1−D)/(1−d_t)] / D`.

**Step 2 — scaled Kelly bet:**

w_i = kelly[i−1] × m_t, clipped to [0, 2.0].

(`MODE_PARAMS`-level `KELLY_WINDOW = 60`.)

**Step 3 — simulation:**

- Portfolio return: `r_i = w_i × r_SPY,i + (1 − w_i) × r_BIL,i`.
- `equity[i] = equity[i−1] × (1 + r_i)`; `hwm = max(hwm, equity[i])`.
- Days with NaN in either return leg: equity carried forward, weight
  carried forward (`w_spy[i] = w_spy[i−1]`).

**Step 4 — weights matrix:** `B[SPY] = w_spy`, `B[BIL] = 1 − w_spy`.
The first 60 days are zeroed: `B_d.loc[:px.index[60]] = 0.0` (inclusive),
so the first nonzero weights are at index 61 — the track record starts
there.

## 5. Portfolio construction / position sizing

Continuous weights: SPY ∈ [0, 2.0] (up to 2× leverage on the Kelly leg),
BIL = 1 − w. The GZ multiplier scales the Kelly fraction down toward 0
as the drawdown approaches D — a gradual stop-loss, not a binary gate.
Long-only (Kelly clipped at 0; no shorting).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Drawdown at exactly D | m = 0 (fully cash; `d_t ≥ D − 1e-12`) |
| Kelly | capped at 2.0; NaN → 0; floored at 0 (long-only) |
| Final weight | clipped to [0, 2.0] |
| d_t | clipped to [0, D] before the multiplier |
| NaN return legs | carry equity and weight forward |

## 7. Warmup, validity, and start of track record

- `px = prices_daily[[SPY, BIL]].dropna(how="any")` — the 2026-10-13 audit
  fix: the old `dropna(how="all")` let the backtest start at SPY inception
  while BIL had no prices, so the cash leg earned a fabricated 0% for
  1993–2007. The honest backtest starts at BIL inception (2007-05-30).
- No `Algo`-level warmup is declared (`super().__init__(**kwargs)` with no
  warmup args); the 60-day Kelly window plus the explicit zeroing of the
  first 61 rows serves as the warmup.

## 8. Rebalance schedule and execution timing

- **Daily** rebalance, fully simulated day by day.
- The weight applied to day i's returns is decided from data through close
  i−1 (`kelly[i−1]`, drawdown on `equity[i−1]`) — the simulation already
  embeds a one-day decision lag, so there is no lookahead. `B_d[i]` is the
  position held across day i.
- Note: unlike the monthly strategies, this file does not rely on the
  runner's execution shift; the lag is intrinsic to the simulation loop.

## 9. Costs

No transaction costs, slippage, or fees modeled. Daily rebalancing of a
continuously-varying weight would incur material turnover costs in live
trading — not modeled.

## 10. Panel contract

`GrossmanZhouKelly` does **not** override `Algo.prepare_panel` — **default
contract** (runner trims to the common valid period). `run()` delegates
straight to `run_daily_direct(S)`, which applies
`dropna(how="any")` on the two tickers itself. No warmup history beyond
the 60-day Kelly window is needed, so pre-trim is harmless.

## 11. Reference results (for validation, not for fitting)

Honest window 2007-05-30 → 2026-10-12 (post-2026-10-13 fix):

- `gz_kelly_30`: **10.24% CAGR / 0.60 Sharpe / −25.82% MaxDD** (30% limit
  respected).
- `gz_kelly_20`: **6.69% CAGR / 0.49 Sharpe / −20.40% MaxDD** (20% limit
  **breached by 0.4pp** — estimated Kelly + daily rebalancing cannot
  guarantee the paper's continuous-time bound).
- `gz_kelly_50`: **12.98% CAGR / 0.65 Sharpe / −33.26% MaxDD** (50% limit
  respected).

⚠️ **Paper-map rows 207–209 are stale:** they still quote the pre-fix
(1993–2026, fabricated-cash) figures — 3.94%/0.73/−10.17% etc. — which the
file's docstring explicitly supersedes. Update the paper map before quoting.

## 12. Known deviations from the source

1. **Kelly is estimated** from trailing 60d mean/var (capped at 2×), not
   known as in the paper.
2. **Long-only** (paper allows the theoretical fraction; code clips at 0).
3. **The drawdown bound is not guaranteed** in discrete daily time:
   gz_kelly_20 breached its 20% limit by 0.4pp. (Memory: he declined fixes
   for the breach — documented as-is.)
4. HWM tracked on the strategy equity curve, per the paper.

## 13. Pseudocode

```
INPUT: daily closes for SPY, BIL; px = dropna(how="any")  (starts 2007-05-30)
r_spy, r_bil = daily simple returns
kelly[i] = clip( (mean(r_spy[i-60:i])*252) / (var(r_spy[i-60:i],ddof=1)*252),
                 upper=2.0 ) -> NaN->0 -> clip lower 0
equity[0] = 1; hwm = 1; w[0] = 0
for i in 1..n-1:
    if isnan(r_spy[i]) or isnan(r_bil[i]):
        equity[i] = equity[i-1]; w[i] = w[i-1]; continue
    d = clip(1 - equity[i-1]/hwm, 0, D)
    m = 0 if d >= D - 1e-12 else clip( (1 - (1-D)/(1-d)) / D, 0, 1 )
    w[i] = clip( kelly[i-1] * m, 0, 2.0 )
    equity[i] = equity[i-1] * (1 + w[i]*r_spy[i] + (1-w[i])*r_bil[i])
    hwm = max(hwm, equity[i])
B[SPY] = w; B[BIL] = 1 - w;  B.loc[:px.index[60]] = 0.0   # 60d warmup
X = close-to-close gross returns
```

## 12. Low-drawdown `_ext` modes (Nov 25, 2026, batch D1)

Same rule, same D, same Kelly estimator and drawdown-control simulation;
only the cash leg changes: `tickers = {"stocks": "SPY", "cash": "TBILL"}`,
where TBILL is the synthetic DTB3-accrued T-bill series (FRED DTB3,
monthly rate accrued at the prior month-end rate, spread geometrically
over the month's trading days — the `strategy_ivy.py` pattern; DTB3 in
`data/fred_cache.csv` covers 1954-01-04→2026-11-06). TBILL earns
1.52%/yr vs BIL 1.41%/yr over 2007-05-30→2026-11-23 (gross). The
runner's panel never contains TBILL; `run_daily_direct` injects it
before selecting legs and includes TBILL relatives in `res.X`.

| Mode | D | Cash | Throttle | Full window (total-return leg) | Overlap window 2007-08-23→2026-11-23 |
|---|---|---|---|---|---|
| `gz_kelly_30_ext` | 30% | TBILL | 0.5 (same as original) | 7.20% / 0.56 / −20.70% / −18.50%, 1993-04-26→2026-11-23 (CORRECTED from batch-trial 6.87% / 0.54 / −23.14% / −19.89% — see §12) | 7.39% / −20.02% / −18.58% vs original 7.57% / −20.12% / −18.69% (both throttled; pre-fix — post-fix overlap not re-measured) |
| `gz_kelly_50_ext` | 50% | TBILL | 1.0 | 9.88% / 0.54 / −42.51% / −38.69%, 1993-04-26→2026-11-23 | 11.40% / −28.89% / −26.92% vs original 11.71% / −29.06% / −27.10% |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (D1 batch trial: 55 ran, 0 omitted).
CORRECTION (combined merge trial, Nov 25-26, 2026: 482 ran, 0 omitted):
`gz_kelly_30_ext` is 7.20% / 0.56 / −20.70% / −18.50%, not the batch-trial
6.87% / 0.54 / −23.14% / −19.89%. The merged tree carries the D2 TBILL
throttle fix (`stress_overlay.py`: TBILL is now a safe ticker and the
preferred safe_col when BIL is absent), so freed weight lands in TBILL
instead of BIL for TBILL-leg modes. The overlap gap (−0.18pp) was measured
under the pre-fix throttle behavior; the post-fix overlap was not re-measured. The overlap
gaps are NOT a cash-yield effect: the pure DTB3-vs-BIL effect,
measured by running the `_ext` on the original's own short panel
(same drawdown state at the window start), is +0.05pp (`gz_kelly_30`)
and +0.03pp (`gz_kelly_50`). The rest is drawdown-state path
dependence — the `_ext` enters the overlap window having lived through
1993–2007 (incl. the 2000–02 bear), so its Grossman–Zhou multiplier
path differs on the shared window (mean |Δw| 0.062 for the 50 mode,
18.6% of days differ by > 0.05 in weight). Unthrottled, the 30 mode is
8.31% vs the original's 8.44% (clean −0.13pp); the throttle costs
−0.87pp on the original and −0.92pp on the `_ext`, so the as-run gap
(−0.18pp) is the clean effect plus a −0.05pp throttle interaction.
The throttled curves were reproduced from `run_daily_direct` +
`apply_stress_throttle` to 0.0 max |diff| against the runner's recorded
curves. Note (pre-fix behavior, batch-D1 trial): the throttle's freed weight
landed in BIL, not TBILL (`SAFE_TICKERS` had no TBILL entry — the freed
weight was swept to a new BIL column and earned BIL's return via
`_append_missing_relatives`). Since the D2 fix (merged Nov 25, 2026), TBILL
is a safe ticker and freed weight lands in TBILL for TBILL-leg modes — this
is why the combined-trial `gz_kelly_30_ext` figure (7.20%) differs from the
batch-trial figure (6.87%).
