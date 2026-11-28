# Implementation Spec — Cross-Sectional Momentum Long-Short (S&P 500 PIT)

**File:** `strategy_xsmom.py` (class `XSMomAlgo`)
**Source:** Idea: Maulin (Oct 13, 2026) — "within SPY, short the stocks
that are down and long the ones that are up"; he explicitly asked to
test the regime-gated variant (short losers only when SPY < 200d MA).
Ranking conventions after Jegadeesh & Titman (1993, JF) (6-month
formation long-short momentum, ~1%/month 1965–1989 CRSP); the 12-1
skip follows Jegadeesh (1990, JF) on short-term reversal; the stop/gate
motivation is Daniel & Moskowitz (2016, JFE) ("Momentum Crashes").
**Replication status:** ORIGINAL RESEARCH (Maulin's construction). The
12-1 ranking is a verified J-T convention; decile long-short on PIT
S&P 500, the gate, and the stop are the file's construction.
**Spec scope:** all 10 registry modes.

## 1. Modes

| Mode | Lookback | Sleeve | Rule |
|---|---|---|---|
| `xsmom_1m_ls` | 1m | ls | Top/bottom decile by 1m return, ±0.5 legs |
| `xsmom_3m_ls` | 3m | ls | Same, 3m |
| `xsmom_6m_ls` | 6m | ls | Same, 6m (J-T formation) |
| `xsmom_12m_ls` | 12-1 (skip newest month) | ls | Same, 12-1 |
| `xsmom_6m_gated` | 6m | ls_gated | Long winners always; short losers ONLY when SPY < 200d MA at month-end, else the short sleeve sits in BIL |
| `xsmom_12m_gated` | 12-1 | ls_gated | Same gating with 12-1 ranking |
| `xsmom_6m_shortonly` | 6m | short | SHORT-ONLY bottom decile, 100% gross short (−1.0) |
| `xsmom_6m_shortonly_gated` | 6m | short_gated | Short losers only when SPY < 200d MA, else 100% BIL — THE thesis test |
| `xsmom_6m_capw` | 6m | ls_capw | 6m LS, cap-weighted within legs (shares history from 2016-01-31) |
| `xsmom_6m_stop` | 6m | ls_stop | 6m LS with 20% stop-loss on shorts (cover any short that rallies 20% above entry; re-short next rebalance if still bottom-decile) |

## 2. Universe (exact tickers and roles)

- **Candidates:** PIT S&P 500 members via `members_on("sp500", date)`
  (cached per month in `_pit_cache`); candidates additionally need full
  lookback price history (momentum panel is NaN otherwise — no warmup
  zero-filling, per the standing rule).
- **Roles (per-algorithm, in each registry entry):** `tickers =
  {"cash": "BIL"}` — `cash_col` read from config; logic never uses
  ticker literals.
- `investable` = `[BIL] + constituent columns` (set in
  `_compute_monthly_weights`).

## 3. Data inputs and point-in-time timing

Self-loaded (the runner's panel is ignored — see §9):

- `data/sp500_prices.parquet` — constituent daily closes (1995+;
  columns sanitized `.` → `-`).
- `data/taa_prices.csv` — BIL / SHY / SPY daily.
- `data/fundamentals_ttm_pit.parquet` — PIT shares outstanding
  (capw mode only; history starts 2016-01-31).
- **Cash leg "BIL":** BIL total return from 2007-05-30, spliced with
  SHY (1–3y Treasury) 2002-07-30 → 2007-05-29, and **0% before
  2002-07-30** ("no T-bill series in the repo" — flagged; comparisons
  vs cash are cleanest post-2007).
- **Month-ends:** actual last trading day per calendar month; the
  trailing incomplete month is dropped (`if not me[-1].is_month_end:
  me = me[:-1]` — note this checks the CALENDAR month-end, so a panel
  ending on the last trading day before a weekend/holiday month-end is
  dropped as "partial").
- **Momentum panels** on month-end closes:
  - 1m: `P/P.shift(1) − 1`; 3m: `P/P.shift(3) − 1`;
    6m: `P/P.shift(6) − 1`;
  - **12-1: `P.shift(1)/P.shift(13) − 1`** — 12-month return skipping
    the most recent month (Jegadeesh 1990 / J-T convention).
- **SPY 200-day gate:** computed on SPY's OWN daily calendar
  (`taa["SPY"]`, ffilled first — the TAA panel is a union calendar so
  SPY is NaN on market holidays; **without ffill, min_periods=200 made
  the MA NaN almost always and the gate never fired — found and fixed
  2026-10-15: the gate was 0/381 months before the fix**). `gate =
  (SPY < MA200).reindex(month-ends).fillna(False)`.
- `MIN_CAND = 10` — months with fewer candidates are skipped.

## 4. Signal computation (per month-end M)

- `mrow` = momentum values at M, dropna; `cand` = candidates in PIT
  membership at M.
- **capw mode:** shares row reindexed to candidates, dropna, > 0;
  `mcap = month-end close × shares`, dropna, > 0; candidates =
  mcap.index. Empty → month skipped (so `xsmom_6m_capw` has no signals
  before the shares history starts, 2016-01-31).
- `ranked` = candidates by momentum descending; `d = max(1,
  len(cand)//10)` (decile size); `longs` = top d; `shorts` = bottom d.
- `gate_on = gate.loc[M]`.

Sleeve weights (per month-end M):

| Sleeve | Longs | Shorts | Cash |
|---|---|---|---|
| `ls`, `ls_stop` | +0.5/d each | −0.5/d each | — |
| `ls_capw` | +0.5 × mcap/mcap.sum() | −0.5 × mcap/mcap.sum() | — |
| `ls_gated` | +0.5/d each | −0.5/d each iff gate_on | +0.5 iff gate off |
| `short` | — | −1.0/d each | — |
| `short_gated` | — | −1.0/d each iff gate_on | 100% BIL iff gate off |

- **Weight convention (sleeve terms):** LS legs ±0.5 (dollar-neutral;
  net 0, gross 1.0). Short-only: weights sum to −1.0 (100% gross
  short). Gated modes park the inactive short sleeve in BIL so
  invested capital stays 1.0.
- Diagnostics recorded: `n_signals`, `gate_on_frac`, `first_signal`,
  `last_signal` (`_diag`).

### Stop-loss (`ls_stop` only — `_apply_stop_loss`)

- For each signal month M with shorts: `E` = first trading day after M
  (execution close); `entry` = close at E per short.
- Until the next signal month's execution day: if any short's close
  rallies to **≥ 1.20 × entry** (`ratio ≥ 1.20`), that short is covered
  (weight → 0) from the trigger day until the next rebalance's first
  live day (exclusive — a still-bottom-decile name is re-shorted there
  and keeps its first day; fixed 2026-11-14, Oct-19 forensic MINOR
  batch 1).
- NaN entry/price → no trigger (`fillna(False)`).

## 5. Portfolio construction

- Monthly weight frame `B_m` on month-ends, columns `[BIL] +
  constituents`.
- Daily: `B_d = B_m.reindex(px.index).ffill().shift(EXEC_LAG=1)` —
  **one internal shift**, then reindexed to panel columns. For
  `ls_stop`, the stop-loss overlay is applied to the shifted daily
  frame.
- Weight rows for LS sum to 0 net (±0.5 legs); short-only rows sum to
  −1.0. (The runner's return accounting handles signed weights; BIL
  rows are +1.0.)

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Momentum ties | pandas `sort_values` descending (deterministic) |
| Decile size | `d = max(1, len(cand)//10)` — floor division |
| Gate boundary | Strict `SPY < MA200`; NaN → False (BIL / no short) |
| Stop boundary | `ratio ≥ 1.20` triggers (inclusive) |
| Capw zero/NaN mcap | Dropped from candidates |
| `< 10` candidates | Month skipped |

## 7. Warmup, validity, and start of track record

- Warmup = the lookback (1/3/6/12 month-ends) + PIT membership; no
  zero-filling — candidates need full lookback history.
- Valid start = first month-end with non-zero weights
  (`compute_valid_start_date` on `B_m`).
- `xsmom_6m_capw` effectively starts 2016-02 (shares history from
  2016-01-31) — documented, not backfilled.

## 8. Rebalance schedule and execution timing

- **Monthly** rebalance (1-month holding — the paper's 6-month
  overlapping holding is NOT used; deviation noted).
- **Execution = signal M → effective M+2 trading days:** the code
  applies `EXEC_LAG = 1` internally (`shift(1)` puts weights at M+1)
  AND the runner applies its unconditional `B.shift(1)` (applies them
  from M+2). The docstring is explicit: "a 2-day total execution lag,
  matching the paper's next-close execution (Convention A)."
- The file's own `main()` uses `res.equity` directly (no second
  shift); its figures reflect only the 1-day internal EXEC_LAG
  (next-day execution), not the 2-day runner total.
- **No transaction costs.**

## 9. Panel contract

- **SELF-LOADING — runner panel ignored:** `run(S)` ignores S and
  calls `_load_panels()` (constituent closes + BIL panel + momentum
  panels + gate + shares). `run_daily_direct(prices_daily)` uses the
  passed panel for PRICES but `_compute_monthly_weights()` always uses
  the internal panels — the two entry points are not equivalent.
- Module-level `_panel_cache` / `_pit_cache` persist across modes in
  one process.
- `DATA_SOURCES`: yahoo BIL, SHY, SPY; parquet fundamentals_ttm_pit,
  sp500_prices; csv taa_prices.csv.

## 10. Worked example

`xsmom_6m_gated` at M = 2008-10-31: 420 PIT candidates with 6m history;
d = 42. Longs = 42 winners × +0.5/42; SPY < 200d MA → gate on →
shorts = 42 losers × −0.5/42. Weights effective M+2 trading days.
If the gate were off: longs × +0.5/42, BIL 0.5, no shorts.

## 11. Reference results (for validation, not for fitting)

Measured 2026-10-15 (signals 1996-01-31 → 2026-09-30, equity to
2026-10-09, next-day execution (1-day internal EXEC_LAG only, as
computed by `main()`; the runner path adds a second shift for a
2-day total), no costs; re-measured after the
EXEC_LAG 2→1 fix and the SPY-gate ffill fix — prior numbers used a
3-day lag and a never-firing gate; **do not quote the pre-fix
numbers**):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `xsmom_1m_ls` | −2.60% | −0.24 | −66.46% |
| `xsmom_3m_ls` | −3.86% | −0.31 | −78.87% |
| `xsmom_6m_ls` | −3.99% | −0.31 | −82.55% |
| `xsmom_12m_ls` | −2.39% | −0.18 | −79.02% |
| `xsmom_6m_gated` | +3.41% | +0.26 | −56.51% |
| `xsmom_12m_gated` | +4.26% | +0.32 | −55.21% |
| `xsmom_6m_shortonly` | −23.89% | −0.79 | −99.98% |
| `xsmom_6m_shortonly_gated` | −10.45% | −0.41 | −96.86% |
| `xsmom_6m_capw` (2016-02-28 →) | +3.40% | +0.23 | −21.67% |
| `xsmom_6m_stop` | −2.94% | −0.25 | −76.19% |

BIL buy-and-hold same window: 1.28% CAGR (2.19% over the 2016+ capw
window). Verdict (in-file): unconditional cross-sectional long-short
on large-cap PIT is a consistent loser — the short leg is the poison;
Maulin's gate rescues the idea (6m LS −3.99% → +3.41% gated; gate on
23.6% of months). The 20% stop helps at the margin (+1.05pp CAGR,
+6.4pp MaxDD vs plain 6m LS). Cap-weighting beats equal-weight over
2016+ (+3.40% vs −0.79% same-window). J-T's ~1%/mo does NOT transfer
to large-cap PIT with monthly rebalancing.

Drawdown anatomy (observed): `xsmom_6m_ls` −82.55%, peak 2000-03-10 →
trough 2025-03-10, NEVER recovered (25 years of grinding decay);
`xsmom_6m_gated` −56.51%, peak 2008-01-09 → trough 2009-05-08,
recovered 2021-01-12 (GFC short-squeeze; the gated sleeve lost −9.04%
in Dec-2008 alone); `xsmom_6m_shortonly_gated` −96.86%, never
recovered — the short leg's left tail dominates its mean.

## 12. Known deviations from J-T (1993)

1. Large-cap PIT universe (paper: CRSP all-stocks).
2. 1-month holding/rebalance (paper: 6-month holding with overlapping
   portfolios).
3. No transaction costs.
4. 2-day total execution lag (code EXEC_LAG=1 + runner shift) vs the
   paper's next-close execution — matched by construction.
5. Cash "BIL" spliced with SHY pre-2007-05-30 and 0% before 2002
   (flagged; cleanest post-2007).

## 13. Pseudocode

```
INPUT: self-loaded panels: constituent closes (1995+), BIL/SHY/SPY, PIT shares, members_on
M = month-ends (last trading days; drop trailing partial month)
moms: 1m/3m/6m = P/P.shift(L)-1; 12-1 = P.shift(1)/P.shift(13)-1
gate[M] = SPY < MA200(SPY) on SPY's own ffill'd calendar
for each month-end M:
    cand = PIT members with valid momentum (>= 10 else skip)
    [capw: cand = positive-mcap subset; empty -> skip]
    d = max(1, len(cand)//10); longs = top d; shorts = bottom d
    sleeve weights per §4 table (gated: shorts/BIL per gate)
B_d = ffill(B_m to daily).shift(1)          # EXEC_LAG=1
[ls_stop: cover shorts rallying >=20% above entry until next rebalance]
# runner applies B.shift(1) again -> effective M+2
```

## Quarantined modes (Oct 31, 2026)

xsmom_6m_shortonly, xsmom_6m_shortonly_gated moved to `research/sandbox/sandbox_strategy_xsmom.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
