# Implementation Spec — VIX Adaptive Momentum (Miller 2017 / Alpha Architect, via BestFolio)

**File:** `strategy_vixadaptive.py` (class `VIXAdaptiveMomentum`)
**Source:** Andrew Miller / David Mesicek (2017/2026), "VIX Adaptive
Momentum (Alpha Architect)"; BestFolio strategy card
https://bestfolio.app/strategies/vix-adaptive-momentum (verified Oct 8
2026); batch post https://bestfolio.app/blog/five-new-strategies-october-2026.
**Replication status:** verified replication.
**Spec scope:** the `VIXAdaptiveMomentum` class and its 2 registry modes.

## 1. Modes

| Mode | `top_n` | Description |
|---|---|---|
| `vix_adaptive_top1` | 1 | Primary variant: hold the single strongest fund, or T-bills |
| `vix_adaptive_top2` | 2 | Study's preferred variant: hold the 2 strongest at 50/50, per-sleeve cash rule |

Ticker roles per mode: `{"cash_asset": "BIL", "vix_ticker": "^VIX"}`;
funds `["SPY", "VXF", "EFA", "AGG"]`.

## 2. Universe (exact tickers and roles)

- **Funds (ranked):** `SPY` (US large cap), `VXF` (US extended market),
  `EFA` (developed international), `AGG` (US aggregate bonds).
- **cash_asset:** `BIL` (1–3 month T-bill ETF) — receives a sleeve's
  weight when that sleeve's momentum is non-positive, and 100% when no
  momentum is valid.
- **vix_ticker:** `^VIX` (daily closes; regime input only, never held).
- **investable:** sorted {funds + BIL}; **full_universe** adds ^VIX.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 5 investable tickers + ^VIX.
- **VIX regime (daily → monthly):** on ^VIX daily closes —
  sma20 = rolling(20).mean(), sma40 = rolling(40).mean() (default
  `min_periods`, i.e. full windows). Month-end regime dates = last
  trading day per calendar month with a valid sma20
  (`sma20.dropna().groupby(to_period("M")).tail(1)`); sma40 reindexed
  onto those dates (may be NaN in the first ~40 days → comparisons
  False → regime defaults to green, §6).
- **Momentum:** total return on month-end closes (adjusted closes,
  dividends reinvested): `prices_m[a].pct_change(L)` for L ∈ {1, 3, 10}.
- **Panel contract:** no `prepare_panel` override; `run()` applies
  `strip_until_all_tickers_valid(S)` (runner default panel).

## 4. Signal computation (per month-end T)

**Step 1 — VIX regime at T:**

- green: sma40(T) ≤ 18.0
- yellow: sma40(T) > 18.0 AND sma20(T) < 32.0
- red: sma40(T) > 18.0 AND sma20(T) ≥ 32.0

(Boundary: sma40 == 18 → green; sma20 == 32 → red. Missing regime →
defaults to "green" via `regime.get(date, "green")`.)

**Step 2 — momentum horizon:** green → 10 months; yellow → 3 months;
red → 1 month. Class constants: `GREEN_SMA40 = 18.0`,
`YELLOW_SMA20 = 32.0`, `LOOKBACK = {"green": 10, "yellow": 3, "red": 1}`.

**Step 3 — rank:** rank the 4 funds by L-month total return at T,
descending. Take the top_n (`picks`); sleeve weight = 1/top_n.

**Step 4 — cash rule (per sleeve):** if a picked fund's momentum ≤ 0
(strictly: non-positive → BIL), that sleeve's weight goes to BIL
instead. For top1: strongest ≤ 0 → 100% BIL. (The per-sleeve cash rule
for top2 is OUR assumption — the card only spells out the
whole-portfolio rule for Top 1.)

**Step 5 — no valid momentum:** if all funds' momentum is NaN at T
(warmup), row = 100% BIL. (Unlike most library strategies, warmup rows
are BIL, not zeros.)

Monthly rows must sum to 1.0 exactly (`np.isclose`, atol=1e-10) or the
run raises `RuntimeError` — including warmup rows.

## 5. Portfolio construction

- Monthly book B: one row per month-end over the investable 5 columns;
  rows always sum to 1.0 (BIL absorbs warmup and negative-momentum
  sleeves).
- Daily book: B unioned with the daily index, forward-filled; runner's
  `B.shift(1)` applies the t+1 lag. `run_daily_direct` applies no inner
  shift.
- No costs charged.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Regime boundaries | sma40 ≤ 18 → green; sma20 ≥ 32 → red (with sma40 > 18) |
| Momentum ≤ 0 | sleeve → BIL (exactly 0.0 counts as non-positive) |
| Ranking ties | `sort_values` descending (pandas stable: original column order) |
| Missing regime date | "green" |
| sma40 NaN (first ~40d) | comparisons False → green |
| Fewer valid momenta than top_n | picks shorter than top_n → row sums < 1 → `RuntimeError` (fail loudly) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 12`.
- `compute_valid_start_date` = 13th month-end (`index[12]`) of the
  funds+BIL monthly frame, maxed across assets each requiring ≥13
  monthly observations (10-month momentum needs 11; the code requires
  13). ^VIX presence checked separately.
- BIL inception (2007-05) binds: effective track record starts
  ≈ 2008-06-02 in the reference data. Before valid momentum, the book
  sits 100% BIL (not zeros).

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly — the regime, horizon, ranking, and cash rule
  are re-evaluated every month-end; positions change whenever the picks
  or regime change.
- **Signal → execution:** Convention A — B[T] is the decision at T's
  close; daily forward-fill + runner `B.shift(1)` → t+1 execution.
- No intra-month trading.

## 9. Worked example

Month-end T: ^VIX sma40 = 16.2 (≤ 18) → green → 10-month horizon.
10m total returns: SPY +18%, VXF +22%, EFA +9%, AGG +2%.
- `vix_adaptive_top1`: top pick VXF (+22% > 0) → 100% VXF.
- `vix_adaptive_top2`: VXF 50% + SPY 50%.
If instead regime were red (1m horizon) and the top fund's 1m return
were −3% → that sleeve (or the whole book in top1) → 100% BIL.

## 10. Reference results (for validation, not for fitting)

- `vix_adaptive_top1`: **12.10% CAGR / 0.80 Sharpe / −21.39% MaxDD**
  (2008-06-02 → 2026-10-12; re-run 2026-10-12 after the Convention-A
  timing fix) vs BestFolio blog card 12.80% / 1.0 / −32.70% (from 1992);
  long-window 10.77% / 0.72 / −27.2% (2000 → 2026).
- SUPERSEDED figures (do NOT quote as current): the WHEN IT WORKS
  section's 11.90% / 0.7889 / −23.76% (2008-06-02 → 2026-10-08) predates
  the Oct-12 Convention-A re-run; use the 12.10% / 0.80 / −21.39% above.

## 11. Known deviations from the source

1. **Top-2 cash rule assumed:** the card specifies the whole-portfolio
   cash rule for Top 1 only; the per-sleeve application for Top 2 is our
   assumption.
2. **Boundary:** 20d SMA == 32 treated as Red (≥ 32); immaterial in
   practice.
3. **Execution:** t+1 via Convention A (card: monthly signals, positions
   next month).

## 12. Pseudocode

```
INPUT: daily closes for SPY, VXF, EFA, AGG, BIL, ^VIX
sma20 = VIX.rolling(20).mean();  sma40 = VIX.rolling(40).mean()
regime_dates = last trading day per month with valid sma20
for each month-end T (prices_m):
    if sma40(T) <= 18: regime=green, L=10
    elif sma20(T) < 32: regime=yellow, L=3
    else: regime=red, L=1
    m = {a: L-month total return at T for a in funds}.dropna()
    if m empty: B[T] = 100% BIL; continue
    picks = top_n funds by m (desc)
    for a in picks: B[T,a or BIL] += (1/top_n) if m[a] > 0 else (1/top_n -> BIL)
    assert sum(B[T]) == 1.0
# daily: union month-ends with trading days, ffill; runner B.shift(1) => t+1
```

## 13. Panel contract and data dependencies

- **No `prepare_panel` override.** `run()` = `strip_until_all_tickers_valid`
  → `run_daily_direct` (runner default panel).
- **yahoo:** AGG, BIL, EFA, SPY, VXF, ^VIX.
