# Implementation Spec — LMMS: Lazy Man's Momentum Strategy (Estrada 2025)

**File:** `strategy_lmms.py` (class `LazyMomentum`)
**Source:** Javier Estrada, "The Lazy Man's Momentum Strategy," Oct 2025
(working paper; Financial Economics Letters 2026, 5(1)).
URL: https://blog.iese.edu/jestrada/files/2026/02/LMMS.pdf
**Replication status:** verified — rules and numbers read directly from the
paper (per the file's SOURCE block).
**Spec scope:** all three modes in `LMMS_MODE_REGISTRY`.

## 1. Modes

| Mode | Rebalance | Direction | Description |
|---|---|---|---|
| `lmms_longonly` | End of June + end of December | Long-only | Equal-weighted top half of countries by 6m return ("Winners"), held 6 months |
| `lmms_longshort` | End of June + end of December | Long/short | Long Winners / short Losers (bottom half), dollar-neutral |
| `lmms_lazier` | End of June only | Long-only | Annual rebalance, held 12 months (paper: strictly worse than semi-annual) |

`rebalance_months = (6, 12)` for longonly/longshort; `(6,)` for lazier.

## 2. Universe (exact tickers and roles)

**Ticker roles (identical in all three registry entries):**
- `universe`: `LMMS_UNIVERSE` — 22 single-country iShares ETFs:
  `EWA, EWO, EWK, EWC, EDEN, EFNL, EWQ, EWG, EWH, EIRL, EIS, EWI, EWJ, EWN,
  ENZL, ENOR, EWS, EWP, EWD, EWL, EWU, SPY` (USA via SPY — the paper uses
  IVV; Portugal has no ETF and is excluded, per the paper's Exhibit A2).
- `benchmark`: `EFA` (role declared; used for benchmark comparison, not traded)

**Point-in-time entry:** countries enter the sample when their ETF data
starts (PIT). At each rebalance a country is eligible iff it has **≥ 7
monthly observations** and a valid 6-month return. If fewer than
`MIN_COUNTRIES = 4` countries are eligible, the portfolio sits in cash
(the paper never hit this; it always had ≥ 17). Cash earns **0%**.

`required_tickers()` returns the universe list. Class warmup parameter:
`min_history_days = 200`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 22 country ETFs. Zeros are
  treated as NaN and forward-filled (`replace(0, np.nan).ffill()`).
- **Month-end closes:** last TRADING day of each month
  (`groupby(to_period("M")).tail(1)` — not `resample("ME").last()`, which
  drops months ending on weekends/holidays).
- **Formation return:** `rets6(T) = C(T)/C(T−6m) − 1` on month-end closes —
  exactly 6 calendar months, matching the paper. Omitting the most recent
  month does NOT help here (paper Exhibit 2, Panel B) — and is not done.

## 4. Signal computation (per rebalance date T = end-June / end-December)

1. Eligible = countries with ≥ 7 monthly closes at T and non-NaN `rets6(T)`.
2. If `len(eligible) < 4`: skip the rebalance (stay in cash); continue.
3. Rank eligible by `rets6(T)` descending. `n_win = len(ranked) // 2`
   (integer division — top half); `winners = ranked[:n_win]`,
   `losers = ranked[n_win:]`.
4. **Fixed-share bookkeeping (buy-and-hold drift between rebalances):**
   - Long book: reinvest the book's current value equally across the new
     winners: `shares[c] = (book_value / n_win) / P_c(T)`. (If the book
     value is non-finite or ≤ 0 — e.g. the first formation — start from 1.0.)
   - Long-short: the short book is a separate book over the losers,
     `shares[c] = −(short_book_value / n_losers) / P_c(T)`; the LS return is
     the zero-cost winners-minus-losers series (the paper's WML). Each side
     compounds its own P&L.
5. Shares are carried forward (`sh.loc[T:] = ...`) until the next rebalance —
   weights drift buy-and-hold; there is no monthly re-weighting to target.

## 5. Position sizing

- Long-only: dollar weights = `shares × prices / book_value` — equal dollar
  at each rebalance, then drifting. Fully invested from the first formation.
- Long-short: long book weights + short book weights, each normalized by its
  own book value (dollar-neutral at each rebalance).
- No weight is ever emitted before the first valid formation date
  (`w.loc[first_form:]`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Formation-return ties | `sorted(..., reverse=True)` — Python stable sort on the eligible list (universe order) |
| Odd country count | Integer division: `n_win = n // 2`; losers get the extra name |
| < 4 eligible countries | Sit in cash (0% return) |
| First formation / invalid book value | Book (re)starts at 1.0 |

## 7. Warmup, validity, and start of track record

- The strategy runs on the panel it receives (`run(price_df)`); the track
  record starts at the **first formation date with ≥ 4 eligible countries**
  (weights are trimmed to `first_form:`; raises `ValueError` if no valid
  formation exists).
- Eligibility (≥ 7 monthly observations) means the first formation needs
  ~7 months of history for at least 4 ETFs.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — the runner's default contract applies (trim to the
  common valid period). The warmup is self-contained: formation dates,
  eligibility counts, and the fixed-share books are all computed on the
  received panel. The first formation's book starts at 1.0 regardless of
  panel start, and every rebalance re-books from the current book value —
  so trimming leading history does not change any emitted weight
  (verified by construction). The track-record start moves with the trim
  date only insofar as the first formation date does.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** semi-annual (end of June / end of December) for
  longonly/longshort; annual (end of June) for lazier. The "lazy" core of
  the paper — Vanguard-cited as a reasonable cost/risk balance.
- **Signal → execution:** the rebalance is booked at the month-end close
  (`sh_long.loc[t:] = ...`); the runner applies its standard
  `w.shift(1)` one-day execution lag against gross returns
  (`port = (w.shift(1) × (X − 1)).sum()`). Weights are decided at close T
  and earn returns from the next trading day.
- **Between rebalances:** fixed-share buy-and-hold drift (weights evolve
  with prices; no trading).

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees
(the paper's whole point is that semi-annual rebalancing makes costs
trivial).

## 10. Worked example

End-June rebalance, 20 eligible countries. 6m returns rank: top 10 =
winners (say EWJ, EWO, EWC, EWA, EWG, EWH, EWL, EWN, EWP, EWS), bottom 10 =
losers. Long-only: $1.00 book → 0.10/price shares in each winner; held
( drifting ) until end-December. Long-short: long book $1.00 across the 10
winners, short book $1.00 across the 10 losers; month return = winners'
return − losers' return. Lazier: same ranking, but the June book is held
for 12 months (no December rebalance).

## 11. Reference results (for validation, not for fitting)

Paper (MSCI country total-return indexes, Jun/1970 → Dec/2024, 17→23
countries): Winners AGM 13.09%, ASD 16.88%, terminal wealth $81,600 per
$100 vs World 10.34% / 14.80% / $21,320; WML long-short AGM 3.46%, ASD
8.99%, AM 0.32%/mo; Lazier AGM 12.28%, ASD 17.37%.

Our ETF replication (1996-12 → 2026-10, 22 country ETFs), from the file's
SOURCE block:

- `lmms_longonly`: **8.47% CAGR / 0.51 Sharpe / −63.69% MaxDD**
- `lmms_longshort`: **1.32% CAGR / 0.20 Sharpe / −34.39% MaxDD**
- `lmms_lazier`: **7.34% CAGR / 0.45 Sharpe / −62.46% MaxDD**
- Common window 2001-08 → 2026-10 vs EFA: 7.94% / 0.48 vs 6.38% / 0.40 —
  beats the World benchmark by +1.56pp with lower vol, same direction as
  the paper's +2.75pp; lazier < LMMS matches the paper's ranking.
  Window/universe-proxy gaps are expected (MSCI indexes from 1969 vs
  liquid ETFs from ~1996; no Portugal).

**Re-run before quoting:** these figures are as reported in the file's
docstring (build validation); they have not been regenerated on the Oct 18
panel-contract path — §7 argues the strategy is unaffected (self-contained
books), but verify.

## 12. Known deviations from the source

1. **ETF proxies** (1996→2026, 22 countries) vs MSCI country total-return
   indexes (Dec/1969→Dec/2024, 17→23 countries).
2. **USA = SPY** (paper uses IVV) — economically identical exposure.
3. **Portugal excluded** (no ETF) — per the paper's own Exhibit A2 note.
4. **Cash earns 0%** (paper never needed the fallback).
5. **No 1-month formation skip** — per the paper's Exhibit 2, Panel B
   (omitting the most recent month does not help here).

## 13. Pseudocode

```
INPUT: daily adjusted closes P for the 22 country ETFs
P = P.replace(0, NaN).ffill()
M = trading-day month-ends; rets6(T) = C(T)/C(T-6m) - 1
form_dates = {T in M: T.month in (6, 12)}  (lazier: month == 6)
sh_long = 0; sh_short = 0; first_form = None
for T in form_dates:
    elig = {c: ≥7 monthly closes at T and rets6(T) valid}
    if len(elig) < 4: continue                      # sit in cash
    first_form ??= T
    ranked = sort elig by rets6 desc; n_win = len//2
    winners = ranked[:n_win]; losers = ranked[n_win:]
    book = max(current long-book value at T, 1.0 if invalid)
    sh_long = (book/n_win)/P_c(T) shares for c in winners, 0 else   # from T on
    if long_short:
        sbook = max(current short-book value at T, 1.0 if invalid)
        sh_short = -(sbook/n_losers)/P_c(T) shares for c in losers
w = (sh_long·P)/long-book-value (+ short-book leg if LS), from first_form on
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) - 1)
```
