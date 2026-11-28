# Algorithm Strat: Left-Tail Momentum — Atilgan, Bali, Demirtas & Gunaydin (2020) (lefttailmom)

Source: Atilgan, Bali, Demirtas & Gunaydin (2020), Journal of Financial Economics 135(3), 725–753, DOI 10.1016/j.jfineco.2019.07.006.
Literature: `docs/literature/atilgan_bali_demirtas_gunaydin_lefttailmom_2020/` (source.md; NO PDF — Elsevier paywall).
Build: `research/sandbox/sandbox_strategy_lefttailmom.py`.
Status: sandbox only. LABELED RECONSTRUCTION (S&P 500 PIT, 2016–2026), verdict HONEST NEGATIVE — sign reverses vs the paper.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily OHLCV 2015-01-02–2026-10-09, 786 tickers). Price returns (no dividends).
- PIT membership via `data.investable_universe.members_on("sp500", date)`; price ≥ $5 at formation.
- VW modes: market cap = month-end close × latest PIT quarterly shares (`data/fundamentals_pit_q.csv`).

## Signals (formation at month-end f, held through month f+1)

- For each stock, the trailing 12 months of daily returns (252 trading days, ≥180 valid obs):
  - VaR1 / VaR5 = −(1st / 5th percentile of daily returns).
  - ES1 / ES5 = −(mean of daily returns at/below the VaR threshold).
  - Higher value = greater left-tail risk (paper convention).
- Decile sort on each measure; long the lowest-tail-risk decile / short the highest-tail-risk decile.

## Modes (one row per mode; modes are never collapsed)

| Mode | Signal | Weighting |
|---|---|---|
| `var5_ew` | VaR5 | EW |
| `var5_vw` | VaR5 | VW |
| `es5_ew` | ES5 | EW |
| `es5_vw` | ES5 | VW |
| `var1_ew` | VaR1 | EW |
| `es1_ew` | ES1 | EW |

## Portfolio construction

- 1-month hold; monthly rebalance; legs each sum to 1 (dollar-neutral).
- No transaction costs.

## Validation (2026-10-24, S&P 500 PIT, N=129 months) — HONEST NEGATIVE

Paper (CRSP 1962–2014): H−L abnormal return −0.94%/mo (t=−4.42), i.e. long-low / short-high earns +0.94%/mo.

| Mode | Ours mean spread (L−H) | t-stat | Paper implied L−H |
|---|---|---|---|
| var5_ew | −1.15%/mo | −1.70 | +0.94%/mo |
| var5_vw | −1.42%/mo | −1.84 | +0.94%/mo |
| es5_ew | −1.05%/mo | −1.59 | +0.94%/mo |
| es5_vw | −1.19%/mo | −1.46 | +0.94%/mo |
| var1_ew | −1.02%/mo | −1.68 | +0.94%/mo |
| es1_ew | −0.92%/mo | −1.63 | +0.94%/mo |

All six modes agree: the sign REVERSES on S&P 500 large caps in 2016–2026 — high-tail-risk stocks outperformed. The paper's effect lives in small caps and 1962–2014; here the left-tail risk premium is positive. Plausible mechanism: COVID-crash and 2022-bear rebound — the names that crashed hardest rebounded hardest (the short leg), while the low-tail long leg lagged the recovery.

## Results

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| var5_ew | −16.08% | −0.519 | −85.02% |
| var5_vw | −19.82% | −0.562 | −91.21% |
| es5_ew | −14.88% | −0.486 | −81.92% |
| es5_vw | −18.11% | −0.445 | −88.46% |
| var1_ew | −14.23% | −0.512 | −80.72% |
| es1_ew | −12.82% | −0.497 | −76.86% |

## Not implemented

- Tail-fatness conditioning (anomaly "lives only in the low tail-fatness group" per the brief): the exact tail-fatness measure and breakpoints could not be verified from readable sources — no conditioning mode was built rather than inventing one.
- Korean follow-up (Eom, Eom & Park 2023, IRFA 87): data-gated, logged in REJECTED.md (no Korean panel).
