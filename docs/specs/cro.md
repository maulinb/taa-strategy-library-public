# Algorithm Strat: Chronological Return Ordering — CRO, Mohrschladt (2021) (cro)

Source: Mohrschladt (2021), J. Banking & Finance 125, 106064, DOI 10.1016/j.jbankfin.2021.106064.
Literature: `docs/literature/mohrschladt_cro_2021/` (source.md; NO PDF — Elsevier paywall).
Build: `research/sandbox/sandbox_strategy_cro.py`.
Status: sandbox only. LABELED RECONSTRUCTION (S&P 500 PIT, 2015–2026), verdict WEAK-PARTIAL — all spreads positive but attenuated and insignificant on the short sample.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily OHLCV 2015-01-02–2026-10-09, 786 tickers). Price returns (no dividends).
- PIT membership via `data.investable_universe.members_on("sp500", date)`; price ≥ $5 at formation.
- VW modes: market cap = month-end close × latest PIT quarterly shares outstanding (`data/fundamentals_pit_q.csv`, acceptedDate ≤ formation date).

## Signals (formation at month-end f, held through month f+1)

- CRO = Pearson correlation between past returns and elapsed time since each return was realised (elapsed largest for the oldest return). High CRO = distant returns high, recent returns low.
- CROM: daily returns of the calendar month ending at f (≥15 valid daily returns required).
- CROA: 12 monthly returns ending at f (all 12 required).
- Residualized CROM: CRO rank regressed cross-sectionally on prior-month-return rank each month; sort on the residual (portfolio analogue of the paper's short-term-reversal control).

## Modes (one row per mode; modes are never collapsed)

| Mode | Signal | Weighting |
|---|---|---|
| `crom_ew` | CROM | Equal weight |
| `crom_vw` | CROM | Value weight (PIT mcap) |
| `crom_resid_ew` | CROM residualized vs prior-month return | Equal weight |
| `croa_ew` | CROA | Equal weight |
| `croa_vw` | CROA | Value weight (PIT mcap) |

## Portfolio construction

- Deciles on eligible stocks at each month-end; long top decile / short bottom decile; 1-month hold; monthly rebalance; legs each sum to 1 (dollar-neutral).
- No transaction costs (paper reports gross spreads).

## Validation (2026-10-24, S&P 500 PIT)

| Mode | Ours mean spread | t-stat | Paper (CRSP 1926–2018, VW) |
|---|---|---|---|
| crom_ew | +0.24%/mo | +0.78 | — |
| crom_vw | +0.58%/mo | +1.56 | +0.81%/mo |
| crom_resid_ew | +0.38%/mo | +1.37 | +0.23%/mo after STR control (CROM) |
| croa_ew | +0.20%/mo | +0.58 | — |
| croa_vw | +0.35%/mo | +0.76 | +0.96%/mo |

Verdict WEAK-PARTIAL: direction replicates in all five modes, but magnitudes are 36–72% of paper levels and no mode reaches t=2 on 129–140 months. Closest: crom_vw (+0.58% vs +0.81%). The residualized mode (+0.38%) is above the paper's reversal-controlled 0.23%, suggesting the S&P sample's CROM edge is less reversal-driven than the CRSP sample's.

## Results

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| crom_ew | 2.13% | 0.227 | −36.10% |
| crom_vw | 6.02% | 0.457 | −37.49% |
| crom_resid_ew | 3.99% | 0.401 | −18.77% |
| croa_ew | 1.47% | 0.176 | −31.38% |
| croa_vw | 2.62% | 0.231 | −41.20% |

## International mode family (not built)

Cakici & Zaremba (2023), JFE 146(2), 689–725 (SSRN 3832358): CRO in 49 countries, +0.91%/mo VW. Data-gated — no 49-country stock-level panel exists here (only a country-ETF panel). Logged in REJECTED.md.
