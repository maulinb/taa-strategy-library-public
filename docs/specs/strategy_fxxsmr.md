# Implementation Spec — FX Cross-Sectional Mean Reversion

**File:** `strategy_fxxsmr.py` (class `FxCrossSectionalMeanReversion`)
**Source:** Quantpedia, "How to Build Mean Reversion Strategies in
Currencies" (October 25, 2024),
https://quantpedia.com/how-to-build-mean-reversion-strategies-in-currencies/
(saved PDF: `docs/literature/web/fxxsmr-quantpedia/paper-page.pdf`,
2026-10-17).
**Replication status:** rule ADAPTATION (labeled reconstruction, kept
as a DOCUMENTED NEGATIVE) — the article's detailed tables/figures were
not retrievable; the article is long-short (long undervalued / short
overvalued) with linear/exponential position sizing on deviations from
mean. Ours is a long-only 12m-loser basket: **no mean reversion is
detectable** on the ETF window (see §11).

## 1. Modes

| Mode | Rule |
|---|---|
| `fxxsmr` | Month-end: rank 5 currency ETFs by trailing 12m total return; long the 2 worst equal-weight |

Single-mode strategy. Registry (`FXXSMR_MODE_REGISTRY`) carries
`tickers`, `formation_months=12`, `n_losers=2`, `label`.

## 2. Universe (exact tickers and roles)

Ticker roles (exact, from the registry):

- `fxe`: **FXE** (EUR), `fxy`: **FXY** (JPY), `fxb`: **FXB** (GBP),
  `fxa`: **FXA** (AUD), `fxc`: **FXC** (CAD).

The five classic G10 currency ETFs vs USD. No UUP (the USD itself is
the base). `DATA_SOURCES` yahoo = FXA, FXB, FXC, FXE, FXY.
`required_tickers()` returns the five.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (0 → NaN, then forward-filled).
- **Signal calendar:** the last tradable day of each month —
  `groupby(index.to_period("M")).tail(1)` on rows with any valid price.
- **Signal:** `trail = mpx.pct_change(12)` — trailing **12-month total
  return**, month-end to month-end, strictly point-in-time at the
  signal date. Note this differs from the article's deviation-from-mean:
  the two are near-equivalent "cheapness" orderings, and the rank
  version is the implemented rule (documented deviation).

## 4. Signal computation (per signal month-end T, index i)

- `row = trail.iloc[i]`; if fewer than **n_losers + 1 = 3** valid
  observations → warmup: no weights (NaN row).
- Otherwise `losers = row.nsmallest(2).index` — the 2 worst trailing-
  12m performers; each gets `1/2` weight; the other three get 0.
- **Tie-break:** pandas `nsmallest` internal ordering for exact ties —
  not specified as deterministic.
- Warmup rows are set to 0.0 (`B_m.where(all-valid, 0.0)`) — never emit
  pre-data weights.

## 5. Portfolio construction (per signal month-end T)

50/50 the 2 losers, fully invested (long-only; no short leg, no
leverage, no exponential sizing — the article's riskier exponential
variant is not implemented). Long-only is the library's documented
translation of the article's loser side.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Formation window | 12 months, trailing total return |
| Loser count | 2, equal-weight 50/50 |
| Warmup validity | ≥ 3 valid 12m returns required |
| Ties | pandas `nsmallest` default order (no documented tie-break) |

## 7. Costs

None modeled (frictionless).

## 8. Warmup, validity, and start of track record

- Effective warmup = 12 month-ends (plus one extra month for the
  `pct_change(12)` base); `min_history_months = formation_months + 1 =
  13` (constructor).
- **Leading-zero trim inside `run()`:** the daily weights are trimmed
  to the first day with any position (`held.idxmax()`), and the
  matching X rows are trimmed likewise — `run()` never emits a
  pre-data period.
- **Panel contract:** default — no `prepare_panel` override, and
  `run()` itself performs NO strip (it uses the passed panel as given).
  The backtest's common-valid start comes entirely from the runner's
  default `dropna(how="any")` trim (the standalone `__main__` applies
  `dropna(axis=0, how="any")` for the same effect). This is the one
  spec in the batch whose `run()` path does its own trimming-free
  pass-through — a builder reimplementing it must apply the common-
  valid trim before the 12m formation, or NaN rows silently become
  zero-weight warmup months.
- `run()` returns `FxxsmrResults(B, X, equity)` — a dataclass, **not**
  `AlgoResult` (the only strategy in this batch with that interface).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Signal → execution:** monthly weights are decision-date aligned
  (the file documents "weights forward-filled to daily; the runner
  applies Convention A (B.shift(1))"); the standalone path computes
  equity with `(B.shift(1) × (X − 1)).sum()` — one trading-day lag, no
  lookahead. Held constant (forward-filled) between signals.

## 10. Worked example

At month-end T the trailing-12m returns are: FXA −9%, FXC −6%, FXB
−2%, FXE +3%, FXY +5%. The 2 losers: FXA, FXC → 50% FXA + 50% FXC for
the next month, taking effect one trading day after T.

## 11. Reference results (for validation, not for fitting)

- `fxxsmr`: **−1.71% CAGR / −0.14 Sharpe / −38.30% MaxDD**
  (2008-02-29 → 2026-10-12). An independent monthly check (rank at
  month-end, earn next month) reproduces −1.72% exactly, so the
  implementation is correct and the result is a **DOCUMENTED NEGATIVE**:
  the 2-loser basket (−1.72%) underperforms the 2-winner basket
  (−1.10%) and equal-weight (−1.4%) on this window — no cross-sectional
  mean reversion is detectable with this simple rule. FX exhibits
  momentum, not reversion, over this sample.
- DRAWDOWN ANATOMY (observed): 2011-07-29 → 2025-01-10, −38.30%, never
  recovered by end of window (~14 years underwater) — persistent
  trending FX regimes (2014–2016 USD bull, 2021–2022 dollar surge)
  where the 12m losers kept losing; each monthly rebalance re-bought
  the falling knives.
- No published CAGR/Sharpe/MaxDD figures were available from the
  article, so validation is by independent re-computation, not
  figure-matching.

## 12. Known deviations from the article

1. LONG-ONLY: the article is long-short with linear/exponential sizing
   on deviations from mean; we hold only the loser side 50/50, fully
   invested.
2. Signal: trailing-12m total-return rank rather than deviation-from-
   mean (near-equivalent cheapness ordering).
3. FX ETFs instead of FX futures (no futures access in the library);
   interest-rate differentials are NOT included (carry ignored — a
   known, documented gap vs the article).

## 13. Pseudocode

```
INPUT: daily closes for FXE, FXY, FXB, FXA, FXC (common-valid trimmed)
prices: replace 0 with NaN, ffill
M = last tradable day of each month; mpx = prices at M
trail = mpx.pct_change(12)
for each signal month-end T (index i):
    row = trail[i]
    if row has < 3 valid:  w = 0 (warmup)
    else: losers = nsmallest(row, 2); w = 0.5 each, 0 else
B = monthly weights forward-filled to daily; trim leading all-zero rows
X = pct_change(prices).add(1).fillna(1)
each month's weights take effect one trading day after T and are held all month
```
