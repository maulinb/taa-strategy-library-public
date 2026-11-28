# Implementation Spec — Diversified Dual Momentum (Newfound)

**File:** `strategy_diversifieddm.py` (class `DiversifiedDualMomentum`)
**Source:** Corey Hoffstein / Newfound Research, "Fragility Case Study:
Dual Momentum GEM" (Jan 2019):
https://blog.thinknewfound.com/2019/01/fragility-case-study-dual-momentum-gem/amp/
(saved: `docs/literature/web/diversifieddm-thinknewfound/paper-page.pdf`,
2026-10-17). Also: AllocateSmartly "Asset Allocation Roundup — Jan 2019";
Gary Antonacci, "Dual Momentum Investing" (the GEM decision tree).
**Replication status:** verified replication of the public spec
(per-sleeve validation in `main()`).
**Spec scope:** the `DiversifiedDualMomentum` class and its single
registry mode (`ddm_standard`).

## 1. Modes

| Mode | Sleeves | Lookbacks | Risky pair | Safety | Filter reference |
|---|---|---|---|---|---|
| `ddm_standard` | 7 equal | 6, 7, 8, 9, 10, 11, 12 months | SPY vs EFA | AGG | BIL |

Single mode. The registry entry carries `lookbacks=(6..12)`,
`risky=("SPY","EFA")`, and the `safety: AGG` / `cash: BIL` roles. Passing
`lookbacks=(k,)` builds a single-lookback sleeve (used for validation
only — with one sleeve there is nothing to rebalance, so it reduces to
plain GEM(k)).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Description |
|---|---|---|
| `risky` | `SPY` | US stocks (relative-momentum candidate) |
| `risky` | `EFA` | International stocks (relative-momentum candidate) |
| `safety` | `AGG` | Aggregate bonds (absolute-filter fallback) |
| `cash` | `BIL` | T-bill total return = the absolute-momentum reference |

Full traded universe = `SPY, EFA, AGG, BIL` (`required_tickers()` returns
exactly this). `investable` is the sorted set.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`).
- **Monthly closes:** last daily observation of each calendar month
  (`groupby(period).tail(1)` on the daily index).
- **Lookback returns:** `px.pct_change(lb)` on the monthly closes — the
  lb-month total return to each month-end (dividends via auto_adjust).
- **Absolute filter reference:** the BIL total return over the *same*
  lookback as the sleeve (Newfound's charts used a T-bill index; BIL is
  this library's standard proxy — assumption A2).
- `run()` strips via `strip_until_all_tickers_valid`; `min_history_months`
  = max(lookbacks) + 1 = 13.

## 4. Signal computation (per signal date T, per sleeve k)

For each sleeve k ∈ {6,…,12} and each month-end T with at least k monthly
observations (`for i in range(lb, len(idx))`):

**Step 1 — relative momentum.** Compute the k-month total returns of SPY
and EFA to T; `winner` = the higher (`idxmax`; NaN candidates dropped; if
both NaN or the BIL reference is NaN → no signal for this sleeve/month).

**Step 2 — absolute momentum.** `excess = winner_k-month_return −
BIL_k-month_return`. If `excess > 0` (strict — assumption A3: a zero excess
holds AGG) → sleeve holds `winner`; else → sleeve holds **AGG**.

`H_sig[sleeve][T]` = the chosen asset, held during the month ending at the
*next* month-end. Signals are computed at month-end T and apply to the
following month (no lookahead).

## 5. Portfolio construction

**Sleeve weights (annual reset, A1):** `W[sleeve][m]` = the sleeve's weight
*during* the month ending at m. Each January the seven sleeves reset to
1/7; within the year each sleeve compounds independently and weights drift:

- `R[s][m]` = sleeve s's return during month m (of the asset chosen at the
  prior month-end; NaN where no signal).
- `E[s][m]` = within-year cumulative sleeve equity
  (`(1+R.fillna(0)).groupby(year).cumprod()`), with `E_prev` reset to 1.0 at
  each January (`E.shift(1)` with new-year rows set to 1.0).
- `W[s][m] = E_prev[s][m] / mean_s(E_prev[s][m]) / 7` — normalized so the
  seven sleeves sum to 1.0 during every month.

**Composite daily weights B_d** (this is the subtle part — replicate
exactly):

- On a signal month-end t (all seven sleeves have a signal):
  `B_d[t] = W[:, t_next] @ onehot(assets)` — the *next* month's start
  allocation, undrifted (Convention A: decided at close t). For the
  trailing partial month, sleeves keep drifting from t
  (`Ws = (E[t]/mean(E[t]))/7`).
- On other trading days d in (t, t_next]: the governing month's allocation
  **drifted** by each sleeve's cumulative gross return since month start:
  `w_s = Ws × cumprod(X_d[days, sleeve_assets])`, renormalized to sum 1.0,
  then `B_d[days] = w_s @ onehot`. Within a month the composite's asset
  weights drift with relative sleeve performance — the composite is seven
  buy-and-hold sleeves between annual resets, not a monthly-rebalanced
  blend.
- Days before the first valid signal month stay 0.0.
- Active rows are asserted to sum to 1.0 (`np.isclose`, atol=1e-10) or
  `RuntimeError`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Relative-momentum tie | `idxmax` → first in `risky` order = **SPY** wins ties |
| Absolute filter | Strict `excess > 0` → winner; zero or NaN → **AGG** |
| Missing sleeve signal | Sleeve/month skipped (`H_sig` NaN); the month-end row is skipped entirely if any sleeve lacks a signal (`hrow.isna().any() → continue`) |
| January reset | Sleeve equities reset to 1.0 at each calendar-year start (A1); drift within the year |
| Trailing partial month | Sleeves keep drifting from the last signal (no reset) |

## 7. Annual sleeve-reset mechanics (A1 — detail)

"Rebalanced annually" (Newfound) is implemented as: at each January, every
sleeve's within-year equity restarts at 1.0, so all seven sleeves re-enter
at exactly 1/7. Within the year, no rebalancing occurs — a sleeve that
picked the winning asset grows relative to the others, and the composite's
month-start weights `W` reflect that drift. A builder must NOT
monthly-rebalance the sleeves to 1/7: the within-year drift is the specified
behavior, and the daily B_d drift math (§5) follows from it. The January
reset uses calendar years on the month-end index.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12 monthly observations (max lookback); `compute_valid_start_date`
  returns `idx[12]` — the 13th month-end of the passed panel. `run()` strips
  to the first all-four-valid date first (BIL inception 2007-05-30), so the
  reference start is **2008-05-30**.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The trim binds on BIL's inception; the strategy's own `run()`
  performs the identical strip (`strip_until_all_tickers_valid`), and the
  12-month lookback at the first signal needs closes back to May 2007 —
  all present post-trim (AGG from 2003, EFA from 2001, SPY from 1993).
  No warmup history is destroyed (bucket (a)).

## 9. Rebalance schedule and execution timing

- **Signal rebalance:** monthly — each sleeve re-selects its asset at every
  month-end for the following month.
- **Sleeve rebalance:** annually (January) back to 1/7; drift within the
  year (§7).
- **Signal → execution:** Convention A — `B_d[t]` on a signal month-end is
  the *next* month's start allocation decided at close t; the runner's
  `B.shift(1)` executes it on the next trading day (T+1). Intra-month,
  B_d holds drifted (not target) weights.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

Suppose at month-end T the 12-month sleeve (k=12) sees: SPY +14%, EFA +9%,
BIL +4% (12m total returns). Relative: SPY wins. Absolute: 14% − 4% =
+10% > 0 → sleeve holds **SPY** next month. The 6-month sleeve sees SPY
−6%, EFA −2%, BIL +2%: relative EFA wins; absolute −2% − 2% = −4% < 0 →
sleeve holds **AGG**. Each sleeve decides independently; the composite for
the next month is the drifted 1/7-weighted blend of the seven sleeves'
picks. If it is January, all sleeves reset to exactly 1/7 first.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, T+1 execution, window 2008-05-30 → 2026-10-16):

- `ddm_standard`: **7.16% CAGR / 0.61 Sharpe / −22.48% MaxDD**

`main()` additionally validates each single-lookback sleeve against
Newfound's 2009–2018 window and prints the composite vs the median-of-specs
comparison (composite Sharpe above / MaxDD better than the median sleeve —
the diversification-across-lookbacks effect). Drawdown anatomy: no
strategy-specific episodes measured yet ("needs review" in the file);
expect GEM-like drawdowns (absolute-filter lag) with shallower whipsaw than
single-lookback GEM.

## 12. Known deviations from the paper / write-up

1. **A1:** annual reset implemented as January 1/7 reset with within-year
   drift (Newfound: "rebalanced annually" — the intra-year convention is
   ours).
2. **A2:** BIL total return as the T-bill reference (Newfound's charts used
   a T-bill index).
3. **A3:** absolute filter is strict `> 0` on the excess return; zero excess
   holds AGG.
4. **A4:** monthly total returns from month-end closes (dividends via
   yfinance auto_adjust).
5. **Execution timing:** T+1 (library convention); the write-up describes
   month-end signals applying to the following month, which matches.

## 13. Pseudocode

```
INPUT: daily adjusted closes P for SPY, EFA, AGG, BIL
MTH = last daily close of each calendar month
for each sleeve k in {6,7,8,9,10,11,12}:
    for each month-end T with ≥ k prior month-ends:
        rSPY, rEFA = k-month total returns to T;  rBIL = BIL k-month return to T
        if any NaN:  no signal; continue
        winner = SPY if rSPY ≥ rEFA else EFA        # ties → SPY
        H_sig[k][T] = winner if (r_winner − rBIL) > 0 else AGG
for each sleeve k, each month m:
    R[k][m] = return during m of H_sig[k][prev month-end]      # NaN if no signal
    E[k][m] = within-calendar-year cumprod(1 + R)              # reset to 1.0 each January
    W[k][m] = (E_prev[k][m] / mean_k(E_prev[k][m])) / 7        # sleeve weight during m
# Daily composite (Convention A):
for each signal month-end t (all 7 sleeves valid):
    B_d[t] = W[:, t_next] @ onehot(sleeve assets)             # next month's start allocation
    for each trading day d in (t, t_next]:
        w_s = W[:, t_next] × cumprod(sleeve gross returns t→d);  renormalize to 1.0
        B_d[d] = w_s @ onehot(sleeve assets)                  # drifted weights
each signal takes effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
