# Implementation Spec — TQX MiniMom Part 2 (TradeQuantiX 2026)

**File:** `strategy_tqxminimom.py` (class `TQXMiniMom`)
**Source:** TradeQuantiX newsletter, "Systematic Trading with
TradeQuantiX", Momentum Mini-Portfolio Development series, Part 2 — USA
Pullback Momentum (2026-08-20):
https://www.tradequantixnewsletter.com/p/momentum-mini-portfolio-development-302
(article text in `docs/literature/web/tradequantix-minimom/`).
**Replication status:** LABELED RECONSTRUCTION of the stated rules. All
performance charts in the article are image-only, so no numeric source
targets exist for Part 2 — validation is qualitative (trade-profile
match) plus mechanics. The author's final system code is in a private
GitHub (not accessible); every gap is labeled DOCUMENTED INFERENCE /
DEVIATION / EXTENSION in the code docstring.
**Spec scope:** the 2 PROMOTED modes (`tqxminimom_us_pullback`,
`tqxminimom_us_nopullback`). Parts 1 (TSX) and 3 (ASX) exist only as
US-adapted sandbox modes and are NOT promoted (TSX: HOLD — unresolved
F3; ASX: REJECTED — structural survivorship bias). The author's 25%
deep-pullback variant also stays in the sandbox
(`research/sandbox/sandbox_strategy_tqxminimom.py`).
**Panel contract:** SELF_LOADING. The strategy loads its own PIT price
panels + membership from `data/` parquet/csv files and ignores the
runner's panel. Prices are adjusted closes from the repo OHLCV panels.

## 1. Modes

| Mode | Pullback threshold | Entry rank basis | Exit rank basis | fee_bps default |
|---|---|---|---|---|
| `tqxminimom_us_pullback` | 15% | within pullback-filtered set | full universe, top 50% | 0 (gross) |
| `tqxminimom_us_nopullback` | 0% (none) | full universe | top_n + 2 = 7 | 0 (gross) |

Both modes share everything else: 3 sleeves × 5 positions, 252d momentum
factor, 200-day SMA uptrend screen, 15% trailing stop, $5 min price,
every-5-trading-day drift rebalance at 10% tolerance, same-close
execution. They differ ONLY in `pullback_pct` (0.15 vs 0.0) and the
exit-rank rule that follows from it (see §5).

## 2. Universe (exact sleeves and roles)

Three independent sleeves, each 1/3 of capital, each holding up to 5
positions (15 total). Holdings may overlap across sleeves (faithful to
the article's nominal system).

| Sleeve (article) | Repo panel | PIT membership file | Substitution |
|---|---|---|---|
| NDX (Nasdaq 100) | `data/nasdaq100_ohlcv.parquet` | `data/membership/nasdaq100.csv` | none (direct) |
| OEX (S&P 100) | `data/dow30_ohlcv.parquet` | `data/membership/dow30.csv` | DOCUMENTED DEVIATION: Dow 30 PIT (no OEX membership in repo) |
| RUI (Russell 1000) | `data/sp500_ohlcv.parquet` | `data/membership/sp500.csv` | DOCUMENTED DEVIATION: S&P 500 PIT (no RUI membership in repo) |

Concentration caveat (F5): the OEX sleeve picks top-5 of 30 Dow stocks
(16.7% of universe) vs the article's top-5 of 100 (5%) — 3.3× the
selectivity, on a price-weighted mega-cap index. The NDX sleeve (top-5
of ~100) and S&P 500 sleeve (top-5 of ~500) are close to the article's
selectivity.

Eligibility on any day: ticker is in the price panel AND in the
membership file with a spell covering the day (`date_added <= t <
date_removed`, NaT removal = still member). A ticker in the panel but
never in membership is never eligible (e.g. delisted names present in
the panel without a membership spell).

## 3. Data inputs and point-in-time timing

- Panels: `data/<panel>_ohlcv.parquet` (`Close`, `Volume` columns;
  `Volume` is loaded but unused by the Part 2 engine). Weekday-filtered
  (dayofweek < 5), deduplicated (keep first), zeros replaced by NaN then
  forward-filled within each sleeve.
- Membership: `data/membership/<panel>.csv` with `ticker`, `date_added`,
  `date_removed`. Expanded to a boolean date×ticker matrix (point-in-time:
  a stock is eligible only while a member).
- All datetime indexes normalized to `datetime64[ns]` on load.
- Panels start 2015-01-02; after the 257-day warmup the effective record
  starts ~2016-01. No weights are emitted before the first position
  (leading no-position period is trimmed).
- Every signal at day `t` uses closes through day `t` only (rolling
  windows are backward-looking; no lookahead — verified in the
  2026-10-19 critical review).

## 4. Signal computation (exact)

Per sleeve, per day `t`, for each eligible ticker with close `C`:

- Momentum factor: `score = C[t] / C[t-252] - 1` (252-trading-day total
  return; DOCUMENTED INFERENCE — the article says only "the factor
  ranking mechanism to be greater than zero").
- Full-universe rank: `rank_all = rank(score, descending, method="min")`
  across the sleeve's eligible columns.
- Uptrend: `C[t] > SMA200[t]`, `SMA200 = rolling mean of C over 200 days`
  (DOCUMENTED INFERENCE for "in an uptrend").
- Pullback depth: `C[t] / max(C[t-251..t]) - 1` (252-day rolling high).
- Entry screen (base): data present, `C > 0`, PIT member, `score > 0`,
  `C > SMA200`, `C >= $5`.
- Entry screen (pullback mode): base AND pullback depth `<= -0.15`.
- Entry rank: `rank_entry = rank(score)` computed ONLY over tickers
  passing the entry screen (DOCUMENTED INTERPRETATION of "must be 15%
  off the yearly highs TO BE CONSIDERED FOR ENTRY"). In the no-pullback
  mode the entry screen equals the base screen, so `rank_entry` is the
  rank within the base-screen set (not literally the full universe).

## 5. Portfolio construction

- Ideal position size: `tw = (1/3) / 5 = 1/15 ≈ 6.67%` of the book per
  position (sleeve capital / top_n). Idle cash earns 0%.
- Entries (evaluation days = every day for both modes): if a sleeve
  holds < 5 positions, fill from candidates with `rank_entry <= 5`,
  best rank first, until 5 held or candidates exhausted.
- Exits (checked daily for stops; rank/screen exits on evaluation days):
  1. **Trailing stop** (daily): exit if `C[t] < peak × (1 - 0.15)`,
     where `peak` is the running maximum close since entry
     (DOCUMENTED INFERENCE: 15%).
  2. **Screen failure** (eval days): exit if the ticker no longer passes
     the base screen — i.e. `score <= 0` OR `C <= SMA200` OR price/data
     failure. Both the factor>0 and uptrend conditions are HOLDING
     conditions, not just entry filters (DOCUMENTED EXTENSION, F2).
  3. **Rank decay** (eval days): pullback mode — exit if
     `rank_all > 0.5 × n_universe` (top-50% fractional exit;
     DOCUMENTED INFERENCE per (d2): pullback entries sit at median
     full-universe rank ~30, so an absolute buffer would churn).
     No-pullback mode — exit if `rank_all > top_n + exit_buffer = 7`.
- Rebalance/resize: on any day with an entry or exit, all held positions
  in the sleeve are reset to exactly `tw`. Otherwise weights drift with
  prices (drift-adjusted bookkeeping: `w_now = w×(1+r)/(1+port_r)`).
- Drift rebalance: every 5th trading day (`i % 5 == 4`), if any held
  position's drifted weight deviates from its target by > 10%
  (relative), reset all held positions to `tw`.

## 6. Rebalance schedule and execution timing

- Evaluation: daily (entries, screen/rank exits); trailing stop daily.
- Drift rebalance: every 5 trading days (NOT calendar-weekly — F8).
- Execution: SAME-CLOSE (closing-auction convention per the article).
  Signals computed on close `t` are booked at close `t`; the book earns
  returns over (t, t+1] (Convention A: `B[t]` decided at close `t`,
  P&L via `B.shift(1) × (X-1)`). OPTIMISTIC-BIAS CAVEAT (F1): a signal
  requiring the close cannot trade that same close live; numbers are
  gross of this shortfall. Do NOT "fix" this by adding a lag — it would
  change every number and contradict the article's stated convention;
  disclose instead.
- Costs: registry default `fee_bps = 0` (gross). `run()` sets
  `res.fee = fee_bps/10000`; AlgoResult charges fee × |rebalanced
  notional|. The shared runner records frictionless stats from B/X and
  ignores `res.fee`; net numbers come from `res.equity` with `fee_bps`
  set. Cost sensitivity measured 2026-10-19 (AlgoResult fee path,
  2016-01-04 → 2026-10-09, 2,708 days):
  — pullback (turnover 14.2×/yr): 0 bps 17.17%/0.78/−31.2% →
  5 bps 16.33%/0.75/−31.4% → 10 bps 15.50%/0.72/−31.6% →
  20 bps 13.86%/0.66/−32.2% (drag ~1.67pp/yr at 10 bps).
  — no-pullback (turnover 43.7×/yr): 0 bps 21.04%/0.82/−37.5% →
  5 bps 18.42%/0.74/−37.8% → 10 bps 15.86%/0.66/−38.7% →
  20 bps 10.90%/0.51/−44.9% (drag ~5.2pp/yr at 10 bps — the gross
  headline is materially overstated; net of 10 bps the pullback mode has
  the better Sharpe 0.72 vs 0.66).

## 7. Per-mode parameter tables

### `tqxminimom_us_pullback`

| Param | Value | Source |
|---|---|---|
| sleeves | nasdaq100 / dow30 / sp500, 1/3 each | article (OEX/RUI substituted) |
| factor | mom252 | DOCUMENTED INFERENCE |
| top_n | 5 per sleeve | article |
| pullback_pct | 0.15 | article |
| exit_rank_frac | 0.5 | DOCUMENTED INFERENCE (d2) |
| exit_buffer | 2 (unused in this mode) | — |
| trail_pct | 0.15 | DOCUMENTED INFERENCE |
| uptrend_sma | 200 | DOCUMENTED INFERENCE |
| mom_window | 252 | DOCUMENTED INFERENCE |
| min_price | 5.0 | DOCUMENTED INFERENCE |
| rebalance_every | 5 trading days | article "weekly" (F8) |
| drift_tol | 0.10 | article |
| trend_exit | False | — |
| fee_bps | 0.0 | repo convention (gross default) |

### `tqxminimom_us_nopullback`

Identical to the pullback mode EXCEPT: `pullback_pct = 0.0` (no pullback
filter; entry screen = base screen) and the exit rule uses
`exit_rk = top_n + exit_buffer = 7` (no `exit_rank_frac`).

## 8. Validation summary (2026-10-19)

- Gross (self-loading run, ~2016-01-04 → 2026-10-09): pullback
  17.17%/0.78/−31.2% (568 trades, avg hold 43d, avg win +20.4%, avg
  loss −6.5%); no-pullback 21.04%/0.82/−37.5% (1,926 trades, avg hold
  18d, avg win +9.5%, avg loss −3.3%).
- Qualitative match vs the article (no numeric Part-2 targets exist):
  no-pullback beats pullback standalone (author's claim ✓); pullback
  trade profile matches the author's described profile (avg win ~30%,
  51d winning holds, avg loss ~10% — ours +20.4% / 43d / −6.5%).
- Critical review (2026-10-19): no logic bugs; PIT/lookahead PASS;
  Part-2 rule fidelity GOOD. Doc fixes F1/F2/F5/F6/F7/F8 applied at
  promotion; F3/F4 labeled in the sandbox file (Parts 1/3 only).
- Known caveats: same-close optimistic bias (F1); OEX sleeve
  concentration (F5); panels miss 7–41% of PIT ever-members (delisted
  coverage gap — numbers are upper bounds); idle cash earns 0%.

## 9. Independent review of this spec

Reviewed 2026-10-19 against `strategy_tqxminimom.py` (line-by-line
re-read after drafting). Checklist: universe exact (§2 ✓ — sleeve
panels/membership match the registry); signals exact (§4 ✓ — score,
rank, SMA, pullback formulas match `_sleeve_indicators`); construction
exact (§5 ✓ — `tw = capital/top_n`, entry fill, exit order: stop →
screen → rank, drift rule `i % 5 == 4` all match `run()`); timing (§6 ✓
— Convention A + same-close caveat matches the docstring and
AlgoResult); per-mode tables (§7 ✓ — every value read off the registry).
Gaps found and fixed during review: (1) the no-pullback entry rank is
within the base-screen set, not the raw full universe — §4 now states
this; (2) `Volume` is loaded but unused by Part 2 — §3 now says so
instead of implying a liquidity screen; (3) the exit order in code is
stop → trend-exit (disabled) → screen/rank, and §5 lists the operative
order. Verdict: a competent quant can implement from this spec alone.
