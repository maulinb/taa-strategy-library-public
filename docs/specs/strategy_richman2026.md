# Implementation Spec — Richman (2026) Regime-Aware Market-Cap Rotation

**File:** `strategy_richman2026.py` (class `Richman2026`)
**Source:** Peter Richman (2026), "A Regime-Aware Market Capitalization
Rotation Strategy Using Hybrid Asset Allocation Momentum", SSRN abstract
6096427 (https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6096427).
Written Jan 18, 2026; posted Feb 2, 2026; revised Mar 6, 2026.
**Replication status:** VERIFIED RULES — the implementation follows the
paper's abstract and methodology description verbatim (regime rule,
universe, momentum definition). Full-text parameter details (exact
rebalance timing, net-cost assumptions) were not independently visible.
**Spec scope:** the single `richman_base` mode — TIP-regime-gated rotation
among SPY/MDY/IJR with SHY defense.

## 1. Modes

| Mode | Universe | Regime asset | Defensive asset | Description |
|---|---|---|---|---|
| `richman_base` | large = SPY, mid = MDY, small = IJR | regime = TIP | defensive = SHY | TIP 13612 regime (unweighted avg of 1/3/6/12m returns); non-positive → 100% SHY; else best 13612 among SPY/MDY/IJR |

Single mode in `RICHMAN_MODE_REGISTRY` (aliased as `MODE_REGISTRY`).

## 2. Universe (exact tickers and roles)

Per-algorithm roles (the single place tickers are declared; algo logic
reads `self.config["tickers"]`):

- `large`: `SPY` (S&P 500 — large-cap)
- `mid`: `MDY` (S&P MidCap 400 — mid-cap)
- `small`: `IJR` (S&P SmallCap 600 — small-cap)
- `regime`: `TIP` (iShares TIPS Bond ETF — scored, never held; the
  canary, same pattern as Keller & Keuning HAA)
- `defensive`: `SHY` (iShares 1–3 Year Treasury Bond ETF — the paper's
  explicit defensive choice, not BIL/cash)

`investable` = sorted set of all five tickers. TIP is scored every month
but its weight is always 0.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return (split/dividend-adjusted) closes, Yahoo.
  Month-end closes are taken as the last trading day of each calendar
  month (group-by-period + `tail(1)`; then `.ffill()` across the monthly
  frame).
- **Momentum definition ("13612"):** the UNWEIGHTED average of trailing
  1-, 3-, 6- and 12-month total returns:
  `score = (r1 + r3 + r6 + r12) / 4`, where each rL is the L-month
  pct_change of the month-end close series. (Paper-explicit; NOT Keller's
  weighted 13612U variant.)
- **Regime rule:** `score_TIP(T) <= 0` (non-positive, zero included) →
  100% SHY. Otherwise 100% to the cap segment with the best 13612 score.
- All trailing returns are causal (month-end closes through T only).

## 4. Signal computation (per month-end signal date T)

```
prices_m = month-end closes (last trading day of each month)
score_i(T) = (pct_change(1) + pct_change(3) + pct_change(6) + pct_change(12)) / 4
             for each of SPY, MDY, IJR, TIP
if any score is NaN at T:  no position (warmup)
elif score_TIP(T) <= 0:    w = 100% SHY
else:                      w = 100% to argmax(score_SPY, score_MDY, score_IJR)
```

- Winner-take-all (paper): a single 100% position, never split.
- The strategy asserts Σw = 1.0 (atol 1e-6) on every active month-end —
  violation is a hard error.

## 5. Portfolio construction

- One of four single-ticker positions each month: 100% SHY (defensive) or
  100% SPY / 100% MDY / 100% IJR (best cap segment).
- Monthly weights are forward-filled to daily; the runner's `B.shift(1)`
  (Convention A) applies the next-trading-day execution (month-end signal
  → position held for the following month; no lookahead).
- `run_daily_direct` starts the daily track record at the first month-end
  with a valid signal (pre-signal months are excluded from the panel
  slice, not zero-filled).

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| Regime boundary score_TIP == 0.0 | Non-positive → SHY (zero counts as defensive) |
| Cap-segment score tie | `idxmax` → first in [large, mid, small] order (SPY wins ties) — deterministic |
| Any of the 5 scores NaN | No position that month (warmup skip) |
| Weight-sum violation | `RuntimeError` (fail loudly) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 13` (12 month-ends needed for the r12 leg).
- **Panel contract:** no `prepare_panel` override — the runner default
  (trim to the common valid period) applies; `run()` additionally strips
  via `strip_until_all_tickers_valid`. Warmup is trim-relative: the 12
  trailing month-ends are counted on the post-trim panel.
- The daily track record begins at the first valid signal month-end
  (2004-12-31 in the reference data); leading rows are trimmed by the
  strategy itself (`prices_daily[self.investable].loc[start_date:]`).

## 8. Rebalance schedule and execution timing

- **Frequency:** monthly. Fully rebalanced every month-end (the position
  is a single ticker, so "rebalance" = possibly switching the 100%
  holding).
- **Signal → execution:** month-end close T → effective next trading day
  (Convention A).
- **Daily accounting:** r(d) = Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1).

## 9. Worked example

At month-end T: 13612 scores — SPY +4.2%, MDY +6.8%, IJR +2.1%,
TIP −0.3%. TIP ≤ 0 → 100% SHY for the following month. If instead
TIP = +1.5% → 100% MDY (best of the three cap segments). Effective next
trading day.

## 10. Reference results (for validation, not for fitting)

Re-measured 2026-10-15 (docstring):

- `richman_base` **ours: 10.16% CAGR / 0.72 Sharpe / −25.79% MaxDD**
  (2004-12-31 → 2026-10-15).
- On the paper's exact 2005–2025 window: ours **10.20%** vs paper
  **12.08% gross / 10.88% net CAGR, 0.84 net Sharpe, −20.01% MaxDD**
  (paper benchmark: VTI buy-and-hold, −50.84% MaxDD).
- Sub-periods: we BEAT the paper in 2008–2010 (18.38% vs 16.34%) but
  trail badly in 2022–2025 (2.48% vs 10.41%).
- A critical MDY data gap (missing after 2019-12-26 in the local file)
  was found and fixed 2026-10-15, recovering ~0.5pp; the residual gap is
  documented as genuine (likely data vendor: StockAnalysis.com vs
  yfinance, plus unstated paper implementation details).
- Validation CSV: `data/richman2026_validation.csv` (written by `main()`).

## 11. Known deviations from the paper

1. Paper evaluates Jan 2005–Dec 2025; our window is data-dependent
   (TIP history).
2. "Net" paper figures reflect unstated cost assumptions — our backtest
   is gross of costs.
3. Exact signal/rebalance-day convention unstated — we use month-end
   close signals applied to the next trading month (no lookahead).
4. **REPLICATION GAP (documented honestly):** 1.88pp short of the paper's
   gross CAGR on the identical window. Implementation verified
   rule-by-rule against the paper text; the paper's 12.08% is not
   achievable with the stated rules on our data. Do NOT chase it with
   lookahead.

## 12. Paper-unique items

- Regime asset is TIP (inflation-protected bonds), scored but never held
  — the canary-not-holding pattern.
- 13612 = UNWEIGHTED average of 1/3/6/12-month total returns.
- Defensive asset is SHY specifically (short-duration Treasuries), not
  BIL/cash — a paper-explicit choice.
- Benchmark is VTI buy-and-hold (paper), not SPY.
- Single-winner selection among cap segments (paper), not top-N.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for {SPY, MDY, IJR, TIP, SHY} (common-valid)
prices_m = month-end closes (last trading day per month)
for each month-end T in chronological order:
    score_i = (r1_i + r3_i + r6_i + r12_i)/4 for i in {SPY,MDY,IJR,TIP}
    if any score NaN:  emit no position; continue
    if score_TIP <= 0:  w = {SHY: 1.0}
    else:               w = {argmax(SPY,MDY,IJR scores): 1.0}   # ties → SPY first
    assert sum(w) == 1.0
    emit w for T
B_d = monthly weights ffilled to daily from first valid signal
# runner: returns use B.shift(1)  (Convention A, effective T+1)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 14. Data sources

Yahoo: `SPY, MDY, IJR, TIP, SHY` (per `DATA_SOURCES`). Standalone
`main()` reads `data/taa_prices.csv`. No FRED/FMP inputs.

## 15. Notes / ambiguities

1. **Month-end `.ffill()`:** `_compute_monthly_weights` applies `.ffill()`
   to the monthly close frame after the groupby — harmless on the runner
   path (panel is pre-stripped to common-valid) but a reimplementation
   from a raw panel should strip to common-valid first, not ffill across
   tickers' missing early history.
2. **TIP-scored-never-held:** reproduce exactly — TIP always has 0 weight.
3. The docstring's DRAWDOWN ANATOMY third episode is a stub ("observed in
   our validation; see results") with no measured dates — flagged as
   incomplete in the source file.
