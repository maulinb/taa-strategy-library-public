# Implementation Spec — Piotroski F-Score + Momentum, Point-in-Time Edition

**File:** `strategy_stockpick_pit.py` (class `StockPickPIT`, extends
`strategy_stockpick.StockPick`)
**Source:** Piotroski (2000, JAR); Chan, Jegadeesh & Lakonishok (1996, JF);
Asness, Moskowitz & Pedersen (2013, JF) — same academic basis as
`strategy_stockpick.py`. Membership: FMP historical constituent endpoints via
`data/build_index_membership.py`.
**Replication status:** verified replication — fixes the A1 survivorship bias
of `strategy_stockpick.py` via point-in-time index membership.
**Spec scope:** all 36 modes in `STOCKPICK_PIT_MODE_REGISTRY` (also aliased as
`MODE_REGISTRY` for runner discovery). The strategy reuses the base class's
F-score and momentum machinery; only universe construction differs.

## 1. Modes (36 = 9 variants x 2 universe modes x 2 indexes)

`_build_registry()` generates modes as `{variant}_{universe}{suffix}`:

| Suffix component | Values |
|---|---|
| variant (9) | momentum_only, piotroski_momentum, piotroski_momentum_q, piotroski_momentum_m, piotroski_only, pm_3m_q, pm_6m_q, pm_3m_m, pm_6m_m (same params as the base registry: mom_lookback in {12,3,6}, rebalance in {annual,quarterly,monthly}, quality flag, no_momentum flag) |
| universe (2) | `current` — today's index roster; `ever` — point-in-time members on the rebalance date |
| index (2) | (no suffix) = S&P 500 (`data/membership/sp500.csv`); `_nq` = Nasdaq-100 (`data/membership/nasdaq100.csv`) |

Example full mode names: `piotroski_momentum_ever`,
`piotroski_momentum_q_current_nq`, `momentum_only_ever_nq`. Each entry carries
`universe_mode` and `index` in addition to the base variant params. Note the
docstring's own table lists the mode names slightly inconsistently (e.g. it
writes `pm_3m_q_current` but the generator always appends the index suffix
pattern `{variant}_{universe}{suffix}` — follow the GENERATOR for exact
names).

## 2. Universe and roles

No static tickers (`required_tickers()` inherits ["SPY"] as the benign
runner gate; `PIT_MANAGED_UNIVERSE` semantics inherited). Candidate universe
at rebalance date R (`_universe_at(R)`):

- `universe_mode = "current"`: `members_on(index, today)` — today's roster
  (equivalent to the original strategy's universe; A/B comparison leg).
- `universe_mode = "ever"`: `members_on(index, R)` — the stocks that were
  index members ON the rebalance date R (canonical via
  `data.investable_universe.members_on`; the local `load_membership` /
  `members_at` wrappers are deprecated pass-throughs kept for compatibility).

**Forced liquidation (B1, labeled rule):** at each rebalance, any holding not
in the current PIT universe is sold at the next rebalance even if it still
ranks well. Forced liquidations are logged in `self._forced_liquidations`
(`forced_liquidation_report()`).

Ticker changes (FB -> META) are treated as continuous membership (B4 —
per docstring; no explicit code path, verify in membership data); added
between rebalances, a stock is eligible at the NEXT rebalance, not immediately
(B3); removed+delisted (no price) holdings use the last available price for
the sale (B2); acquired holdings liquidate at the last price before delisting
(proxy for acquisition price; B5).

## 3. Data inputs and point-in-time timing

- **Prices:** combined panel — `data/sp500_prices.parquet` (current members,
  full history) layered with `data/sp500_pit_prices.parquet` (historical
  members, 2021 -> 2026), main taking precedence on overlap
  (`load_pit_price_panel`). `DATA_SOURCES["parquet"]`.
- **Fundamentals:** `DATA_SOURCES["csv"]` lists
  `fundamentals_pit_annual.csv` / `fundamentals_pit_quarterly.csv` — **BUT
  the code does not use them** (see Section 8 FLAG): the inherited
  `_f_universe` calls `strategy_stockpick.compute_annual_fscores()` /
  `compute_ttm_fscores()`, which read the NON-PIT caches
  (`fundamentals_cache.csv` / `fundamentals_quarterly.csv`).
- **Membership:** `data/membership/sp500.csv` (FMP-derived, 1996 -> 2026,
  1,177 S&P 500 ever-members) and `data/membership/nasdaq100.csv`.

**DATA COVERAGE (honest, B6):** FMP has prices for 372/712 (52.2%) of
historical tickers but ONLY from ~2021 onwards. Pre-2021, `*_ever` modes
effectively converge to current members — the bias correction is partial but
directional. The docstring labels the remaining upward bias (pre-2021 the
effective universe converges to current members; ~60% of historical tickers
have pre-2021 prices per the SOURCE block).

## 4. Signal and selection logic (differs from base only in universe)

Inherits everything from `StockPick`: same F-score machinery (9 signals,
F >= 7, see strategy_stockpick spec Section 4), same momentum definition
(`mom(T) = p(T-1m)/p(T-n) - 1`), same equal-weight top-20 selection, same
rebalance calendars (May annual; Feb/May/Aug/Nov quarterly; monthly with
quarterly F refresh), same `TOP_N = 20`, `F_MIN = 7` (imported from the base
module).

Per-rebalance flow (`_compute_monthly_weights`, PIT edition):
1. `pit_universe = self._universe_at(R)`.
2. Forced liquidation of prior picks not in `pit_universe`.
3. F-universe (inherited `_f_universe`) intersected with `pit_universe`.
4. Momentum row restricted to `pit_universe`.
5. Same pick rules as base (F >= 7 + momentum rank / F-rank with P/B
   tie-break / momentum only); top 20 equal weight; hold previous picks on
   empty selection; forward-fill across months.
6. **FLAG on prices:** `_compute_monthly_weights` ignores its `px_daily`
   argument and re-loads `load_pit_price_panel()` internally (same for
   `run()` — the runner's frame is ignored).

## 5. Rebalance schedule and execution timing

Identical to the base class: annual/quarterly/monthly rebalances at the last
trading day of the rebalance month; Convention A — monthly weights at
month-end T are the decision at T, the runner's `B.shift(1)` applies the
one-day execution lag; held intra-month via forward-fill. No transaction
costs; turnover via inherited `turnover_annualized()`.

## 6. Warmup and panel contract

Inherits `compute_valid_start_date` from `StockPick` (first rebalance date,
mom_lookback+1 month-ends, +3 months past first TTM quarter-end for
quarterly/monthly modes). Note the class does NOT call
`sp.StockPick.__init__` — it calls `Algo.__init__` directly (no base default
min_history_months is applied either way).

**Panel contract:** the strategy does NOT override `Algo.prepare_panel` and
effectively IGNORES the runner's panel: `run()` loads `load_pit_price_panel()`
and calls the inherited `run_daily_direct(panel)`. The runner's default
pre-trim is therefore moot (the contract question does not apply — the
strategy self-loads). Inherited `PIT_MANAGED_UNIVERSE = True`.

## 7. Reference results (for validation, not for fitting) — re-run pending

From the docstring:

- momentum-only (`momentum_only_ever`): 13.74% CAGR vs 24.26% biased —
  A1 bias measured at -10.5pp.
- Piotroski+momentum (`piotroski_momentum_ever`): 12.72% vs 18.03% biased —
  bias measured at -5.3pp.

**FIX Oct 13 2026 (docstring):** `main()`/`_run_mode` now use the runner's
B.shift(1) (T+1 execution); the numbers above were computed with same-day
execution (`res.equity`) and are inflated — re-run pending. Do not quote
these figures as current.

## 8. Known deviations / ambiguities

1. **FLAG — PIT fundamentals declared but not used (code vs docstring):**
   the file defines `PIT_FUND_ANN` / `PIT_FUND_QTR`
   (`data/fundamentals_pit_annual.csv`, `data/fundamentals_pit_quarterly.csv`)
   and `DATA_SOURCES` lists those CSVs, but NOTHING reads them. The PIT
   edition inherits `_f_universe` from `strategy_stockpick.StockPick`, which
   calls `sp.compute_annual_fscores()` / `sp.compute_ttm_fscores()` — those
   read the NON-PIT `fundamentals_cache.csv` / `fundamentals_quarterly.csv`
   and cache to `data/annual_fscores.parquet` / `data/ttm_fscores.parquet`.
   Per the conflict rule, follow the CODE: the PIT edition's F-scores come
   from the SAME (non-PIT) fundamentals as the base strategy; only the
   MEMBERSHIP and PRICE panels are PIT. This is either an incomplete
   migration or an intentional choice — the docstring is silent on it.
2. **FLAG — mode-name table vs generator:** the docstring's "MODES" list
   writes e.g. `piotroski_momentum_current`, which matches the generator's
   `{variant}_{universe}{suffix}` pattern with empty suffix for S&P 500.
   Consistent — but quote generator output, not the prose table, when in
   doubt.
3. B1–B7 assumptions as listed in Section 2 (forced liquidation, B2 last-price
   sale, B3 next-rebalance eligibility, B4 ticker-change continuity, B5
   acquisition proxy, B6 2021 -> 2026 PIT-price window, B7 same F/momentum
   logic).
4. `load_membership` is DEPRECATED (delegates to
   `data.investable_universe.members_on`); the membership_df argument of
   `members_at` is ignored.

## 9. Pseudocode

```
INPUT: self-loaded PIT panel (sp500_prices.parquet + sp500_pit_prices.parquet);
       NON-PIT annual/quarterly F-score machinery (inherited); membership CSVs
for each rebalance date R:
    pit = members_on(index, R) if universe_mode == "ever" else members_on(index, today)
    prev_picks = [t for t in prev_picks if t in pit]     # forced liquidation (B1)
    funiv = {tickers with (non-PIT) F >= 7 usable at R} intersect pit
    mom_row = momentum at R, restricted to pit
    picks = top-20 per variant rule (same as base strategy)
    if not picks: picks = prev_picks
    emit 1/len(picks) per pick for month R
# daily: forward-fill monthly weights; month-end T weights held from T+1
```
