# Implementation Spec — Pre-Peak Momentum (Busing, Mohrschladt & Siedhoff 2021/2024)

**File:** `strategy_prepeak.py` (class `PrePeakAlgo`)
**Source:** Busing, P., Mohrschladt, H. & Siedhoff, S., "Decomposing
Momentum: The Forgotten Component", SSRN 4298538 (posted 19 Jul 2021,
revised 10 Dec 2022); published *Journal of Banking & Finance* 168 (2024).
DOI: 10.1016/j.jbankfin.2024.107292.
**Replication status: needs review** (citation details not yet verified
against the paper; the module header marks this file
"LOCAL RESEARCH BUILD ONLY. Not pushed."). Per the abstract, the pre-peak
component (formation start → intra-window peak) accounts for 84% of overall
momentum profits in month t.
**Spec scope:** both modes in `PREPEAK_MODE_REGISTRY` (identical machinery;
only the score differs).

## 1. Modes

| Mode | `score` | Scoring rule |
|---|---|---|
| `prepeak_top3` | `prepeak` | Score = peak/WindowStart − 1, where peak = argmax of daily closes inside the formation window (paper signal) |
| `endpoint_top3` | `endpoint` | Score = formation-end close/WindowStart − 1 (plain 12-2 endpoint momentum over the same window; control) |

Shared parameters (`MODE_PARAMS`): `top_n = 3` (`TOP_N`).

## 2. Universe (exact tickers and roles)

Role-less universe list `UNIVERSE` (fixed order — the deterministic
tie-break, §6): `SPY, QQQ, IWM, EFA, EEM, VNQ, GLD, DBC, TLT, IEF`.
Cash asset `CASH = "BIL"` — **never ranked**; held only via the cash rule
(§5). Full traded set = the 10 ETFs + BIL. `MODE_PARAMS["tickers"]` =
`list(UNIVERSE) + [CASH]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted (total-return) closes as supplied by the repo
  runner (Yahoo: BIL, DBC, EEM, EFA, GLD, IEF, IWM, QQQ, SPY, TLT, VNQ).
- **Signal calendar:** month-end = last trading day of each calendar month
  present in the panel (`trading_calendar.month_end_rows`).
- **Formation window (per signal month-end t at positional index i):**
  - `W_start = me[i − 12]` (`LOOKBACK_MONTHS = 12`) — the **anchor** is the
    close AT W_start itself.
  - `W_end = me[i − 2]` (`SKIP_MONTHS = 2`).
  - The window = daily closes with dates in **(W_start, W_end]** — 10
    months of daily prices ending 2 months before t. The peak date can
    never lie past the formation end. Only closes with dates ≤ W_end are
    ever used — no lookahead.
- **Eligibility:** anchor non-NaN **and** ≥ `MIN_WINDOW_OBS = 100` daily
  closes in the window per asset; otherwise that asset is ineligible that
  month (this is how late-inception tickers such as DBC enter only once
  their window is populated). Ineligible assets are skipped, never
  forward-filled into the ranking.

## 4. Signal computation (per signal month-end t, positional index i ≥ 12)

For each asset in UNIVERSE:

- `anchor = close(W_start)`; `window = daily closes in (W_start, W_end]`.
- `prepeak`: `peak_date = window.idxmax()`; `score = close(peak_date)/anchor − 1`.
- `endpoint`: `score = close(W_end)/anchor − 1` (NaN if the W_end close is
  NaN).

Scores form a Series over UNIVERSE (NaN where ineligible), in UNIVERSE
order.

## 5. Portfolio construction (per signal month-end t)

1. `eligible = scores.dropna()`.
2. **Cash rule (A3):** if `eligible` is empty **or** `eligible.max() ≤ 0`
   → hold 100% BIL that month. (Translation choice — the paper has no cash
   state.)
3. Otherwise rank eligible by score descending (stable mergesort, §6) and
   hold the top `top_n = 3` — **fewer if fewer are eligible** — at exactly
   `1/k` each (k = number picked). A top-3 pick with a non-positive score
   is still held (only the all-≤-0 case goes to cash).
4. Monthly weight rows sum to exactly 1.0 by construction.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Ranking ties | Stable mergesort on the UNIVERSE-ordered score Series → **earlier in UNIVERSE order ranks higher** (A4) |
| Peak-date ties (equal daily closes) | `idxmax` returns the **first** occurrence |
| Cash trigger | `eligible.max() <= 0.0` — exactly 0.0 goes to cash |
| Endpoint score with NaN W_end close | Ineligible (NaN) |

## 7. Deviations from the paper (all labeled in ASSUMPTIONS)

- **A1 (cross-asset translation):** the paper sorts individual stocks
  long-short; here the signal ranks 10 cross-asset ETFs long-only, top-3
  equal-weight. No short leg, no deciles, no value weighting.
- **A2 (daily closes):** the paper's 11 monthly formation returns (t−12 to
  t−2) are implemented on daily adjusted closes with the anchor AT
  me[i−12]. **Note:** the implemented window is (t−12, t−2] = 10 months of
  daily closes (code), not the paper's 11 monthly returns — the docstring
  documents "10 months of daily prices" explicitly. Follow the code.
- **A3 (cash rule):** translation choice; paper has no cash state.
- **A4 (ties):** universe-order tie-break; exactly 1/k weights.
- **A5 (prices):** total-return adjusted closes assumed; BIL never ranked.

## 8. Warmup, validity, and start of track record

- **Panel-relative warmup:** the first signal requires positional index
  `i ≥ LOOKBACK_MONTHS = 12`, i.e. 12 prior month-ends on the panel; each
  asset additionally needs 100 daily closes in its window.
- No explicit `min_history_months` (Algo default 0); no
  `strip_until_all_tickers_valid` call in `run()` — `run(S)` delegates
  directly to `run_daily_direct(S)`.
- **Panel contract:** no `prepare_panel` override, no
  `PIT_MANAGED_UNIVERSE` flag. The strategy consumes the runner's
  **default panel**; per-asset eligibility (§3) handles late-inception
  tickers, so no panel trim is needed for correctness.
- `run_daily_direct` raises `ValueError` if no valid monthly signal exists
  (insufficient history) — fail loudly, never zero-filled.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end closes.
- **Signal → execution:** `run_daily_direct` returns **decision-date
  weights** in B (each day carries the most recent month-end signal via
  ffill, unshifted); the runner's `B.shift(1)` turns them into holdings —
  positions decided at month-end t earn from t+1 (next trading day).
  `X = pct_change().add(1).fillna(1)` on the signal-span panel.
- No intra-month trading.

## 10. Worked example

Signal month-end t = 2024-01-31 (positional i). W_start = 2023-01-31,
W_end = 2023-11-30. For QQQ: anchor = close(2023-01-31); window = daily
closes 2023-02-01 … 2023-11-30 (≥100 obs). Suppose the window's highest
close was 2023-07-19: prepeak score = close(2023-07-19)/close(2023-01-31)
− 1. Endpoint score = close(2023-11-30)/close(2023-01-31) − 1. Rank all 10
ETFs; hold the top 3 at 1/3 each (or 100% BIL if every eligible score ≤ 0).
Weights effective 2024-02-01.

## 11. Reference results (for validation, not for fitting)

**None recorded.** The docstring's DRAWDOWN ANATOMY is "needs review —
populate from a validation run", and WHERE TO FIND RESULTS points only at
the paper map and the full library run. **Do not quote any CAGR/Sharpe/
MaxDD for these modes — re-run before quoting** (`main()` downloads via
yfinance from 2005-01-01 and prints CAGR per mode; it is the standalone
path, not the runner path).

## 12. Known deviations from the paper (summary)

Cross-asset ETF long-only top-3 translation of a cross-sectional
stock long-short signal (A1); daily-close formation window of 10 months
(A2, §7); all-≤-0 → 100% BIL cash rule (A3); next-trading-day execution
(library convention).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 11 tickers
me = last trading day of each calendar month in P
for i, t in enumerate(me):
    if i < 12: continue                                   # warmup
    W_start = me[i-12];  W_end = me[i-2]
    for asset in UNIVERSE (fixed order):
        anchor = P[asset](W_start)
        window = P[asset] on (W_start, W_end], dropna
        if isna(anchor) or len(window) < 100: score = NaN; continue
        if mode == prepeak:  score = window.max()/anchor - 1
        else:                score = P[asset](W_end)/anchor - 1   # NaN-aware
    eligible = scores.dropna()
    if eligible.empty or eligible.max() <= 0:  B[t] = {BIL: 1.0}
    else:
        picks = eligible.sort_values(desc, kind="mergesort")[:3]  # ties -> UNIVERSE order
        B[t] = {a: 1/len(picks) for a in picks}
DAILY: B_sig = monthly B forward-filled onto trading days from the first
       signal (unshifted); runner applies B.shift(1): signal at T earns from T+1
```

**Ambiguity flags:**
- Module header says "LOCAL RESEARCH BUILD ONLY. Not pushed." — stale if
  the file is now tracked in the library; confirm intended status.
- SOURCE status "needs review" (verify citation details against the
  paper); "Our deviations: needs review."; DRAWDOWN ANATOMY unpopulated.
- `main()` uses a direct `yfinance` download (2005-01-01) rather than the
  runner panel — its printed CAGRs are standalone-path numbers.
