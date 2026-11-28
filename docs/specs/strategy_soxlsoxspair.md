# Implementation Spec — VIX-Gated Short SOXL/SOXS Pair

**File:** `strategy_soxlsoxspair.py` (class `SoxlSoxsPair`)
**Source:** Trade Intelligent (Substack), "Member Backtest Request: Timing
SOXS / SOXL Pair Trades" (2026-10-06);
https://tradeintelligent.substack.com/p/member-backtest-request-timing-soxs;
saved PDF snapshot at
`docs/literature/web/soxlsoxspair-tradeintelligent/paper-page.pdf`
(captured 2026-10-17).
**Replication status:** RULE REPLICATION of a practitioner's published
backtest post (not a peer-reviewed paper). The post gives the rule skeleton
plus qualitative findings and no per-config CAGR/Sharpe tables, so
validation is qualitative (rank-order checks) plus the one hard number it
publishes (open-days for the VIX≥30 gate).
**Spec scope:** all 8 modes (2 rebalance frequencies × 4 VIX gates) of
`SOXLSOXSPAIR_MODE_REGISTRY`.

## 1. Modes

| Mode | Rebalance | VIX gate |
|---|---|---|
| `soxlsoxs_daily_nofilter` | daily | none — trade always on |
| `soxlsoxs_daily_vixlt20` | daily | ON when VIX < 20 |
| `soxlsoxs_daily_vix20plus` | daily | ON when VIX ≥ 20 |
| `soxlsoxs_daily_vix30plus` | daily | ON when VIX ≥ 30 |
| `soxlsoxs_weekly_nofilter` | weekly | none |
| `soxlsoxs_weekly_vixlt20` | weekly | ON when VIX < 20 |
| `soxlsoxs_weekly_vix20plus` | weekly | ON when VIX ≥ 20 |
| `soxlsoxs_weekly_vix30plus` | weekly | ON when VIX ≥ 30 |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Use |
|---|---|---|
| `bull3x` | SOXL | 3x long semiconductor bull ETF — short −0.5 when the pair is on |
| `bear3x` | SOXS | 3x inverse semiconductor ETF — short −0.5 when the pair is on |
| `vol` | VIX | gate signal (the runner panel carries Yahoo `^VIX`; the code maps `^VIX` → `VIX` when needed) |
| `cash` | RF | French daily risk-free rate when the gate is off |

When the gate is ON: short −0.5 SOXL / −0.5 SOXS (equal-dollar pair, 100%
gross short exposure). When OFF: 100% T-bill cash (French daily RF).
Every rebalance closes and re-opens the pair (per the source's
"closing: every rebalance closes the trade").

**Cash-leg caution (FX-INDEP-02, in code):** a panel column named `RF` is
the Regions Financial *stock price* (Yahoo), not a rate — the code always
drops the panel's `RF` column and re-attaches the French daily RF rate.
Do not "fix" this by reading `RF` from Yahoo prices.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/soxlsoxs_cache.csv` (SOXL, SOXS, VIX; standalone path via
  `ensure_cache`); in the library path the runner panel supplies them.
- **Cash rate:** `data/french_rf_daily.parquet` (French daily RF, in percent
  → divided by 100). Always (re-)attached inside the code.
- Gate comparisons on the raw VIX level: `< 20.0`, `≥ 20.0`, `≥ 30.0`.
  NaN VIX → gate fails (pair closed).

## 4. Signal computation (per decision date d)

- **Daily modes:** every trading day is a decision date.
- **Weekly modes:** decision dates = last trading day of each ISO week
  (normally Friday), via `strftime("%G-%V")` grouping.
- If the gate passes: `B[d] = (−0.5 SOXL, −0.5 SOXS, 0.0 cash)`.
- If the gate fails: `B[d] = (0, 0, 1.0 cash)`.
- Between decision dates the pair is held: decision weights are written as
  NaN on non-decision days and forward-filled (ffill fills NaN, not zeros —
  hence the NaN construction). Before the first decision, the book is flat
  cash (no lookahead, no zero-filled warmup).

## 5. Execution timing

**Convention A:** B[t] = weights decided at close t; the runner's
`B.shift(1)` applies the one-day execution lag — so a Friday-close decision
executes at Monday's open.

**Our deviations from the source:** (1) continuous compounding portfolio
(the source sizes each trade at a fixed $5,000/leg with no compounding —
ours compounds so modes are comparable with the rest of the library);
(2) idle capital earns the French daily risk-free rate (source is silent on
idle capital); (3) gross of borrow fees (the source itself flags borrow
fees as the deciding factor in low-VIX regimes — the one cost the model
cannot ignore in practice); (4) weekly rebalance anchored on Friday-close
decision / Monday-open execution (source says "holding a week" without
naming the day); (5) sample starts at the first date all three series are
available (measured 2010-03-12; source: Mar 2011).

## 6. Warmup

No lookback-based warmup. The track record starts at the **first date
where SOXL, SOXS and VIX all exist** (measured: 2010-03-12); no
zero-filling through the warmup.

## 7. Panel contract

**Runner default panel (no `prepare_panel` override).**
`run_daily_direct(prices_daily)` uses the runner's panel when given
(renaming `^VIX` → `VIX`, and always dropping/re-attaching the `RF` cash
rate); it falls back to its own `soxlsoxs_cache.csv` + French RF caches
when `prices_daily` is None. Not self-loading in the library path.

## 8. Reference results (for validation, not for fitting)

Measured **2010-03-12 → 2026-10-14**, runner shift convention, gross of
borrow fees (docstring SOURCE block):

| Mode | CAGR | Sharpe | MaxDD | Open days |
|---|---|---|---|---|
| daily_nofilter | 2.38% | 0.69 | −3.83% | 4,174 |
| daily_vixlt20 | 0.63% | 0.34 | −5.36% | 2,985 |
| daily_vix20plus | 3.24% | 1.09 | −3.83% | 1,189 |
| daily_vix30plus | 2.49% | 0.92 | −3.83% | 256 |
| weekly_nofilter | 2.36% | 0.69 | −3.83% | — |
| weekly_vixlt20 | 1.03% | 0.55 | −2.80% | — |
| weekly_vix20plus | 2.82% | 0.96 | −3.83% | — |
| weekly_vix30plus | 2.40% | 0.89 | −3.83% | — |

Checks vs the source's published findings:

- (a) vixlt20 worst ("below VIX 20 the trade doesn't pay"): REPLICATED —
  lowest CAGR/Sharpe on both frequencies.
- (b) vix30plus open 233–300 days in ~16 years: REPLICATED — 256 days
  (daily). The weekly figure (244 days) has no stated provenance in the
  docstring (the table shows "—" for weekly open days) — treat as
  unverified, not quoted.
- Source's "rebalancing less often earned more but with much bigger
  drawdowns": weekly_nofilter CAGR (2.36%) ≈ daily (2.38%) — the
  magnitude claim is NOT replicated in our compounding construction,
  though the deeper-drawdown claim is partially reflected.

## 9. Known deviations / ambiguity flags

1. Continuous compounding vs the source's fixed-$5,000/leg sizing.
2. Idle capital earns French daily RF (source silent).
3. **Gross of borrow fees** — the dominant real-world cost for a 3x-ETF
   short pair, and the source's own flagged deciding factor.
4. Weekly anchor (Friday close → Monday open) is our choice.
5. `RF` is ALWAYS the French risk-free rate in this strategy — never the
   Yahoo `RF` (Regions Financial) price column (FX-INDEP-02).

## 10. Pseudocode

```
INPUT: SOXL, SOXS, VIX (panel or soxlsoxs_cache.csv); French daily RF
valid = first date all three of SOXL/SOXS/VIX exist; idx = valid dates
decisions = all trading days (daily) or last trading day of each ISO week (weekly)
for each decision date d:
    if _gate_passes(VIX_d, gate): B[d] = (-0.5 SOXL, -0.5 SOXS, 0 cash)
    else:                         B[d] = (0, 0, 1.0 cash)
B = ffilled over non-decision days; pre-first-decision = flat cash
# Runner B.shift(1): one-day execution lag; weekly: Friday decision → Monday execution.
```
