# Implementation Spec — Defensive Absolute Return (quality/low-vol + overlay)

**File:** `strategy_defabsret.py` (class `DefensiveAbsoluteReturn`)
**Source:** Cavaglia et al. (2022), defensive absolute-return portfolio
construction, via the FAJ 2026 survey (concept-level spec).
**Replication status:** LABELED RECONSTRUCTION — the authors' exact factor
definitions, screens, and overlay rules are not available; only the
concept: "low-beta, quality-tilted equity selection with a
volatility/drawdown control overlay". **Every threshold below is the
implementer's practitioner choice**, documented as such. Do not attribute
the numbers to Cavaglia et al.
**Spec scope:** the single mode `defabsret`.

## 1. Modes

| Mode | label |
|---|---|
| `defabsret` | Defensive Absolute Return (quality/low-vol S&P 500 + vol-target/drawdown overlay) |

Parameters (module constants): `TOPN_QUALITY = 50`, `TOPN_FINAL = 25`,
`VOL_WINDOW = 60`, `VOL_TARGET = 0.10`, `VOL_TARGET_WINDOW = 20`,
`DD_WINDOW = 126`, `DD_HALVE = 0.10`, `DD_ZERO = 0.15`, `GAMMA = 0.002`,
`Z_CAP = 3.0`. `min_history_months = 14`.

## 2. Universe (exact tickers and roles)

- **Selection universe:** **point-in-time S&P 500 members**
  (`members_on("sp500", date)`), further restricted to names with
  fundamentals coverage and a valid price history at T
  (`sp.pit_members(..., [panels["ni_ttm"]])`).
- **Price panel:** self-loaded stock OHLCV via `stock_pit.load_ohlcv()`
  (**unadjusted** — no dividends; CAGRs miss ~1.5–2pp/yr of yield and are
  not comparable to any published figure).
- **Fundamentals panel:** `data/fundamentals_ttm_pit.parquet` (PIT,
  monthly; starts 2016-01), fields: `ni_ttm, gp_ttm, rev_ttm, cfo_ttm,
  ta, debt, equity`.
- **Cash leg:** `BIL` (from `data/taa_prices.csv`, forward-filled) —
  receives the residual `1 − exposure`.

## 3. Data inputs and point-in-time timing

- All selection inputs are PIT: membership at T, fundamentals vintage at
  T, prices through T.
- The fundamentals panel starts 2016-01, so the backtest is 2016-06 →
  (a large-cap growth decade — friendly to quality, hostile to the
  drawdown brake's opportunity cost).
- Monthly reselection at month-end; **honest next-open execution** via
  `stock_pit.execute_next_open` (§9).

## 4. Signal computation (per month-end T)

**Step 1 — quality score (PIT).** For each member with complete
fundamentals at T:

ROE = ni_ttm / equity            (equity > 0)
margin = gp_ttm / rev_ttm        (rev > 0)
accruals = (ni_ttm − cfo_ttm) / ta   (ta > 0; Sloan accruals, lower better)
leverage = debt / equity         (equity > 0; lower better)

Cross-sectional z-scores per factor, **winsorized at ±3**
(`_zscore`: inf → NaN; zero-std → 0). Rows with any NaN dropped.

composite(T) = z(ROE) + z(margin) − z(accruals) − z(leverage)

**Step 2 — quality shortlist:** top **50** by composite, descending,
**stable sort** (`kind="mergesort"` — deterministic given the sorted
member input). If fewer than 50 members or fewer than 50 scored names →
skip the month (no signal).

**Step 3 — low-vol screen:** 60-trading-day realized daily vol
(`std × √252`) of the shortlist through T (no lookahead: closes through
T are known). Require ≥ 55 observations (`len(hist) ≥ VOL_WINDOW − 5`).
Keep the **25 lowest-vol** names (stable sort); require **≥ 10** survivors
else skip the month.

**Step 4 — vol-target overlay:** 20-trading-day realized vol of the
equal-weighted selected basket (mean of daily returns × √252 annualised):

exposure = 1.0; if vol > 1e-8: exposure = min(1.0, 0.10 / vol)

No leverage (cap 1.0).

**Step 5 — drawdown brake:** trailing-126-trading-day max drawdown of the
**buy-and-hold proxy** of the current picks
(mean of cumulative (1+r) paths; require ≥ 121 observations):

dd = 1 − bh(−1) / max(bh)
if dd > 0.15: exposure = 0.0        # fully to BIL
elif dd > 0.10: exposure *= 0.5     # halve equity

**Step 6 — weights:** each pick gets `exposure / 25`;
`w[BIL] = 1.0 − exposure`. Months with no signal are dropped from B
(`B = B.loc[(B != 0).any(axis=1)]`).

## 5. Portfolio construction (per month-end T)

- 25-stock equal-weighted sleeve (within the exposure scaler) + BIL
  residual. Long-only.
- Effective equity exposure = vol-target scaler × drawdown brake
  (measured in-sample: 78% average equity exposure over 129 monthly
  rebalances).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Quality ranking ties | Stable mergesort on the sorted member list — deterministic |
| Vol-screen ties | Stable mergesort — deterministic |
| Drawdown at exactly 10% / 15% | Strict `>` — equality does NOT trigger |
| Vol exactly 0 / NaN | exposure stays 1.0 (no scaling) |
| < 10 vol-screen survivors, < 50 scored names, < 55d vol history | Skip month (no position change that month) |

## 7. Gates/filters

- **Vol-target scaler** (10% annualized on 20d basket vol, no leverage).
- **Drawdown brake** (10% halve / 15% to cash on 126d basket drawdown).
- The quality + low-vol screens are the stock-selection filter; the
  overlays are the absolute-return (capital-protection) leg.

## 8. Warmup, validity, and start of track record

- `min_history_months = 14` (class-level).
- Binding constraint: fundamentals panel starts 2016-01; reference track
  record starts **2016-02-01** (first month with a full signal).
- **Panel contract: SELF-LOADING (functionally).** `run(S)` **ignores**
  the runner's panel and self-loads the stock OHLCV panel, the PIT
  fundamentals parquet, and BIL from `taa_prices.csv`. The runner
  pre-trim is therefore inapplicable — it cannot help or harm this
  strategy. (Note: the class does not declare the `SELF_LOADING = True`
  attribute; the exemption is functional, via the `S=None`-ignoring
  `run()` signature. A builder formalizing the attribute would change
  nothing behaviorally.)

## 9. Rebalance schedule and execution timing

- **Monthly reselection; honest next-open execution** via
  `stock_pit.execute_next_open(closes, opens, B_m, GAMMA)`:
  - The monthly target decided at month-end T trades at the **next
    open**; the overnight gap belongs to the OLD position, the new
    position earns intraday only, minus `GAMMA × half-turnover`
    (0.002 ≈ 10 bps per full one-way reselection).
- **Runner-facing encoding (fill-aware X, fixed 2026-10-15 per #178):**
  the exact honest daily return R[d] from the simulated equity is encoded
  uniformly into `X_d[d]` so the runner's `B.shift(1) × (X−1)` reproduces
  it to machine precision (same issue class as #177 Darvas, #165 nr7).
  Cash-transition days where B = 0 but R ≠ 0 are counted in
  `res.n_cash_mismatch_days` (runner misses those days' returns).
- `res.equity_net` = honest simulated equity; `res.daily_turnover`
  recorded; `_picks` / `_exposure` diagnostics per month.

## 10. Worked example (illustrative, not backtest output)

At month-end T, 480 PIT members have full fundamentals. Quality
composite top-50 → 60d-vol screen keeps the 25 calmest (all ≥ 10 pass).
The 25-stock basket's 20d vol = 14% → exposure = min(1, 0.10/0.14) ≈
0.714. The basket's 126d buy-and-hold drawdown = 12% → halve:
exposure ≈ 0.357. Each of the 25 names gets 0.357/25 ≈ 1.43%;
**BIL gets 64.3%**. Effective next open, held one month.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `defabsret`: **7.12% CAGR / 0.63 Sharpe / −19.33% MaxDD**
  (2016-02-01 → 2026-10-09).

Consistent with the file's in-sample measurement (7.12% / 0.67 /
−19.33%, 2016-02 → 2026-10, 129 rebalances, 78% avg exposure).
Price panel is unadjusted (no dividends) — CAGRs understate a
total-return implementation by ~1.5–2pp/yr. Strategy-specific detail:
`data/defabsret_validation.csv` (written by `main()`).

## 12. Known deviations

1. **Everything parameterized is the implementer's choice** — factor
   definitions (ROE/margin/Sloan accruals/leverage), z-score composite,
   50→25 screen, 60d vol window, 10% vol target on 20d vol, 10%/15%
   drawdown brake on a 126d window, monthly rebalance, BIL residual,
   S&P 500 selection universe. None are the paper's.
2. **Unadjusted prices** — no dividends in the panel or the CAGRs.
3. **Backtest window** (2016+) is a large-cap growth decade — friendly
   to quality, hostile to the brake's opportunity cost; not a full-cycle
   test.

## 13. Pseudocode

```
INPUT: self-loaded — stock OHLCV panel (unadjusted), PIT fundamentals parquet (from 2016-01), BIL closes
months = monthly index within fundamentals coverage
for each month-end T:
    members = PIT S&P 500 members at T with fundamentals + price history
    if len(members) < 50: skip
    for each member: roe, margin, accruals, leverage (PIT, guards on denominators)
    z = winsorized(±3) cross-sectional z-scores; composite = z(roe)+z(margin)-z(acc)-z(lev)
    shortlist = top 50 composite (stable sort); if < 50: skip
    vol60 = 60d realized vol of shortlist through T (need >= 55 obs)
    picks = 25 lowest vol60 (stable); if < 10: skip
    sig20 = 20d realized vol of equal-weighted picks; exposure = min(1, 0.10/sig20)
    dd = 126d max drawdown of buy-and-hold picks proxy (need >= 121 obs)
    if dd > 0.15: exposure = 0
    elif dd > 0.10: exposure *= 0.5
    B[T, picks] = exposure/25;  B[T, BIL] = 1 - exposure
# honest next-open execution: overnight gap to OLD position, new position earns intraday minus 0.002 x half-turnover
# exact honest daily returns encoded into X_d so runner B.shift(1)*(X-1) reproduces them
```
