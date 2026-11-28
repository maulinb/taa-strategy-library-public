# Implementation Spec — Sector-Neutral 6/6 Momentum (Piras 2020)

**File:** `strategy_secmom.py` (class `SecMomAlgo`)
**Source:** Antonio Piras (2020), "Concentrated Portfolios of Momentum
Stocks" (SSRN 3695892); Jegadeesh & Titman (1993) overlapping
portfolios; Jegadeesh (1990) 1-month formation lag; Rachev et al.
(2007) Sharpe-style momentum.
**Replication status:** verified rules (6/6 Sharpe-style momentum,
1-month lag, 6 overlapping subportfolios, top-n per sector,
long-only) on S&P 500 PIT members.
**Spec scope:** the `SecMomAlgo` class and its 4 registry modes
(`SECMOM_MODE_REGISTRY`).

## 1. Modes

| Mode | `n_per_sector` | `unconstrained` | Stocks per subportfolio |
|---|---|---|---|
| `secmom_1ps` | 1 | `False` | 11 (top 1 per sector; paper N=10 analog) |
| `secmom_2ps` | 2 | `False` | 22 (paper N=20 analog) |
| `secmom_3ps` | 3 | `False` | 33 (paper N=30 analog) |
| `secmom_unconstr` | 2 | `True` | top 22 by score, no sector constraint (ablation; paper's "simple" analog) |

All modes share signal, universe, and construction; they differ only in
`n_per_sector` and the sector-neutrality constraint.

## 2. Universe (exact tickers and roles)

- The tradeable universe is the **S&P 500 point-in-time membership**
  (`data.investable_universe.members_on("sp500", t.date())`), priced
  from the self-loaded panel `data/sp500_prices.parquet` (~503 tickers,
  1995+ daily closes).
- Sector map: `data/sp500_sectors.csv` (FMP) — a **current snapshot
  applied backward** (documented approximation A2; the 2016 Real Estate
  split and 2018 Telecom→Communication Services changes are NOT
  modeled point-in-time). 11 modern sectors (paper: 10).
- Tickers with no sector (1 of 503: DWDP, defunct) are excluded loudly.
- Registry ticker roles: `{"cash": None}` in every mode — long-only;
  uninvested weight sits in 0 (A6). The strategy declares no Yahoo
  tickers for its own data; `required_tickers()` returns `["SPY"]`
  purely so the runner's non-empty-panel gate passes (the frame itself
  is unused).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/sp500_prices.parquet` (loaded via
  `data.ensure_cache`), converted to **month-end closes on the actual
  last tradable day of each month** (`groupby(period).tail(1)` — not
  calendar month-end labels).
- **PIT membership:** candidates at formation month-end t must be S&P
  500 members on `t.date()` AND have a sector mapping AND a non-NaN
  momentum score.
- **Signal timing:** the score at formation month t uses data through
  t−1 only (1-month formation lag — no lookahead).

## 4. Signal computation (per formation month-end t)

Constants: `J_FORM = 6` (formation), `K_HOLD = 6` (holding / live
subportfolios), `VOL_WIN = 12` (vol window).

1. Monthly closes `px_m`; monthly returns `rets_m = px_m.pct_change()`.
2. 6-month return (through t−1):
   `mom6(t) = px_m.shift(1)/px_m.shift(1+J_FORM) − 1`
   i.e. cumulative return over the 6 months t−6..t−1.
3. Volatility: `vol12(t) = std(rets_m over trailing 12 months).shift(1)`
   (std of monthly returns through t−1); zeros replaced with NaN.
4. **Score:** `score(t) = mom6(t) / vol12(t)` (Sharpe-style momentum).
5. **Selection** among PIT members with a sector and non-NaN score:
   - constrained modes: within each of the 11 sectors, take the top
     `n_per_sector` by score (a sector with fewer eligible stocks
     contributes what it has — A4);
   - `secmom_unconstr`: top `n_per_sector × 11 = 22` by score
     universe-wide.
6. Each month's picks form one subportfolio, **equal-weighted**
   (1/len(picks)); held K=6 months.

## 5. Portfolio construction

Overlapping subportfolios (Jegadeesh–Titman): every month-end t a new
subportfolio is formed. The consolidated portfolio at month-end m is
the **equal-weighted average of the K=6 live subportfolios** — the
picks formed at t ∈ [m−5, m]:

`B[m] = (1/6) · Σ_{t=m−5..m} picks(t)` (fewer than 6 legs while the
book is filling or if a formation month had no candidates).

`B[m]` is the decision at close of month m and **applies to month
m+1** — the t+1 lag is encoded in the monthly grid itself, so
`run_daily_direct` forward-fills `B_m` to daily **without an extra
shift** (the runner/`AlgoResult` then applies its standard one-trading-day
`B.shift(1)`, which delays the monthly turn by one day — the
docstring's recorded figures come from that runner-convention path via
`res.equity`).

Weights are long-only and each consolidated row sums to 1.0 when at
least one leg is live (0.0 rows before the book fills).

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| Score ties | `sort_values(ascending=False)` — pandas default (quicksort, order not guaranteed); ties among equal scores are not deterministically broken — follow the code |
| Sector with < n_per_sector eligible stocks | Contributes what it has; subportfolio equal-weights actual picks |
| Month with no candidates at all | No subportfolio formed that month |
| Zero-vol (vol12 = 0) | Replaced with NaN → stock unpickable that month |

## 7. Costs

None modeled (paper is gross too; A5 notes monthly single-stock
turnover is high and costs would bite).

## 8. Warmup, validity, and start of track record

- Binding constraint: 12 months of monthly returns (vol12) + 6-month
  formation + 1-month lag + K−1 = 5 months to fill the 6 legs.
  `compute_valid_start_date` derives it from the data (it does NOT
  simply take the first score month).
- First live consolidated month-end ≈ **1996-07-31** in the reference
  data.
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` and **ignores the runner's price frame
  entirely** — `_load_panels()` self-loads `sp500_prices.parquet` and
  `sp500_sectors.csv` (via `ensure_cache`) inside
  `_compute_monthly_weights`. The panel contract is effectively moot.
  `run(S)` self-loads; `run_daily_direct(prices_daily)` accepts a panel
  only to derive the calendar/start date, not prices.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. One new subportfolio is formed each
  month-end; 1/6 of the book turns over each month by construction.
- **Signal → execution:** picks formed at month-end t are tradable
  from the next month (the monthly grid encodes this); daily
  forward-fill holds the consolidated weights constant within each
  month. No intra-month trading.

## 10. Worked example

Formation month-end t, `secmom_2ps`, 11 sectors. In Technology, the top
2 eligible stocks by score are A (+0.42) and B (+0.31); in Energy, C
(+0.55) and D (+0.20); … (2 per sector → 22 picks). Subportfolio(t):
each pick 1/22. Consolidated B[m] for the following months averages
the 6 most recent such subportfolios — e.g. with all 6 legs live, a
stock picked in 3 of the 6 legs has weight 3/6 × 1/22 ≈ 2.27%.

## 11. Reference results (for validation, not for fitting)

Docstring validation (monthly signals; `main()` → `res.equity`,
i.e. the runner-convention shifted path):

Paper window 1999-03 → 2019-06 (paper: N=10 diversified 11.3%/0.59/−47%):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `secmom_1ps` | 12.93% | 0.67 | −50.97% |
| `secmom_2ps` | 13.46% | 0.71 | −47.97% |
| `secmom_3ps` | 13.18% | 0.70 | −49.71% |
| `secmom_unconstr` | 13.24% | 0.67 | −52.18% |

Full window 1996-07-31 → 2026-10-09:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `secmom_1ps` | 15.67% | 0.80 | −50.97% |
| `secmom_2ps` | 15.84% | 0.83 | −47.97% |
| `secmom_3ps` | 15.45% | 0.82 | −49.71% |
| `secmom_unconstr` | 16.63% | 0.81 | −52.18% |

Level runs 1.4–2.7pp hot vs the paper (S&P 500 vs MSCI USA universe +
data-coverage gap, §14) but the directional findings replicate:
diversified Sharpe ≥ simple Sharpe; diversified MaxDD 2–4pp shallower
than unconstrained.

## 12. Known deviations from the paper

1. S&P 500 PIT universe (paper: MSCI USA, ~640 stocks).
2. 11 modern sectors (paper: 10; Real Estate was inside Financials).
3. Current-snapshot sector map applied backward (A2).
4. No transaction costs (A5).

## 13. Pseudocode

```
INPUT: daily closes px (self-loaded sp500_prices.parquet),
       sector map sec (current snapshot), PIT membership fn
px_m = month-end closes (last tradable day); rets_m = pct_change
for each formation month-end t:
    mom6  = px_m(t-1)/px_m(t-7) - 1            # 6m return through t-1
    vol12 = std(rets_m[t-12..t-1])             # monthly-return std
    score = mom6 / vol12  (0-vol -> NaN)
    cand  = {c : c in PIT(t), c in sec, score_c(t) not NaN}
    if constrained: picks = union over sectors of top-n_per_sector(cand by score)
    else:           picks = top 22 of cand by score
    subpf(t) = equal-weight over picks          # held 6 months
for each month-end m:
    legs = [subpf(t) for t in m-5..m if formed]
    B[m] = mean(legs) if legs else 0           # applies to month m+1
B_d = B forward-filled to daily
```

## 14. Notes / honest ambiguity flags

1. **Coverage caveat (docstring):** the price panel holds ~503 tickers
   (survivors + current members); delisted historical constituents
   without price history cannot be picked, which flatters all
   stock-picker modes (direction ambiguous but likely upward for
   momentum: missing bankruptcies = dodged losers).
2. **Sector map staleness (A2):** GICS assignments are a current
   snapshot; the 2016/2018 sector redefinitions are not modeled
   point-in-time.
3. **Score ties** have no deterministic tie-break in the code
   (`sort_values` default) — a reimplementation should note this rather
   than invent one.
4. The runner-path one-day shift (§5) delays each monthly turn by one
   trading day vs the file's own monthly grid; the recorded figures
   already reflect the runner path.
