# Implementation Spec — Sectoral Intramonth Momentum Cycle (Dujava / Quantpedia, Aug 2026)

**File:** `strategy_intramonth.py` (class `Intramonth`)
**Source:** Dujava, C. (Quantpedia, Aug 2026), "Sectoral Intramonth Momentum
Cycle: Exploiting Turn-of-the-Month Patterns in Sector ETF Strategies";
quantpedia.com/sectoral-intramonth-momentum-cycle/.
Saved: `docs/literature/web/intramonth-quantpedia/paper-page.pdf` (PDF
snapshot, 2026-10-17).
**Replication status:** RULE REPLICATION on the same universe and window —
**partial validation** (Sharpe/MaxDD validate; ~1.5pp Strat2 CAGR gap).
**Spec scope:** the `Intramonth` class and its 2 registry modes. `main()`
prints the composite plus the three leg ablations.

## 1. Modes

| Mode | variant | Construction |
|---|---|---|
| `intramonth` | `longshort` | Composite long-short (the post's "Strat2"): long top-3 / short bottom-3 sectors |
| `intramonth_neutral` | `neutral` | Composite market-neutral (the post's "Strat1-SPY"): long top-3 sectors / short SPY in equal notional |

Ticker roles (from `INTRAMONTH_MODE_REGISTRY`; same sector roles both modes):
- `s_materials: XLB`, `s_energy: XLE`, `s_financials: XLF`,
  `s_industrials: XLI`, `s_tech: XLK`, `s_staples: XLP`, `s_utils: XLU`,
  `s_health: XLV`, `s_discretion: XLY`
- `market: SPY` — declared **only** in the `intramonth_neutral` mode
  (the `longshort` mode has no `market` role)

Both modes trade the same weight universe `SECTORS + ["SPY"]` in code; the
neutral variant is the only one that uses the SPY column.

## 2. Universe (exact tickers and roles)

- **9 original Select Sector SPDR ETFs:** `XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY`
  (+ SPY as the market leg in the neutral variant). **No XLC/XLRE** — they
  post-date the 1998 sample start.
- `LOOKBACK = 252` trailing **trading days**.

## 3. Data inputs and point-in-time timing

- Prices from `data/taa_prices.csv` (`read_price_csv` via `ensure_cache`,
  honoring TAA_DATA_DIR/offline). `run_daily_direct(prices_daily=None)` —
  the runner-supplied panel is used when passed.
- **Trading-day calendar:** the shared CSV keeps weekend rows (crypto weekend
  bars); ALL day-counting and the 252-day lookback run on **market days only**
  (`tdays = px.index[px["SPY"].notna()]`), or "D−10" would land on weekends.
- **Ranking:** `_rank_at(px, mend)` — trailing-252-trading-day total return
  `px.iloc[i]/px.iloc[i−252] − 1` through the close of month-end `mend`;
  strictly causal (PIT). Returns `None` when any sector lacks the full
  lookback or `base <= 0`.

## 4. The three legs (post §5.4), all driven by the trailing-252d ranking

Day counts are trading days relative to the month boundary.

- **Leg 3 (pre-month-end), D−10 → D−5:** hold the momentum position over
  X-days D−9..D−5 (`xd = tm[-9:-4]`, entered at the close of D−10, exited at
  the close of D−5), using the ranking from the **most recent month-end**
  (no extra signal, no lookahead). Sit in cash D−4 → D−1.
- **Leg 1 (turn-of-month):** re-rank at the close of the last trading day of
  the month; hold the new momentum position for one X-day
  (D+1, the first trading day of the new month).
- **Leg 2 (post-ToM reversal):** at the close of D+1 **flip the whole book**;
  hold the reversed position over X-days D+2, D+3.
- Close everything at the close of D+3; cash until the next D−10.
- `leg_masks` (`pre`/`tom`/`rev`, on X-days) are stored for the ablation
  diagnostics.

## 5. Portfolio construction

- `_weights(ranked, reversed_)`: top3 = `ranked.head(3)`, bot3 = `ranked.tail(3)`.
  - **longshort:** +1/3 per top name, −1/3 per bottom name (flipped when
    reversed). Dollar-neutral.
  - **neutral:** +1/3 per top name vs −1.0 SPY (flipped: +1.0 SPY vs −1/3 per
    top name when reversed). Equal notional long/short.
- Self-financing; uninvested capital earns **zero** (the post's Sharpe footnote
  assumes a 0% risk-free rate; the book is invested ~40% of trading days).
- **Convention A entry:** the code above marks **holding X-days**; the whole
  matrix is then encoded `B = B.shift(-1, fill_value=0.0)` — the decision for
  X-day T sits at close T−1 — so the runner's `B.shift(1)` captures each
  leg's **full close-to-close return, overnight gap included** (same treatment
  as `strategy_preholiday.py`). `leg_masks` stay on X-days (they index the
  return series, which accrues on X-days).
- `res.event_frac` = fraction of days with nonzero exposure.

## 6. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| Ranking ties | `r.sort_values(ascending=False)` — sort order; deterministic per the header |
| Pre-month-end window | X-days D−9..D−5 (`tm[-9:-4]`); requires ≥10 trading days in the month |
| Reversal leg | needs ≥3 trading days in the next month (`tm_next[1:3]`) |
| Month-end leg | needs a next month with ≥1 trading day |
| Uninvested capital | earns 0% |

## 7. Warmup, validity, and start of track record

- First signal requires a full 252-trading-day lookback ending at a
  month-end; months with fewer than 10 trading days skip the pre-month-end
  leg. Reference window starts Dec 1998.
- **Panel contract (Oct 18, 2026):** the class sets **neither**
  `PIT_MANAGED_UNIVERSE` **nor** `SELF_LOADING` and does not override
  `prepare_panel`, so the runner applies the **default contract — trim to
  the common valid period**. **However:** `run()` **ignores the runner's
  panel entirely** — `run(self, S, ...)` calls `self.run_daily_direct()`
  with no arguments, which loads `data/taa_prices.csv` via `ensure_cache`
  when `prices_daily is None`. So the contract is moot in practice; the
  self-sourced CSV is the true input. (Flag: if the runner ever passes a
  panel explicitly, `run_daily_direct` honors it but `run` does not.)

## 8. Rebalance schedule and execution timing

- **Event-driven by the calendar:** positions exist only on the ~8–9 X-days
  per month (D−9..D−5, D+1, D+2, D+3); flat (cash) otherwise.
- Convention A encoding (close T−1 decision → X-day T return), runner
  `B.shift(1)` completes execution. No costs modeled.

## 9. Worked example

Month-end ranking (252d returns): XLE +40%, XLK +32%, XLI +25%, …, XLU −8%,
XLP −11%, XLY −15% (bottom 3). Next month has 21 trading days.

- **Leg 3** (prior month-end ranking, X-days D−9..D−5): long XLE/XLK/XLI
  1/3 each, short XLU/XLP/XLY −1/3 each (longshort); or long top-3 1/3 each
  short SPY −1.0 (neutral).
- **Leg 1** (D+1): same direction with the fresh month-end ranking.
- **Leg 2** (D+2, D+3): flipped — longshort goes long the bottom 3 and short
  the top 3; neutral goes long SPY 1.0 and short the top 3.
- Flat from D+4 until the next month's D−10.

## 10. Reference results (for validation, not for fitting)

Post §5.4 composite (Dec 1998–Jun 2026): Strat2 5.99% p.a., 10.87% vol,
Sharpe 0.55, MaxDD −21.72%, Calmar 0.28; Strat1-SPY 3.77%, 6.99%, 0.54,
−14.73%, 0.26. Legs (Strat2): ToM D+1 2.83%/0.42/−14.85%; reversed D+2,D+3
3.26%/0.46/−16.74%; pre-month-end D−10..D−5 1.35%/0.32/−12.02%.

Ours (same window): Strat2 composite **4.47% p.a., Sharpe(QP) 0.49, MaxDD
−20.28%**; Strat1-SPY **1.95%/0.33/−13.49%**. Sharpe and MaxDD validate; the
~1.5pp Strat2 CAGR gap is plausibly data (EODHD vs Yahoo adjusted closes) and
cash treatment (a spread+RF convention overshoots at 6.61%/0.65). Leg Sharpes
match (ToM 0.38 vs 0.42; reversal 0.53 vs 0.46). **PARTIAL VALIDATION.**

- Drawdown anatomy (observed): 2008-03-04 → 2008-10-03 −20.28% (recovered
  2008-12-02) — the 2008 momentum crash inverted the ranking and all three
  legs harvested the wrong side; neutral variant −13.49%, cushioned by the
  SPY short. Regime note: the pre-month-end leg decayed — +33.0% cumulative
  2000–2009, +6.7% 2010–2019, **−24.0% 2020–2026** ("dash for cash" weakened;
  ±1-day window shift tested, does not recover it).
- Paper-map row: NOT yet added (`data/paper_algorithm_map.csv` — add on next
  map update; the file is new and uncommitted).

## 11. Known deviations from the post

1. **Convention A entry:** the post trades close-to-close (enter at signal
   close); the library encodes each X-day's decision at the prior close so
   the runner's `B.shift(1)` captures the full close-to-close return —
   equivalent economics, explicit encoding.
2. Uninvested capital earns zero (post Sharpe assumes 0% RF).
3. Ranking ties broken by sort order (deterministic); the post does not
   specify tie-breaking.

## 12. Pseudocode

```
INPUT: daily closes for the 9 sector SPDRs (+ SPY), market-days only
for each calendar month p with ≥1 trading day:
    # Leg 3: pre-month-end (ranking from end of p-1)
    if len(trading_days(p)) >= 10:
        ranked = rank_252d(month_end(p-1))
        hold momentum position on X-days D-9..D-5 of p; cash D-4..D-1
    # Legs 1+2: re-rank at month_end(p)
    ranked = rank_252d(month_end(p))
    D+1: hold momentum position (first trading day of p+1)
    D+2, D+3: hold FLIPPED position
    close all at close of D+3
encode B[X-day T] at index T-1 (Convention A); runner shift(1) executes
longshort: ±1/3 per name, dollar-neutral
neutral:   +1/3 per winner vs -1.0 SPY (flipped: +1.0 SPY vs -1/3 per winner)
```
