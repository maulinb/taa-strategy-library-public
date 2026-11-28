# Implementation Spec — Volatility-Weighted Global Momentum

**File:** `strategy_volweightedmom.py` (class `VolWeightedGlobalMomentum`)
**Source:** PortfolioDB (strategy author not named) (2024+),
"Volatility-Weighted Global Momentum Portfolio"
(https://www.portfoliodb.com/portfolios/volatility-weighted-global-momentum-portfolio).
**Replication status:** labeled reconstruction.
**Spec scope:** both registry modes, `volweightedmom_standard` and
`volweightedmom_intermediate`.

## 1. Modes

| Mode | Momentum blend (`score_spec`) | Vol window |
|---|---|---|
| `volweightedmom_standard` | `mom3612` = mean(3m, 6m, 12m total returns) | 60 trading days |
| `volweightedmom_intermediate` | `mom3612w` = (r3 + 2·r6 + r12)/4 | 60 trading days |

Both modes: same 8-ETF universe, top-3 selection, inverse-vol weighting,
monthly, fully invested. They differ only in the momentum blend formula.

## 2. Universe (exact tickers and roles)

Both modes: `funds = ["SPY", "QQQ", "EEM", "EFA", "GLD", "TLT", "IEF",
"XLE"]` (fixed order in the registry; `investable = sorted(set(funds))`
in the class). No cash role — the strategy is fully invested at all
times (no absolute-momentum / cash filter, per the card — A3).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted). Signals and returns
  from these.
- **Signal calendar:** `groupby(index.to_period("M")).tail(1)` on the
  price panel — actual last trading day of each month (rows actually
  present, not calendar month-ends). The momentum/volatility lookbacks
  reach into whatever history the panel holds before the trim date.
- **Momentum inputs:** `r3/r6/r12 = pct_change(3/6/12)` on the monthly
  last-trading-day closes.
- **Volatility input:** 60-trading-day rolling std of daily total
  returns (`min_periods = 30`, i.e. half the window — A2), sampled at
  the same month-ends, then `reindex(prices_m.index).ffill()` to align
  to the price month-ends (the vol series starts later due to rolling
  warmup; ffill is deemed safe for a slow-moving 60d measure).
- **Missing data:** `compute_valid_start_date` raises `ValueError` if
  any fund is missing from the panel or has fewer than 13 monthly
  observations.

## 4. Signal computation (per month-end T)

- Score (per asset): `mom3612` = (r3 + r6 + r12)/3; `mom3612w` =
  (r3 + 2·r6 + r12)/4. **The exact blend is unspecified on the card —
  both formulas are flagged assumptions (A1).**
- `srow = score.loc[T].dropna()` — assets with NaN score are excluded
  from selection that month.
- `top = srow.sort_values(ascending=False).index[:3]` — top 3 by score.
  Ties broken by pandas' deterministic sort order (not specified
  further; effectively stable order on the sorted index).
- Volatility: `vrow = vol_m.loc[T]`; for the selected top-3,
  `vols = vrow[top].replace(0, nan).dropna()`.
  - If `vols` empty (all NaN/zero vol) → equal weight 1/3 each.
  - Else `w = (1/vols) / (1/vols).sum()` — inverse-vol weights over the
    top 3 (assets with missing vol are silently dropped from the
    weighting but remain "selected").
- **Fallback:** if `top` is empty (no valid scores) → equal weight 1/8
  across all funds that month.
- **Weight invariant:** monthly weights are asserted to sum to 1.0
  within 1e-10; violation raises `RuntimeError` (hard error, never
  silent renormalize).

## 5. Portfolio construction

- Fully invested across the top 3 (or fallback 1/8 × 8). No cash.
- Columns are `self.investable` (sorted tickers).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Momentum ties | pandas `sort_values` descending (deterministic, order not documented) |
| Zero/missing vol | Zero → NaN → dropped from weighting; all-missing → equal weight |
| No valid scores | Equal weight 1/8 across all funds |

## 7. Warmup, validity, and start of track record

- `min_history_months = 13` (constructor).
- Valid start: per fund, the month-end of its 13th valid monthly
  observation; start = the max across funds
  (`compute_valid_start_date`). Raises if any fund has < 13 months.
- The runner path (`run`) first applies `strip_until_all_tickers_valid`
  (drop leading rows until all 8 tickers valid), then
  `run_daily_direct` trims the panel to `loc[start_date:]`.

## 8. Rebalance schedule and execution timing

- **Monthly rebalance** on the signal schedule.
- **CODE QUIRK — double execution lag:** `run_daily_direct` applies
  `.shift(1)` to the forward-filled monthly weights INTERNALLY
  (`monthly_weights.reindex(combined).ffill().shift(1)`), recording
  B_d[t] = weights decided at month-end T−1day. The runner then applies
  its unconditional `B.shift(1)` on top. Net effect under the current
  runner: the month-end-T signal becomes effective at **T+2 trading
  days**, not T+1. The in-file docstring ("positions applied to the NEXT
  month") and the code comment do not acknowledge the second shift.
  A builder reproducing runner behavior must apply BOTH shifts; a
  builder reproducing the strategy's standalone intent applies ONE.
- The file's own `main()` computes stats as
  `(res.B.shift(1) * (res.X - 1))` — i.e. it reproduces the runner's
  second shift (2-day total lag), consistent with the quirk above.

## 9. Panel contract

- **Runner default** — no `prepare_panel` override; the price panel comes
  from the runner (declared tickers).
- `DATA_SOURCES` declares yahoo: EEM, EFA, GLD, IEF, QQQ, SPY, TLT, XLE.
- The runner's `run(S)` path strips to all-tickers-valid before signals.

## 10. Worked example

At month-end T the scores (%) are SPY 12, QQQ 18, EEM −4, EFA 3,
GLD 9, TLT −8, IEF −2, XLE 15 → top 3: QQQ, XLE, SPY. 60d daily vols:
QQQ 0.22, XLE 0.28, SPY 0.16 (annualized-scale irrelevant — ratio
only). Inverse vols: 4.545, 3.571, 6.250 → weights 31.7%, 24.9%,
43.5%. Effective (under the current runner) from T+2 trading days.

## 11. Reference results (for validation, not for fitting)

From the docstring (2005-11-30 → 2026-10-08):

- Ours: **12.80% CAGR / 0.91 Sharpe / −18.3% MaxDD** vs PortfolioDB card
  **15.42% / 0.90 / −16.3%** (34y). 1Y: ours +23.2% (to Sep-2026) vs
  card +37.7% (endpoint-sensitive). (Mode not named in-file for the
  12.80% figure — presumably `volweightedmom_standard`.)

## 12. Known deviations from the source

1. Momentum blend formula unspecified — mean(3m,6m,12m) assumed;
   intermediate-weighted variant also shipped (A1).
2. 60-trading-day vol lookback assumed (A2).
3. No cash filter per card (A3) — fully invested even when all scores
   are negative.
4. In-file execution-lag accounting (the code's own `.shift(1)`) vs the
   runner's unconditional shift produces a 2-day total lag.

## 13. Pseudocode

```
INPUT: daily adjusted closes P for the 8 funds
M = actual last trading day of each month in P
Pm = P at M; r3/r6/r12 = pct_change(3/6/12) on Pm
vol_d = rolling60(std(daily rets), min_periods=30); vol_m = vol_d at M, ffilled
for each month-end T in M:
    score = (r3+r6+r12)/3  (standard) or (r3+2*r6+r12)/4 (intermediate)
    top3 = 3 largest scores (dropna)
    if none: w = 1/8 each; else w = inv-vol(top3), normalized (missing vol dropped)
    assert sum(w) == 1.0 (1e-10)
# Execution (code as-is):
B_d = ffill(monthly weights to daily).shift(1)   # strategy's own lag
# runner applies B.shift(1) again -> effective T+2
```

## `_ext_gcf` modes (low-drawdown extension, Nov 25, 2026)

Same rules; the gold leg is a CHAIN-LINKED series — GC=F (COMEX gold
futures) returns before GLD's first valid date (seam 2004-11-18), GLD
returns after it; post-seam levels equal GLD exactly. Built by
`_splice_gold_prices()` in `prepare_panel` (runner path) and in `run()`
(direct calls). The mode holds a futures contract, not bullion, before
the seam — roll/contract difference disclosed; the `_gcf` tier label
marks it.

| Mode | New start | CAGR / Sharpe / MaxDD-d / MaxDD-m | Overlap vs original |
|---|---|---|---|
| `volweightedmom_standard_ext_gcf` | 2004-04-30 | 12.86% / 0.926 / -18.28% / -13.36% | dCAGR +0.04pp, dMaxDD 0.00pp, 1 diff day (2005-12-01) — PASS |
| `volweightedmom_intermediate_ext_gcf` | 2004-04-30 | 12.36% / 0.886 / -18.28% / -15.71% | dCAGR +0.04pp, dMaxDD 0.00pp, 1 diff day — PASS |

Window end 2026-11-23. The single differing day is 2005-12-01: the
original's Oct-2005 12m scores are all-NaN (its panel starts Nov 2004),
so it holds the equal-weight fallback that month while the `_ext` holds
the real top-3 — a warmup artifact of the original's short history, not
a splice defect. Starts match the audit's predicted 2004-04-30 exactly.
Figures standalone, runner-equivalent panel, canonical `compute_stats`;
runner-trial verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran, 0 omitted).
