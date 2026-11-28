# Implementation Spec — Industry Momentum (Moskowitz & Grinblatt 1999, sector-ETF proxy)

**File:** `strategy_indmom.py` (class `IndustryMomentumAlgo`)
**Source:** Tobias J. Moskowitz & Mark Grinblatt (1999), "Do Industries Explain
Momentum?", Journal of Finance, Vol. 54, No. 4, pp. 1249–1290.
**Replication status:** labeled reconstruction with a documented industry proxy.
**Spec scope:** the `IndustryMomentumAlgo` class and its 4 registry modes in
`INDMOM_MODE_REGISTRY`. The same file also carries `main()` smoke-test/print
helpers and `monthly_stats`, which are NOT part of the strategy logic.

## 1. Modes

| Mode | top_n | Formation (months) | Long-short? |
|---|---|---|---|
| `indmom_top3_6m` | 3 | 6 (paper baseline) | No |
| `indmom_top2_6m` | 2 | 6 | No |
| `indmom_top3_12m` | 3 | 12 (robustness variant, not in the paper) | No |
| `indmom_ls_top3_6m` | 3 | 6 | Yes — winner-minus-loser |

All modes share universe, signal, and timing; they differ only in `top_n`,
`formation`, and `long_short`.

## 2. Universe (exact tickers and roles)

**Tradeable universe (11 GICS sector ETFs), in this fixed order:**
`XLY, XLP, XLE, XLF, XLV, XLI, XLB, XLK, XLU, XLC, XLRE`
(`SECTOR_TICKERS`; logic reads this list, never ticker literals).

Per-mode ticker roles (identical for all 4 modes, `dict(TICKER_ROLES)`):
- `"universe"`: "11 GICS sector ETFs (`data/sector_etf_prices_11.parquet`)"
- `"cash"`: "none — fully-invested industry portfolios (no defensive leg in the paper's rule)"

There is no cash/defensive leg; the long-only modes are 100% invested.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 11 sector ETFs from
  `data/sector_etf_prices_11.parquet` (1998-12-22 → 2026-10-09 per the
  docstring). If the parquet is missing, `load_sector_panel()` falls back to
  `load_prices_with_fallback(SECTOR_TICKERS)` (Yahoo). Weekend rows are dropped
  in the fallback path (`px[px.index.dayofweek < 5]`).
- **Signal calendar:** month-ends via the shared `trading_calendar.month_end`
  (`"last"`) — the actual last trading day of each calendar month.
- **PIT discipline on late ETFs:** an industry is rankable at formation
  month-end `f` only if **all `formation+1` month-end closes** in the window
  are valid — `valid = ~window.isna().any(axis=0)`. XLC (2018) and XLRE (2015)
  therefore enter the ranking only once their full formation window is valid;
  no backfill, no lookahead. At least `MIN_VALID_INDUSTRIES = 6` valid
  industries are required to rank; otherwise the month is skipped (zero
  weights).
- **Full-panel signal computation:** the parquet (1998+) supplies the warmup;
  no zero-filling through warmup (`PRICE_TYPE = "absolute"` class attribute).

## 4. Signal computation (per rebalance month m)

Let `me` be the month-end series, `W` the formation length.

```
for m in range(W + 1, n):          # m indexes month-end rows
    f = m - 1                      # formation month-end; earns month m
    window = me.iloc[f - W : f + 1] # W+1 closes -> W-month return
    valid = industries with no NaN anywhere in window
    if valid.count() < 6: continue
    ret_i = me_i(f) / me_i(f - W) - 1   (trailing W-month total return)
    order = ret.sort_values(ascending=False)
    top = first top_n; bot = last top_n (ls mode only)
    Bm.loc[me.index[m], top] = 1/top_n           (long-only)
    Bm.loc[me.index[m], top] = +0.5/top_n        (ls)
    Bm.loc[me.index[m], bot] = -0.5/top_n        (ls)
```

Ranking ties are resolved by `pandas sort_values` order (default quicksort —
see §6 ambiguity note).

## 5. Portfolio construction

- **Long-only modes:** each of the top-N industries gets `1/N`; everything
  else 0. Gross long = 1.0, fully invested.
- **`indmom_ls_top3_6m`:** long top 3 at +0.5/3 each, short bottom 3 at −0.5/3
  each — **dollar-neutral** per formation, net 0. No borrow costs modeled.
- After the loop, the warmup is trimmed: rows before the first row with
  non-zero weights are dropped (`nz = Bm.abs().sum(axis=1)`; keep `Bm.loc[first:]`).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule (as coded) |
|---|---|
| Ranking ties | `ret.sort_values(ascending=False)` — quicksort default; **not guaranteed stable → needs review for determinism** |
| Validity gate | Full formation window must be non-NaN, ≥6 valid industries |
| LS symmetry | +0.5 long / −0.5 short, equal per-name split |

## 7. Warmup, validity, and start of track record

- First nonzero weight row: formation end + 1 month (loop starts at
  `m = W+1`). The 6-month modes' first signal month is 1999-07-31
  (1998-12-22 panel start + 7 formation-end months).
- No weights before the first valid formation; the track record starts at the
  first live month.
- **Panel contract (Oct 18, 2026):** the class sets
  `PIT_MANAGED_UNIVERSE = True`, so the runner's `prepare_panel` returns the
  panel **untrimmed** (the honored exception in `Algo.prepare_panel`). This is
  moot in practice: `run()`/`run_daily_direct()` **ignore the runner's panel
  entirely** and call `load_sector_panel()` (parquet or Yahoo fallback) for
  their own data. The strategy does NOT override `prepare_panel` itself.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; fully rebalanced every formation month.
- **Convention A (fixed Oct 2026):** the internal matrix `Bm` is indexed by the
  month the weights are *held during* (decided at the prior month-end). Before
  returning, `B_out.index = Bm.index − pd.offsets.MonthEnd(1)` relabels each
  row to its **decision month**, so the runner's `B.shift(1)` applies the
  rebalance to the correct month. The internal `_port_net`/`_equity` are
  computed from `Bm` directly (held-month indexing) and are unchanged by the
  relabeling.
- **Between signals:** positions held constant all month. No intra-month
  trading.
- **Costs:** none modeled (paper-consistent; full monthly rotation of a
  concentrated top-N book would be expensive in practice).

## 9. Worked example

Suppose at formation end (6-month returns): XLK +18%, XLE +15%, XLV +12%,
XLI +9%, XLB +7%, XLF +5%, XLP +3%, XLU +1%, XLY −2%, XLRE −4%, XLC −6%.

- `indmom_top3_6m`: XLK 33.33%, XLE 33.33%, XLV 33.33% for the next month.
- `indmom_ls_top3_6m`: long XLK/XLE/XLV at +16.67% each; short XLY/XLRE/XLC
  at −16.67% each (dollar-neutral).

## 10. Reference results (for validation, not for fitting)

Measured 1999-07-31 → 2026-10-31 (post-Oct-2026 execution-timing fix):

- `indmom_top3_6m`: **8.71% CAGR / 0.64 Sharpe / −44.13% MaxDD** (long-only;
  mostly equity beta).
- `indmom_ls_top3_6m`: **−0.12% / 0.02 / −27.07%**, mean +0.014%/mo — the
  paper's headline winner-minus-loser premium is **dead** on 1999–2026 sector
  ETFs (10-year grind from the 2009 peak, no recovery), a documented negative
  consistent with post-2000 momentum decay, not the paper's 1973–1995 result.
- Paper-map row: `data/paper_algorithm_map.csv` (search `strategy_indmom.py`).

## 11. Known deviations from the paper

1. **Universe proxy:** 11 GICS sector ETFs, not the paper's 20 SIC industries
   of individual stocks.
2. **Hold period:** monthly rebalance with a 1-month hold, not the paper's
   6-month overlapping holding.
3. **Sample:** 1999 → 2026 ETF history, not 1973–1995.
4. **Long-only top-N modes** are investable variants the paper does not report
   (paper is long-short only).
5. **Top-3 cut** is our concentrated choice; the paper studies broader
   winner/loser baskets.
6. **No borrow/transaction costs** (long-short mode assumes costless shorting).

## 12. Pseudocode

```
INPUT: daily closes for the 11 sector ETFs (parquet; Yahoo fallback)
ME = actual last trading day of each month
W = formation (6 or 12)
for m in W+1 .. len(ME)-1:
    f = m - 1
    if any of the W+1 month-ends through f is NaN for industry i: i not rankable
    if fewer than 6 rankable: continue
    ret_i = C_i(f)/C_i(f-W) - 1
    rank desc; top = top_n; bot = bottom_n
    long-only: w[top] = 1/top_n
    ls:        w[top] = +0.5/top_n; w[bot] = -0.5/top_n
trim leading all-zero rows
# Convention A: store rows indexed by DECISION month (index - 1 month-end);
# the runner applies B.shift(1) for execution
```
