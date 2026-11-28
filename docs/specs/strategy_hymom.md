# Implementation Spec — High-Yield Bond Momentum

**File:** `strategy_hymom.py` (class `HYMomentum`)
**Source:** Jostova, Nikolova, Philipov & Stahel (2013), "Momentum in
the Corporate Bond Market," Review of Financial Studies. The paper
documents strong momentum profitability for 3/6/9/12m formation/holding
windows in US corporate bonds 1991–2011, concentrated in
non-investment-grade — it reports anomaly t-stats, not a packaged
strategy backtest, so there is no single published CAGR/Sharpe to
replicate.
**Replication status:** labeled reconstruction (docstring: "Our
deviations: none material"; also "No documented deviations — implemented
per source spec").
**Spec scope:** the `HYMomentum` class and its single registry mode
`hymom_winner`.

## 1. Modes

| Mode | Rule |
|---|---|
| `hymom_winner` | Each month-end, hold the HY ETF with the highest trailing 6-month **excess** return over T-bills; if the winner's excess momentum is negative, hold 100% BIL |

Registry: `tickers = {"safe": "BIL"}`, `lookback_months = 6`.

## 2. Universe (exact tickers and roles)

- **Ticker roles:** `tickers = {"safe": "BIL"}` — the T-bill leg and the
  excess-return benchmark.
- **HY candidate universe** (ticker lists, not roles):
  `HY_UNIVERSE = ["HYG", "JNK", "HYGH", "SHYG"]`; only candidates
  present in the input panel are ranked.
- **Core HY guard:** `CORE_HY = ["HYG", "JNK"]` — weights are never
  emitted before both core tickers have data, so the late-inception
  HYGH/SHYG must not gate the warmup.
- **Runner ticker discovery:** `required_tickers()` returns
  `["HYG", "JNK", "BIL"]` — deliberately narrow. (Fixed Oct 14, 2026:
  the runner's `find_tickers` introspection only saw BIL from the
  registry tickers dict, so the strategy received no HY tickers and
  emitted all-zero weights — 0.00/0.00/0.0 in the CSV. The explicit
  `required_tickers()` override fixed it.) A broad list including
  HYGH/SHYG/IEF/LQD/TLT/SPY would truncate the runner window to the
  latest inception (~2013) via the common-period trim; IEF/LQD/TLT/SPY
  are never touched by the logic.
- `ALL_COLS = HY_UNIVERSE + ["BIL", "IEF", "LQD", "TLT", "SPY"]` defines
  the weight-frame columns (subset to what's in the panel).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the required tickers; resampled to
  month-end closes via `trading_calendar.month_end(X, "last")`.
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `Algo.prepare_panel` — the runner applies the **default trim**
  (common valid period over `required_tickers()` = HYG/JNK/BIL). The
  engine itself is the legacy `weights(X)` path (not
  `run_daily_direct`): monthly signals computed from month-end closes,
  forward-filled onto the daily index.
- No extra internal strip; the core-HY guard (§7) handles the warmup.

## 4. Signal computation (per month-end t)

Constants: `lookback_months = 6`.

**Step 1 — 6m total returns:** `ret6 = P(t)/P(t−6) − 1` per HY candidate
present in the panel (month-end closes, 6 calendar months back).

**Step 2 — 6m excess over T-bills:** `exc6 = ret6 − rf6` where
`rf6 = BIL(t)/BIL(t−6) − 1` (if BIL is in the panel; otherwise raw
total returns are used — fallback path).

**Step 3 — winner selection:** drop NaN; if no valid signal, emit zero
weights for t. `winner = idxmax(exc6)` — the HY ETF with the highest
6-month excess return. **Strict positivity gate:** if `exc6[winner] >
0`, hold 100% winner; otherwise (winner's excess ≤ 0, or no valid
signal with BIL available) hold 100% BIL. The gate is strict — a
winner with exactly 0.0 excess goes to BIL.

**Step 4 — core-HY guard:** all rows before the first date on which
both HYG and JNK have data are zeroed (`w.loc[index < first_valid] =
0.0`), so late-inception HYGH/SHYG never delay or distort the start.

## 5. Portfolio construction

- Single-ETF concentration: 100% in the winner or 100% in BIL —
  never split, never short.
- Monthly weights forward-filled onto the daily index (`reindex(ffill)`)
  and held constant between month-ends.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Winner ties | `idxmax` — first in `HY_UNIVERSE` column order wins (HYG before JNK before HYGH before SHYG); not specified in the paper |
| Winner excess == 0 | Strict `> 0` → goes to BIL |
| BIL missing from panel | Falls back to raw total returns (no excess computation) |
| No valid HY signal | Zero weights for that month |
| Late-inception candidates | Ranked when present; never gate the start (core-HY guard) |

## 7. Warmup, validity, and start of track record

- **Signal warmup:** 6 months of month-end closes (plus BIL history for
  the excess computation).
- **Start gate:** no weights before HYG and JNK both have data
  (HYG/JNK inception ~2007; reference window starts 2007-12-04).
- The legacy `weights()` path emits the monthly frame forward-filled to
  daily; the runner applies its standard execution shift.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly; the full 100% rotates to the new winner (or
  BIL) each month-end.
- **Signal → execution:** the month-end signal is applied to the next
  month (no lookahead) — the runner's standard shift on the
  forward-filled weight frame.
- Note the paper uses overlapping 6-month holding portfolios; ours is
  the standard month-end adaptation (1-month hold, re-selected monthly)
  — flagged as assumption A2 in the code.

## 9. Costs

- **None modeled.** Figures are gross; monthly 100% rotation between
  HY ETFs is the turnover reality.

## 10. Reference results (for validation, not for fitting)

- **Post-fix (current): 5.04% CAGR / 0.80 Sharpe / −22.03% MaxDD**
  (2007-12-04 → 2026-10-13) — after the Oct 14, 2026
  `required_tickers()` fix.
- ⚠️ **Superseded:** the docstring's older "Ours 4.51%/0.65 (per Oct 10
  notes)" and the 0.00/0.00/0.0 CSV row both predate the fix (the zeros
  were the all-zero-weights bug). Do NOT quote the 4.51% or the zeros
  as current — re-run before quoting.

## 11. Known deviations from the paper

1. **ETF proxies** (HYG/JNK + HYGH/SHYG when available) for the paper's
   bond portfolios.
2. **Monthly rebalance of the 6m signal** vs the paper's overlapping
   6-month holding portfolios (assumption A2).
3. **BIL as the T-bill leg** and excess-return benchmark.
4. Single-winner concentration (the paper sorts into portfolios; we hold
   the top ETF).

## 12. Pseudocode

```
INPUT: daily closes for HYG, JNK, BIL (+ HYGH/SHYG if present); runner-trimmed to common valid period
Pm = month-end closes ("last")
for each month-end t in Pm:
    ret6 = Pm(t)/Pm(t−6) − 1 over HY candidates present
    exc6 = ret6 − (BIL(t)/BIL(t−6) − 1)
    s = exc6.loc[t].dropna()
    if s empty: emit zero weights; continue
    winner = argmax s                                   # ties → first in HY_UNIVERSE order
    w = {winner: 1.0} if s[winner] > 0 else {BIL: 1.0}  # strict positivity gate
zero all rows before HYG and JNK both have data
forward-fill monthly weights onto the daily index (runner applies execution shift)
```
