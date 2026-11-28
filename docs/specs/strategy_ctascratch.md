# Implementation Spec — CTA from Scratch (minimal educational trend-following CTA)

**File:** `strategy_ctascratch.py` (class `CTAFromScratch`)
**Source:** "Trend Following Made Easy: How to Create a CTA from Scratch" (2023) —
educational reference implementation of a minimal CTA: time-series momentum
signals across a multi-asset universe, vol-targeted position sizing,
portfolio-level vol target.
**Replication status:** LABELED RECONSTRUCTION — the source spec is concept-level
(signal family + sizing philosophy); all exact parameters below are the
implementer's documented assumptions (A1–A6 in the file), not published values.
**Spec scope:** the single `ctascratch` registry mode.

## 1. Modes

| Mode | label | signal_months | vol_days | port_vol_target | scale_lo | scale_hi |
|---|---|---|---|---|---|---|
| `ctascratch` | CTA from Scratch (12m TSMOM, inv-vol sizing, 10% port vol target) | 12 | 60 | 0.10 | 0.25 | 2.0 |

`from_registry` also accepts per-call overrides (`assets`, `cash`,
`signal_months`, `vol_days`, `port_vol_target`, `scale_lo`, `scale_hi`); the
runner uses registry defaults. `PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

**Risk assets (7):** `SPY` (US equity), `EFA` (intl equity), `TLT` (long
Treasuries), `IEF` (intermediate Treasuries), `GLD` (gold), `DBC` (broad
commodities), `VNQ` (REITs) — in this order.
**Cash leg:** `BIL` (1–3 Month T-Bill ETF) — holds the residual
`1 − Σ w_assets`, which may be negative (funded) or exceed 1 (net-short book).

Full traded universe = the 8 tickers. `required_tickers()` returns all 8.
`run()` strips the panel to the first date on which all 8 are valid
(`strip_until_all_tickers_valid`); the binding ticker is **BIL**
(inception 2007-05-30).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (total-return basis; e.g. Yahoo
  `auto_adjust=True`). All signals and returns are computed from adjusted
  closes.
- **Month-end calendar:** for each calendar month, the signal observation is
  the **last row of the daily panel within that month** among rows where at
  least one ticker is non-NaN (`groupby(index.to_period("M")).tail(1)` on
  the not-all-NaN rows). On a trading-days-only panel this is the last
  trading day of the month.
- **Signal uses information through the month-end close inclusive.**
  Positions decided at month-end T are held during month T+1
  (Convention A — the runner applies the one-day execution lag via
  `B.shift(1)`; `run_daily_direct` returns decision-date weights, see §9).
- **No forward-fill of prices in signal computation.** Month-end prices are
  the raw last observations.

## 4. Signal computation (per signal date T)

Let C_i(T) be the month-end close of asset i on signal date T
(risk assets only; BIL is not signaled).

**Step 1 — 12-month time-series momentum (A1):**

MOM_i(T) = C_i(T) / C_i(T−12) − 1

i.e. `prices_m[assets].pct_change(12)`, a 12-month total return.
Requires 12 valid trailing month-end closes; undefined → the asset is
skipped for that month (its signal row entry is dropped, contributing 0).

**Step 2 — momentum sign (A5):**

sig_i(T) = sign(MOM_i(T)), with **exactly 0.0 mapped to +1.0** (flat 12m
→ treated as long — a deterministic tie-break; rare with real data).

The strategy is long/short: negative 12m return → short position.

**Step 3 — trailing 60-day annualized volatility (A2):**

σ_i(T) = std(daily simple returns over the last 60 trading days through T)
× √252

(`rets_d.rolling(60).std() * sqrt(252)`, default `min_periods=60`.)
Sampled at month-end and reindexed onto the month-end calendar. If σ is
missing or non-positive for an asset at T, **assume σ = 0.20 (A6)** rather
than dropping the asset (binds only in the first months after inception).

**Step 4 — inverse-vol raw weights:**

budget = port_vol_target / √N,  N = 7 → budget ≈ 0.03780

w_i^raw(T) = sig_i(T) × budget / σ_i(T)

Each asset gets a vol budget of 10%/√7 so that uncorrelated assets aggregate
to roughly the 10% portfolio target.

**Step 5 — portfolio-level vol targeting (A3, A4):**

Using the raw weights, compute the trailing-60-trading-day realized
annualized volatility of the hypothetical portfolio:

port_rets = daily returns of the 7 assets over the 60 trading days ending
at T (`.loc[:T].tail(60)`)
port_vol(T) = √[ Σ_d (port_rets_d · w^raw)² / len(port_rets) ] × √252

(`np.nansum` over squared portfolio daily returns; divisor = number of
rows, normally 60.) Then:

scale(T) = clip(port_vol_target / port_vol(T), 0.25, 2.0)

applied only if at least one raw weight is non-zero and port_vol is finite
and > 1e-8; otherwise scale = 1. Final asset weights:

w_i(T) = w_i^raw(T) × scale(T)

**Step 6 — cash sleeve:**

w_BIL(T) = 1.0 − Σ_i w_i(T)

No constraint is imposed: the cash leg may be negative (the long/short book
is funded) or above 1.0. There is no sum-to-1 assertion on the portfolio —
the only guard is the gross-leverage guard (§6).

## 5. Portfolio construction (per signal date T)

- 7 risk assets: weights from §4 (long/short, inverse-vol sized,
  portfolio-vol-target scaled).
- BIL: residual 1 − Σ w_assets.
- Fully rebalanced every month (weights recomputed from scratch each
  signal date, whether or not positions changed).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 12m return exactly 0.0 | Sign mapped to **+1.0** (long), not 0 |
| Missing/non-positive 60d vol | Assume **σ = 20%** annualized (A6) |
| Gross leverage | Σ\|w_assets\| > 4.0 at any date → hard `RuntimeError` (long/short allowed below that) |
| Cash residual | Unconstrained — may be negative or > 1 |

## 7. Gates/filters

None. There is no trend filter, no stop-loss, no regime gate. The only
risk controls are the inverse-vol sizing, the portfolio vol target, and
the [0.25, 2.0] scale clip (A4).

## 8. Warmup, validity, and start of track record

- `min_history_months = signal_months + 3 = 15` (class-level warmup
  parameter).
- A month-end signal is live iff **all 7 risk assets have valid 12m
  momentum AND valid 60d month-end vol** on that date
  (`compute_valid_start_date`: `mom.notna().all(axis=1) &
  vol_m.notna().all(axis=1)`; first such month-end). The 60d vol additionally
  needs 60 trading days of daily history before the first valid month for
  the portfolio-vol scale.
- The reported track record starts at that first valid signal's month-end
  and is forward-filled to daily; the runner's one-day lag makes positions
  effective the next trading day. Reference data: 2008-05-30
  (= BIL inception 2007-05-30 + 12 months of momentum history).
- **Panel contract:** DEFAULT — the runner trims the panel to the first
  common-valid date before the strategy runs. This is benign here: the
  binding ticker (BIL) has no pre-trim history to destroy, and the 12-month
  momentum / 60-day vol warmups are counted from the trim date, which
  coincides with BIL's inception. No warmup-correct override is needed.
  (The analysis in `~/workspace/pretrim_analysis.md` found the trim
  destructive only when a strategy needs history *before* the first
  all-valid date; this strategy needs none.)

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, full rebalance every month.
- **Signal → execution:** `run_daily_direct` returns **decision-date
  weights**: `B_d.loc[t]` is the target decided at close t (Convention A).
  The consumer (library runner) applies `B.shift(1)` before daily returns,
  so each month-end signal takes effect on the **next trading day** and is
  held (forward-filled) until the next signal. Standalone
  `AlgoResult.equity` is not timing-safe — always shift B by one day.
- Daily returns accounting: r(d) = Σ_i B_d,i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example (illustrative, not backtest output)

At month-end T, N = 7, budget = 0.10/√7 ≈ 0.03780. Suppose:

| Asset | 12m ret | sign | 60d ann vol | raw w = sign×0.0378/σ |
|---|---|---|---|---|
| SPY | +15% | +1 | 16% | +0.2363 |
| TLT | −4% | −1 | 8% | −0.4725 |
| GLD | +22% | +1 | 19% | +0.1989 |
| (4 others) | … | … | … | +0.10 net |

Raw book: Σw ≈ +0.163 (net long). Trailing-60d realized vol of the raw
book = 12% → scale = clip(0.10/0.12, 0.25, 2.0) = 0.833. Final asset
weights ≈ raw × 0.833 (Σ ≈ +0.136); **BIL = 1 − 0.136 = 0.864**.
These weights take effect the next trading day and are held all month.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`,
matched by File column):

- `ctascratch`: **7.47% CAGR / 0.63 Sharpe / −28.04% MaxDD**
  (2008-05-30 → 2026-10-16).

No published figures exist for this educational spec (labeled
reconstruction); the numbers above are the library's own measurement.

## 12. Known deviations / assumptions

1. **All parameters are the implementer's choices (A1–A6):** 12m signal
   (Moskowitz-Ooi-Pedersen horizon), 60d vol window, 10% vol target (CTA
   industry anchor), [0.25, 2.0] scale clip, zero-return → long, missing
   vol → 20%. None come from the source.
2. **Execution timing:** the source spec is silent; this implementation
   uses the library's Convention A (signal at close T, effective T+1).
3. **Cash sleeve unconstrained:** the source's cash treatment is
   unspecified; here BIL = 1 − Σw_assets can go negative.
4. Standalone `main()` downloads via yfinance and applies a weekday
   filter; the library path uses the runner panel.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 8 tickers (runner pre-trimmed to first all-valid date)
M = last panel row of each calendar month                     # month-end closes
for each signal date T in M:
    MOM[i] = C[i](T)/C[i](T-12) - 1 for each of the 7 risk assets   # skip asset if undefined
    sig[i] = sign(MOM[i]); 0.0 -> +1.0
    sig60[i] = std(daily returns over last 60 trading days through T) * sqrt(252)
    if sig60[i] missing or <= 0: sig60[i] = 0.20
    budget = 0.10 / sqrt(7)
    w_raw[i] = sig[i] * budget / sig60[i]
    port_rets = daily returns .loc[:T].tail(60)
    port_vol = sqrt( nansum((port_rets @ w_raw)^2) / len(port_rets) ) * sqrt(252)
    scale = clip(0.10 / port_vol, 0.25, 2.0)      # if computable, else 1
    w[i] = w_raw[i] * scale
    w[BIL] = 1.0 - sum(w[assets])
    assert sum(abs(w[assets])) <= 4.0            # hard error otherwise
    emit w as decision-date weights for T
# consumer: B_d = monthly weights ffilled to daily; positions effective next trading day via B.shift(1)
# daily return: r(d) = sum_i B_d[i](d-1) * (P[i](d)/P[i](d-1) - 1)
```
