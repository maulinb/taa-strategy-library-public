# Implementation Spec — Dynamic Asset Allocation via Systematic Sector Rotation (Sassetti & Tani 2003)

**File:** `strategy_sector_sassetti.py` (class `SectorSassettiAlgo`)
**Source:** Sassetti & Tani, "Dynamic Asset Allocation Using Systematic
Sector Rotation", SSRN 548162 (Dec 2003); Journal of Wealth Management
8(4), 59–70 (2006). Full 22-page PDF behind SSRN login — NOT recovered;
reconstruction from the SSRN abstract plus the secondary summary
(marketremarks.com, 2021-10-25, "Business Cycle and Sector Rotation")
naming the third indicator.
**Replication status:** labeled reconstruction. FORENSIC RESULT
(2026-10-11): verdict GENUINELY BROKEN as an 11-ETF mapping — on the
paper's own window (1999-03 → 2003-10) at every paper lookback (30/60/90d)
only CAPM-60 beats buy-and-hold; ROC and MACD lag at all lookbacks and at
top-N = 1/2/3/5. Root cause: the paper's edge lived in 41 granular Fidelity
Select funds during the dot-com boom/bust; 11 broad SPDR ETFs cannot
reproduce it.
**Spec scope:** the three registry modes. `main()` is a validation/plot
harness (out of scope).

## 1. Modes

| Mode | Indicator (60 trading days) |
|---|---|
| `sassetti_roc60` | Rate of Change over prior 60 trading days |
| `sassetti_capm60` | CAPM alpha (Jensen) over prior 60 trading days |
| `sassetti_macd60` | Relative Strength vs market via MACD over 60 days |

Per-mode parameters (`MODE_REGISTRY`): all three share
`tickers = {"market": "SPY"}` (see the market-proxy flag, §2); they differ
only in the score builder called in `_prepare` and in `label`.

Key constants: `LB_D = 60` (lookback trading days), `LB_MIN = 60` (min
observations), `N_TOP = 3`, `COST_BPS = 0.0002`. `__init__` declares
`min_history_months = 4`.

## 2. Universe (tickers and roles — with substitutions)

Traded columns = **all columns of the working panel** (`cols = list(px.columns)`
in `_prepare`; `build_top3_weights` picks the top-3 scored candidates among
*all* columns with no filter restricting to `SECTOR_ETFS_11`):

- **Standalone `main()` use:** 11 SPDR sector ETFs only —
  XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE.
- **Runner use:** the 11 sector ETFs **plus the runner-supplied SPY column**.
  `_with_sector_panel` keeps the sector panel and left-joins the runner's
  extra (non-sector) columns; the runner's per-run ticker discovery yields
  SPY from the `"market": "SPY"` role. SPY is scored and selectable as a
  top-3 candidate like any sector in the runner path — the production path
  that generates the library's official results.

Paper used 41 Fidelity Select Sector funds (Jan 1998–Sep 2003 sample) —
mapped to the 11 SPDR ETFs (documented; dead/merged funds).

| Role | Declared ticker | Actual implementation |
|---|---|---|
| market | "SPY" | **equal-weight mean of the 9 original sector ETFs (all start 1998-12-22) — NOT SPY** (flag, §11) |

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (self-loaded; clean builds fall back to `load_prices_with_fallback`). In
  the runner, `_with_sector_panel` keeps the supplied panel only if it
  already has all 11 sector ETFs.
- **Risk-free:** FF5 monthly RF from `data/french_ff5_monthly.parquet`,
  spread evenly across trading days (as in sarwar's `build_cash_daily`);
  used only as the excess-return baseline in the CAPM score — **no cash
  position is ever held** (see §6 flag).
- **Signal calendar:** month-ends = last trading day of each month
  (`trading_calendar.last_trading_days`).
- **Eligibility:** ≥ 60 trading days of history per ETF at the signal date
  (`eligible_mask`); XLC/XLRE join when their history allows.

## 4. Signal computation (per month-end t; higher score = stronger)

All three indicators use the 60 trading days ending at t (paper tested
30/60/90; we implement the 60-day variant for all three — no cherry-pick):

- **roc60:** `P_t / P_{t−60} − 1` (daily `pct_change(60)`); NaN unless ≥60
  observations.
- **capm60:** daily sector excess returns (over the daily RF spread) and
  market excess returns; OLS of fund excess on market excess over the 60
  trading days `[t−59, t]`; score = daily intercept × 252 (annualized
  Jensen's alpha). Requires all 60 market-excess observations valid; each
  sector needs its own 60 valid observations.
- **macd60:** ratio = P / market; `macd_line = EMA(12) − EMA(26)` on the
  ratio (`adjust=False`); `sig_line = EMA(9)` of the MACD line; score =
  `(macd_line − sig_line) / ratio` at t. MACD(12,26,9) and the
  normalization are OUR assumptions — the paper's MACD construction is
  unspecified. (Wilder's RSI as an alternative reading of "Relative
  Strength Indicator" was tested and rejected: worse than MACD on the
  paper window.)

## 5. Portfolio construction

- `build_top3_weights`: per month-end t, among score-valid AND eligible
  (≥60d history) **columns of the working panel** (see §2 — 11 sectors in
  standalone use; 11 sectors + runner-supplied SPY in runner use), pick the
  **top-3 by score, equal-weighted** (1/3 each). Top-N is unspecified in
  the surveyed sources → top-3 is our spec (27% of universe ≈ top-11 of 41
  funds). There is no filter restricting candidates to `SECTOR_ETFS_11`:
  in the runner path the supplied SPY column is scored and can be selected.
- **If fewer than 3 candidates are available, the month emits ZERO weights
  (flat) — there is no cash leg.** Months with no target are dropped from
  `Bm` entirely.
- `run(S)` delegates directly to `run_daily_direct(S)` — no stripping.

## 6. Warmup and start of track record

- **Warmup = 60 trading days** (score windows) per ETF; eligibility requires
  ≥60 trading days of history, so XLC/XLRE enter late. First live month-end
  is the first with ≥3 eligible scored sectors.
- Class declares `min_history_months = 4` (≈ the 60-trading-day window).

## 7. Panel contract

- **Does NOT override `Algo.prepare_panel`.** `_prepare` uses the
  self-loaded sector panel merged with the runner's frame when needed; the
  docstring explicitly warns NOT to strip (XLC/XLRE start late; per-date
  eligibility is inside the signal builders). Relies on the runner handing
  the full panel.
- **Universe caveat (runner path):** the working panel in runner use is
  11 sector ETFs + the runner-supplied SPY column (`_with_sector_panel`
  left-joins runner extras onto the sector panel). SPY is scored and
  tradeable — see §2. A reimplementation hardcoding 11 columns would differ
  from the runner path.

## 8. Rebalance schedule and execution timing

- **Monthly.** Indicator at month-end t → top-3 held from the next trading
  day (Convention A: `B_d[t]` = decision at t; the file's own `port_rets_`
  uses `B_exec = B_d.shift(1)`). (Oct 13 2026 fix removed a double shift.)
- Weights held constant between month-ends (forward-filled).

## 9. Costs

- `COST_BPS = 0.0002` (2 bps) on one-way turnover:
  `turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0`.

## 10. Reference figures (validation, 2026-10-10/11; monthly, 2bps, next-day)

Own run (1999-03-31 → 2026-10-09) vs EW-11 benchmark (9.07% / 0.50 / −52.53%):

> NOTE: these figures were produced via the standalone `main()` path on
> the 11-column sector panel (`load_sector_panel()`). The runner path
> trades 11 sectors + runner-supplied SPY (§2) and will differ.

| Mode | Ours (CAGR/Sharpe/MaxDD) | vs benchmark |
|---|---|---|
| `sassetti_roc60` | 8.54% / 0.46 / −50.23% | trails |
| `sassetti_capm60` | 10.82% / 0.56 / −49.70% | beats — only one |
| `sassetti_macd60` | 7.96% / 0.40 / −64.28% | trails; worst MaxDD |

Claimed: each method "consistently beat buy-and-hold" over Jan 1998–Sep
2003 — **no exact figures exist in ANY accessible source** (verified
2026-10-11 across SSRN abstract, marketremarks, Sharma et al. PDF,
paperswithbacktest, Atlantis Press: all qualitative, none with
numbers/tables/equity curves). There is no calibration target; this is a
labeled reconstruction.

## 11. Known deviations and ambiguity flags

1. 41 Fidelity Select funds → 11 SPDR ETFs (sector-level approximation;
   the identified cause of the replication failure — forensic verdict
   GENUINELY BROKEN as an 11-ETF mapping; not correctable with our data).
2. Top-3 EW is our spec (paper unspecified); 60-day variant for all three
   indicators (paper tested 30/60/90).
3. MACD(12,26,9) params and `(MACD−signal)/ratio` normalization are OUR
   assumptions (paper's MACD construction unspecified).
4. **FLAG (substitution):** the "market"/"SPY" role is the equal-weight mean
   of the 9 original sector ETFs, not SPY — no long SPY daily existed in
   shared data and no downloads were allowed.
5. **FLAG:** there is **no cash leg** — months with <3 eligible scored
   sectors emit zero weights (flat), and the daily RF spread is used only
   for CAPM excess returns, never as a held position. A reimplementation
   that parks in cash would differ.
6. **FLAG:** DRAWDOWN ANATOMY in the file is a placeholder ("to be filled
   by run") — no observed episodes recorded.
7. CAPM-60 (Jensen's alpha) is the one surviving leg — consistent with the
   secondary note that the alpha method was the most stable of the three.

## 12. Pseudocode

```
INPUT: daily closes for 11 XL* ETFs; FF5 monthly RF
market = mean(XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY)   # EW-9, NOT SPY
cash_ret = daily spread of monthly RF                        # excess-return baseline only
me = last trading day of each month
for each month-end t:
    for each ETF with >= 60 trading days of history:
        roc60:   P_t / P_{t-60} - 1
        capm60:  intercept*252 of OLS(fund_excess ~ 1 + market_excess) over 60 trading days
        macd60:  (MACD(12,26,9) line - signal line) / (P/market) on the fund/market ratio
    eligible = ETFs with >=60d history
    if >= 3 eligible scored: w = 1/3 on top-3 by score
    else: w = 0 (flat; NO cash leg)
effective next trading day (Convention A); held to next month-end
port(d) = sum_i w_i(d-1)*(P_i(d)/P_i(d-1)-1) - turnover(d)*0.0002
```
