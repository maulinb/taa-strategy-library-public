# Implementation Spec — Transaction Cost Optimization (TCO1 / TCO2), Online Portfolio Selection

**File:** `strategy_tco.py` (class `TCO`)
**Source:** "Transaction cost optimization for online portfolio
selection" (Quantitative Finance, 2017;
https://doi.org/10.1080/14697688.2017.1357831). Reference
implementations read 2026-10-10: (a)
shayandavoodii/onlineportfolioselection.jl, src/Algos/TCO.jl
(formulas transcribed, but carries a TCO1 forecast bug — see §10);
(b) Marigold/universal-portfolios, universal/algos/tco.py — verified
aligned (single-step update diff 0.0; TCO2 forecast diff 1e-16).
Parameters from the APPLU 2024 comparison setup.
**Replication status:** labeled reconstruction (daily OLPS algorithm
adapted to the backtest harness; universe is PIT index members, not
the paper's fixed datasets).
**Spec scope:** all 7 registry modes. The file's own verdict is
NEGATIVE — kept as a documented negative; do not promote as a viable
strategy (see §9).

## 1. Modes

`MODE_REGISTRY = {k: TCO for k in MODE_PARAMS}` — one class, the mode
kwarg selects behavior:

| Mode | Variant | `deduct_costs` | Overlay |
|---|---|---|---|
| `tco1` | TCO1 | True | — |
| `tco2` | TCO2 | True | — |
| `tco1_notc` | TCO1 | False (isolates the update rule) | — |
| `tco2_notc` | TCO2 | False (isolates the update rule) | — |
| `tco2_volcap` | TCO2 | True | Vol-targeting: 15% annualized, trailing-20d realized vol, 1-day lag |
| `tco2_maxwt` | TCO2 | True | 10% single-name cap via water-filling (`_cap_weights`) |
| `tco2_trendfilter` | TCO2 | True | SPY > 200d SMA gate; gate off → all cash at 0% |

All salvage overlays (2026-10-10) keep the paper's TCO2 signal
untouched; they act on the resulting weights only.

Shared constructor parameters (defaults): `index="sp500"`,
`gamma=0.0002` (2bp), `execution="open"`, `lam=None` (→ `10*gamma`),
`eta=10`, `w=4` (TCO2 SMA window), `vol_target=0.15`,
`max_wt=0.10`, `trend_window=200`.

## 2. Universe (exact tickers and roles)

- **Traded universe:** PIT index members at the **first panel date**
  (`members_on(index, start)`), intersected with tickers having
  **complete** price history from that date (TCO needs a complete
  relative-price matrix, like the paper's fixed datasets). In open
  execution mode, opens must be complete too. The default index is
  `"sp500"` (the registry modes do not pin an index; callers pass
  `index=` for dow30/nasdaq100).
- There is no fixed ticker list; coverage limits are documented per
  index. `DATA_SOURCES` declares `yahoo: ["SPY"]` but the price data
  actually used is self-loaded FMP OHLCV (see §3).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/{index}_ohlcv.parquet` (MultiIndex
  `(field, ticker)`; Open/High/Low/Close/Volume), FMP
  stable/historical-price-eod/full, ever-members, 2015→now,
  regenerable via `python3 data/pull_ohlcv.py --index all`
  (gitignored; ~1,700 FMP calls). FMP EOD is split-adjusted
  (verified on AAPL 4:1); dividend ex-dates show as small negative
  overnight gaps. Does NOT touch `data/sp500_prices.parquet`.
- **SPY trend input** (`tco2_trendfilter` only):
  `data/spy_daily.parquet` (FMP EOD, pulled 2026-10-10), or SPY from
  the strategy panel if present.

## 4. Signal computation (daily, per day t → portfolio for t+1)

Relative prices: `X[:, j] = P[:, j+1] / P[:, j]` (closes). Entering
portfolio `b̂` is uniform `1/n` at start.

### 4.1 Forecast f

- **TCO1 (single-period mean reversion):** `f = 1 / X[:, t−1]`
  (yesterday's losers rebound). Corrected 2026-10-10: the Julia
  reference implements `f = x_t` (momentum) — a bug confirmed against
  the paper, the OLPS literature, and the universal-portfolios
  reference (which defaults TCO1 to `type="reversal"`). The paper
  specifies mean reversion.
- **TCO2 (SMAR, multi-period mean reversion):**
  `f = (1/w) Σ_{k=0}^{w−1} p_{t−k}/p_t`, `w = 4` (SMA_t / p_t).

### 4.2 Soft-threshold update (transcribed from the Julia reference)

```
v      = f / (b̂ · f)              (uniform fallback if denominator 0)
vbar   = mean(v)
b̃      = η · (v − vbar)           (η = 10)
b_next = b̂ + sign(b̃) · max(|b̃| − λ, 0)     (λ = 10γ by default; lam kwarg overrides)
b_next = simplex_project(b_next)  (Duchi et al. 2008 exact projection:
                                   sort descending, threshold rho, clip at 0)
# tco2_maxwt only:
b_next = _cap_weights(b_next, 0.10)   # sorted threshold search, excess
                                      # redistributed proportionally;
                                      # feasibility guard cap ≥ 1/n
```

### 4.3 Drift

`b̂_next = (x_{t+1} ⊙ b_next) / Σ(x_{t+1} ⊙ b_next)` (transcribed `b̂`
function). Returns **zeros** if the portfolio is all cash (s == 0) —
cash does not drift; this state occurs only in the trendfilter mode.

### 4.4 Overlays

- **tco2_maxwt:** after the simplex projection, cap each name at 10%
  via `_cap_weights` (see §4.2).
- **tco2_volcap:** `s_t = min(1, vol_target / trailing-20d ann vol of
  gross returns)`, applied with a 1-day lag; both returns and turnover
  costs scale with exposure.
- **tco2_trendfilter:** signal = SPY close > 200d SMA (known at
  close t, no lookahead; warmup defaults to "on"). Gate off →
  `b_next = 0` (all cash at **0%** — no T-bill credit).

## 5. Portfolio construction and execution models

### execution="open" (DEFAULT, honest — Maulin's correction, 2026-10-10)

The paper and the Julia reference assume trading at the close price
the signal is computed on. The open model keeps the paper's signal
untouched but fixes the accounting:

- Signal/weights computed at close_t exactly as in §4.
- **Overnight t→t+1:** hold the OLD pre-rebalance portfolio `b̂`,
  earning `open_{t+1}/close_t` (the overnight gap is borne as
  implementation shortfall, not wished away).
- **At open_{t+1}:** trade to `b_next`, paying
  `γ · ||b_next − b_open||_1 / 2` where `b_open` is the
  overnight-drifted old portfolio.
- **Intraday t+1:** hold `b_next`, earning `close_{t+1}/open_{t+1}`.
- Day t+1 net = `(b̂ · o_{t+1}) · (b_next · c_{t+1}) · (1 − γ·turnover) − 1`.

### execution="close" (old behavior, kept for comparison)

Trade at close_t, earn the full close_t → close_{t+1} move on the new
weights (the paper's fantasy accounting).

### Cost accounting (both engines)

The reference does NOT deduct costs from the equity curve (γ enters
only via λ). This backtest **additionally deducts γ (default 2bp) on
half-turnover** for honest reporting; the `_notc` modes skip the
deduction to isolate the update rule. `AlgoResult`'s `B*X` is always
GROSS of costs — the honest series is `res.equity_net`
(`res.daily_turnover`, `res.tickers_used`, `res.execution` are also
attached). Warmup days (1..w) hold uniform through overnight+intraday
(or cash when the trend gate is off).

`B_d` records decision-date weights (B_d[t] = decided at end of day
t — fixed 2026-10-10; was t+1, which lagged every decision a day in
P&L). It is display/convention output; P&L uses the on_rets/id_rets
series directly.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| TCO1 forecast | `f = 1/x_{t−1}` (mean reversion — NOT the Julia reference's momentum bug) |
| TCO2 forecast | `f = SMA_w/p_t`, w = 4 |
| Stickiness | λ = 10γ (default 2bp → λ = 0.002); `lam` kwarg decouples it from the deducted cost |
| Simplex projection | Duchi et al. (2008) exact closed form |
| Max-weight cap | 10%, water-filling, proportional redistribution |

## 7. Warmup, validity, and start of track record

- `w = 4` (TCO2) or `1` (TCO1) days of closes for the forecast, plus
  the signal loop starts at day w; `B_d` warmup rows are uniform 1/n.
- No `min_history_months` is passed to `Algo`.
- The universe requires **complete** price history from the panel's
  first date (tickers with any NaN are dropped from the universe) —
  TCO needs a complete relative-price matrix.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily — the paper's native OLPS frequency
  (via the repo's `run_daily_direct` pattern, not the repo's usual
  monthly cadence).
- **Signal → execution:** weights computed at close_t; in the default
  open model they earn from open_{t+1} (see §5).

## 9. Reference results (for validation, not for fitting)

Validation 2026-10-10, honest next-open execution, 2bp costs, FMP
OHLCV, 2015-01-02 → 2026-10-09 (default settings; turnover/year):

| Index | tco1 | tco2 | EQW buy-and-hold |
|---|---|---|---|
| dow30 | 2.55% / 0.23 / −62.0% (111/yr) | 5.23% / 0.32 / −69.8% (70/yr) | 10.68% / 0.69 / −36.5% |
| nasdaq100 | 2.88% / 0.28 / −84.8% (159/yr) | 10.42% / 0.45 / −79.4% (96/yr) | 15.20% / 0.83 / −31.3% |
| sp500 | 1.01% / 0.37 / −94.4% (197/yr) | 0.65% / 0.34 / −91.7% (116/yr) | 10.15% / 0.62 / −40.9% |

Close-vs-open at 2bp (the fantasy premium): dow30 tco1 10.07% →
2.55%; nasdaq100 tco1 11.32% → 2.88%; sp500 tco1 26.80% → 1.01%;
sp500 tco2 31.44% → 0.65%. Cost sweep (open, tco1): dow30 0bp 4.83%
/ 2bp 2.55% / 10bp −5.71%. Sticky lam=0.05 + honest 2bp: no rescue
(dow30 tco1 3.85%, sp500 tco1 2.24%).

Salvage validation 2026-10-10 (same setup):

| Variant | sp500 | nasdaq100 | dow30 |
|---|---|---|---|
| tco2_maxwt | 7.43% / 0.45 / −40.8% | 15.43% / 0.78 / −39.5% | 8.73% / 0.56 / −36.1% |
| tco2_volcap | 1.25% / 0.16 / −52.4% | −0.84% / 0.04 / −37.0% | 3.64% / 0.30 / −27.8% |
| tco2_trendfilter | −2.05% / 0.20 / −89.2% | −2.89% / 0.10 / −66.2% | 3.49% / 0.28 / −34.9% |

tco2_maxwt yearly (n100): 2016:+10.7% 2017:+31.7% 2018:+5.3%
2019:+34.8% 2020:+37.3% 2021:+1.8% 2022:−23.2% 2023:+53.3%
2024:+10.8% 2025:+19.1% 2026:+8.8% (positive 9/11 years).

**Verdict (docstring):** NEGATIVE result. TCO does not survive honest
execution at realistic costs: nothing beats buy-and-hold on any index
(CAGR or Sharpe), and drawdowns are 2–3x worse. The close-execution
edge was unharvestable overnight momentum. tco2_maxwt is the best
variant (beats raw tco2 everywhere; matches EQW-BH on n100) but
correlation 0.91–0.95 vs buy-and-hold = no diversification value.
**Do NOT promote as a viable strategy; kept as a documented negative.**

## 10. Known deviations from the paper / references

1. **Simplex projection:** the Julia code solves a QP (JuMP/Ipopt);
   this uses the closed-form Duchi et al. (2008) projection — the
   exact minimizer of the same problem.
2. **Cost deduction:** the reference does not deduct costs from the
   equity curve; this backtest additionally deducts γ (default 2bp) on
   half-turnover (`_notc` modes match `B*X` exactly).
3. **Universe:** fixed PIT index members at start ∩ complete history
   (the reference uses fixed complete datasets like DJIA).
4. **Daily rebalancing** via `run_daily_direct` (the paper's native
   OLPS frequency).
5. **Open execution model** (Maulin's correction): next-open execution
   with overnight-gap accounting (§5).
6. **lam override:** `lam` kwarg decouples update stickiness from the
   deducted cost (default λ = 10γ per the paper).
7. **Salvage overlays** (tco2_volcap/maxwt/trendfilter) are additive
   2026-10-10 modes; signal untouched.

## 11. Notes and ambiguity flags

1. **Index is a constructor kwarg, not a registry dimension:** the 7
   registry modes map to the bare `TCO` class; `from_registry(mode)`
   defaults to `index="sp500"`. The dow30/nasdaq100 figures in §9 come
   from sweep runs with `index=` overridden. A builder reproducing a
   specific index's numbers must pass the index explicitly.
2. **Two equity series:** `AlgoResult`'s internal equity is
   close-execution based; for `execution="open"` the honest series is
   `res.equity_net`. Quote `equity_net`, not `res.equity`.
3. **TCO1 forecast corrected 2026-10-10** (momentum → mean reversion,
   §4.1) — any older TCO1 numbers used the bugged forecast.
4. With the paper's 0.5% cost rate ALL modes bleed catastrophically
   (−24% to −52% CAGR, −94% to −99.98% MaxDD): 57–184x/year turnover ×
   0.5% = 28–92%/year cost drag. The L1 soft-threshold does not
   suppress turnover enough on volatile modern data (observed
   57–199/year vs the paper's ~10/year on DJIA).
5. Cap choice in `_cap_weights` is twitchy (non-monotonic in
   sensitivity sweeps) — do not overclaim the 10% cap.

## 12. Panel contract

**No `prepare_panel` override — and effectively moot.** In the
default open-execution mode, `run(S)` → `run_daily_direct(S,
opens_daily=None)` **self-loads** `data/{index}_ohlcv.parquet` for
both closes and opens and ignores the runner's panel entirely. (In
close-execution mode the passed `S` would be used.) The runner's
default trim therefore has no effect on the default path. Universe
selection (PIT members ∩ complete history) happens inside the
engines; the full frame is deliberately NOT stripped (503 columns
with ragged history would push the start date to the most recent
listing).

## 13. Pseudocode

```
INPUT: data/{index}_ohlcv.parquet (closes P, opens O), n assets, gamma, lam=10*gamma, eta=10, w=4
universe = PIT index members at first date ∩ complete close+open history
b_hat = uniform(1/n); X = P[:,1:]/P[:,:-1]            # close-to-close relatives
for t in w .. n_days-2:                                # decide at close_t
    f = 1/X[:,t-1]                    if TCO1           # single-period mean reversion
      = mean(P[:,t-w+1:t+1],axis=1)/P[:,t]  if TCO2     # SMAR
    v = f/dot(b_hat,f); b_tilde = eta*(v - mean(v))
    b_next = b_hat + sign(b_tilde)*max(|b_tilde|-lam, 0)
    b_next = project_simplex(b_next)                   # Duchi et al.
    if maxwt: b_next = cap_weights(b_next, 0.10)
    if trendfilter and not (SPY > SMA200 at t): b_next = 0
    # open execution:
    on_ret = b_hat·(O[:,t+1]/P[:,t]) + (1 - sum(b_hat))
    b_open = drift(O[:,t+1]/P[:,t], b_hat)
    to = |b_next - b_open|_1 / 2
    id_ret = b_next·(P[:,t+1]/O[:,t+1]) + (1 - sum(b_next))
    day_ret = on_ret * id_ret * (1 - gamma*to) - 1      # costs if deduct_costs
    b_hat = drift(P[:,t+1]/O[:,t+1], b_next)
    B_d[t] = b_next                                    # display/convention
if volcap: scale exposure to 15% ann (trailing-20d vol, 1-day lag)
equity_net = cumprod(1 + day_ret)
```

## Quarantined modes (Oct 31, 2026)

tco1, tco1_notc moved to `research/sandbox/sandbox_strategy_tco.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
