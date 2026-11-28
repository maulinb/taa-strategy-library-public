# Algorithm Strat: Stop-Loss Momentum — Sadaqat, Butt & Demirer (2026) (stoplossmom)

Source: Sadaqat, Butt & Demirer (2026), "Risk Mitigation of Momentum Strategy Using Stop-Loss Rules", SSRN 7511970, DOI 10.2139/ssrn.7511970.
Literature: `docs/literature/sadaqat_butt_demirer_stoplossmom_2026/` (full 32 pp. SSRN PDF + source.md).
Build: `research/sandbox/sandbox_strategy_stoplossmom.py`.
Status: sandbox only. LABELED RECONSTRUCTION (S&P 500 PIT US analog, 2016–2026), verdict HONEST NEGATIVE — every stop threshold earns less than the no-stop control on US large caps, opposite to the paper's Asian-market result. Do not promote.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily OHLCV 2015-01-02–2026-10-09, 786 tickers). Price returns (no dividends).
- PIT membership via `data.investable_universe.members_on("sp500", date)`; price ≥ $5 at formation; ≥ 50 eligible stocks per formation month.
- VW mode: market cap = month-end close × latest PIT quarterly shares outstanding (`data/fundamentals_pit_q.csv`).

## Signals (formation at month-end f, held through month f+1)

- Formation: cumulative price return over months f−12..f−1 (11-month window, most recent month omitted). Quintile sort.
- Stop (checked daily within the holding month on cumulative return from the formation close): winner sold the first day cumret ≤ −theta; loser covered the first day cumret ≥ +theta. Exited proceeds earn 0 for the rest of the month (cash). Realized leg return = return to the exit day if stopped, else the full-month return.
- WML = mean(winner realized returns) − mean(loser realized returns), as in the paper.

## Modes (one row per mode; modes are never collapsed)

| Mode | Stop theta | Weighting |
|---|---|---|
| `sl15_ew` | 15% (paper headline) | EW |
| `sl10_ew` | 10% (Han et al. 2016 variant) | EW |
| `sl20_ew` | 20% (paper Table A1) | EW |
| `sl30_ew` | 30% (paper Table A1) | EW |
| `conv_ew` | none (conventional control) | EW |
| `sl15_vw` | 15% (paper headline) | VW |

## Portfolio construction

- Quintiles on eligible stocks at each month-end; long top quintile / short bottom quintile; 1-month hold; monthly rebalance; legs each sum to 1 (dollar-neutral).
- No transaction costs.

## Validation (2026-10-27, S&P 500 PIT, N=128 months, Mar 2016–Oct 2026)

| Mode | Ours mean spread | t-stat | Paper (LSEG Asian markets, 1992–2022) |
|---|---|---|---|
| sl15_ew | −0.10%/mo | −0.24 | Taiwan +2.8%/mo (t=11.29), SR 0.591 |
| sl10_ew | −0.12%/mo | −0.32 | — (Han et al. variant) |
| sl20_ew | −0.04%/mo | −0.08 | Taiwan +2.0%/mo (t=7.81), SR 0.409 |
| sl30_ew | −0.05%/mo | −0.11 | Taiwan +1.2%/mo (t=4.33), SR 0.226 |
| conv_ew | +0.09%/mo | +0.21 | Taiwan +0.3%/mo (t=0.94), SR 0.049 |
| sl15_vw | −0.09%/mo | −0.18 | — |

Paper cross-market SL WML: China +3.2%, Indonesia +5.2%, Malaysia +3.6%, Korea +5.3%/mo; 3-factor alphas +3.0% to +5.3%/mo; avg of 10 largest crashes −6.8% vs −19.3% conventional (Taiwan).

Verdict HONEST NEGATIVE: on US large caps the stop overlay is a cost, not insurance — every threshold underperforms the no-stop control and deepens MaxDD. Trigger rates (15%: 6.49% winners / 13.42% losers) are in the paper's ballpark (9.72% / 10.61%), so the mechanics fire correctly; the sign flip is a market difference. Mar 2020 hand-verified: 90.3% of winners tripped the stop; stopped WML +11.81% vs +15.87% unstopped.
Sibling build `sandbox_strategy_slmom.py` (Oct 24) implements the same paper with the same triggers but at-threshold exit pricing (+0.46%/mo) — the verdict flips on the fill assumption alone; see the docstring cross-reference in both files.

## Results

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| sl15_ew | −2.52% | −0.074 | −47.39% |
| sl10_ew | −2.62% | −0.097 | −44.41% |
| sl20_ew | −1.84% | −0.025 | −45.99% |
| sl30_ew | −2.01% | −0.032 | −46.65% |
| conv_ew | −0.36% | 0.064 | −37.43% |
| sl15_vw | −2.83% | −0.054 | −48.94% |

## Deviations (labeled)

- Universe S&P 500 PIT (paper: 5 Asian markets, 674–4,583 firms each); window 2016–2026; price returns; stop checked on daily closes (paper: "at any point in a month"); exited proceeds earn 0 (paper silent; Han et al. use T-bills); $5 price filter; no transaction costs.
