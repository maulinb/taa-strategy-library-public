# Implementation Spec — TradeQuantiX "ETF Diversifier" (Momentum Mini-Portfolio Part 4)

**File:** `strategy_tqxdiversifier.py` (class `TQXDiversifier`)
**Registry constant:** `TQXDIV_MODE_REGISTRY` (2 modes; not named `MODE_REGISTRY`).
**Source:** TradeQuantiX newsletter, "Momentum Mini-Portfolio Development — Part 4:
ETF Diversifier" (Oct 2026),
https://www.tradequantixnewsletter.com/p/momentum-mini-portfolio-development-e1e.
**Replication status:** verified replication of the stated rules (no in/out-of-sample
split in the source).
**Spec scope:** both modes. Daily long-only cross-asset momentum rotation with a
10-rule engine. **Note the class defines `run(price_df)` returning a custom
`TQXDivResults` dataclass (B, X, equity) — not `AlgoResult` and not
`run_daily_direct`.**

## 1. Modes

| Mode | Universe | Notes |
|---|---|---|
| `tqxdiversifier_full` | 20 ETFs (incl. GBTC, ETHE) | The paper's 20-ETF spec |
| `tqxdiversifier_nocrypto` | 18 ETFs (drops GBTC, ETHE) | Author's own robustness test: crypto is not carrying the backtest |

Full 20-ETF universe: EFA, IEV, EWJ, INDA (intl stocks); XLE, XLU, VNQ (sectors);
TLT, IEF, LQD, CWB, PFF (bonds); DBC, USO, DBA (commodities); GLD, SLV (metals);
UUP (currency); GBTC, ETHE (crypto). Roles per mode: `{"universe": [...],
"cash": "BIL"}` — idle cash earns **0%** (runner measures price return only);
BIL names the intended live-trading cash vehicle.

## 2. Data sources

- **Prices:** runner's adjusted-close daily panel. `run()` keeps tickers present in
  the panel (requires ≥ 2, else `ValueError`), filters to weekdays, `replace(0, NaN).ffill()`
  (leading NaNs stay NaN — no forward tricks).
- **Volume panel (liquidity screen):** self-loaded via `ensure_cache("tqxdiv_ohlcv.parquet")`
  → raw (unadjusted) Close × Volume. The 20-trading-day average dollar volume is
  computed on the **native trading-day panel first**, then reindexed to the price
  panel (a calendar-day reindex first would inject weekend NaNs).
- `DATA_SOURCES`: yahoo = the 20 tickers; parquet = `["tqxdiv_ohlcv.parquet"]`.

## 3. The 10-rule daily engine (signals evaluated at the daily close; trades act on the next close, t+1)

1. **Liquidity screen:** 20-trading-day average dollar volume ≥ **$2M**.
2. **Trend screen:** price above its own **200-day SMA**.
3. **Positive momentum score:** `score = 252-trading-day total return / annualized
   252-day realized vol`. **DOCUMENTED INFERENCE:** the article only says "ranks on
   returns normalized by volatility" — 252d is our assumption. Flat line (vol = 0) → no score.
4. **Rank & hold:** rank passers by score (rank computed across **all ETFs with a
   valid score** — see §8 deviation (c)); hold up to **6**. Enter when ranked in
   the **top 6** AND a slot is free; best rank first; fewer than 6 qualifiers →
   remainder in cash.
5. **Exit** (only after the 25-trading-day minimum hold): rank drops past **9**
   (ranks 7–9 are the hold buffer), close below the 200DMA, score ≤ 0, or
   liquidity screen fails.
6. **Minimum 25-trading-day holding period** after the entry signal day (exits ignored before).
7. **Inverse-volatility sizing:** weights ∝ 1/vol (the same 252d vol); **resize the
   book when a position drifts > 10% (relative)** from its target allocation.
8. Next-close execution: `B` rows are decision-date weights; the class's own equity
   uses `B.shift(1)` (t+1). Max exposure 100%: weights normalized to sum to 1.0
   (**documented deviation** from the author's published ~85%-exposure run — expect
   slightly higher CAGR and slightly deeper drawdown than published).

Daily loop detail: weights held during [prev, t] are drifted to the close
(`w_now = w_held×(1+r)/(1+port_r)`) before exits/entries; entries/exits (or first
fill) rebalance to inverse-vol targets; otherwise resize only on >10% relative drift.

## 4. Edge rules (normative)

| Decision | Rule |
|---|---|
| Score window | 252d total return / 252d ann. vol (inference) |
| Entry rank | ≤ 6 with a free slot; best rank first |
| Exit rank | > 9 (7–9 hold buffer); NaN rank exits |
| Min hold | 25 trading days from entry signal day |
| Resize trigger | relative drift > 10% vs target |
| Degenerate vol (0) | score invalid; inv-vol falls back to equal weight |
| Idle cash | 0% return |
| Ranking set | all ETFs with a valid score (screens gate entry) |

## 5. Warmup, validity, panel contract

- `min_history_days = mom_window + 5 = 257`. Effective: 252d momentum/vol +
  200d SMA → first signals ≈ 1 trading year in. Leading no-position period is
  trimmed (`B` starts at first active row — no pre-data weights).
- **Panel contract:** no `prepare_panel` override → runner default panel, plus the
  strategy's own weekday filter and ≥2-ticker requirement. The **volume panel is
  self-loaded** from `tqxdiv_ohlcv.parquet` via `ensure_cache` (moot for the price
  panel contract; the runner must not strip the volume cache's dates).

## 6. Rebalance schedule

Daily evaluation; trades on entry/exit signals (25d min hold, 7–9 hold buffer, 10%
resize band all exist to cut whipsaw). Next-close execution (t+1).

## 7. Reference results

**Own figures: not recorded in the docstring — re-run before quoting.**
The docstring gives only the author's published figures for their ~85%-exposure
run: **~4.5% CAGR / 0.76 Sharpe / ~11% MaxDD** (2008 → Oct 2026, 2 down years in
19: 2015, 2018). Our replication runs at 100% exposure, so expect somewhat higher
CAGR and deeper drawdown than those figures. Measured drawdown episodes (our run,
2008-01-02 → 2026-10-13, in DRAWDOWN ANATOMY — episode depths, not full-sample
figures): Jun 2022 → Oct 2023 **−17.7%** (worst); Jul 2008 → Oct 2008 −16.0%;
Jan 2018 → Jan 2019 −12.4%; 2015 −2.3%, 2016 −1.5%.
Paper map: `data/paper_algorithm_map.csv`; full library run:
`data/final_summary_report.csv`; `python3 strategy_tqxdiversifier.py` smoke-constructs both modes.

## 8. Known deviations / ambiguity flags

1. **Momentum window is our inference** (article: "returns normalized by volatility").
2. **100% max exposure** is a documented deviation from the author's ~85% run.
3. **Ranking set:** rule 5 says "rank the ETFs that pass the screens," but the
   article's GLD chart shows rank vs all 19 others — code ranks all ETFs with a
   valid score; screens gate entry; the 7–9 band is the hold buffer (labeled).
4. **`run()` returns `TQXDivResults`, not `AlgoResult`** — runner integration must
   call `.run()` and read `.B`/`.X`/`.equity` accordingly.
5. Crypto mode kept per the standing rule (standalone crypto variants held for
   explicit approval) — `tqxdiversifier_nocrypto` is the non-crypto variant.

## 9. Pseudocode

```
INPUT: daily panel P; volume panel V (tqxdiv_ohlcv.parquet)
prices = P[universe ∩ P].weekdays.ffill(); rets = pct_change
score = (P/P.shift(252)-1) / (std(log rets, 252)*sqrt(252))
rank = score.rank(ascending=False); sma = P.rolling(200).mean()
dvol = (raw_close*volume).rolling(20).mean()  # on native trading-day panel
eligible = valid(score,sma,dvol) & dvol>=2M & P>sma & score>0
for each day i:
    drift held weights to close
    exits: for h in held: if i-entry >= 25 and (rank>9 or not eligible): drop
    entries: best-ranked eligible, rank<=6, while slots < 6
    if rotation or first fill: B[i] = inv-vol weights (normalize to 1.0)
    elif any relative drift > 10%: B[i] = new inv-vol weights
    else: B[i] = drifted weights
trim leading all-zero rows; equity = cumprod(1 + (B.shift(1)*(X-1)).sum(axis=1))
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
