# Implementation Spec — SACEVS (CXO Advisory, Steve LeCompte)

**File:** `strategy_sacevs.py` (class `Sacevs`)
**Source:** Steve LeCompte / CXO Advisory, SACEVS — Simple Asset Class ETF
Value Strategy — https://cxoadvisory.com/value-strategy/ (tracked since
2015; backtest from Jul 2002).
**Replication status:** labeled reconstruction (NOT a verified
replication — verdict: MISS vs CXO published figures; see §10).
**Spec scope:** the `Sacevs` class and its 2 registry modes
(`sacevs_bestvalue`, `sacevs_weighted`; `MODE_REGISTRY` is an alias of
`SACEVS_MODE_REGISTRY`).

## 1. Modes

| Mode | Rule |
|---|---|
| `sacevs_bestvalue` | 100% to the asset of the most-undervalued premium (highest z-score); if no premium is undervalued (all z ≤ 0) → 100% BIL |
| `sacevs_weighted` | Split 100% across the undervalued premiums (z > 0), weights proportional to z-scores (renormalized); if none → 100% BIL |

## 2. Universe (exact tickers and roles)

Per-algorithm roles, declared once in module `_TICKERS` and referenced by
both modes via `"tickers"`:

| Role | Ticker | Premium it carries |
|---|---|---|
| `term` | TLT | Term premium = 10y Treasury yield − 3m T-bill yield |
| `credit` | LQD | Credit premium = Moody's Baa yield − 10y Treasury yield |
| `equity` | SPY | Equity premium = S&P earnings yield − 10y Treasury yield |
| `cash` | BIL | T-bill cash (when no premium is undervalued) |

`PREMIUM_ORDER = ["term", "credit", "equity"]` (column order — matters for
the idxmax tie-break, §6).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes of BIL/LQD/SPY/TLT from the
  runner's panel (Yahoo). `DATA_SOURCES` declares `"yahoo": [BIL, LQD,
  SPY, TLT]`, `"fred": ["BAA", "GS10", "TB3MS"]`,
  `"csv": ["fred_cache.csv", "sacevs_earnings.csv"]`.
- **Premiums (self-loaded, trailing-only):**
  - GS10, TB3MS, BAA: monthly FRED series from `data/fred_cache.csv`
    (FRED month-start stamps normalized to calendar month-end via
    `resample("ME").last()`).
  - Earnings yield: `data/sacevs_earnings.csv` (`ensure_cache`; multpl.com
    S&P 500 TTM as-reported earnings / ^GSPC month-end level).
  - Premiums: term = GS10 − TB3MS; credit = BAA − GS10;
    equity = EY − GS10.
- **Publication lag (A2):** all three premiums lagged **1 month** —
  signal at month-end T uses premiums through T−1
  (`prem.shift(1)`; library convention for monthly macro data; CXO's
  page does not state a lag).
- **Signal calendar:** z-scores are calendar-month-end indexed; they are
  mapped **by month** (Period) onto the price panel's last-trading-day
  month-ends. A plain `reindex()` on exact dates yielded NaN for the
  ~28% of months whose calendar month-end falls on a weekend, silently
  skipping those signals (fixed Oct 2026).
- **No lookahead:** z-scores use strictly historical 120-month windows;
  no weights before sufficient history (no flat warmup emission).

## 4. Signal computation (per signal date T)

**Step 1 — undervaluation z-scores** (HIST_MONTHS = 120):

z_p(T) = ( premium_p(T) − mean(premium_p, T−120..T−1) )
         / std(premium_p, T−120..T−1)

using the **sample** std (ddof=1; A5); requires the full 120 months.
A premium is "undervalued" (cheap/attractive) when z > 0 (current level
HIGH vs its own 10y history).

**Step 2 — allocation:**

- Any month where any z is NaN → no weights (warmup skip).
- If no z > 0 → 100% BIL.
- `sacevs_bestvalue`: 100% to the asset of `argmax(z)` over the positive
  z's.
- `sacevs_weighted`: weights = z_pos / Σ z_pos (proportional to positive
  z-scores, renormalized — A3; CXO says "splits by z-scores" without a
  formula).

Weights sum to 1.0 on active rows (hard `RuntimeError` otherwise).

## 5. Portfolio construction (per signal date T)

- Monthly. Best-value concentrates 100% in one premium's asset;
  weighted splits across the cheap premiums; cash (BIL) when nothing is
  cheap.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Undervalued | Strict `z > 0` |
| Ties for max z | `idxmax` takes the first in column order [term, credit, equity] (economically irrelevant — float ties; A4) |
| Trailing std | Sample std, ddof=1; full 120-month window required |
| Weighted split | Proportional to positive z-scores, renormalized (A3) |

## 7. Warmup and start of track record

- Declared class-level warmup: `min_history_months = HIST_MONTHS + 2 =
  122`.
- Effective constraint: z-scores need 120 months of premium history
  (credit premium needs BAA from 1980) + 1m lag; `compute_valid_start_
  date` takes the max of the first all-funds-valid price date and the
  first valid z date.
- TLT/LQD inception Jul/Aug 2002 constrains the backtest start (A7);
  BIL inception May 2007 binds the cash leg. Post-fix docstring window:
  2007-05-31 → 2026-10-12.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Execution:** `run_daily_direct` returns B with **Convention A** —
  monthly weights ffill'd onto the daily index with **no internal
  shift**; the runner's `_portfolio_returns` applies `B.shift(1)`, so
  month-end-T weights apply from T+1 (no lookahead). (No double-shift in
  this class.)

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`), plus
`strip_until_all_tickers_valid` inside `run()`. The strategy is
**partially self-loading**: the premium inputs (GS10/TB3MS/BAA from
`data/fred_cache.csv`, earnings yield from `data/sacevs_earnings.csv`
via `ensure_cache`) are read at signal time, not from the price panel.
The panel contract applies to the BIL/LQD/SPY/TLT price panel only;
the signal contract is effectively moot (the signal comes from caches).

## 10. Reference results (for validation, not for fitting)

CXO PUBLISHED (from SACEVS-stats-Sep-2026R.png, Aug 2002 → Sep 2026):
Best Value 11.5% CAGR / −27% MaxDD / 0.72 Sharpe (2003–2025);
Weighted 10.0% / −25% / 0.74; benchmark 60-40 SPY-TLT 8.5% / −28%.

OURS, **labeled per mode** (docstring, BIL cash):

| Window | bestvalue (CAGR / Sharpe / MaxDD) | weighted (CAGR / Sharpe / MaxDD) |
|---|---|---|
| 2007-06 → 2026-10 (pre-fix) | 7.05% / 0.63 / −21.05% | 6.26% / 0.66 / −22.74% |
| 2002-08 → 2026-10 (VFISX cash, diagnostic) | 6.99% / 0.64 / −21.05% | 5.98% / 0.65 / −22.74% |
| **2007-05-31 → 2026-10-12 (POST-FIX Oct 12, weekend month-end alignment)** | **8.86% / 0.60 / −33.72%** | **8.37% / 0.66 / −33.72%** |

**VERDICT: MISS.** Post-fix, Best Value trails CXO by ~2.6pp CAGR
(was 4.5pp); Weighted trails by ~1.6pp (was 4.0pp). Window is NOT the
driver (the 2002-start diagnostic gives the same results). Diagnosed
causes: (1) z-score calibration window — CXO uses inception-to-date
EXPANDING, we use 120m rolling (diagnostic 2026-10-10: expanding closes
~1.3pp of the gap); (2) CXO uses S&P OPERATING earnings vs our TTM
reported; (3) CXO yield inputs are monthly averages / prior-day Baa vs
our month-end.

**Curiosity (reported verbatim from the docstring):** post-fix MaxDD is
−33.72% for BOTH modes — plausible if both were in the same asset
through the drawdown episode, but note it as a spot-check item on any
re-run.

## 11. Known deviations from CXO specification (all labeled)

- **[D1] Z-score calibration window (MATERIAL):** CXO uses
  inception-to-date EXPANDING window; we use trailing 120m ROLLING.
- **[A1] Earnings:** CXO uses S&P OPERATING earnings yield; we use
  multpl.com TTM as-reported earnings / ^GSPC — likely explains most of
  the remaining CAGR gap.
- **[A2] Publication lag:** 1 month on all premiums (library convention;
  CXO unstated).
- **[A3] "Weighted" split:** proportional to positive z-scores
  (renormalized); CXO gives no formula.
- **[A4] Baa timing:** CXO uses prior-day Baa (Apr 2017 change); we use
  month-end.
- **[A5]** Trailing std = sample std (ddof=1); full 120 months required.
- **[A6] Cash:** CXO uses T-bills; we use BIL (2007+). VFISX (1991+)
  extends the backtest to 2002-08 with identical results.
- **[A7]** TLT/LQD inception Jul 2002 constrains the backtest start
  (matches CXO).

## 12. Honest ambiguity flags

1. **Labeled reconstruction, verdict MISS** — do not present as a
   verified replication of CXO's published figures.
2. Post-fix MaxDD identical (−33.72%) across both modes — reported as
   in the docstring; verify on re-run.

## 13. Pseudocode

```
INPUT: daily price panel P for [BIL, LQD, SPY, TLT]  (runner pre-trims; run() strips)
# self-loaded signal inputs:
FRED = read data/fred_cache.csv → GS10, TB3MS, BAA (monthly, month-end labels)
EY   = read data/sacevs_earnings.csv → ey (monthly)
prem_term   = GS10 − TB3MS
prem_credit = BAA − GS10
prem_equity = EY − GS10.reindex(EY.index)
prem = shift(1)                                    # 1-month publication lag
z = (prem − rolling(120).mean()) / rolling(120).std(ddof=1)
# map z to signal dates by calendar month:
Z = z indexed by Period("M"), reindexed to P's last-trading-day month-ends
for each signal date T in P's month-ends:
    row = Z(T); if any NaN: emit nothing; continue   # warmup
    pos = row[row > 0]
    if pos empty: w[BIL] = 1.0
    elif mode == bestvalue: w[asset(argmax(pos))] = 1.0
    else: w[asset(p)] = pos[p] / Σ pos                 # weighted
    assert sum(w) == 1.0
    emit w for T
# daily: ffill (no internal shift; runner applies B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
