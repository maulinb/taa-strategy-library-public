# Implementation Spec — Acquirer's Multiple (Tobias Carlisle)

**File:** `strategy_acquirers_multiple.py` (class `AcquirersMultiple`)
**Source:** Tobias E. Carlisle (2014), *Deep Value* (Wiley); Carlisle
(2017), *The Acquirer's Multiple* (self-published).
**Replication status:** labeled reconstruction (book rules are prose; the
monthly cadence, exact EBIT proxy, and positive-earnings gate are OUR SPEC).
**Spec scope:** both registry modes (`acquirer_ebit`, `acquirer_ebitda`).

## 1. Modes

| Mode | `earn` panel | Earnings proxy | Label |
|---|---|---|---|
| `acquirer_ebit` | `ttm_opinc` | TTM operating income (EBIT proxy) | EV / TTM operating income, 30 cheapest |
| `acquirer_ebitda` | `ttm_ebitda` | TTM EBITDA | EV / TTM EBITDA, 30 cheapest |

Shared parameters (both modes): `top_n = 30`, `mcap_floor = $1e9`,
`gamma = 0.0002` (2 bps half-turnover, from `stock_pit.GAMMA`).
Registry tickers role: `{}` (empty — the picked set is dynamic).

## 2. Universe (exact tickers and roles)

**Dynamic PIT universe — no fixed tickers.** Membership is point-in-time via
`data/investable_universe.py::members_on("sp500", tstr)`, intersected with
price-panel and fundamentals-panel coverage
(`stock_pit.pit_members`). The price panel (`data/sp500_ohlcv.parquet`)
covers 672 of 1177 ever-members from 2015-01-02; the fundamentals panels
come from `stock_pit.build_panels(stock_pit.full_panel_specs())` (PIT
quarterly statements with `acceptedDate ≤ T`).

**SURVIVORSHIP CAVEAT (disclosed):** delisted ever-members are mostly
missing from FMP history, so the backtest cannot trade the full historical
roster. Measured impact on the sibling stock-picker family: −10.5pp CAGR.
**Reported CAGRs are UPPER BOUNDS.**

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes + opens from `data/sp500_ohlcv.parquet`
  (self-loaded via `stock_pit.load_ohlcv()`; the runner's panel is ignored).
- **Fundamentals:** PIT panels built by `stock_pit.build_panels`:
  `ttm_opinc` / `ttm_ebitda` (TTM sums needing 4 consecutive valid quarters;
  availability = max `acceptedDate` over the 4 input quarters),
  `lvl_debt` (totalDebt), `lvl_cash` (cashAndCashEquivalents),
  `lvl_shares` (weightedAverageShsOutDil). All PIT — only statement rows
  with `acceptedDate ≤ T` enter the panel at T.
- **Signal calendar:** monthly. `months = trading_calendar.last_trading_days(closes.index)` =
  actual last trading days of each month from 2015-01-31 onward. (FIX 2026-11-14, #18:
  was `stock_pit.monthly_index()` — calendar month-end labels, despite the spec's prior
  'last trading days' claim.)
- **Self-loaded panels:** the strategy loads its own price and
  PIT-fundamentals data inside `run()`; it does not consume the runner's
  price panel.

## 4. Signal computation (per month-end T)

**Step 1 — PIT enterprise value and market cap:**

mcap(T) = lvl_shares(T) × close(T)  (PIT shares × month-end close — no lookahead)

EV(T) = mcap(T) + lvl_debt(T) − lvl_cash(T)

all components PIT levels at T.

**Step 2 — candidate gates** (applied BEFORE ranking; our spec).
For each PIT member with price + fundamentals coverage:

- `earn = ttm_opinc(T)` (`acquirer_ebit`) or `ttm_ebitda(T)`
  (`acquirer_ebitda`) — must be **> 0** (positive-earnings gate; negative
  multiples would otherwise rank "cheapest")
- `EV(T) > 0`
- `mcap(T) ≥ $1,000,000,000` (Carlisle's published $1B floor)

All three must hold (and all inputs non-NaN).

**Step 3 — ranking and selection:**

multiple_i = EV_i(T) / earn_i(T)

Rank ascending (cheapest first); take the top 30 (`multiple.head(30)`).
Equal weight: `w_i = 1/30` (if fewer than 30 candidates, `1/len(picks)` —
in practice the S&P 500 cross-section always fills 30).

## 5. Portfolio construction (per month-end T)

30 cheapest names, equal-weight (`1/30` each), monthly rebalance. No cash
sleeve — the full 100% is always in the 30 picks (a month with zero
candidates would emit a zero row; in practice this never occurs).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Multiple ties | File docstring claims "ties broken by lower EV first (deterministic)", but the code ranks by `multiple.sort_values()` on the multiple alone with no secondary key — **flagged as a code/doc ambiguity** (exact float ties are rare; behavior on ties is not pinned by the code) |
| Fewer than 30 candidates | `w = 1/len(picks)` on however many qualify |
| Zero candidates | Zero-weight row (never observed) |
| NaN inputs | Excluded by the gate (`notna` required) |

## 7. Gates/filters

- Positive TTM operating-earnings gate (`earn > 0`), `EV > 0`, `$1B`
  market-cap floor — all applied before ranking (§4 Step 2).
- No momentum, volatility, or market-regime filter.

## 8. Warmup, validity, and start of track record

- **Warmup:** TTM earnings need 4 consecutive valid quarters; the monthly
  index starts 2015-01-31. The honest execution engine
  (`stock_pit.execute_next_open`) trims the leading pre-signal period
  (no non-zero allocation yet).
- **Track record start:** first traded day after the first month-end with
  a non-empty 30-stock cohort — **2015-02-02** in the reference run.
  ⚠️ **Discrepancy flagged:** the file docstring claims "backtest starts
  Feb 2016 (price panel starts 2015-01-02; TTM needs 4 quarters)", but
  `data/final_summary_report.csv` (Oct 17, 2026 run) starts **2015-02-02**.
  The docstring's Feb-2016 claim appears stale — needs review.
- **Panel contract (Oct 18, 2026): EXEMPT — PIT-managed universe.**
  `PIT_MANAGED_UNIVERSE = True`: the strategy self-loads its price and
  PIT-fundamentals panels via `stock_pit` and manages its own point-in-time
  membership. The default `prepare_panel` honors this exception and returns
  the runner's panel untrimmed (the strategy ignores the runner's panel
  entirely). No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The 30-stock cohort is re-selected at
  each month-end.
- **Execution — honest next-open** (`stock_pit.execute_next_open`,
  `gamma = 0.0002`): signal at month-end T; the OLD portfolio earns
  close_T → open_{T+1}; the trade executes at the **open** of the first
  trading day after T, paying `gamma × half-turnover`; the NEW portfolio
  earns open → close each day. Signed (dollar-neutral) weights are
  supported with per-leg renormalization; cash earns zero, no short
  rebate (documented assumption in `stock_pit`).
- **Costs:** 2 bps half-turnover on every rebalance.

## 10. Worked example

Month-end T = 2021-12-31. Among ~480 PIT members with coverage, 350 pass
the gates (positive TTM opinc, EV > 0, mcap ≥ $1B). Cheapest multiple:
EV/EBIT = 4.2 (an energy name); 30th-cheapest = 8.9. Each of the 30 gets
`1/30 ≈ 3.333%`, bought at the open of 2022-01-03 (first trading day after
T), paying 2 bps on the entry turnover. Held through January; re-selected
at 2022-01-31.

## 11. Reference results (for validation, not for fitting)

From the **Nov 14, 2026 runner trial** (frozen Nov 10 snapshot, post-fix #18;
`data/final_summary_report.strategy_acquirers_multiple.csv`):

- `acquirer_ebit`: **8.57% CAGR / 0.35 Sharpe / −52.67% MaxDD**
  (2015-02-02 → 2026-10-09).
- `acquirer_ebitda`: **8.96% CAGR / 0.36 Sharpe / −55.66% MaxDD**
  (2015-02-02 → 2026-10-09).

Pre-fix (Oct 17, 2026 full-library run): 8.44% / 0.35 / −52.80% (EBIT) and 8.74% / 0.35 /
−56.33% (EBITDA).

**History:** the file docstring's Oct-11 validation (PIT S&P 500,
monthly, next-open, 2 bps) reported 8.40% / 0.46 / −52.38% (EBIT) and
8.56% / 0.46 / −55.83% (EBITDA) — consistent with the above. Published
targets: 17.9% CAGR since 1973 (30 lowest EV/EBIT, mcap ≥ $1B, finbox
summary of Carlisle's paper); gap is window-driven (2016–2026 large-cap
growth decade) plus large-cap-only universe and monthly (vs annual)
rebalance.

## 12. Known deviations from the books

1. **EBIT proxied by TTM operatingIncome** (FMP quarterly file has no EBIT
   field; operatingIncome is the closest operating-earnings line).
2. **Monthly rebalance** vs the book's annual rebalance (uniform engine
   with the single-stock family; raises turnover).
3. **Positive-earnings gate made explicit** (the book's published 30-stock
   backtest implicitly screens on operating businesses).
4. **Universe:** PIT S&P 500 (~500 large caps) vs the book's broader US
   universe with a $1B floor.
5. **Execution:** next-open with 2 bps costs (the book's published numbers
   are gross).

## 13. Pseudocode

```
INPUT: self-loaded closes/opens (sp500_ohlcv.parquet); PIT panels via stock_pit.build_panels
months = actual last trading day of each month, from 2015-01-31
for each month-end T in months:
    members = PIT S&P 500 members on T ∩ price cols ∩ fundamentals cols
    mcap = lvl_shares[T] * close[T]            # PIT shares × month-end close
    ev   = mcap + lvl_debt[T] - lvl_cash[T]    # all PIT levels
    e    = ttm_opinc[T]  (ebit mode)  or  ttm_ebitda[T]  (ebitda mode)
    ok   = e.notna() & ev.notna() & mcap.notna() & (e > 0) & (ev > 0) & (mcap >= 1e9)
    cand = members where ok
    multiple = (ev[cand] / e[cand]).sort_values()   # ascending; tie order NOT pinned (§6)
    picks = multiple.head(30)
    B_m[T, picks] = 1.0 / len(picks)
# Honest next-open execution (stock_pit.execute_next_open):
#   signal at T; old portfolio earns close_T -> open_{T+1};
#   trade at open_{T+1} paying 0.0002 × half-turnover; new portfolio earns open->close
# trim leading pre-signal period; equity starts at first traded day (2015-02-02)
```
