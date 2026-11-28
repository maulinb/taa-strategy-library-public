# Implementation Spec — Minervini 8-Point Trend Template (Stage-2 stock screen)

**File:** `strategy_minervini.py` (class `MinerviniTemplate`)
**Source:** Mark Minervini, *Trade Like a Stock Market Wizard* (2013,
McGraw-Hill) and *Think & Trade Like a Champion* (2017). The 8-condition Trend
Template is Minervini's published Stage-2 (uptrend) checklist.
**Replication status:** RULES FROM PUBLISHED SOURCE, with labeled proxies —
Minervini publishes no composite backtest (his documented results are
contest/audited personal records), so there is no published number to validate
against; our measured numbers stand alone.
**Spec scope:** the single registry mode `minervini_template`. `main()` writes
`data/minervini_validation.csv`.

## 1. Modes

| Mode | Universe | Max names | RS threshold |
|---|---|---|---|
| `minervini_template` | S&P 500 PIT membership | 50 | 12-1 momentum ≥ 70th percentile |

## 2. Universe (exact tickers and roles)

Registry entry:
```python
"tickers": {"cash": "BIL"}, "index": "sp500", "max_names": 50, "rs_percentile": 70
```

- **Stock panel:** NOT the runner's panel — the strategy self-loads
  `data/sp500_prices.parquet` overlaid with `data/sp500_pit_prices.parquet`
  (removed members) via `load_stock_panel()`. **Membership is point-in-time**
  via `data.investable_universe.members_on(index, date)` — no survivorship bias
  by construction.
- **Cash leg:** BIL — from `data/taa_prices.csv` in the standalone path
  (`prices_daily[self.cash]` when a panel is passed). No other ticker roles.
- A stock is screened only if it is a PIT member at that month-end AND present
  in the price panel.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the self-loaded S&P 500 panel (parquet; PIT
  overlay).
- **Moving averages:** `ma50/ma150/ma200` = trailing 50/150/200-day rolling
  means of daily closes; 52wk high/low = trailing **252**-trading-day rolling
  max/min of closes — all trailing-only, PIT-clean.
- **Signal calendar:** last trading day of each calendar month
  (`groupby(period("M")).tail(1)` on the panel's real rows).
- **12-1 momentum (RS proxy):** `mom = px_m.shift(1) / px_m.shift(13) − 1` on
  month-end closes (standard 12-1 skip). The snapshot values are taken at the
  last panel date ≤ the month-end.

## 4. The 8 qualifying conditions (all must hold at month-end)

For each PIT member stock, with `p` = close, `m50/m150/m200` = MAs,
`m200_prev` = 200d MA 21 rows earlier (≈ 20 trading days before the snapshot
date — code: `px_daily.index[px_daily.index <= d][-21]`, matching the
docstring's "20 trading days ago"), `h52/l52` = 252d high/low:

1. `p > m150` AND `p > m200`
2. `m150 > m200`
3. `m200 > m200_prev` (200-day MA trending up)
4. `m50 > m150` AND `m50 > m200`
5. `p > m50`
6. `p >= 1.30 × l52` (≥30% above 52-week low)
7. `p >= 0.75 × h52` (within 25% of 52-week high)
8. **RS proxy:** stock's 12-1 momentum ≥ the 70th percentile of 12-1 momentum
   **among the qualifiers of steps 1–7** (`np.percentile(mq.values, 70)` over
   the qualifier set — not over the whole universe; see §10 note 5).

Stocks missing any finite value (price or MAs/highs/lows) are skipped. Only
months at/after the first date with any valid 200d MA emit signals
(`first_valid`); earlier months are skipped entirely.

## 5. Position sizing and rebalancing

- **Equal-weight all qualifiers**, capped at `max_names = 50`. Truncation is
  deterministic: qualifiers are sorted by the RS proxy (12-1 momentum)
  **descending** and the top 50 are taken (previously set-iteration order was
  hash-randomized — fixed for determinism).
- Months with zero qualifiers → **100% BIL**.
- Rows sum to 1.0 exactly (verified to 1e-10; violation is a hard error).
- Monthly rebalance: holdings forward-filled between month-ends; no intra-month
  trading. Execution is next-day per the runner convention (`B.shift(1)` in
  `main()`); the class returns decision-aligned monthly weights.
- Track record starts at the first month-end with a non-zero-weight row
  (`B_m.sum > 1e-12`).

## 6. Costs

No explicit transaction-cost model. The screen churns monthly in rotational
markets; that turnover cost is NOT deducted.

## 7. Panel contract

Does NOT override `Algo.prepare_panel` — but the contract is **effectively
moot**: `run(S)` ignores its argument and calls `run_daily_direct(None)`,
which self-loads the parquet stock panel + BIL from `taa_prices.csv`. The
runner's trim never touches the strategy's data. PIT membership comes from the
panel/membership tables, not from the runner's panel. (Contrast with truly
panel-consuming strategies: nothing the runner trims can change this strategy's
output.)

## 8. Reference results (for validation, not for fitting)

From the module docstring (standalone `main()` path, runner convention
`B.shift(1)`, next-day execution, clean BIL cash series):

- **16.35% CAGR / 0.69 Sharpe / −51.31% MaxDD**, avg 23.1 names
  (1995-10-31 → 2026-10-09). No published composite backtest exists; numbers
  stand alone. Detail: `data/minervini_validation.csv`.
- **Superseded:** 19.01% / 0.80 / −52.23% — measured with a 1-day lookahead
  (`res.equity` = same-day weights); superseded Oct 12, 2026. Do not quote.
- **Superseded:** 13.43% / 0.57 / −56.58% — from the pre-Oct-10 narrower price
  panel; superseded. Do not quote.

## 9. Pseudocode

```
INPUT: self-loaded S&P 500 daily close panel (PIT overlay); BIL daily closes
M = last trading day of each calendar month
for each T in M (T >= first date with valid 200d MA):
    members = PIT S&P 500 members on T
    for each member stock with full MA/high/low history:
        if all 8 conditions hold (§4): qualify
    if qualifiers:
        rs_cut = 70th percentile of qualifier 12-1 momentum
        qual = [t for t in qual if mom12_1[t] >= rs_cut]
        qual = top-50 by mom12_1 descending
        w_t = 1/len(qual) each
    else: w_BIL = 1.0
    emit decision-month weights at T; forward-fill daily; next-day execution
```

## 10. Known deviations / maintenance notes

1. **RS rating → 12-1 momentum percentile proxy** (Minervini's RS is IBD's
   proprietary 1–99 score) — labeled.
2. **No stop-loss modeled** — Minervini's 7–8% per-trade stop cannot be modeled
   faithfully at monthly cadence; not modeled (documented, not hidden).
3. **Price-template core only** — Minervini's earnings/sales growth and
   institutional-sponsorship screens are NOT implemented (labeled subset).
4. **BIL is the empty-month asset**, but Minervini himself is not a cash-timing
   system; this is a library convention for empty screens.
5. **Reviewer note — RS percentile base:** the docstring header says "12-1
   momentum percentile rank >= 70 within the screened universe," but the code
   computes the 70th percentile **over the qualifiers** (stocks passing
   conditions 1–7), then keeps qualifiers at/above that cutoff. Docstring and
   code agree in `PAPER-UNIQUE ITEMS` language but the header phrasing is
   ambiguous — spec follows the code.
6. **Docstring condition 3** says "200-day MA trending up (today > 20 trading
   days ago)"; the code uses the row 21 positions back (≈ 20 trading days
   before the snapshot) — consistent.
