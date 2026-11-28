# Implementation Spec — Jiang-Qi-Tang-Huang Fundamental Timing ("It Takes Two to Tango")

**File:** `strategy_tango_fundtiming.py` (class `TangoFundTiming`)
**Source:** Fuwei Jiang, Xinlin Qi, Guohao Tang & Nan Huang, "It Takes
Two to Tango: Fundamental Timing in Stock Market" (SSRN 3252887, first
draft Jun 2016, this draft Sep 2018) — paper sections 2.2–2.3, eq. 5–8.
**Replication status:** labeled reconstruction + adaptation. The
paper's rules are fully public and exact; the universe is adapted from
all Chinese A-shares to PIT S&P 500 (the paper also tests the strategy
on the U.S. market and finds it profitable there, so a U.S.
implementation is paper-sanctioned). The library's PIT TTM fundamentals
start in 2016, so the window is 2017–2026 vs the paper's 2001–2017.
**Spec scope:** all 4 registry modes (one per fundamental).

## 1. Modes

| Mode | Fundamental (definition in code) |
|---|---|
| `tango_bm` | BM = book/market = `equity / mcap` |
| `tango_ep` | EP = earnings/price = `ni_ttm / mcap` |
| `tango_gp` | GP = gross profitability = `gp_ttm / ta` (Novy-Marx) |
| `tango_roa` | ROA = `ni_ttm / ta` |

All four modes share identical formation and timing machinery; they
differ only in the sort metric. `MODE_REGISTRY = {k: TangoFundTiming
for k in FUND_MODES}`.

## 2. Universe (exact tickers and roles)

- **Traded representation:** synthetic legs `LONG_LEG`, `SHORT_LEG`,
  `BIL` (`LEG_COLS`). `X_d` carries synthetic daily return columns
  whose values already embed the MA timing (paper eq. 7–8); `B_d` is
  constant +1/−1 on the legs from the first formation onward.
- **Underlying stock universe:** PIT S&P 500 members
  (`members_on("sp500", date)`), intersected with tickers present in
  both the OHLCV panel and the fundamentals panel. Financials are NOT
  excluded (documented deviation — the paper excludes them; no sector
  map exists here).
- **`required_tickers()` returns `["SPY"]`** — a declaration-only
  stub for the runner's ticker gate; the strategy's real universe is
  the ~500 PIT S&P 500 names it loads itself.

## 3. Data inputs and point-in-time timing

- **Prices:** S&P 500 OHLCV panel self-loaded via `stock_pit` loaders
  (`sp.load_ohlcv()`), closes used for formation and decile legs.
- **Fundamentals:** `fundamentals_ttm_pit.parquet` via
  `data.ensure_cache`, columns `(metric, ticker)` pivoted to
  metric → DataFrame; metrics used: `equity, ni_ttm, gp_ttm, ta,
  shares`. Market cap = price × shares at the formation date.
- **Risk-free rate:** French `RF` daily from
  `french_rf_daily.parquet` (÷ 100); BIL column in `X_d` = `1 + rf`.
- **Formation timing (no lookahead):** at each end-June (year t+1),
  stocks are ranked on **fiscal-year fundamentals ending in calendar
  year t** — a ≥6-month lag, no lookahead.

## 4. Signal computation

### 4.1 Annual June formation (paper §2.2)

For each June month-end J ≥ 2017-06-30:

1. Candidate members: PIT S&P 500 members on J's date with OHLCV and
   all of `ni_ttm, gp_ttm, ta, shares` available; skip the year if
   <100 candidates.
2. Compute the mode's metric (BM/EP/GP/ROA per the §1 table).
3. Filters (paper): keep names with non-NaN metric, `mcap > 0`,
   `ta > 0`, `equity` non-NaN **and `equity > 0`** (paper: drop
   negative book). Skip the year if <100 survive.
4. Deciles via `pd.qcut` (10, `duplicates="drop"`). **Long leg =
   Decile 10 (high), Short leg = Decile 1 (low)** — paper's value
   direction. **Value-weighted** legs (paper's primary, Table 1):
   weights = mcap / Σmcap within each decile; the daily decile return
   renormalizes by the weights of names with non-NaN returns that day.

### 4.2 Daily MA(20) timing (paper §2.3, eq. 5–8)

- Decile index levels are **chained across holding years**
  (`(1+r).cumprod()` over the concatenated holding segments, holding
  year = July(year) → June(year+1)); documented deviation — the paper
  rebases each July, but chaining avoids a 20-day dead zone every July
  and the MA is identical after warmup.
- `MA_L = 20` days (paper's main spec; 10/50/100/200 are the paper's
  robustness checks, not built here).
- Timing signals at close t−1 applied to day t (paper eq. 6 already
  embeds this one-day shift):
  - Long sleeve (eq. 7): `sig_l = (level_l.shift(1) > ma_l.shift(1))`;
    timed long return = decile return if uptrend else `r_f`.
  - Short sleeve (eq. 8): `sig_s_down = (level_s.shift(1) <
    ma_s.shift(1))`; timed short return = decile return if the short
    leg is in a downtrend else `r_f`.
- The strategy return is `DIF_t = Long_MA,t − Short_MA,t` — a
  zero-cost timed spread. When a sleeve is flat it earns the risk-free
  rate, so DIF collapses gracefully (both-trending → full spread;
  one flat → single-leg carry; neither → 0).

## 5. Portfolio construction

- `X_d["LONG_LEG"] = 1 + timed_long`, `X_d["SHORT_LEG"] = 1 +
  timed_short`, `X_d["BIL"] = 1 + rf` (daily).
- `B_d` = +1.0 on `LONG_LEG`, −1.0 on `SHORT_LEG`, 0 on `BIL`, constant
  from the first formation date onward.
- **No execution shift is applied** (neither in the file nor by
  convention): the t−1 → t timing is already inside the leg series per
  eq. 6. `main()` computes returns as `(res.B * (res.X − 1)).sum()`
  with NO `B.shift(1)`.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Decile sort | Strict qcut deciles; long = top decile (high), short = bottom |
| Timing direction | Long sleeve in when `P > MA20`; short sleeve short when `P < MA20` (asymmetric by construction) |
| Flat sleeves | Earn the risk-free rate (eq. 7–8), not zero |
| Negative book | Excluded (`equity > 0`) per the paper |

## 7. Warmup, validity, and start of track record

- Fundamentals panel starts 2016; first formation June 2017; first
  holding segment starts 2017-07-03 (reference window:
  2017-07-03 → 2026-10-09).
- MA(20) needs 20 days of chained decile levels; the very first
  formation year therefore has a short timing warmup (the paper's
  July-rebase dead zone is avoided by chaining).
- No `min_history_months` is passed to `Algo` (constructor takes
  `**kwargs` only).
- If no formation produces legs, the run raises `RuntimeError("tango:
  no formation produced legs")`.

## 8. Rebalance schedule and execution timing

- **Formation:** annual, end of June; legs held July → June.
- **Timing:** daily MA(20) evaluation per leg (the sleeves toggle
  between the decile return and T-bills day to day).
- **Signal → execution:** the eq. 6 timing (signal at close t−1 →
  day t) is embedded in the leg return series; there is no separate
  execution lag.

## 9. Reference results (for validation, not for fitting)

Ours (PIT S&P 500, 2017-07-03 → 2026-10-09, value-weighted deciles;
timed spread CAGR/Sharpe/MaxDD vs untimed buy-and-hold spread):

| Mode | Timed | Untimed B&H spread |
|---|---|---|
| `tango_bm` | 0.45% / 0.02 / −42.70% | −8.84% / −0.39 / −66.71% |
| `tango_ep` | −2.61% / −0.12 / −53.68% | −12.91% / −0.59 / −74.30% |
| `tango_gp` | 6.07% / 0.27 / −43.81% | 2.57% / 0.12 / −53.64% |
| `tango_roa` | 6.80% / 0.32 / −45.79% | 4.61% / 0.26 / −42.80% |

Paper (China A-shares, 2001:07–2017:12, value-weighted, MA(20)): timed
spread ann. returns 34.33% (BM) / 41.07% (EP) / 37.61% (GP) /
38.72% (ROA); Sharpe 1.26–1.35; improvements over buy-and-hold
spreads +24.63% (BM) to +33.70% (EP), all sig. at 1%; FF5 alphas
34.66%–45.52%. The paper's U.S. test: "profitable... but annualized
returns are less than those in the Chinese market."

Honest verdict (docstring): the MECHANISM replicates — MA(20) timing
adds +2.2pp (ROA) to +10.3pp (EP) of CAGR and cuts MaxDD by 10–24pp on
all four spreads — but the LEVELS do not transfer: S&P 500 large-cap
value spreads were flat-to-negative 2017–2026 (growth's decade).

## 10. Known deviations from the paper

1. **Universe:** PIT S&P 500 (~500 large caps) vs all Chinese A-shares
   (paper-sanctioned: the paper also tests the U.S. market).
2. **Fundamentals:** library PIT TTM panel
   (`equity/eps_ttm/ni_ttm/gp_ttm/ta/shares`) with EP = ni_ttm/mcap.
3. **Financials not excluded** (no sector map; paper excludes them).
4. **Decile index chaining** across holding years vs the paper's July
   rebase (avoids a 20-day dead zone every July; MA identical after
   warmup).
5. **BIL for r_f**; signals computed at close t applied to t+1 (paper
   eq. 6 already embeds this one-day shift).
6. Window 2017–2026 vs paper's 2001–2017 (data availability).

## 11. Notes and ambiguity flags

1. **The `BIL` leg column is effectively dead:** `X_d` carries a BIL
   column (`1 + rf`) but `B_d` never allocates to it (constant
   +1/−1 on LONG_LEG/SHORT_LEG). A rebuild must reproduce this
   exactly — do not park any residual in BIL.
2. `required_tickers() → ["SPY"]` is declaration-only; the strategy
   never uses SPY prices. Do not interpret SPY as part of the traded
   universe.
3. The short-sleeve return series is the timed short-*decile* return
   (positive when junk falls); the −1 weight in `B_d` turns it into the
   spread short leg. Signs must be reproduced exactly as in §5.

## 12. Panel contract

**No `prepare_panel` override — and effectively moot.** `run(S)` calls
`run_daily_direct(None)`, which self-loads the S&P 500 OHLCV panel, the
fundamentals parquet, and the French RF series. The runner's panel is
ignored by design (the docstring: "the runner's S is an ETF panel with
no S&P members, so every June formation had <100 names"). The runner's
default trim therefore has no effect on this strategy.

## 13. Pseudocode

```
INPUT: SP500 OHLCV panel (closes), fundamentals_ttm_pit.parquet, french_rf_daily RF
for each June month-end J >= 2017-06-30:
    members = PIT SP500 members on J with OHLCV + fundamentals
    if < 100: skip year
    metric = {BM: equity/mcap, EP: ni_ttm/mcap, GP: gp_ttm/ta, ROA: ni_ttm/ta}
    keep = non-NaN metric & mcap>0 & ta>0 & equity>0 ; if < 100: skip year
    deciles = qcut(metric, 10); d10 = top decile, d1 = bottom decile
    value-weight each leg by mcap
for each holding year (July -> next June):
    daily value-weighted decile returns rl (d10), rs (d1)
chain levels: L_lvl = cumprod(1+rl), L_svl = cumprod(1+rs)
ma_l = rolling20(L_lvl); ma_s = rolling20(L_svl)
sig_l  = (L_lvl.shift(1) > ma_l.shift(1))       # eq. 6
sig_s  = (L_svl.shift(1) < ma_s.shift(1))
timed_long  = where(sig_l, rl, rf)              # eq. 7
timed_short = where(sig_s, rs, rf)              # eq. 8
X: LONG_LEG = 1+timed_long, SHORT_LEG = 1+timed_short, BIL = 1+rf
B: +1 LONG_LEG, -1 SHORT_LEG, 0 BIL (constant; NO shift)
portfolio return = (B * (X-1)).sum(axis=1)      # = DIF_t
```
