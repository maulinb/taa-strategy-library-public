# Algorithm Strat: Rank and Sign Momentum — Chen, Chou, Ko & Rhee (2021) (ranksignmom)

Source: Chen, Chou, Ko & Rhee (2021), J. Empirical Finance 60, 94–109, DOI 10.1016/j.jempfin.2020.11.004.
Literature: `docs/literature/chen_chou_ko_rhee_ranksignmom_2021/` (source.md; NO PDF — Elsevier paywall).
Build: `research/sandbox/sandbox_strategy_ranksignmom.py`.
Status: sandbox only. LABELED RECONSTRUCTION (S&P 500 PIT, 2015–2026), verdict PARTIAL — 6m RM replicates/exceeds the paper's headline level; SM and 12m attenuated; JT control is dead in this window, matching the subsumption ordering.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily OHLCV 2015-01-02–2026-10-09, 786 tickers). Price returns (no dividends).
- PIT membership via `data.investable_universe.members_on("sp500", date)`; price ≥ $5 at formation.
- VW modes: market cap = month-end close × latest PIT quarterly shares outstanding (`data/fundamentals_pit_q.csv`).

## Signals (formation at month-end f, held through month f+1)

- Daily standardized rank (Wright 2000): (2·y − N − 1)/N, y = ascending cross-sectional rank among N valid stocks that day; range (−1, +1).
- Daily sign: 1 if daily return > 0, else 0.
- Monthly average of daily ranks/signs, then averaged over the p-month formation window ending at f (no skip month, labeled).
- JT 12-1 control: cumulative return over months f−12..f−1.

## Modes (one row per mode; modes are never collapsed)

| Mode | Signal | Formation | Weighting |
|---|---|---|---|
| `rm6_ew` | Average rank (RM) | 6m | EW |
| `rm6_vw` | RM | 6m | VW |
| `sm6_ew` | Average sign (SM) | 6m | EW |
| `sm6_vw` | SM | 6m | VW |
| `rm12_ew` | RM | 12m | EW |
| `rm12_vw` | RM | 12m | VW |
| `sm12_ew` | SM | 12m | EW |
| `sm12_vw` | SM | 12m | VW |
| `jt12_ew` | Jegadeesh-Titman 12-1 | 12m | EW |

## Portfolio construction

- Deciles on eligible stocks at each month-end; long top decile / short bottom decile; 1-month hold; monthly rebalance; legs each sum to 1 (dollar-neutral).
- No transaction costs.

## Validation (2026-10-24, S&P 500 PIT)

| Mode | Ours mean spread | t-stat | Paper (CRSP, after controlling price momentum) |
|---|---|---|---|
| rm6_ew | +0.70%/mo | +1.39 | RM +0.438%/mo |
| rm6_vw | +0.79%/mo | +1.32 | RM +0.438%/mo |
| sm6_ew | +0.35%/mo | +0.86 | SM +0.429%/mo |
| sm6_vw | +0.26%/mo | +0.55 | SM +0.429%/mo |
| rm12_ew | +0.29%/mo | +0.51 | — |
| rm12_vw | +0.53%/mo | +0.83 | — |
| sm12_ew | +0.06%/mo | +0.14 | — |
| sm12_vw | +0.32%/mo | +0.59 | — |
| jt12_ew | +0.09%/mo | +0.15 | JTM +0.107%/mo after controlling for RM (insignificant) |

Verdict PARTIAL: RM6 exceeds the paper's controlled headline (+0.70%/+0.79% vs +0.438%) but at t≈1.3–1.4, not t=2, on 136 months. SM and 12m formations are attenuated. The ordering matches the paper's subsumption claim: RM earns while JT12 earns ~nothing in the same window. Distinct from MRRO (within-stock time-series rank order, sandbox_strategy_mrro.py).

## Results

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| rm6_ew | 6.51% | 0.413 | −37.14% |
| rm6_vw | 6.60% | 0.391 | −38.90% |
| sm6_ew | 2.88% | 0.255 | −27.54% |
| sm6_vw | 1.27% | 0.164 | −27.10% |
| rm12_ew | 0.93% | 0.155 | −46.74% |
| rm12_vw | 3.15% | 0.251 | −53.10% |
| sm12_ew | −0.93% | 0.042 | −42.92% |
| sm12_vw | 1.56% | 0.179 | −31.79% |
| jt12_ew | −1.48% | 0.047 | −48.04% |
