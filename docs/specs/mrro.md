# Algorithm Strat: Monthly-Return Rank-Order Momentum — MRRO (mrro)

Source: Pätäri, Ahmed, Luukka & Yeomans (2023), NAJEF 65, 101884, DOI 10.1016/j.najef.2023.101884.
Literature: `docs/literature/patari_mrro_2023/`. Build: `research/sandbox/sandbox_strategy_mrro.py`.
Status: sandbox only. LABELED ADAPTATION (S&P 500 PIT, 2016–2026), verdict MIXED — see source.md.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (builder `pull_ohlcv.py`; daily OHLCV
  2015-01-02–2026-10-09, 786 tickers). Month-end closes = last trading day per month.
- PIT membership via `data.investable_universe.members_on("sp500", date)`.
- Price returns (no dividends in the panel); the paper uses total returns.
- No market caps in the panel: the paper's NYSE bottom-quintile microcap screen is NOT
  replicable; S&P membership (stricter) replaces it.

## Signals (formation at month-end index i)

- Monthly return for month j: `C_j / C_{j-1} − 1` from month-end closes.
- MRRO: 11 monthly returns for months i−11..i−1 (most recent month i skipped).
  `T = [11, 10, …, 1]` (oldest → newest); `B` = rank scores of those returns with the
  highest return scored 1 (lowest 11); `MRRO = Spearman(T, B)` = Pearson correlation of
  the two rank vectors. Range [−1, +1]; monotonically rising returns → +1 (unit-checked).
- 11M-1M control: cumulative return over the same 11 months, `C_{i-1}/C_{i-12} − 1`.
- Eligibility at formation: PIT member, month-end close ≥ $5, signal non-NaN
  (complete 11-month return history required by construction).

## Modes (one row per mode; modes are never collapsed)

| Mode | Signal | Mitigated | Holding / reformation |
|---|---|---|---|
| `mrro_pure_1m` | MRRO | No | 1 month |
| `mrro_mitigated_1m` | MRRO | Yes | 1 month |
| `mrro_pure_6m` | MRRO | No | 6 months |
| `mrro_mitigated_6m` | MRRO | Yes | 6 months |
| `mrro_pure_12m` | MRRO | No | 12 months |
| `mrro_mitigated_12m` | MRRO | Yes | 12 months |
| `mom11_1m` | 11M-1M | No | 1 month |
| `mom11_6m` | 11M-1M | No | 6 months |
| `mom11_12m` | 11M-1M | No | 12 months |
| `ew_benchmark` | — | — | Monthly-rebalanced EW over all eligible stocks |

## Portfolio construction

- At each reformation month-end: pure → holdings = top decile (top 10% of ranked
  eligible stocks), equal weight. Mitigated → holdings = (previous holdings still in
  the top 30% at this reformation) ∪ (new top-decile entrants), equal weight.
- Between reformations: holdings drift with prices (buy-and-hold); monthly portfolio
  return from drifted weights renormalised over names with valid returns.
- First formation at month-end index 12 (needs 13 month-end closes); first holding
  month is index 13 (Feb 2016). Series length: 129 months (Feb 2016–Oct 2026).

## Costs (labeled simplification of the paper's Appendix A)

- One-way cost per traded stock = Abdi-Ranaldo half-spread over the calendar month
  preceding reformation (`sqrt(mean((c_t − η_t)(c_t − η_{t+1})))`, `c = log close`,
  `η = mean(log high, log low)`, negative inside-sqrt clipped at 0) + 0.12% commission
  + flat 10 bps price impact.
- Cost drag at each reformation = one-way turnover (0.5 × Σ|Δw|) × trade-weighted
  average one-way cost, charged against the first holding month after the reformation.
  Initial formation charges full purchase cost (1.0 × average cost); inception is
  excluded from reported mean turnover.
- The paper's time-varying commission schedule (0.90% → 0.12%) and cap-percentile
  impact (0–20 bps) are not replicable on this panel.

## Validation (S&P 500 PIT, Feb 2016–Oct 2026, standard stats convention)

| Mode | CAGR | Sharpe | MaxDD | Mean 1-way turnover / reformation |
|---|---|---|---|---|
| mrro_pure_1m | 8.98% | 0.604 | −28.19% | 53.99% |
| mrro_mitigated_1m | 9.07% | 0.616 | −29.79% | 32.48% |
| mrro_pure_6m | 13.52% | 0.842 | −25.98% | 94.99% |
| mrro_mitigated_6m | 13.74% | 0.848 | −25.39% | 83.23% |
| mrro_pure_12m | 10.03% | 0.653 | −25.97% | 92.78% |
| mrro_mitigated_12m | 9.38% | 0.636 | −24.32% | 75.85% |
| mom11_1m | 12.87% | 0.733 | −21.76% | 31.49% |
| mom11_6m | 15.63% | 0.868 | −23.20% | 69.62% |
| mom11_12m | 13.27% | 0.754 | −29.07% | 86.38% |
| ew_benchmark | 10.81% | 0.715 | −27.36% | — |

Paper Table 3 post-cost targets (CRSP 1963–2018, NOT level-comparable): monthly mitigated
6.52%/0.091 vs benchmark 11.86%/0.377; semiannual mitigated 11.29%/0.339 vs benchmark
11.60%/0.361; annual mitigated 14.15%/0.493 (p=0.6% vs benchmark) vs benchmark 11.76%/0.366.
Replicates: 6m > 1m for MRRO; mitigation cuts turnover everywhere; pure monthly turnover
matches the paper (53.99% vs 54.44%); 6m MRRO beats the benchmark. Fails: annual MRRO
trails the benchmark; 11M-1M beats MRRO at every horizon.

## Deviations and notes

- S&P PIT universe replaces CRSP non-microcap (see Data); price returns replace total
  returns; window 2016–2026 replaces 1963–2018; cost model simplified (see Costs);
  mitigated × holding-length interaction is a labeled reading (hold rule evaluated at
  reformation dates); 6M-1M control not built.
- Monthly selection portfolios: `run()` returns monthly returns + equity rather than
  forcing the series through `AlgoResult`'s daily weight engine. Documented in the file
  header.
