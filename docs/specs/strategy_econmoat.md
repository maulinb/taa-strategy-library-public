# Implementation Spec — S&P 500 Economic Moat Index Replication

**File:** `strategy_econmoat.py` (class `EconMoat`)
**Source:** S&P Dow Jones Indices, "S&P 500 Economic Moat Index Methodology"
(2024; index ticker SP5ECMUT, inception 4/15/24). Public methodology summary
via the Indexology blog (Rupert Watts, May 2024) and the First Trust EMOT
ETF factsheet (fund inception 6/26/24). Links in the file header.
**Replication status:** LABELED RECONSTRUCTION. The four scoring inputs are
public but two are proprietary/underspecified (Syntax RBRG market-share
scores; S&P's own 5-year statement history) — see §12.
**Spec scope:** the `EconMoat` class and its single registry mode
`econmoat`.

## 1. Modes

| Mode | Selection | Weighting | Reconstitution | Costs |
|---|---|---|---|---|
| `econmoat` | Top 50 by moat score, S&P 500 ex-REITs | Equal-weight (2% each) | Semi-annual, March/September month-ends | 2 bps half-turnover (gamma=0.002) |

Per-mode parameter table:

| Mode | `top_n` | `HIST_MONTHS` | `ANCHOR_MONTHS` | `GAMMA` | REIT exclusion | Financials carve-out |
|---|---|---|---|---|---|---|
| `econmoat` | 50 | 60 | (3, 9) | 0.002 | Yahoo "Real Estate" sector | Score = mean of ROIC + mshare z-scores only |

`PIT_MANAGED_UNIVERSE = True`; `PRICE_TYPE = "absolute"`;
`min_history_months = HIST_MONTHS + 2 = 62` (declared on the base class).

## 2. Universe (exact tickers and roles)

No fixed ticker list. Roles:

- **Candidate universe:** point-in-time S&P 500 members
  (`members_on("sp500", date)`) **excluding** GICS real estate — implemented
  as Yahoo sector == "Real Estate" from `data/sp500_sectors.csv` (a
  *current* snapshot applied backward; documented approximation, §12).
- **Prices:** `data/sp500_ohlcv.parquet` via `stock_pit.load_ohlcv()`
  (Close/Open/High/Low). **Price-only — no dividends** (§12).
- **Fundamentals:** `data/fundamentals_ttm_pit.parquet` — monthly
  point-in-time TTM panels (`rev_ttm`, `gp_ttm`, `ni_ttm`, `debt`,
  `equity`, `shares`); every input uses only statement rows with
  `acceptedDate ≤ T`.
- **Cash:** none — fully invested between anchors (buy-and-hold drift).

Survivorship note (file header, Oct 13 2026): membership is PIT but the
price and fundamentals panels cover only a subset of the 1,177
ever-members; the bias direction is ambiguous (excluded names mix
takeovers and bankruptcies) — CAGRs are neither upper nor lower bounds.

## 3. Data inputs and point-in-time timing

- **Gross margin:** `gm = gp_ttm / rev_ttm` (monthly PIT TTM).
- **Margin stability input:** trailing-60-month std of monthly PIT `gm`
  (`rolling(60, min_periods=60).std()`); **inverted** in scoring (lower
  std → higher score).
- **ROIC:** `roic = ni_ttm / (debt + equity)` (latest-quarter levels);
  **ROIC5** = trailing-60-month mean (`rolling(60, min_periods=60).mean()`).
- **Market-share proxy** (RBRG substitute): `mshare_i = mcap_i / Σ mcap over
  the stock's sector`, with `mcap = PIT diluted shares × month-end close`.
  Tickers with no sector mapping are ineligible (set NaN).
- **Anchors:** March/September **month-end closes**; first anchor =
  `months[0] + 62 months`. The fundamentals panel starts 2016-01-31, so the
  first anchor with full 60-month history is **March 2021**.

## 4. Signal computation (per anchor T)

**Step 1 — eligible members:** PIT S&P 500 members at T with price +
fundamental coverage and non-null `(gm, mstab, roic5, mshare)` — for
financials (Yahoo "Financial Services") only `(roic5, mshare)` required;
ex-REITs removed. Members are ticker-sorted (`sorted(...)`).

**Step 2 — cross-sectional z-scores** (sample std, ddof=1; a series with
< 3 observations or zero std yields all-NaN):

- `zg` = z(gm), `zv` = z(−mstab) (stability enters inverted),
  `zr` = z(roic5), `zm` = z(mshare).

**Step 3 — moat score:**

- Non-financials: mean of the 4 z-scores (requires all 4 non-null).
- Financials: mean of `zr`, `zm` only (per the published methodology).
  Financials that also qualify on all 4 legs keep the 4-leg score (the
  full-score assignment runs first; the financials-only score fills in
  names not already scored).

**Step 4 — selection:** `score.dropna().sort_values(ascending=False,
kind="mergesort")` — stable sort over the ticker-sorted member list, so
**ties break alphabetically by ticker**. Top 50 → 2% each. Only
March/September rows of B_m are non-zero; all-zero rows are dropped.

## 5. Portfolio construction (per anchor T)

- 50 names × 2%, written onto B_m at the anchor's price month-end `Tp`.
- **Execution:** `stock_pit.execute_next_open(closes, opens, B_m, gamma)` —
  honest **next-open** execution: the anchor-T decision trades at the next
  trading day's open, with **2 bps half-turnover** cost applied to traded
  notional. Between anchors the engine **drifts holdings daily**
  (buy-and-hold), matching the index's behavior between reconstitutions.
- `B_d = B_m.reindex(closes.index, method="ffill").fillna(0)`;
  `X_d` = close-to-close gross returns. `res.equity_net` is the
  **costed** equity (the reference track record); `res.daily_turnover` is
  recorded; `res.execution = "open"`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Moat-score ties | Stable mergesort over ticker-sorted members → alphabetical ticker order wins |
| z-score degeneracy | < 3 obs or zero std → NaN → name ineligible |
| Financials | ROIC + mshare legs only (gross-margin legs excluded by methodology) |
| Missing sector map | Ineligible (NaN mshare), logged not silent |
| Anchor lookup | `(year, month)` → price month-end; anchor skipped if unmapped |

## 7. Costs and the price-only panel

Two facts a builder must not miss: (1) the 2 bps half-turnover cost is
applied inside the execution engine on every rebalance — the reference
equity is net of costs; (2) the price panel is **price-only (no
dividends)** while the EMOT factsheet NAV is total-return net of a 0.60%
fee. The Oct 13, 2026 validation found the backtest printing *hotter*
than EMOT's total-return NAV on the live window despite missing ~1.5pp/yr
of dividend yield — i.e. on an apples-to-apples basis the backtest runs
~1.5pp/yr hot. Treat the validation as directional only (§11).

## 8. Warmup, validity, and start of track record

- **Warmup:** 60 months of fundamentals panels + 2 months declared margin;
  first anchor March 2021 (panel starts 2016-01-31).
- **Track record:** 2021-04-01 (first anchor's next-open execution) →
  latest; 12 semi-annual anchors in the validation window.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — **self-managed PIT
  panel.** `PIT_MANAGED_UNIVERSE = True`; `run(S)` ignores the runner's
  panel entirely and self-loads the OHLCV + fundamentals + sector-map
  caches. The runner must not assume its pre-trim bounds this strategy's
  sample: anchor eligibility, the 60-month rolling statistics, and the
  track-record trim are all computed inside the strategy on its own data.
  **Code follow-up pending:** no `prepare_panel` override is defined yet
  (none of the batch defines one). The intended override returns the panel
  untouched and documents that it is unused — the `PIT_MANAGED_UNIVERSE`
  attribute already exempts the strategy from the runner pre-trim, so this
  is housekeeping, not a behavior change.

## 9. Rebalance schedule and execution timing

- **Frequency:** semi-annual (March/September month-end anchors only).
- **Execution:** next trading day's **open** after the anchor close, net of
  2 bps half-turnover. This is one of the few library strategies on
  next-open (not close-to-close) execution — the backtest never earns the
  anchor day's close-to-close move on new positions.
- **Between anchors:** daily drift, no trading.

## 10. Worked example

Anchor T = 2024-03-31 (a Sunday; price month-end Tp = 2024-03-28). Eligible
PIT members ex-REITs: ~440. Cross-sectional z-scores computed on the four
legs; a financials name scores (z(roic5) + z(mshare))/2. Top 50 by score →
2% each at Tp. The book trades at the 2024-04-01 open, paying 2 bps on
turned-over notional, then drifts until the September 2024 anchor. Annual
turnover ≈ 0.4× (per validation).

## 11. Reference results (for validation, not for fitting)

Nov 11, 2026 full-library run (`data/final_summary_report.csv`) and
single-strategy trial after the Nov 14 #100 fill-aware-X fix — runner
path now reproduces the honest next-open equity_net exactly (verified
to machine precision):

- `econmoat`: **12.26% CAGR / 0.79 Sharpe / −25.29% MaxDD**
  (2021-04-01 → 2026-10-09). Before the fix the runner reported
  12.38% / 0.79 / −24.98% (it credited the new position with the
  overnight gap and missed the compounding split).

Strategy-specific validation (Oct 13, 2026,
`data/econmoat_validation_20261013.csv`, price-only, next-open): 12.55% /
0.84 / −25.29% over the same window; live-EMOT window (2024-07-01 →):
13.28% / 0.98 / −15.69% vs EMOT's published 13.21% annualized NAV
(6/26/24 → 12/31/25, total-return, net of 0.60% fee) — directional only,
given the price-only panel (§7).

## 12. Known deviations from the paper / write-up

1. **RBRG market-share → market-cap share within sector** — the largest
   structural deviation (proprietary Syntax scores unreplicable).
   Mega-caps score higher on the proxy than on true product-market share.
2. **5-year statistics on 60 monthly PIT TTM observations**, not 5 annual
   fiscal observations (overlapping TTM windows understate true
   year-to-year margin volatility).
3. **ROIC** uses latest-quarter debt+equity levels; the index uses average
   total debt and equity.
4. **Reference timing:** anchors on March/September month-end closes with
   next-open execution; S&P's reference dates are the last business days
   of February/August — the implementation lags ~one month by
   construction.
5. **Sector map is a current snapshot** applied backward (Real Estate /
   Financials split of 2016 not honored historically).
6. **2 bps half-turnover cost** modeled; the index is gross of costs.
7. **Price-only panel** (no dividends), §7.
8. Same-issuer conditions and corporate-action handling not modeled.

## 13. Pseudocode

```
INPUT: monthly PIT TTM fundamentals (rev, gp, ni, debt, equity, shares),
       daily OHLCV panel, sector map, PIT membership
months = fundamentals index (from 2016-01-31)
closes_m = month-end closes
gm = gp_ttm/rev_ttm
mstab = roll60_std(gm);  roic5 = roll60_mean(ni_ttm/(debt+equity))
mcap = shares × closes_m;  mshare = mcap / sector-mcap-sum  (NaN if no sector)
anchors = March/September month-ends ≥ months[0] + 62 months
for each anchor T:
    members = ticker-sorted PIT S&P 500 members with full coverage, ex-REITs
    z-scores: zg=z(gm), zv=z(−mstab), zr=z(roic5), zm=z(mshare)  (ddof=1)
    score = mean(zg,zv,zr,zm); financials: mean(zr,zm)
    picks = top 50 by score (ties → alphabetical ticker)
    B_m[Tp, picks] = 1/50
equity, turnover = execute_next_open(closes, opens, B_m, gamma=0.002)
B_d = B_m ffill'd to daily; X_d = close pct_change + 1
return AlgoResult(X_d, B_d) with equity_net (costed), daily_turnover
```
