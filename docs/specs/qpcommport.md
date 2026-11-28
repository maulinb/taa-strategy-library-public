# Algorithm Strat: Commodity Portfolio Strategy for a 2026 Inflationary/Supply-Shock Regime — Quantpedia (Mesicek, Mar 2026) (qpcommport)

Source: Quantpedia blog, Mar 2026, "Commodity Portfolio Strategy for a Potential 2026 Inflationary and Supply Shock Regime" (David Mesicek).
Literature: `docs/literature/web/qp-commodity-portfolio-2026/` (source.md + article.md text capture + paper-page.pdf text-rendered capture).
Build: `research/sandbox/sandbox_strategy_qpcommport.py`.
Status: sandbox only. REPLICATION VERIFIED on the article's ~10-year window (see Validation); full-history numbers are much weaker — see Window-sensitivity flag. Do NOT promote without noting the flag.

## Universe

10 single-commodity ETFs, one per role (per-algorithm ticker roles; the mode registry carries role → ticker):

| Role | Ticker | Fund |
|---|---|---|
| CANE | CANE | Teucrium Sugar Fund |
| CPER | CPER | United States Copper Index Fund |
| CORN | CORN | Teucrium Corn Fund |
| GLD | GLD | SPDR Gold Shares |
| PALL | PALL | abrdn Physical Palladium Shares ETF |
| PPLT | PPLT | abrdn Physical Platinum Shares ETF |
| SLV | SLV | iShares Silver Trust |
| SOYB | SOYB | Teucrium Soybean Fund |
| USO | USO | United States Oil Fund |
| WHEAT | **WEAT** | Teucrium Wheat Fund — the article prints "WHEAT", but no such ticker exists; the tradable ticker is WEAT (verified Oct 2026). Any rebuild downloading "WHEAT" will fail. |

Point-in-time membership: all 10 ETFs exist from 2011-11-15 (CPER, the youngest). Signals require full lookback history; no partial-window warmup. Common first-signal dates: momentum/vol-targeted 2012-11-30, MA-24m 2013-11-29, EW benchmark 2011-11-30.

## Data

- Daily adjusted closes, Yahoo Finance, cached per ticker as `data/{T}_daily.csv` (gitignored regenerable caches; the strategy downloads via yfinance and caches on first use, following `strategy_commdualmom.py`). FMP was rate-limited (HTTP 429) at build time, so the build uses the yfinance path; the FMP key mechanism in `run_all_strategies.py` remains the repo's preferred source when it is not rate-limited.
- Panel hygiene (repo convention): leading NaNs (pre-inception) stay NaN; no forward-filling of prices before inception; weekday bars only; duplicate index rows dropped.

## Signals

All decisions are made at the month-end close (last trading day of the calendar month) and held for the whole next month; execution is at the EOM close via the standard `B.shift(1)` convention (weight set on the EOM bar, applied to the next day's return).

- **12-month momentum** (Top-3 / Top-4): `ROC12 = month-end close / month-end close 12 months earlier − 1`. Rank all 10 ETFs by ROC12 descending (`method="first"` tie-break); hold the top M. No absolute trend veto in these modes (unlike commdualmom).
- **MA filter** (MA-24m): `SMA24 = trailing 504-trading-day mean of daily closes`, sampled at month-ends. Hold every ETF whose month-end close is strictly above its SMA24. If none pass, hold all cash at 0%.
- **Vol targeting** (Top-2): at each month-end, trailing 252-trading-day realised vol per ETF, annualised (`std(daily returns) × sqrt(252)`); `scale = 10% / vol`. The scale is fixed at month-end and applied to the next month's daily returns. Ranking uses the trailing-12-month return of the vol-scaled series (cumulative product of scaled daily returns, month-end sampled, 12-month shift). Capital weight per selected ETF is `(1/M) × scale`; the residual sits in cash at 0%. The portfolio is NOT re-levered back to 10% — the per-asset target is the only scaling.
- **EW benchmark**: 10% in each of the 10 ETFs, rebalanced monthly (not drifted buy-and-hold).

Costs: 0 bps transaction costs, 0% risk-free rate — exactly as the article's tables.

## Modes (one row per mode; modes are never collapsed)

| Mode | Kind | Parameters |
|---|---|---|
| `comm_ew` | EW benchmark | 10 ETFs × 10%, monthly rebalance |
| `comm_top3` | 12m momentum | Top 3, equal-weight |
| `comm_top4` | 12m momentum | Top 4, equal-weight |
| `comm_top2_voltarg` | 12m momentum + vol targeting | Top 2 by vol-scaled 12m return; weight (1/2) × scale_i, scale = 10% / trailing-252d vol |
| `comm_ma24` | MA filter | Hold ETFs above trailing 504-trading-day SMA, equal-weight |

## Portfolio construction

- Monthly target weights decided at each month-end close; expanded to daily by forward-fill; held for the whole next month.
- Momentum modes are always fully invested (relative ranking always picks M leaders — there is no cash fallback). MA mode can go 100% cash. Vol-targeted mode is partially in cash by construction (capital weight `(1/M) × scale`, scale usually < 1).
- No leverage, no shorting, no transaction-cost model.

## Validation (2026-10-27, Yahoo adjusted closes, EOM-close execution)

The article does not state its backtest window. A window scan (start dates 2012–2021, end 2026-02-27) identifies it as a ~10-year window starting late 2015 (best fit 2015-10-31; 2015-12-31 and 2016-01-31 score equally closely — consistent with Quantpedia's 10-year tool default for a Mar 2026 article). Ours vs published (CAR / vol / Sharpe / MaxDD), window 2015-10-31 → 2026-02-27:

| Mode | Ours | Published | Δ |
|---|---|---|---|
| comm_ew | 7.40% / 15.03% / 0.55 / −26.95% | 7.39% / 15.42% / 0.48 / −26.95% | CAR exact, MaxDD exact |
| comm_top3 | 14.82% / 22.88% / 0.72 / −30.81% | 16.17% / 22.32% / 0.72 / −31.41% | CAR −1.4pp, Sharpe exact |
| comm_top4 | 13.51% / 20.88% / 0.71 / −26.20% | 15.72% / 20.73% / 0.76 / −26.30% | CAR −2.2pp, MaxDD exact |
| comm_top2_voltarg | 8.32% / 9.42% / 0.89 / −11.84% | 8.68% / 9.68% / 0.90 / −11.85% | all within 0.4pp / 0.01 |
| comm_ma24 | 11.39% / 19.82% / 0.64 / −30.81% | 11.41% / 18.20% / 0.63 / −28.74% | CAR exact, Sharpe exact, vol +1.6pp, MaxDD −2.1pp |

Verdict: REPLICATION VERIFIED on the matched window. Residual gaps are consistent with EODHD-vs-Yahoo closes and exact start-date differences. Two implementation variants were tested for the MA filter (504-trading-day SMA on daily closes vs 24-month SMA on month-end closes) — results are identical to 0.2pp, so the choice is not load-bearing.

## Window-sensitivity flag (do not remove)

The published numbers are window-dependent. The same rules over the FULL available history (first signal → 2026-10-26) earn far less:

| Mode | Full history (first signal → 2026-10-26) |
|---|---|
| comm_ew | 1.67% / 14.83% / 0.19 / −52.67% |
| comm_top3 | 5.32% / 21.71% / 0.35 / −44.19% |
| comm_top4 | 4.06% / 20.44% / 0.30 / −50.83% |
| comm_top2_voltarg | 5.14% / 8.85% / 0.61 / −22.93% |
| comm_ma24 | 7.65% / 19.18% / 0.48 / −30.81% |

The article's window excludes the 2012–2015 commodity bear market. The published 16% momentum CARs do not survive extending the window back to inception. This is a property of the strategy and its window, not a build error. Any promotion or dashboard display must carry this caveat next to the headline numbers.

## Relationship to commdualmom (not a duplicate)

`strategy_commdualmom.py` implements a different Quantpedia (2026) article: dual momentum over 4 commodity basket ETFs (DBA/DBB/DBE/DBP) with an absolute SMA veto and lookbacks {3,6,9,12}. This build uses 10 single-commodity ETFs, no absolute SMA filter on the momentum modes, a standalone MA-filter mode, and a 10% vol-targeting layer. Different universe, different rule set — a variant/extension of the commodity-momentum family, verified by grep 2026-10-27 (no shared tickers, no overlapping mode names).
