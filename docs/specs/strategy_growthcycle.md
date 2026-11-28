# Implementation Spec — Global Growth Cycle Enhanced Momentum (GGCEM)

**File:** `strategy_growthcycle.py` (class `GrowthCycleMomentum`)
**Source:** Grzegorz Link (2025), "Global Growth Cycle Enhanced Momentum";
BestFolio strategy card `https://bestfolio.app/strategies/ggcem`
(card rules verified Oct 9, 2026; real-time data check
`https://bestfolio.app/blog/ggcem-realtime-data-check`).
**Replication status:** labeled reconstruction.
**Spec scope:** the single-registry-mode implementation in
`strategy_growthcycle.py`.

## 1. Modes

| Mode | Risk-on pool | Risk-off pool | Diffusion threshold | Momentum lookback |
|---|---|---|---|---|
| `ggcem_link_original` | SPY, VEU | IEF, BIL | 0.50 | 12 months |

`min_history_months = 13`.

## 2. Universe (exact tickers and roles)

**Registry structure note (flagged for reviewer):** this registry entry
has **no `"tickers"` role dict** — roles live in two ticker lists:

| Registry key | Tickers |
|---|---|
| `risk_on` | SPY, VEU |
| `risk_off` | IEF, BIL |

`self.investable = sorted(set(risk_on) | set(risk_off))` =
`[BIL, IEF, SPY, VEU]`. If any is missing from the price panel,
`compute_valid_start_date` raises `ValueError`.

CLI panel: 17 FRED OECD-CLI series (see §3).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes; month-end closes via
  `groupby(index.to_period("M")).tail(1)` (actual last trading day).
- **CLI panel:** 17-country OECD Composite Leading Indicators from FRED
  (amplitude-adjusted, normalized, SA, monthly), cached at
  `data/fred_cli_panel.csv`:
  `USALOLITONOSTSAM, DEULOLITONOSTSAM, JPNLOLITONOSTSAM, GBRLOLITONOSTSAM,
  FRALOLITONOSTSAM, ITALOLITONOSTSAM, CANLOLITONOSTSAM, KORLOLITONOSTSAM,
  AUSLOLITONOSTSAM, ESPLOLITONOSTSAM, NLDLOLITONOSTSAM, BELLOLITONOSTSAM,
  AUTLOLITONOSTSAM, CHELOLITONOSTSAM, SWELOLITONOSTSAM, MEXLOLITONOSTSAM,
  NORLOLITONOSTSAM` (US, DE, JP, GB, FR, IT, CA, KR, AU, ES, NL, BE, AT,
  CH, SE, MX, NO).
- **Publication lag (no lookahead):** the signal formed at month-end M
  uses CLI months t = M−1 vs M−2 (1-month publication lag; OECD releases
  ~12th of the next month). Implementation: monthly share-rising series
  shifted by one month, indexed by calendar month-end.
- **REVISED-DATA CAVEAT (from BestFolio):** the CLI is revised every
  month; this backtest uses revised (latest-vintage) FRED values.
  BestFolio's own real-time replay (as-published vintages from 2006)
  cuts Sharpe from 1.24 to 0.79 and deepens max drawdown from −19% to
  −34%. Live signals use first publications.
- **ASSUMPTION A1:** the 17-country panel is ours — BestFolio does not
  name the 17 countries; we use the 17 largest OECD economies with
  continuous FRED CLI histories.
- **ASSUMPTION A2:** diffusion = simple (equal-weight) share of
  countries with rising CLI.
- **ASSUMPTION A3:** BIL (from Jul 2007) is the T-bill leg; VEU (from
  Mar 2007) the international equity leg, per the card's primary funds.

## 4. Signal computation (per signal month-end T)

**Step 1 — diffusion:**
`up(t)` = share of the 17 countries with `CLI(t) > CLI(t−1)` (strict).
`diffusion(M)` = `up(M−1)` — the share rising in month M−1 vs M−2,
indexed by the calendar month-end M.

**Step 2 — regime:** `diffusion(M) ≥ 0.50` → risk-on (pool SPY/VEU);
`diffusion(M) < 0.50` → risk-off (pool IEF/BIL). Exactly 0.50 is
risk-on.

**Step 3 — within-regime momentum:** 12-month total-return momentum
`mom = prices_m.pct_change(12)` (month-end to month-end). The winner is
`argmax` momentum over the regime pool (pandas `idxmax`; ties → first
max in pool order `[SPY, VEU]` / `[IEF, BIL]`).

**Step 4 — validity:** if diffusion is NaN at T **or** the momentum row
is empty → the month is skipped (`continue`, no signal).

The portfolio is 100% in the single winner each live month.

## 5. Portfolio construction

- Winner-take-all: the momentum winner gets 1.0; all other investable
  tickers 0. Months with a signal are kept (`B.loc[B.sum > 1e-12]`);
  weight sums asserted to 1.0 within 1e-10 (violation raises
  `RuntimeError`).
- Monthly weights are forward-filled onto the daily index in
  `run_daily_direct`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Country rising | Strict `CLI(t) > CLI(t−1)`; flat does not count |
| Regime | `diffusion ≥ 0.50` → risk-on; exactly 0.50 is risk-on |
| Momentum winner | `idxmax` of 12m return over the regime pool; ties → first in pool order |
| Missing diffusion / empty momentum | Month skipped (no signal); daily weights hold the previous month via ffill |

## 7. CLI–price date-alignment quirk (flagged for reviewer — probable bug)

`diffusion` is indexed by **calendar month-ends** (e.g. 2023-04-30),
while the signal loop reindexes it onto **last trading days**
(e.g. 2023-04-28). In months where the last trading day ≠ calendar
month-end (~23% of months measured Jun 2022–Jun 2023: 3 of 13 missed),
the reindex yields NaN → the month is silently skipped and the daily
weights forward-fill the **previous** month's position. Net effect: the
strategy rebalances on ~77% of month-ends and holds a stale (one-month-old)
signal on the rest. The docstring's stated rule ("signal at month-end M
uses CLI months M−1 vs M−2") intends a signal every month; the code only
delivers one when the calendar month-end is itself a trading day. A
period-based or ffilled alignment would fix it.

## 8. Warmup, validity, and start of track record

- `need = momentum_months + 1 = 13` non-NaN month-end observations per
  ticker; valid start = max over the four tickers of their 13th valid
  month-end.
- The 12-month momentum needs 13 post-trim month-ends (trim-relative
  warmup — see §9).

## 9. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims to the common valid period;
`run()` additionally calls `strip_until_all_tickers_valid`. The CLI
diffusion is computed from its own cache file and is unaffected by the
panel trim.

## 10. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (subject to the §7 alignment quirk).
- **Execution timing — DOUBLE-LAG SUSPECT (flagged for reviewer):**
  `run_daily_direct` applies an **inner `.shift(1)`**
  (`monthly_weights.reindex(combined).ffill().shift(1).reindex(px.index)`).
  The class's own `main()` then computes returns with a **second**
  `.shift(1)` (`(res.B.shift(1) * (res.X − 1))`), and the runner likewise
  applies its standard `B.shift(1)`. This is the same double-lag pattern
  that was fixed in goldxmomentum (#151) and gtaa5 (#152) by removing the
  inner shift. The intended Convention A is: B[t] = weights decided at
  month-end t, runner applies the single execution lag. As written, the
  signal is delayed by an extra trading day. Needs review before the
  reference numbers below are treated as final.
- **Costs:** none modeled.

## 11. Reference results (for validation, not for fitting)

From the module docstring (2026-10-08 validation):

- `ggcem_link_original`: **12.5% CAGR / 0.95 Sharpe / −33.72% MaxDD**
  (2008-05-30 → 2026-10-08).
- Card (stand-ins from 1986): 14.12% CAGR / −20.95% DD. Different
  window, stand-in history, and revised CLI vintages — not directly
  comparable; the revised-data caveat (§3) applies.

## 12. Known deviations from the source

1. **A1:** 17-country panel is our assumption (card does not name them).
2. **A2:** diffusion = simple share assumed.
3. **Revised CLI vintages** used; real-time replay materially worse
   (Sharpe 1.24→0.79 per BestFolio).
4. **§7 alignment quirk** and **§10 double-lag suspect** are
   implementation issues, not source deviations.

## 13. Pseudocode

```
INPUT: daily price panel P for {SPY, VEU, IEF, BIL} (runner pre-trimmed — §9);
       monthly 17-country CLI panel (own cache file)
up(t) = mean over countries of [CLI_c(t) > CLI_c(t-1)]        # strict
diffusion(M) = up(M-1), indexed by calendar month-end M       # 1-month pub lag
M_px = last trading day of each calendar month in P
mom = M_px.pct_change(12)
diff_px = diffusion.reindex(M_px)        # ⚠ §7: NaN when last trading day ≠ calendar month-end
for each month-end T in M_px:
    d = diff_px(T);  mrow = mom(T).dropna()
    if d is NaN or mrow empty:  continue                     # hold previous via ffill
    pool = [SPY, VEU] if d >= 0.50 else [IEF, BIL]
    winner = argmax mrow over pool
    emit {winner: 1.0} for T
start = max over tickers of 13th valid month-end
daily track record from start; monthly weights ffill'ed daily,
then .shift(1) INSIDE run_daily_direct (⚠ §10: runner shifts again)
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
