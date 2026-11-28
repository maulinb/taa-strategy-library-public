# Implementation Spec — Defensive Rotation (BestFolio, default variant)

**File:** `strategy_defensiverotation.py` (class `DefensiveRotation`)
**Source:** BestFolio Research (2026), "Defensive Rotation" strategy card
(https://bestfolio.app/strategies/defensive-rotation, published Oct 7,
2026); companion piece "Ballast: the right sleeve with no stocks in it
depends on what sits next to it" (Oct 9, 2026 — 250 sleeves tested, 7
published).
**Replication status:** verified replication (of the default variant).
**Spec scope:** ONLY the `defrot_default` registry mode — the single mode
present in the code. Six further modes are marked "verified" in
`data/paper_algorithm_map.csv` but were **never committed to the file**
(see §12).

## 1. Modes

| Mode | Funds | lookback_months | Rule |
|---|---|---|---|
| `defrot_default` | IEF, TIP, BIL | 12 | Each month-end, hold 100% of the fund with the highest trailing 12-month total return |

`from_registry` also accepts per-call `funds` / `lookback_months`
overrides; the runner uses registry defaults. `PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

**Ballast funds (3):** `IEF` (intermediate Treasuries), `TIP` (TIPS),
`BIL` (T-bills). A ballast sleeve with **no stocks in it**, built to sit
next to a portfolio at a fixed weight. `DATA_SOURCES` yahoo:
`["BIL", "IEF", "TIP"]`. All three are equal candidates; there is no
separate cash leg (BIL doubles as the T-bill candidate).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (total-return; adjusted).
- **Monthly grid:** `groupby(index.to_period("M")).tail(1)` — the last
  panel row of each calendar month.
- **Signal:** trailing 12-month total return per fund,
  `mom12 = prices_m.pct_change(12)` (index-preserving).
- **Signal → execution:** monthly signals on month-end closes; positions
  applied to the NEXT month — Convention A: `run_daily_direct` returns
  decision-date weights and the runner's `B.shift(1)` applies the one-day
  execution lag (fixed 2026-10-13; previously an inner `.shift(1)`
  double-lagged signals to t+2 under the runner).
- **Real ETF data only (no synthetics):** BIL starts May 2007, so the
  window begins there; the card's pre-2007 history uses mutual-fund
  stand-ins (IEF→VFITX, TIP→VIPSX/PRTNX) which are NOT implemented here.

## 4. Signal computation (per month-end T)

For each month-end T:

srow = mom12(T) with NaNs dropped (funds lacking 12m of history are
excluded from contention that month).

- If srow is empty (no fund has a valid 12m return — pre-start only):
  park **100% in the last fund, BIL** (T-bills). (`run()` strips leading
  history anyway, so this branch never affects the live track record.)
- Else: **winner = fund with the highest 12m total return**;
  w[winner] = 1.0, others 0.

Every monthly row must sum to exactly 1.0 (tolerance 1e-10) or the run
raises `RuntimeError` — never a silent renormalize. The same sum-to-1
check is applied to the active daily rows.

## 5. Portfolio construction (per signal date T)

- 100% of the sleeve in the single highest-12m-momentum fund (IEF, TIP,
  or BIL). No splitting, no scaling, no leverage.
- Held for the full next month; re-selected every month-end.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 12m-return tie for first | `sort_values(ascending=False).index[0]` — **pandas default quicksort; tie order is NOT deterministic** — flagged ambiguity (ties are rare with real return data) |
| No fund with valid 12m return | 100% BIL (last fund) |
| Missing required column | Hard `ValueError` |
| Monthly/daily weights ≠ 1.0 | Hard `RuntimeError` (tol 1e-10) |

## 7. Gates/filters

None — no absolute-momentum gate, no trend filter. When all three funds
are falling, the strategy still holds 100% of the least-bad one
(relies on relative momentum, not a cash filter).

## 8. Warmup, validity, and start of track record

- `min_history_months = lookback_months + 1 = 13` (class-level).
- A fund needs 13 monthly observations for its first 12m return
  (`compute_valid_start_date`: per fund, the 13th valid month-end; start
  = the max across funds). The binding ticker is **BIL** (inception
  2007-05-30) → first live signal month-end **2008-05-30**.
- `run()` strips the panel to the first all-valid date
  (`strip_until_all_tickers_valid`), then `run_daily_direct` trims the
  daily panel to the valid start date; monthly weights are ffilled onto
  the daily index from there.
- **Panel contract:** DEFAULT — the runner trims to the first common-valid
  date. Benign: BIL has no pre-trim history to destroy, and the 12-month
  momentum warmup is counted from BIL's inception, so the trim removes
  nothing the signal needs. No override needed.

## 9. Rebalance schedule and execution timing

- **Monthly, full rotation:** 100% re-selected every month-end.
- **Convention A:** `run_daily_direct` returns decision-date monthly
  weights ffilled to daily; the runner applies `B.shift(1)` for the
  one-day execution lag. (Pre-2026-10-13 the inner shift double-lagged —
  fixed; the file header notes the old figures need re-validation, and
  §11 gives the post-fix Oct 17 run.)

## 10. Worked example (illustrative, not backtest output)

At month-end T, trailing 12m total returns: IEF +4.2%, TIP +6.8%,
BIL +4.9%. Winner: **TIP** → 100% TIP for the next month (effective the
next trading day, held all month). Next month-end the three 12m returns
are recomputed and the sleeve rotates again — toward T-bills whenever
bonds/TIPS are the laggards.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `defrot_default`: **3.30% CAGR / 0.62 Sharpe / −10.40% MaxDD**
  (2008-05-30 → 2026-10-16).

Card statistics (with mutual-fund stand-ins back to 1974, for context):
7.37% CAGR, −12.06% MaxDD, 1974-02-28 → 2026-10-08; trailing 12m 1.09%.
The library window starts at BIL's inception (real-ETF-data-only rule).

## 12. Known deviations — SIX DOCUMENTED MODES NEVER COMMITTED

1. **Integrity issue (known, GitHub issue filed):** the paper map
   (`data/paper_algorithm_map.csv`) marks **six further modes as
   "verified"** with measured results, but none of them exists in
   `strategy_defensiverotation.py`'s `DEFROT_MODE_REGISTRY` (which
   contains only `defrot_default`). Per the batch instructions, this
   spec covers **only the mode actually present in the code**. The six
   missing modes, as documented in the paper map, are:
   - `defrot_top2_6040` — Defensive Rotation: top-two 60/40 —
     paper-map result 2.63%/0.56/−7.06% (2008-05-30→2026-10-09);
     blog: no standalone numbers.
   - `defrot_ief_bil` — Defensive Rotation: IEF/BIL 12m —
     3.29%/0.62/−10.40% (2008-05-30→2026-10-09); blog 3.4%/−10.4%
     (2004+, stand-ins) — near-exact.
   - `defrot_haa_riskoff` — Defensive Rotation: HAA risk-off leg —
     2.81%/0.52/−10.92% (2008-05-30→2026-10-09); blog: no standalone
     numbers.
   - `defrot_70_15_15` — Defensive Rotation: 70/15/15 —
     5.68%/1.38/−4.79% (2021-12-31→2026-10-09); blog 4.4%/−10.0%
     (2004+, stand-ins) — window-driven.
   - `defrot_defensefirst_riskoff` — Defensive Rotation: Defense First
     risk-off leg — 4.91%/0.56/−17.04% (2008-06-02→2026-10-09); blog
     6.5%/−15.0% (2004+, stand-ins) — close, window-driven.
   - `defrot_trend_basket` — Defensive Rotation: 7-asset trend basket —
     5.69%/1.08/−6.11% (2021-12-31→2026-10-09); blog 3.2%/−6.1%
     (2004+, stand-ins) — MaxDD exact; CAGR window-driven.
   
   Status: **documented in the paper map, code never committed —
   pending rebuild.** Their rules are not public (per the file header,
   the six further sleeves' exact rules sit in BestFolio's Pro research),
   so they cannot be re-derived from this spec — the rebuild needs the
   original research or the missing code. Nothing about these six modes
   should be treated as implemented.
2. **Pre-2007 history:** the card's 1974+ backtest uses mutual-fund
   stand-ins; this implementation uses real ETFs only (window from BIL
   inception).
3. **Tie order** for the monthly winner is not deterministic (§6).
4. Execution timing: Convention A (t+1) per library convention.

## 13. Pseudocode

```
INPUT: daily closes for IEF, TIP, BIL (runner pre-trimmed to first all-valid date; BIL binds)
M = last panel row of each calendar month
mom12 = M.pct_change(12)
start = max over funds of (13th valid month-end)     # = 2008-05-30 (BIL binding)
B = zeros/NaN (months x 3)
for each month-end T:
    srow = mom12(T).dropna()
    if srow empty: winner = BIL                       # pre-start only
    else: winner = argmax(srow)                        # highest 12m total return
    B[T, winner] = 1.0
    assert sum(B[T]) == 1.0 (tol 1e-10)
# daily: trim to start, ffill monthly weights
# consumer: B.shift(1) — the month-end pick takes effect the next trading day
```
