# Implementation Spec — Merrill Lynch Investment Clock (2004, 4-phase macro rotation)

**File:** `strategy_investclock.py` (class `InvestmentClock`)
**Source:** Merrill Lynch, "The Investment Clock" (2004). Classic 4-phase
macro rotation. The phase→asset mapping is from Merrill; every threshold,
proxy choice, and timing convention below is **our implementation**, not
Merrill's.
**Replication status:** labeled reconstruction — implementation is ours.
**Spec scope:** the `InvestmentClock` class and its 2 registry modes.

## 1. Modes

| Mode | growth proxy | Inflation signal |
|---|---|---|
| `investclock_monthly` | FRED INDPRO (monthly industrial production) vs its trailing 12m MA | CPI YoY vs its trailing 12m MA |
| `investclock_quarterly` | FRED GDP (quarterly real GDP) vs trailing 4-quarter average (resampled monthly, ffilled) | same as monthly |

Registry fields: `"growth"`: `"indpro"` / `"gdp"`; `"tickers"`: phase→ticker
roles (identical for both modes, §2).

## 2. Universe (exact tickers and roles)

Ticker roles (registry `"tickers"` — **phase names as roles**, identical in
both modes):

| Role (phase) | Ticker | Condition |
|---|---|---|
| `reflation` | TLT | growth < trend, inflation falling → long bonds |
| `recovery` | SPY | growth > trend, inflation falling → equities |
| `overheat` | DBC | growth > trend, inflation rising → commodities |
| `stagflation` | BIL | growth < trend, inflation rising → cash |

`required_tickers()` = `[BIL, DBC, SPY, TLT]` (sorted). Binding warmup ticker:
**BIL** (2007-05+; TLT 2002-07+, DBC 2006-02+, SPY 1993+).

## 3. Data inputs and point-in-time timing

- **Macro:** FRED `INDPRO` (monthly), `CPIAUCSL` (monthly), `GDP` (quarterly)
  via `load_fred_with_fallback` (latest-vintage series — **revision caveat**:
  not ALFRED real-time vintages, so early-period phase calls may use
  subsequently-revised data).
- **Prices:** monthly closes via `trading_calendar.month_end(..., "last")`
  (last trading day of each month) of the 4 tickers via
  `load_prices_with_fallback`, unless the runner passes `prices_daily`.
- **PIT-safe publication lags** (applied before any comparison):
  - Monthly macro: `PUB_LAG_M = 1` — signal at month-end M uses data through M−1.
  - Quarterly GDP: `PUB_LAG_Q = 3` — FRED dates each quarter at its first
    month; the advance estimate lands ~end of the month after quarter-end, so
    `shift(3)` is the minimum PIT-safe lag.
- **Binarization** (`TREND_MONTHS = 12`):
  - monthly: `growth_rising = INDPRO.shift(1) > INDPRO.shift(1).rolling(12).mean()`;
    `infl_rising = CPI_YoY.shift(1) > CPI_YoY.shift(1).rolling(12).mean()`.
  - quarterly: `gdp_m.shift(3) > gdp_m.shift(3).rolling(12).mean()`
    (12m average of quarterly = 4-quarter average).
- Macro vintages are month-start indexed, then mapped to the decision
  month's last trading day: `phase` is relabelled with
  `trading_calendar.relabel_month_end(phase, prices.index)` (FIX 2026-11-14, #15;
  was `phase.index = index + MonthEnd(0)` — calendar month-ends).
- Warmup: 24 months for the monthly mode (12m CPI YoY + 12m MA); quarterly
  additionally needs 5 quarters of GDP.

## 4. Signal computation (per decision month-end M)

```
g = growth above trend?   (per §3, lagged)
i = inflation above trend? (per §3, lagged)
phase(M) = reflation   if not g and not i
           recovery    if g and not i
           overheat    if g and i
           stagflation if not g and i
```

**Decision → holding:** the signal at month-end M is held through month M+1
(`hold_phase = phase.shift(1)`); no lookahead, no zero-filled warmup.

## 5. Portfolio construction

- **100% in the phase asset** (`W.loc[m, asset] = 1.0`), monthly rebalance.
- Weights are emitted **only** for months where the phase is defined AND the
  held asset has valid current and prior-month prices (the BIL binding check);
  otherwise the month is skipped (no zero-fill).
- **Costs:** `COST_BPS = 0.0002` (**2 bps on traded value**):
  `net = gross − 0.0002 × |ΔW|/…` — coded as `traded = W.diff().abs().sum(axis=1)`
  with the first month's trade counted at full weight; costs charged against
  the held month's return.
- **Convention A (fixed Oct 2026; relabeled Nov 2026, #15):** the internal `W` is indexed
  by the **held month** (last trading day). Before returning, `W` is reindexed to a full
  consecutive range of trading-day month-end labels (ffill — **second Oct-2026 fix:** on
  gapped indexes 1993–2005 a raw `MonthEnd(1)` subtraction silently misaligned decision
  months and fabricated returns in gap months), then `B_out` is indexed so each row
  carries its **decision month** as the previous trading-day month-end label, so the
  runner's `B.shift(1)` applies each rotation to the correct month. Internal
  `_port_net`/`_equity` are computed from the held-month `W` and are unchanged. (Nov 2026:
  the old `B_out.index = W_full.index − MonthEnd(1)` produced calendar month-end labels
  absent from the trading-day-labelled return index, so the runner path reindexed to
  all-NaN.)

## 6. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| Growth/inflation binarization | strict `>` vs 12m MA |
| Monthly macro lag | 1 month (PUB_LAG_M) |
| GDP lag | 3 months (PUB_LAG_Q) |
| Missing phase or missing held-asset price | month skipped (no weights, no zero-fill) |
| Costs | 2 bps on traded value, every rebalance |

## 7. Warmup, validity, and start of track record

- No weights before all inputs are finite (24m monthly-mode warmup). Note the
  month-skip rule (§5): months whose held asset has no price history are
  skipped, not zero-filled — so e.g. Stagflation→BIL months simply do not
  exist before BIL's 2007-05 inception, while Recovery→SPY months do. The
  reference track record starts 1993-02-28 on the monthly mode.
- **Panel contract (Oct 18, 2026):** the class sets **neither**
  `PIT_MANAGED_UNIVERSE` **nor** `SELF_LOADING` and does not override
  `prepare_panel`, so the runner applies the **default contract — trim to
  the common valid period**. **However:** `run()`/`run_daily_direct()`
  ignore the runner's panel (`run_monthly_direct()` is called with no panel)
  and source their own monthly prices via `load_prices_with_fallback` plus
  FRED macro. The contract is moot in practice; the self-sourced inputs are
  the true data. (Flag: months are skipped — never zero-filled — when the
  held asset has no price history, so the default trim's exact behavior does
  not change the signal series.)

## 8. Rebalance schedule and execution timing

- **Monthly.** Phase decided at month-end M → held through month M+1
  (Convention A storage; runner `B.shift(1)` executes). Full rebalance every
  month whether or not the phase changed. No intra-month trading.

## 9. Worked example

At month-end M: INDPRO.shift(1) = 103.2 vs its 12m MA 102.1 → growth RISING;
CPI YoY.shift(1) = 2.8% vs its 12m MA 3.1% → inflation FALLING.
Phase = **recovery** → hold **100% SPY** through month M+1 (2 bps cost on the
trade into SPY if the prior month held something else).

## 10. Reference results (for validation, not for fitting)

**No canonical published backtest figures could be located** for the
Investment Clock (only the phase→asset mapping is documented) — reported
plainly; nothing to validate against. Ours (1993-02-28 → 2026-10-31,
2 bps costs):

- `investclock_monthly`: **6.38% CAGR / 0.62 Sharpe / −31.31% MaxDD**
- `investclock_quarterly`: **6.11% / 0.54 / −58.00% MaxDD**

**FIX 2026-11-14 (#15, MONTHEND):** month-ends moved from calendar month-ends to last
trading days (see §3, §5). Runner trial on the frozen Nov 10, 2026 snapshot: NO CHANGE —
monthly 8.26% / 0.57 / −44.73% and quarterly 8.40% / 0.53 / −57.94% identical before and
after (the honest paths were already label-correct; only runner-path labels moved).

Drawdown anatomy (observed): monthly mode −31.3% Jun 2014–Aug 2019 (100% DBC
through oil's collapse); −31.2% Jan 1999–Jan 2008 (Recovery→SPY through the
dot-com bust); −27.0% Dec 2008–Apr 2011 (phase whipsaw). Quarterly mode −58.0%
Jun 2008–Jan 2022 (slow GDP kept the clock in Overheat→DBC through DBC's
~−59% Jul-2008–Feb-2009 collapse); −33.4% Jan 1999–Feb 2008. Structural note:
the quarterly mode spends 95%+ of months in Recovery/Overheat — effectively an
SPY/DBC toggle with almost no cash/bond ballast.

- Paper-map row: `data/paper_algorithm_map.csv` (records "no canonical
  published numbers" explicitly).

## 11. Known deviations from Merrill

Everything quantitative is ours: the 12m-MA binarization, INDPRO-vs-GDP proxy
choice, publication-lag handling, and monthly rebalance are all our
construction. Merrill's original work gave no precise thresholds or proxy
definitions in the material we could locate. Plus the FRED revision caveat
(latest-vintage, not ALFRED) and 2 bps modeled costs.

## 12. Pseudocode

```
INPUT: monthly INDPRO, CPIAUCSL, quarterly GDP (FRED, latest vintage);
       monthly closes for TLT/SPY/DBC/BIL
yoy = CPI.pct_change(12).shift(1);  g_m = INDPRO.shift(1)
infl_rising = yoy > yoy.rolling(12).mean()
# monthly mode:
growth_rising = g_m > g_m.rolling(12).mean()
# quarterly mode:
gdp_m = GDP.resample("MS").ffill().shift(3)
growth_rising = gdp_m > gdp_m.rolling(12).mean()   # 4-quarter average
phase = 2x2 from (growth_rising, infl_rising)      # §4 table
for each month m: held_asset = phase_ticker[phase(m-1)]
    if phase undefined or asset price missing at m or m-1: skip (no weights)
    else W[m, asset] = 1.0
gross = Σ W·r;  net = gross - 0.0002·traded_value
# Convention A: reindex W to full range of trading-day month-ends, then
# index B_out to the previous trading-day month-end (decision month);
# runner shift(1) executes
```
