# Implementation Spec — Yield Curve Momentum (Sihvonen 2024)

**File:** `strategy_yccm.py` (class `YieldCurveMomentum`)
**Source:** Sihvonen (2024), "Yield Curve Momentum," *Review of Finance* 28(3),
805–830. DOI: https://doi.org/10.1093/rof/rfae003
(local PDF capture status: check `docs/literature/`; the Oct 11, 2026
docstring note corrected the DOI from rfad029 — the wrong paper — to rfae003).
**Replication status:** labeled reconstruction.
**Spec scope:** the single-mode `YieldCurveMomentum` implementation and its
one registry mode `yccm_1m`. The paper documents the 1-month time-series
momentum anomaly per maturity (t-stats), NOT a packaged strategy backtest —
there is no headline CAGR/Sharpe to replicate; the numbers here are the
library's own ETF translation of the anomaly.

## 1. Modes

| Mode | Buckets | Cash leg | Lookback |
|---|---|---|---|
| `yccm_1m` | SHY, IEF, TLT | BIL | 1 month |

One mode only. The registry entry `YCCM_MODE_REGISTRY["yccm_1m"]` carries the
ticker roles (`{"cash": "BIL"}`), the bucket list, and `lookback_months: 1`.
`from_registry()` accepts keyword overrides of `buckets`, `cash`, and
`lookback_months`, but the registered config is the canonical one.

## 2. Universe (exact tickers and roles)

**Maturity buckets (3):** `SHY` (short), `IEF` (intermediate), `TLT` (long).
**T-bill leg / fallback:** `BIL` (1–3 month T-Bill ETF) — the excess-return
benchmark and the 100% fallback when no bucket qualifies.

Full traded universe = `SHY, IEF, TLT, BIL` (all Yahoo; see `DATA_SOURCES`).
`compute_valid_start_date` raises `ValueError` if any of the four is missing
from the input panel (fail loudly — never silently drops a ticker).
`self.investable` = sorted set = `[BIL, IEF, SHY, TLT]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Month-end definition:** the **actual last trading day of each calendar
  month** — `prices_daily[self.funds].groupby(index.to_period("M")).tail(1)`,
  NOT `resample("ME")` (which can land on a non-trading day).
- **Panel contract:** the class does **not** override `Algo.prepare_panel`,
  so the runner's default applies: trim to the common valid period (drop
  any row where ANY ticker is NaN). `run()` additionally calls
  `strip_until_all_tickers_valid(S)` before `run_daily_direct`.
- **No lookahead:** the 1-month return ending at month-end T uses only closes
  ≤ T; the signal is executed T+1 (§9).

## 4. Signal computation (per month-end T)

Let C_i(T) be the month-end close of asset i.

**Step 1 — trailing 1-month total return (per asset, incl. cash leg):**

r_i(T) = C_i(T) / C_i(T−1) − 1,  via `prices_m.pct_change(lookback_months=1)`

where T−1 is the previous month-end.

**Step 2 — excess return over T-bills (per bucket):**

ER_b(T) = r_b(T) − r_BIL(T),  b ∈ {SHY, IEF, TLT}

**Step 3 — hold/exit decision:**

Hold bucket b iff **ER_b(T) > 0** (strict). Buckets with ER exactly 0.0 are
exited.

**Warmup rule inside the signal loop:** any month-end row where any bucket's
excess return is NaN is skipped (`continue`) — a zero-weight row is left in
place; no position is taken. (`compute_valid_start_date` separately
guarantees the track record starts after `lookback_months + 1 = 2` valid
monthly observations per fund, so these skips only bite on ragged panels.)

## 5. Portfolio construction (per month-end T)

- **Held buckets:** `held = [b : ER_b(T) > 0]`.
- If `held` non-empty: each held bucket gets w = 1.0 / len(held)
  (equal-weight); BIL gets 0.
- If `held` empty: BIL gets 1.0 (100% T-bills).
- **Weight invariant:** on every non-warmup month-end, weights sum to exactly
  1.0 (checked to 1e-10; violation raises `RuntimeError` — never silently
  renormalized). Warmup zero rows are excluded from the check
  (`nonzero = sums > 1e-12` gate).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Hold/exit | Strict `ER > 0`; exactly 0.0 → exit to BIL |
| Weight split | Equal 1/k across held buckets; no ranking, no ties possible |
| All-exit | 100% BIL (no partial defensive blend) |

## 7. Warmup, validity, and start of track record

- `min_history_months = lookback_months + 1 = 2` (constructor).
- `compute_valid_start_date`: per fund, the (`lookback_months`+1)-th valid
  month-end of the (panel-trimmed) input; the track record starts at the
  **maximum** across the four funds. All four funds must have ≥ 2 monthly
  observations or `ValueError`.
- The daily track record starts at that month-end date; the first live
  position is the signal computed from that month-end's close (§9).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The portfolio is fully rebalanced every
  month-end on the signal schedule, whether or not holdings changed.
- **Signal → execution (Convention A):** the monthly weights are recorded
  at month-end T (the `B` frame's month-end rows). They are forward-filled
  onto the daily grid and the **runner applies `B.shift(1)`** — the position
  decided at T's close earns returns from the **next trading day** (T+1).
  `main()` mirrors this with `res.B.shift(1) * (res.X − 1)`. The docstring's
  "Month-end signals, applied to the next month" is this T+1 convention:
  the signal from month M's close is held through month M+1.
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)); equivalently `res.B.shift(1) * (res.X−1)`.
  The first daily gross-return factor is 1.0 (`pct_change().add(1).fillna(1)`).
- **Between signals:** target weights held constant (forward-filled) each
  trading day until the next month-end. No intra-month trading.

## 9. Worked example

At month-end T, trailing 1-month total returns: SHY +0.20%, IEF +0.65%,
TLT +1.10%, BIL +0.35%. Excess: SHY −0.15%, IEF +0.30%, TLT +0.75%.
Held = {IEF, TLT} → w_IEF = 0.50, w_TLT = 0.50, w_SHY = 0, w_BIL = 0,
effective the next trading day and held through the following month. If all
three excess returns were ≤ 0, w_BIL = 1.0.

## 10. Reference results (for validation, not for fitting)

- **Paper:** documents statistically significant 1-month TSMOM across
  maturities 1971–2019 (per-maturity t-stats). **No packaged strategy
  backtest, no headline CAGR/Sharpe to replicate** — stated plainly in the
  docstring ("ours not yet validated").
- **Ours:** no validated strategy-level figures exist yet. Any future
  validation run must be recorded here with its exact window; do not invent
  one.

## 11. Known deviations from the paper

1. **ETF bucket proxies:** SHY/IEF/TLT stand in for the paper's
   maturity-sorted bond portfolios (1971–2019 bond data / futures). A1 in
   the docstring.
2. **Packaging is ours:** equal-weighting of qualifying buckets and the
   100%-BIL fallback are the library's translation of the documented
   anomaly, not a paper rule. A2.
3. **Execution timing:** next-trading-day (T+1) application; the paper
   discusses the anomaly, not an execution rule.
4. **Paper-map staleness (docs, not code):** `data/paper_algorithm_map.csv`
   row 453 embeds an old docstring copy that still cites the wrong DOI
   (rfad029) and "verified replication" status; the live `.py` docstring
   was corrected Oct 11, 2026 to rfae003 / labeled reconstruction. The map
   row needs a refresh — do not treat its embedded copy as current.

## 12. Known properties / non-bugs

- **High turnover by construction:** a 1-month lookback on 3 buckets is the
  fastest signal in the library; `main()` reports the fraction of month-ends
  where the allocation changed. This is expected behavior, not a defect.
- **Weak standalone packaging per the paper's own framing:** best viewed as
  a sleeve or overlay input, not a core strategy (docstring EXPECTED
  PROPERTIES).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for SHY, IEF, TLT, BIL
M = actual last trading day of each calendar month in P   # groupby period("M").tail(1)
for each month-end T in M (chronological):
    if fewer than 2 month-ends ≤ T:  emit zero weights; continue
    r_i(T) = C_i(T)/C_i(T-1) - 1 for i in {SHY,IEF,TLT,BIL}
    ER_b(T) = r_b(T) - r_BIL(T) for b in {SHY,IEF,TLT}
    if any ER_b(T) is NaN:  emit zero weights; continue
    held = [b : ER_b(T) > 0]                       # strict
    if held:   w_b = 1/len(held) for b in held; w_BIL = 0
    else:      w_BIL = 1.0
    assert sum(w) == 1.0 (tol 1e-10) on non-warmup rows
    record w at T                                  # Convention A
# Daily: forward-fill each month-end's w onto trading days; runner's
# B.shift(1) makes the signal effective T+1, held through the next month
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) - 1)
```
