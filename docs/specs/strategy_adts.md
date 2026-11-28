# Implementation Spec — ADTS/CADTS Bandit Networks over a strategy pool (+ LETF anomaly diagnostic)

**File:** `strategy_adts.py` (class `ADTSBandit`)
**Source:** Fonseca, Coelho e Silva & de Castro (2024), "Improving Portfolio Optimization Results with Bandit Networks", arXiv:2410.04217; plus a Levered ETF Anomaly diagnostic (Journal of Asset Management).
**Replication status:** LABELED RECONSTRUCTION — the paper uses a stock universe; the implementation uses library strategies as the bandit arms. Methodology needs review against the paper.
**Spec scope:** all 3 registry modes. Note `letf_anomaly` is a DIAGNOSTIC, not a tradable strategy.

## 1. Modes

| Mode | Method | Output |
|---|---|---|
| `adts_select` | Adaptive Discounted Thompson Sampling (single-arm mixture) | Softmax-weighted blend of pool strategies |
| `cadts_select` | Combinatorial ADTS — select top-2 arms | 50/50 of the two top-sampled pool strategies |
| `letf_anomaly` | Levered ETF anomaly diagnostic (SSO/UPRO vs synthetic 2x/3x SPY) | Prints decomposition; returns a 100%-SPY dummy `AlgoResult` |

All three share `MODE_PARAMS[mode]["tickers"]`: adts/cadts → `["SPY", "TLT", "BIL", "GLD"]`; letf_anomaly → `["SPY", "SSO", "UPRO"]`.

## 2. Universe (exact tickers and roles)

**Declared tickers:** per `MODE_PARAMS` above. Additionally:
- A synthetic `"META"` column is constructed in the returned `AlgoResult` (the whole strategy is wrapped as a single meta-asset "META"); note `DATA_SOURCES["yahoo"]` also lists `"META"`, which is the name of Meta Platforms' stock — a quirk: it is the synthetic column label, and if the runner downloads a real META series it is unused by the logic (§6).
- **External pool:** the bandit arms are not ETFs but other library strategies, run inside this file:
  `STRATEGY_POOL = [("strategy_adaptive","adapt_lookback"), ("strategy_adaptive","adapt_volregime"), ("strategy_dmbear","dm_bear_dynamic")]`.
  The pool legs run on the **unfiltered panel passed into this strategy** — so that panel must contain the pool legs' own tickers (e.g. `SH` for the DM Bear leg); a leg whose tickers are absent is silently skipped with a printed warning (§6).

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return closes for the strategy's own tickers plus whatever the pool legs need.
- **Pool monthly returns:** each pool leg is executed via `algo.run_daily_direct(prices_daily)` (the FULL unfiltered panel), then `(res.B.shift(1) * (res.X − 1)).sum(axis=1)` — Convention A one-day execution lag applied inside this file (fixed 2026-10-12; the old code let the month-end signal earn the signal day's own return) — then aggregated to month-end via `trading_calendar.month_end(1 + port_rets, "prod") − 1`. `.dropna()` aligns the pool to the common valid period.
- **Signal timing:** the bandit iterates over pool-return month-ends in chronological order; posterior updates at iteration t use only data through month t−1 (the update happens AFTER the weight/return for t), so weights w_t are decided with information through month-end t−1 — no lookahead at monthly granularity.

## 4. Signal computation (per month-end T, index t)

Hyperparameters (A1): discount γ = 0.95, sliding window = 12 months (the window is approximated by the discounting itself — no explicit window truncation is coded).

**ADTS (`_adts`):**
1. Priors: α = β = ones(n) (n = number of surviving pool legs).
2. At month t: sample θ_i ~ Beta(α_i, β_i) independently per arm.
3. Softmax with temperature scaling: w_i = exp(5·θ_i) / Σ_j exp(5·θ_j).
4. Portfolio month return: port_rets[t] = Σ_i w_i · r_i,t.
5. Discounted posterior update: α ← γ·α + (1−γ)·1; β ← γ·β + (1−γ)·1.
6. Reward: median split — arms with r_i,t ≥ median(r_t) get α_i += 1, others β_i += 1.

**CADTS (`_cadts`):** same sampling/update, but the portfolio is combinatorial: the top-2 sampled θ get weight 0.5 each, all others 0.

**`_anomaly_diagnostic` (letf_anomaly):** for each of SSO (2x) and UPRO (3x): ideal daily = lev × SPY daily; actual = ETF daily; reports ideal vs actual CAGR, the gap, average daily ratio actual/(SPY), and `Cov(return-ratio, 1+SPY)` as the covariance-decay term. Returns the 100%-SPY dummy result and attaches `res.anomaly_results_`.

## 5. Portfolio construction

- adts: monthly softmax weights over the pool (continuous, sum to 1, all ≥ 0).
- cadts: 50/50 of the two top Thompson-sampled arms each month.
- The monthly portfolio-return series is converted to daily by **geometric spreading** (`_monthly_to_daily`): month t's return m is spread over the trading days (month-start(t), month-end(t)] as (1+m)^(1/n_days) − 1 per day. The returned `AlgoResult` is a single synthetic asset "META" with X = 1+daily_rets, B = 1.0 — the strategy is 100% "invested" in its own blend at all times (when monthly data exists).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| **Randomness** | `np.random.beta` with NO seed — results are NON-DETERMINISTIC; every run draws fresh Thompson samples. Reference numbers are one random realization and cannot be reproduced exactly. |
| Pool leg failure | Leg skipped with printed warning; bandit runs on surviving legs |
| `letf_anomaly` track record | 100%-SPY dummy book — its CSV row is NOT a strategy result |
| `DATA_SOURCES` "META" | Synthetic column name colliding with Meta Platforms' ticker; unused by the logic |
| Daily spreading | Month t's return spread over days (month-start(t), month-end(t)]; the first trading day of each month is excluded from that month's block (negligible boundary effect) |
| NaN monthly pool return | Dropped by `strat_rets.dropna()` before the bandit loop |

## 7. Gates/filters

None. The only "gate" is the bandit's adaptive reweighting itself. No volatility, drawdown, or regime filters.

## 8. Warmup, validity, and start of track record

- **Warmup:** the bandit loop starts at the first common-valid pool-return month (after `.dropna()`); there is no explicit burn-in — early weights come from near-uniform priors with the discount recursion. The 12-month "window" is emergent from γ=0.95 discounting, not enforced.
- **Track-record start:** 2012-05-18 in the reference data, driven by the pool legs' common valid start (the DM Bear leg's history is the binding constraint).
- **Panel contract:** DEFAULT — the runner pre-trims the passed panel to the common valid period. Dependency note: the pool legs are executed on that same passed panel, so the panel must include each pool leg's own tickers (e.g. `SH` for the DM Bear leg); otherwise the leg is silently skipped and the bandit runs on a smaller pool. No `prepare_panel` override.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly — new bandit weights each pool month-end; weights held (implicitly, via the geometrically-spread daily returns) through the month.
- **Execution:** monthly-level no-lookahead (weights at t use data through t−1). Pool legs internally carry the daily Convention A shift. The `_monthly_to_daily` spreading is a reporting device; CAGR/MaxDD are unaffected by the spreading, but **Sharpe computed on the spread daily series is understated ~√21 and must be recomputed from monthly returns** (the file's `main()` does this; the library runner's daily Sharpe on these modes is likewise deflated — see §11).

## 10. Worked example

Three pool legs with month-t returns: Adapt Lookback +1.0%, Adapt VolRegime −0.5%, DM Bear +2.0%. Median = +1.0%. Suppose sampled θ = (0.6, 0.4, 0.7) → softmax(5θ): w ∝ (e^3.0, e^2.0, e^3.5) ≈ (20.1, 7.4, 33.1) → w ≈ (33.2%, 12.2%, 54.6%). port_rets[t] = 0.332·1.0% + 0.122·(−0.5%) + 0.546·2.0% ≈ 1.36%. Update: α,β discounted by 0.95 then +0.05; arms ≥ median (Lookback, DM Bear) get α += 1; VolRegime gets β += 1. CADTS on the same θ would hold 50% DM Bear + 50% Adapt Lookback.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_adts.py`):
- `adts_select`: **5.24% CAGR / 1.08 Sharpe / −8.13% MaxDD** (2012-05-18 → 2026-10-16).
- `cadts_select`: **5.79% CAGR / 1.09 Sharpe / −7.69% MaxDD** (2012-05-18 → 2026-10-16).
- `letf_anomaly`: 15.07% / 0.92 / −33.72% — DIAGNOSTIC MODE; this is the 100%-SPY dummy book, not a strategy result. **Anomaly:** the figure does not match a plain SPY total-return book over the same window — treat the row as suspicious/stale, do not cite.
Caveats: (a) Thompson sampling is now SEEDED (local `RandomState(42)`, Nov 2026) — figures are the seeded reference and reproduce bit-identically; the §11 library-run figures below predate seeding and refresh on the next full run; (b) the library Sharpe is computed on the geometrically-spread daily series and is deflated; the docstring's monthly Sharpe (adts 1.23, cadts 1.23 on a 2010+ standalone seeded run) is the correct scale.

## 12. Known deviations

1. **Stock universe → strategy pool:** the paper's bandit allocates across stocks; this implementation allocates across library strategies (labeled reconstruction; "needs review against the paper's actual methodology").
2. **Window approximation:** the sliding 12m window is approximated by γ=0.95 discounting — no explicit window truncation is coded.
3. **Softmax temperature:** exp(5·θ) smoothing is an implementation choice, not from the paper.
4. **Reward signal:** median-split Sharpe-style success (≥ median → α+=1) is a labeled parameterization.
5. **Diagnostic mode:** `letf_anomaly` is not a strategy; its inclusion in the library run as a 100%-SPY book is an artifact.

## 13. Pseudocode

```
INPUT: daily panel containing the mode's tickers AND the pool legs' tickers
for each pool leg (adaptive/lookback, adaptive/volregime, dmbear/dynamic):
    res = leg.run_daily_direct(full panel)          # leg's own logic
    port_d = (res.B.shift(1) * (res.X − 1)).sum(axis=1)   # Convention A
    strat_rets[leg] = month_end(1 + port_d, "prod") − 1   # monthly
strat_rets = strat_rets.dropna()                    # common valid months
α, β = ones(n), ones(n);  γ = 0.95
for each month t in strat_rets.index (chronological):
    θ_i ~ Beta(α_i, β_i)   # SEEDED — RandomState(42), fresh per call
    adts:    w = softmax(5θ)
    cadts:   w = 0.5 on top-2 θ, 0 elsewhere
    port_rets[t] = w · r_t
    α ← γα + (1−γ);  β ← γβ + (1−γ)
    for each arm i:  α_i += 1 if r_i,t ≥ median(r_t) else β_i += 1
spread each monthly port_rets[t] geometrically over (month-start(t), month-end(t)]
return single-asset "META" AlgoResult with the spread daily returns
```
