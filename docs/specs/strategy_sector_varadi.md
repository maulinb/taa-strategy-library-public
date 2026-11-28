# Implementation Spec — Growth and Inflation Sector Timing (Varadi 2025)

**File:** `strategy_sector_varadi.py` (class `VaradiGrowthInflation`)
**Source:** David Varadi (2025), "Growth and Inflation Sector Timing" via
AllocateSmartly —
https://allocatesmartly.com/david-varadis-growth-and-inflation-sector-timing-a-wildcard-strategy/
(verified live)
**Replication status:** labeled implementation. Fixed baskets
VALIDATED against the AllocateSmartly article (live page + PDF mirror);
the inflation rising/falling trigger (ratio vs 60-day MA) is ours —
Varadi's exact trigger is undisclosed (see §11.1).
**Spec scope:** the single mode `varadi_growth_inflation`. `main()` is a
validation/plot harness (out of scope).

## 1. Modes

| Mode | Rule |
|---|---|
| `varadi_growth_inflation` | Daily 2×2 regime: SPY 200-day trend × sector-implied expected inflation; one sector (or staples+bonds) held per quadrant |

Per-mode parameters (`MODE_REGISTRY["varadi_growth_inflation"]`): only the
`tickers` dict (see §2) plus `label`. Key constants: `PERF_LB = 252`
(basket rebasing window), `RATIO_MA = 60` (inflation-trigger MA),
`TREND_LB = 200` (SPY trend window), `COST_BPS = 0.0002`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Used for |
|---|---|---|
| materials | XLB | inflation-beta+ basket |
| comm | XLC | declared; **unused by the signal logic** (flag, §11) |
| energy | XLE | inflation-beta+ basket; held in up/rising quadrant |
| financials | XLF | inflation-beta+ basket |
| industrials | XLI | inflation-beta+ basket |
| tech | XLK | held in up/falling quadrant |
| staples | XLP | inflation-beta− basket; 50% in down/falling quadrant |
| utilities | XLU | inflation-beta− basket; held in down/rising quadrant |
| healthcare | XLV | inflation-beta− basket |
| discretionary | XLY | declared; **unused by the signal logic** (flag, §11) |
| realestate | XLRE | declared; **unused by the signal logic** (flag, §11) |
| bond | IEF | 50% in down/falling quadrant (self-loaded via Yahoo; not in sector panel) |
| market | SPY | growth regime (self-loaded via Yahoo) |

Note: the module-level `SECTOR_ROLES` lists all 11 sector roles, but only
the basket members and the 4 held positions enter the signals.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (self-loaded; when a runner frame is supplied it is used as-is).
- **Broad prices:** SPY and IEF via Yahoo (`load_broad_prices`, start
  1990-01-01), cached in-process only, never written to disk. The held
  price frame is assembled per column: sector columns from the panel, IEF
  from the Yahoo download.
- **Prices:** total-return closes (`auto_adjust=True`) for SPY/IEF;
  sector panel per the shared cache convention.
- **Evaluation is DAILY** ("at the close of each trading day" per the
  article); signals use only closes through day t (no lookahead).

## 4. Signal computation (per trading day t)

**Growth regime:** SPY close vs its trailing 200-day SMA (min 200 obs).
`growth_up = SPY_t > SMA_200(t)` — "the current trend of the S&P 500" per
the article.

**Inflation regime (sector-implied expected inflation):** fixed baskets per
the AllocateSmartly article (source correction 2026-10-11 — baskets are
FIXED memberships, not re-ranked):
- inflation-beta+ = Energy, Industrials, Financials, Materials
  (XLE/XLI/XLF/XLB).
- inflation-beta− = Utilities, Health Care, Staples (XLU/XLV/XLP).

`ratio_t = mean(P_t/P_{t−252} over beta+ basket) / mean(P_t/P_{t−252} over
beta− basket)` — the relative 252-day performance of the inflation-sensitive
basket vs the insensitive basket, **rebased every day** (no fixed base
date, no lookahead).

`rising = ratio_t > MA_60(ratio)` (trailing 60-day MA, min 60 obs) —
**OUR implementation** of Varadi's "inflation expectation up/down"; his
exact trigger is undisclosed.

**2×2 → position:**

| | Inflation rising | Inflation falling |
|---|---|---|
| Growth up | 100% XLE | 100% XLK |
| Growth down | 100% XLU | 50% XLP + 50% IEF |

Valid only when `growth_up`, `rising`, and `ratio` are all non-NaN (days
before the warmup are dropped: `W = W[valid]`).

## 5. Portfolio construction

- Exactly one quadrant position per day (100% in one sector, or 50/50
  XLP+IEF); fully invested on all valid days.
- `compute_valid_start_date()` returns the first valid day.

## 6. Warmup and start of track record

- **Warmup ≈ 312 trading days:** 252 (basket rebasing) + 60 (ratio MA) for
  the inflation leg; 200 for the SPY trend. All inputs must be non-NaN.
- With the sector panel starting 1998-12-22, the first valid day is
  **1999-12-23** (measured).

## 7. Panel contract

- **Does NOT override `Algo.prepare_panel`.** `_prepare` uses the supplied
  panel when given, else self-loads the sector parquet; SPY/IEF are always
  self-loaded via Yahoo. The daily NaN-validity mask is the warmup
  mechanism; the code expects full history.

## 8. Rebalance schedule and execution timing

- **Daily evaluation.** `B_d[t]` = target weights decided at day t's close
  (Convention A); the runner's `B.shift(1)` applies the one-day execution
  lag (the file's own `port_rets_` uses `B_exec = B_d.shift(1)`).
  (Oct 13 2026 fix removed a double one-day shift.)

## 9. Costs

- `COST_BPS = 0.0002` (2 bps) on one-way turnover:
  `turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0`.
  The article assumed 0.1% per trade / 0.2% round trip — we keep the house
  2 bps; deviation documented.

## 10. Reference figures (validation, 2026-10-11; daily, 2bps)

- **1999-12-23 → 2026-10-09: 10.00% CAGR / 0.50 Sharpe / −50.62% MaxDD.**
- **23.9 regime changes/year** (measured). The article's geek note says the
  TRACKED version was modified with Varadi to reduce turnover (<6
  changes/yr) while "Varadi's original traded much more frequently".
  Turnover forensics (independent re-run): inflation leg flips 16.9/yr vs
  growth leg 6.6/yr — the ratio-vs-MA crossover is the flicker source;
  hysteresis (≤3% band) bottoms at 10.7/yr, longer ratio MAs (120/200d) at
  18.8/yr. NO turnover-reduction mechanism is hinted anywhere in the
  article — implementing one would be invention, not replication. Our
  ~24/yr follows the disclosed original and is faithful, not a failure.
- Survey headline (from 1991, net): wildcard — 24% EOM drawdown in 2025,
  +39% YTD at writing; no beat vs S&P 500 since 2008; corr to SPX 0.60.

## 11. Known deviations and ambiguity flags

1. The rising/falling trigger (ratio vs 60-day MA) is OUR implementation of
   "inflation expectation up/down" — Varadi's exact trigger is undisclosed.
2. Costs: house 2 bps vs the article's 0.1%-per-trade assumption
   (documented).
3. Our build follows the ORIGINAL daily-evaluation variant, not the
   undisclosed turnover-reduced tracked variant (documented; forensically
   the tracked variant cannot be replicated from the article).
4. **FLAG (unused roles):** the tickers dict declares `comm` (XLC),
   `discretionary` (XLY), and `realestate` (XLRE) roles, but the signal
   logic never reads them (baskets use only energy/industrials/financials/
   materials vs utilities/healthcare/staples; positions use XLE/XLK/XLU/
   XLP/IEF). They exist for role-completeness; a reimplementation must not
   invent uses for them.

## 12. Pseudocode

```
INPUT: daily closes for 11 XL* sectors; SPY and IEF daily (Yahoo)
growth_up(t) = SPY_t > SMA_200(SPY)(t)                    # min 200 obs
pos basket = {XLE, XLI, XLF, XLB}; neg basket = {XLU, XLV, XLP}   # FIXED
gross(t) = P_t / P_{t-252} per sector                     # rebased daily
ratio(t) = mean(gross over pos) / mean(gross over neg)
rising(t) = ratio(t) > MA_60(ratio)(t)                    # min 60 obs; OUR trigger
for each trading day t with all inputs valid:
    up & rising   -> 100% XLE
    up & falling  -> 100% XLK
    down & rising -> 100% XLU
    down & falling-> 50% XLP + 50% IEF
weights decided at close t, effective from t+1 (Convention A)
port(d) = sum_i w_i(d-1)*(P_i(d)/P_i(d-1)-1) - turnover(d)*0.0002
```
