# Implementation Spec — LEAN Example Strategies (ETF Global Rotation + CAPM Alpha)

**File:** `strategy_lean_examples.py` (class `LeanExamples`)
**Source:**
- ETF Global Rotation: QuantConnect LEAN
  `Algorithm.Python/ETFGlobalRotationAlgorithm.py` (Apache 2.0) — monthly
  rotation among 5 growth ETFs + 2 safety ETFs; score = (100 × 1-month return
  + 75 × 3-month return) / 175; each month hold 100% of the best ETF if its
  score > 0, else cash.
- CAPM Alpha Ranking: QuantConnect LEAN
  `Algorithm.Python/CapmAlphaRankingFrameworkAlgorithm.py` (Apache 2.0) —
  monthly top-N Dow 30 by 21-day CAPM alpha (regression intercept vs SPY),
  equal weight, 1% per-security stop in the original.
**Replication status:** LABELED RECONSTRUCTION for both (see §12 for
documented deviations).
**Spec scope:** the three modes in `MODE_PARAMS`/`MODE_REGISTRY`.

## 1. Modes

| Mode | Algo | Universe | Rule |
|---|---|---|---|
| `lean_grot` | grot | 5 growth + 1 safety ETF | Top-1 by (100·r21d + 75·r63d)/175 if score > 0, else cash; monthly |
| `lean_capm3` | capm | Dow 30 (PIT members) | Top-3 by 21-day CAPM alpha vs SPY, equal weight; monthly |
| `lean_capm5` | capm | Dow 30 (PIT members) | Top-5 by 21-day CAPM alpha vs SPY, equal weight; monthly |

**⚠ Flagged for reviewer:** the file docstring describes a fourth mode,
`lean_grot_safety` ("rotation restricted to safety when best growth score
≤ 0 — matches original's cash fallback via SHY"), but `MODE_PARAMS` defines
only the three modes above. The current code's cash fallback is a cash leg
earning BIL (see §4), not a safety-ETF rotation.

## 2. Universe (exact tickers and roles)

**Ticker-role convention deviation:** registry entries carry
`"tickers": {"universe": "etf"}` (grot) or `{"universe": "dow30"}` (capm) —
a single string-valued key, not a ticker→role mapping. Actual tradables:

- **grot:** growth = `SPY, EFA, VNQ, GLD, USO`; safety = `TLT`.
  (Documented deviation: LEAN original uses MDY/IEV/EEM/ILF/EPP + EDV/SHY,
  none of which are in the library's ETF panel; mapped to available
  equivalents preserving the growth-vs-safety structure.)
- **capm:** `DOW30` list in code (30 tickers), intersected with PIT Dow
  members via `members_on("dow30", first_panel_date)` from
  `data/investable_universe.py` — i.e. the Dow members as of the panel
  start, not LEAN's hardcoded 2016 list.
- **Cash leg (grot):** unallocated weight earns the BIL return (BIL loaded
  from the same parquet panel; if BIL is unavailable the cash return
  defaults to 1.0).

## 3. Data inputs and point-in-time timing

- **Self-loaded parquet panels** (`data/turtle_etf_ohlc.parquet` for grot,
  `data/dow30_ohlcv.parquet` for capm; both Open and Close). The strategy's
  `run(S)` **ignores the runner's price panel entirely** — `DATA_SOURCES`
  notes "Loads its own parquet panels; no yahoo price-panel columns are
  consumed."
- **Common-history alignment:** grot does `px.dropna()` — the backtest
  starts at the latest inception among the 6 ETFs.
- **Signal calendar:** month-ends mapped to the last trading day ≤ the
  calendar month-end (`_month_ends` via `trading_calendar.month_end`).
- **Next-OPEN execution** (Maulin's rule; LEAN examples trade at market on
  the signal bar): the signal at month-end close t−1 is traded at the open
  of day t. The engine compounds `r_open(t) × r_close(t)` where
  `r_open = Open(t)/Close(t−1)` and `r_close = Close(t)/Open(t)`.

## 4. Signal computation

**grot (per month-end):**
1. `r1 = P(t−1)/P(t−1−21d) − 1` (21-trading-day return), `r3 =
   P(t−1)/P(t−1−63d) − 1` (63-trading-day return).
2. `score = (100·r1 + 75·r3) / 175` for each of the 6 ETFs.
3. `best = argmax(score)`; if `score[best] > 0` → 100% in that ETF; else
   100% cash (zero weights; the cash leg earns BIL in the equity
   computation).

**capm (per month-end):**
1. Over the trailing 21 trading days, regress each stock's daily returns on
   SPY's daily returns (total returns; risk-free rate omitted — documented
   as negligible over the short window). `alpha = y.mean() − beta·x.mean()`
   (the intercept); stocks with any non-finite window get `alpha = −inf`.
2. Top-N by alpha, equal weight (1/N). Signals with fewer than 22 days of
   history keep the previous weights (initialized equal-weight 1/n).

**Weight bookkeeping:** `W_held[i]` = weights held during day i, set by the
signal at close i−1. The returned frame is `W_out = W.shift(-1).fillna(0.0)`
so that the runner's `B.shift(1)` reproduces the engine's next-open timing
("Repo Convention A", fixed Oct 2026). `res.equity_net` carries the internal
next-open-compounded curve; `res.execution = "open"`.

## 5. Position sizing

- grot: 100% single ETF or 100% cash — fully concentrated by construction.
- capm: 1/3 or 1/5 equal weight among the selected names.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| grot best-score ties | `np.argmax` — first index wins |
| grot score cutoff | Strict `score > 0`; exactly 0.0 → cash |
| capm alpha ties | `np.argsort` — lowest index wins the top-N cutoff |
| capm missing SPY window | Signal block skipped (previous weights held) |

## 7. Warmup, validity, and start of track record

- grot: common-history start (`dropna`); the 63-day return needs ~3 months
  of history — early month-ends rank on partial windows via `max(0, ...)`
  indexing (no explicit warmup gate).
- capm: 21-day regression needs `i − 1 ≥ 21`; earlier month-ends hold the
  initial equal weight.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — but it never reads the runner's panel (self-loads
  its parquet files), so the default trim is irrelevant to its signals.
  Treat as panel-exempt by construction. The Oct 18 panel-contract change
  cannot alter this strategy's results.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (both algos).
- **Signal → execution:** signal at month-end close, traded at the NEXT
  open (`r_open × r_close` compounding). The returned `B` frame is shifted
  so the runner's single `B.shift(1)` reproduces this timing — no double
  shift.
- **Between signals:** weights held constant (forward-carried `cur_w`).

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example (grot)

Month-end T−1: 21d/63d returns give scores SPY +2.1, EFA +0.8, VNQ −1.2,
GLD +3.4, USO +1.0, TLT −0.5. Best = GLD (+3.4 > 0) → hold 100% GLD from the
next open through the next month-end. If all scores were ≤ 0 → 100% cash
(earns BIL). capm: 21-day alphas rank the Dow 30; top-3 (say JPM, MSFT,
UNH) get 1/3 each.

## 11. Reference results (for validation, not for fitting)

- Strategy-specific: `research/lean_examples_20261012.csv` (Oct 12, 2026
  validation run).
- Paper map: `data/paper_algorithm_map.csv` (search this filename).
- Full library run: `data/final_summary_report.csv`.

The file docstring is explicit that LEAN ships no published CAGR/Sharpe —
validation is honest/observational. Because the strategy self-loads its
panels, the Oct 12 figures are not affected by the Oct 18 panel-contract
change; still, re-run before quoting.

## 12. Known deviations from the source

1. **ETF universe mapping** — original MDY/IEV/EEM/ILF/EPP + EDV/SHY →
   SPY/EFA/VNQ/GLD/USO + TLT (documented in code).
2. **Next-open execution** per Maulin's rule; LEAN examples trade at market
   on the signal bar.
3. **Dow 30 universe** = PIT members at panel start, not the hardcoded 2016
   list.
4. **CAPM regression omits the risk-free rate** (short window).
5. **The 1% per-security stop is omitted** (a risk overlay, not the
   selection signal).
6. **Cash fallback** = BIL-earning cash leg, not the original's SHY safety
   rotation (and the docstring's `lean_grot_safety` mode does not exist in
   the registry — §1 flag).

## 13. Pseudocode

```
INPUT: (self-loaded) parquet Open/Close panels; mode
if grot: tickers = [SPY, EFA, VNQ, GLD, USO, TLT]; px = closes.dropna() (common history)
else:    tickers = PIT dow30 members ∩ parquet columns
M = month-ends mapped to last trading day ≤ month-end
cur_w = 1/n (equal); W_held = zeros
for each day i ≥ 1:
    if day i-1 ∈ M:
        grot: score = (100·r21d + 75·r63d)/175; cur_w = 100% argmax if score>0 else zeros
        capm: alpha_j = 21d regression intercept vs SPY; cur_w = 1/N on top-N alphas (if i-1 ≥ 21)
    W_held[i] = cur_w
cash_w = 1 - sum(W_held[i]); portfolio compounds Open(t)/Close(t-1) × Close(t)/Open(t)
    plus cash_w × BIL gross return
W_out = W_held shifted -1 (Convention A); res.execution = "open"
```
