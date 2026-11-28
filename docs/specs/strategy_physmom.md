# Implementation Spec — Physical Momentum (Devulapally & Tripurana 2023)

**File:** `strategy_physmom.py` (class `PhysicalMomentum`)
**Source:** Naresh Kumar Devulapally & Tulasi Narendra Das Tripurana,
"Physical Momentum in the Indian Stock Market", arXiv:2302.13245 (Feb
2023). The ranking formulas are Choi (2014)'s definitions (Physica A
415:61–72), reused verbatim by the paper.
**Replication status:** labeled reconstruction. Paper universe NSE 500
→ our S&P 500 PIT; paper's 50 groups of 10 → deciles; turnover-rate
mass proxied (labeled).
**Spec scope:** the single registry mode `physmom`.

## 1. Modes

| Mode | Rule |
|---|---|
| `physmom` | Physical momentum p²(1/υ*) traditional (long winners / short losers), J=6-month lookback, K=2-month holding with overlapping tranches, decile sort on S&P 500 PIT membership, dollar-neutral |

Per-mode parameter table (from `PHYSMOM_MODE_REGISTRY`):

| Mode | `tickers` | `J` | `K` | `n_groups` |
|---|---|---|---|---|
| `physmom` | `{}` (none declared) | 6 | 2 | 10 |

## 2. Universe (exact tickers and roles)

No fixed tickers and no ticker roles: the universe is **dynamic** —
the point-in-time S&P 500 membership at each formation date
(`data.investable_universe.members_on("sp500", rdate)`), intersected
with the price panel's columns. `investable` is set to the sorted full
panel column list at compute time. Dollar-neutral: +0.5 long leg /
−0.5 short leg (paper convention, no borrow costs — same convention as
`strategy_pead.py`).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_prices.parquet` overlaid with
  `data/sp500_pit_prices.parquet` (adds removed members' histories),
  via `ensure_cache`. If a price panel is passed to
  `run_daily_direct`, it is used instead — but volume is always loaded
  from disk.
- **Volume:** `data/sp500_ohlcv.parquet["Volume"]` (monthly sums),
  reindexed to the price panel's tickers. The volume panel starts
  2015; pre-2015 months are NaN.
- **Membership:** `data.investable_universe.members_on("sp500", date)` —
  point-in-time, no survivorship bias by construction.
- **Signal calendar:** month-end (last trading day of each month).

## 4. Signal computation (per formation month-end rdate)

With log-price x(t) = log S(t), velocity v = monthly log return, and
financial mass m:

1. **Turnover proxy (labeled):** the paper's turnover rate
   υ = volume/shares-outstanding is not in our panel, so
   `υ* = monthly share volume / trailing-12m mean monthly volume`
   (self-normalized; preserves the "relative trading intensity"
   ordering). Mass `m = 1/υ*` (the paper's winning variant).
2. **Formation window:** the J=6 formation months **including** the
   rdate month (`months[pos−J+1:pos+1]`) — fixed 2026-10-13; an
   earlier build silently excluded the rdate month (an undocumented
   6-1-2). The paper's p² sums i=0..k−1 over v_{t−i}, i.e. includes the
   formation month. PIT-safe: the rdate month's log return is known at
   the month-end close.
3. **Score:** `p² = Σ(m·v) / Σ(m)` — the mass-weighted mean log return
   over the window (center-of-mass momentum). A ticker is scored only
   if all J velocities and masses are finite and all masses > 0.
4. **Sort:** among PIT members with valid scores, require at least
   `2 × n_groups = 20` names; `pd.qcut` into deciles
   (`duplicates="drop"`). Winners = top decile, losers = bottom
   decile. If fewer than 20 scored names, or qcut fails, or only one
   distinct group: the tranche is **empty** (no position that month).
5. **Tranche weights:** winners `+0.5/len(winners)` each, losers
   `−0.5/len(losers)` each (dollar-neutral per tranche).
6. **Overlapping tranches (Jegadeesh-Titman):** each month holds the K=2
   most recent formation dicts, averaged: `agg[t] += w/len(tranches)`.
   **Empty tranches count in the divisor** — a month with an empty
   formation dilutes the book to half weight. On the very first signal
   month there is only one tranche, so it carries full 0.5/−0.5.
7. **Convention A:** `B_d = B_m.reindex(px.index).ffill()` — no internal
   shift; the docstring states the runner's `B.shift(1)` provides the
   execution gap. `main()` mirrors with `res.B.shift(1)`.

## 5. Portfolio construction

- Dollar-neutral long/short equity book; no cash leg is modeled (gross
  exposure 1.0 when both tranches are live; net 0).
- Track record trimmed to the first month with non-zero gross weight.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Decile assignment | `pd.qcut(scores, 10)`; `duplicates="drop"` on ties |
| Minimum breadth | < 20 scored names → empty tranche (no trade) |
| Invalid mass/velocity | Ticker skipped (requires all-finite, mass > 0) |
| Non-members | PIT members only; `members_on("sp500", rdate)` |

## 7. Not applicable

No regime gate.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = 14`.
- Binding constraints in `_compute_monthly_weights`: the J-month
  formation needs `months[J+1]` (8th month-end), **and** the turnover
  proxy needs 12 valid volume months (`avg12.dropna(how="all").index.min()`).
  The volume panel starts 2015, so the first signal needs 12 valid
  volume months regardless of price history length (effectively no
  earlier than Dec 2015).
- Track record starts at the first month with non-zero gross weight.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. A new tranche is formed each
  month-end; each tranche is held K=2 months (overlapping).
- **Signal → execution:** formation at month-end close; effective next
  trading day via the runner's `B.shift(1)` (no internal shift).
- **Daily returns accounting:** `X_d` = daily gross returns on the
  price panel; `B_d` = monthly tranche weights ffill'd to daily.

## 10. Worked example

At month-end rdate, 420 PIT members have valid p² scores. Top decile
(42 names) each get +0.5/42 ≈ +1.19%; bottom decile (42 names) each get
−1.19%. This tranche is averaged with last month's tranche (K=2): each
name's book weight is the mean of its two tranche weights. Effective
next trading day.

## 11. Reference results (for validation, not for fitting)

Not recorded in docstring — re-run before quoting. (`main()` writes
`data/physmom_validation.csv` with per-mode CAGR/Sharpe/MaxDD, window,
and average names per leg-pair.)

The paper's figures (different universe — NSE 500, 2014–2021 — NOT a
replication target): best medium-horizon portfolio p²(1/υ)
traditional 6-2: monthly mean 4.32%, monthly std 5.31%, Sharpe 0.325,
max drawdown −16.94%, final wealth 4.35x vs Nifty 50. The paper
concludes all physical-momentum Sharpe ratios are < 1.

## 12. Known deviations from the source

1. **Universe:** NSE 500 → S&P 500 PIT via `data.investable_universe`
   (no survivorship bias by construction) — labeled.
2. **Groups:** paper's 50 groups of 10 → deciles (~50 names per leg on
   ~500 names), same granularity — labeled.
3. **Turnover proxy:** υ = volume/shares-outstanding unavailable; use
   υ* = monthly volume / trailing-12m mean (labeled proxy) — labeled.
4. **Cadence:** monthly rebalance at month-end with next-trading-day
   execution (library Convention A) — labeled.
5. Formation window includes the rdate month (paper-faithful 6-2;
   fixed 2026-10-13; DRAWDOWN ANATOMY re-measured accordingly).

## 13. Pseudocode

```
INPUT: sp500 price panel (+ PIT overlay), monthly Volume panel, PIT membership
px_m = month-end closes; vol_m = monthly volume sums (calendar month)
upsilon* = vol_m / rolling(12).mean(vol_m); mass = 1/upsilon*
lr = log(px_m / px_m.shift(1))                                  # velocity
first_valid = max(8th month-end, first month with 12 valid volume months)
for each month-end rdate >= first_valid:
    win = 6 formation months ending AT rdate (inclusive)
    for t in PIT members at rdate with all-finite v, m and m > 0:
        p2[t] = sum(m*v)/sum(m)
    if len(p2) >= 20:
        deciles = qcut(p2, 10, duplicates='drop')
        tranche = {winners: +0.5/n_w} ∪ {losers: -0.5/n_l}
    else: tranche = {}                                          # empty
    tranches = last 2 formation dicts (empties included)
    B[rdate, t] = mean of t's weights across tranches
trim to first month with gross weight > 0; ffill to daily
runner: rets = (B.shift(1) * (X-1)).sum(axis=1)                  # T+1
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel`, and it sets
`SELF_LOADING = True`: `run()` ignores the runner's panel entirely and
loads its own (`sp500_prices.parquet` + `sp500_pit_prices.parquet` +
volume from `sp500_ohlcv.parquet`). The panel contract is effectively
moot. (The docstring references an internal ticket "FX-DSJUNK-02" for
this — no action for builders.)

## 15. Notes for builders

- `DATA_SOURCES`: parquet `[sp500_ohlcv.parquet,
  sp500_pit_prices.parquet, sp500_prices.parquet]`; csv
  `[physmom_validation.csv]`; no yahoo/fmp.
- `PRICE_TYPE = "absolute"`. `from_registry` accepts `tickers={}`.
- `self._tranches[rdate]` records each formation's tickers (used by
  `main()` for the avg-names diagnostic).
- Short leg: paper convention, no borrow costs modeled.
