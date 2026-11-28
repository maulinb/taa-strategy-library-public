# Implementation Spec — Breaking Bad Trends (Goulding–Harvey–Mazzoleni 2023)

**File:** `strategy_breakbadtrend.py` (class `BreakBadTrend`)
**Source:** Christian L. Goulding, Campbell R. Harvey & Michele G.
Mazzoleni, "Breaking Bad Trends", Financial Analysts Journal 80(1),
84–98 (2023). DOI: 10.1080/0015198X.2023.2270084. Open-access PDF read
Oct 13 2026 (incl. Appendix C mixing equations and Table E.1).
**Replication status:** VERIFIED SPEC — kSLOW=12/kFAST=2, four-state
definition, dynamic blend rule, and Appendix C mixing equations taken
from the paper. Labeled reconstruction only for: (a) ETF proxies for the
43 futures, (b) our evaluation window, (c) shorter warmup.
**Validation (paper, 43 futures, 1990–2022, unscaled):** Dynamic Sharpe
0.80 / avg excess 4.7% / worst DD −13.2% vs Static-12m 0.64 / 4.2% /
−18.8%; post-GFC 2009–2019 (10%-vol scaled): dynamic +3.4% vs static
+0.3% avg annual. Our ETF-proxy replication is directional-only —
compare the DYNAMIC-vs-STATIC GAP, not levels.
**Spec scope:** the two registry modes below.

## 1. Modes

| Mode | Rule |
|---|---|
| `breakbadtrend` | Dynamic: blend 12m/2m time-series momentum by observed market state, per-asset ex-ante mixing weights (the paper's repair) |
| `trend_plain` | Static 12m time-series momentum baseline: +1 if 12m slow ≥ 0 else −1 |

Both modes: `k_slow=12`, `k_fast=2`, `mix_refresh_months=30`,
`mix_min_phase_months=12`.

## 2. Universe (exact tickers and roles)

Per-mode `tickers` (role = asset class):
- `equities`: [SPY, EFA]
- `bonds`: [TLT, IEF]
- `commodities`: [GLD, DBC]

ETF proxies for the paper's 43 futures (A1). Weighting: equal weight
within each class, equal weight across the 3 classes — exactly the
paper's weighting (NOT inverse-vol).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner panel.
- **Risk-free (excess-return basis):** daily French RF from
  `data/french_rf_daily.parquet` (percent → decimal), compounded to
  monthly: `(1+rf_d).groupby(Period[M]).prod() − 1`, aligned to the
  excess-return months on Period[M] (NOT on timestamps — timestamp
  alignment silently zeroed 28.9% of months; fixed in code with an
  explicit comment).
- **Signal calendar:** monthly. Month-end = last row of each calendar
  month group. Excess returns, slow/fast means, and states are computed
  on months ≤ T only (no lookahead).
- **Code path note:** `run_daily_direct` computes monthly weights on the
  panel as passed in, then trims via `compute_valid_start_date`.
  `run()` strips to all-tickers-valid first. Under the current default
  panel contract (see §8) all monthly computation happens on the
  pre-trimmed panel.

## 4. Signal computation (per month-end T)

Let x_a(M) = monthly EXCESS return of asset a in month M
(total return − compounded French RF).

**Slow/fast (paper §5):**
- `slow_a(T) = mean(x_a(T−11 .. T))` — `rolling(12).mean()`.
- `fast_a(T) = mean(x_a(T−1 .. T))` — `rolling(2).mean()`.
- Zero signals are treated as nonnegative (A4): `sign` with 0 → +1.

**Four states (turning point = sign(slow) ≠ sign(fast)):**
- Bull: slow ≥ 0 and fast ≥ 0
- Correction: slow ≥ 0 and fast < 0
- Bear: slow < 0 and fast < 0
- Rebound: slow < 0 and fast ≥ 0
- State is observable at the beginning of month T+1; the position is
  held through it.

**Mixing parameters (paper Appendix C, Eqs 8–10), per asset, ex ante
through month T:**
- The state prevailing during month m is the state observed at the end
  of month m−1 (`states.shift(1)`); estimation uses inception-to-date
  data through T.
- `AVG[r|s]` = mean asset excess return over past months in state s;
  `AVG[r²|s]` likewise.
- `C = (FREQ[Bu]/FREQ[Bu∪Be])·AVG[r|Bu]/AVG[r²|Bu∪Be]
       − (FREQ[Be]/FREQ[Bu∪Be])·AVG[r|Be]/AVG[r²|Bu∪Be]`
  (code: `n_bube = len(r_bu)+len(r_be)`; `r2_bube = mean(r² over bull∪bear)`).
- `aCo = ½·(1 − AVG[r|Co] / (C·AVG[r²|Co]))`
- `aRe = ½·(1 + AVG[r|Re] / (C·AVG[r²|Re]))`
- Clipped to [0,1]; non-finite → 0.5. If C ≤ ~0 → (0.5, 0.5)
  (no-information fallback).
- **Exclusion:** if an asset has < 12 months in EITHER the correction or
  rebound phase, it is excluded that month (contributes 0; its class
  weight redistributes among included assets).
- **Refresh:** re-estimated every 30 months on inception-to-date data
  (`mix_refresh_months=30`); the estimates are held constant between
  refreshes (`mix_cache` per 30-month block).

**Directions (per asset, per month):**
- `trend_plain` (static): d = +1 if slow_s ≥ 0 else −1.
- `breakbadtrend` (dynamic): Bull → +1; Bear → −1;
  Correction → 1 − 2·aCo; Rebound → 2·aRe − 1.
  (Blend of slow/fast direction by state: with aCo=aRe=0.5 the
  turning-point direction is 0 — shrinks to 50/50 when uninformative.)

## 5. Portfolio construction (per month-end T)

- Weight per asset: `w_a = (1/3)·(1/n_avail_in_class)·d_a`
  (1/n_class × 1/class-count × direction). Long/short allowed.
- **Gross-leverage guard:** Σ|w| ≤ 1.0 enforced in code (tolerance
  1e-9; `RuntimeError` on breach).
- Excluded assets (dynamic, insufficient phase history) get 0 — the
  class's 1/3 sleeve is split among the included names.
- Daily execution: monthly weights reindexed to the union of monthly
  and daily indices, forward-filled, reindexed to daily, `fillna(0.0)`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Zero slow/fast | Treated as nonnegative (bull/rebound side), per paper's ≥ 0 convention |
| Mixing ties / boundary | `clip(0,1)`; equality at bounds passes |
| C ≤ 0 or non-finite | Fall back to (0.5, 0.5) |
| Phase-history shortfall | Asset excluded that month (weight 0) |
| Gross leverage | Hard cap 1.0 (raises, never renormalizes) |

## 7. Gates/filters

None beyond the state machinery and the per-asset exclusion rule. No
volatility targeting (the paper scales to 10% vol in one exhibit; this
implementation is unscaled).

## 8. Warmup, validity, and start of track record

- **Signal warmup:** 12 months for slow/fast (`min_history_months =
  k_slow + 1 = 13` on the Algo base). The dynamic mode additionally
  needs 12 months in EACH of the correction and rebound phases per
  asset — the binding constraint (measured: `breakbadtrend` starts
  2017-02-28 vs `trend_plain` 2007-02-28).
- `compute_valid_start_date`: static → first month-end with all states
  non-NaN; dynamic → first month-end where the mixing estimation leaves
  ≥ 1 included asset in EVERY class (then valid from that month onward).
- **Panel contract (Oct 18, 2026) — CODE FOLLOW-UP PENDING:** bucket (b)
  of the pre-trim analysis. The 12-month slow mean and the inception-
  to-date mixing estimation both consume pre-trim month-ends; the
  runner's default `dropna(how="any")` trim destroys that history and
  delays/corrupts the first live signals vs the strategy's own logic.
  **Recommended contract: full untrimmed panel in (compute-first, trim
  after)** — the strategy already trims its own track record in
  `run_daily_direct`; it needs a `prepare_panel` override returning the
  panel untrimmed. Runner change → branch + PR + Maulin's merge per
  §7.1. DO NOT modify code in this task.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Fully rebalanced each month-end (mixing
  estimates refresh every 30 months; weights recomputed monthly).
- **Signal → execution:** Convention A — `B_d[t]` = weights decided at
  month-end close *t*; the runner's `B.shift(1)` applies the one-day lag.
  Positions effective the first trading day of month M+1, held all month.

## 10. Worked example

Month-end T. For SPY: slow = +0.8%/mo (12m mean excess), fast =
−1.2%/mo → Correction. Mixing for SPY: aCo = 0.35 → direction
d = 1 − 2·0.35 = +0.30. Equities class has 2 assets both included →
SPY weight = (1/3)·(1/2)·0.30 = +0.05; EFA in a Bull state gets
(1/3)·(1/2)·1.0 = +0.1667. Bonds/commodities analogous; total gross ≤ 1.
In `trend_plain`, SPY's slow ≥ 0 → d = +1 → weight +0.1667.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_breakbadtrend.py`):

- `breakbadtrend`: **4.07% CAGR / 0.48 Sharpe / −14.51% MaxDD**
  (2017-02-28 → 2026-10-16).
- `trend_plain`: **3.78% CAGR / 0.43 Sharpe / −21.40% MaxDD**
  (2007-02-28 → 2026-10-16).

Directional check (paper): dynamic beats static on Sharpe and drawdown
(0.48 > 0.43; −14.51% vs −21.40%) — the gap, not the level, is the
validation target. Compare only on overlapping windows (dynamic starts
a decade later).

## 12. Known deviations from the paper

1. **ETF proxies (A1):** 6 ETFs for the paper's 43 futures — equal
   within class / equal across classes, exactly the paper's weighting.
2. **Evaluation window (A2):** starts when ETF data + mixing allow (vs
   paper's 1990–2022 futures).
3. **Excess basis (A3):** French daily RF compounded to monthly (same
   T-bill-excess family as the paper).
4. **No vol scaling:** the paper's 10%-vol-scaled exhibit is not
   replicated; this implementation is unscaled.

## 13. Pseudocode

```
INPUT: daily closes for SPY,EFA,TLT,IEF,GLD,DBC; French daily RF
rets_m = month-end pct changes; rf_m = (1+rf_d) compounded per Period[M]
exc_m = rets_m - rf_m                        # aligned on Period[M]
slow = exc_m.rolling(12).mean(); fast = exc_m.rolling(2).mean()
signs: 0 -> +1
state: bull/correction/bear/rebound from sign agreement
for each month-end T:
    if dynamic and (first or 30 months since last refresh):
        mix[a] = Appendix-C (aCo,aRe) per asset, ex ante through T,
                 excluding assets with <12 months in Co or Re
    for each class (1/3 sleeve), each included asset a:
        d = +1/-1 (static: sign(slow))
        d = +1 (bull), -1 (bear), 1-2*aCo (correction), 2*aRe-1 (rebound)  # dynamic
        w[a] = (1/3)*(1/n_included_in_class)*d
assert sum(|w|) <= 1.0
trim track record to compute_valid_start_date; ffill monthly weights to daily
weights decided at month-end T; effective next trading day (runner shift)
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none — the `n_bube` denominator matches the paper's FREQ[Bu|Be] notation
(bull-OR-bear count), verified against the docstring formula.
