# Algorithm Strat: Country Economic Momentum — Dahlquist & Hasseltoft (2020) (countrymom)

Source: Dahlquist & Hasseltoft, "Economic Momentum and Currency Returns", Journal of Financial Economics 136(1), 152–167 (2020), DOI 10.1016/j.jfineco.2019.09.002; working paper: Swedish House of Finance Research Paper No. 16-14, SSRN 2579666 (Mar 2019).
Literature: `docs/literature/dahlquist_hasseltoft_2020_economic_momentum/` (source.md only — the working-paper PDF could not be downloaded: super.so 403, SSRN JS challenge, ZORA HTML error page; full text was read via browser.open from the assets.super.so mirror, 2026-10-27).
Build: `research/sandbox/sandbox_strategy_countrymom.py`.
Status: sandbox only. LABELED G10 RECONSTRUCTION (9 traded currencies vs the paper's 21; CIP forward proxy instead of 1M forwards; monthly EWMA vol instead of daily), verdict PARTIAL — structure replicates, headline magnitude and the subsumption claim do not under the paper's stated 3-month information lag.

## Data

- `data/countrymom_macro.csv` — five OECD MEI series per country, pulled from DBnomics (OECD MEI, same underlying dataset the paper uses; FRED's OECD mirror is partial under stable IDs — no monthly IP for AUS/NZL/CHE, no usable retail-trade index IDs, PPI index IDs resolve only to frozen vintages, EA19 has no CPI/unemployment in MEI). Builder: `data/pull_countrymom_macro.py`, registered in `data/ensure_cache.py`. Series (MEI subjects): IP `PRINTO01.IXOBSA` (s.a. index), retail sales `SLRTTO01.IXOBSA` (volume, s.a.), unemployment `LRHUTTTT.STSA` (s.a. rate %), CPI `CPALTT01.IXOB` (n.s.a. index), PPI `PIEAMP02.IXOB` (manufacturing, domestic, n.s.a.). Quarterly-only in MEI (repeated to monthly, as the paper does): AUS/NZL for IP/retail/CPI/PPI; NZL/CHE for unemployment.
- `data/countrymom_fx.csv` — month-end spot USD/foreign (FRED DEX daily via repo cache `data/fx_g10_spot_daily.csv`; EUR = DEM pre-1999 via FRED `EXGEUS`, DEM/USD inverted, ×1.95583 DEM/EUR) and 3M rates (repo cache `data/fx_g10_rates3m.csv`, IR3TIB01 panel; DEM 3M `IR3TIB01DEM156N`; JPY T-bill `INTGSTJPM193N` spliced to MEI interbank from 2002-04). Builder: `data/pull_countrymom_macro.py`, registered in `data/ensure_cache.py`.
- Coverage (macro, first/last): AUD IP 1974-07Q, RS 1983-07Q, UN 1978-02, CPI 1948-07Q, PPI 1968-07Q; CAD IP 1961-01, RS 1991-01, UN 1955-01, CPI 1914-01, PPI 1956-01; DEU IP 1958-01, RS 1955-01, UN 1991-01, CPI 1955-01, PPI 1955-01; EUR IP 1975-07, RS 1995-01, CPI 1996-12 (HICP), PPI 1995-01; JPY IP/RS/UN/CPI 1955-01, PPI 1960-01, CPI ends 2021-06; NZD IP 1977-04Q, RS 1963-01Q, UN 1986-01Q, CPI 1914-04Q, PPI 1960-01Q; NOK IP 1955-01, RS 1960-01, UN 1989-01, CPI 1955-01, PPI 1977-01; SEK IP 1959-01, RS 1960-01, UN 1983-01, CPI 1955-01, PPI 1975-01; CHF IP 2010-10, RS 1955-01, UN 1999-04Q, CPI 1955-01, PPI 2002-06; GBP IP 1948-01, RS 1957-01, UN 1983-01, CPI 1955-01, PPI 1957-01. Macro ends 2022-12 (PPI) to 2023-12 (CPI/UN); EUR HICP runs to 2026-09.
- Substitutions (documented, never silent): S1 EUR CPI = Eurostat HICP via FRED `CP0000EZ19M086NEST` (EA19 has no CPI in MEI). S2 JPY 3M rate = T-bill splice pre-2002-04. S3 CHF 3M rate starts 1999-07 → CHF enters only then. S4 EUR activity = IP+retail only from 1999 (no EA19 unemployment in MEI; German unemployment used through 1998-12 while the leg is Germany). S5 JPY CPI ends 2021-06 → JPY inflation leg fades after 2021-09.
- Universe: 9 traded currencies AUD, CAD, EUR (DEM pre-1999), JPY, NZD, NOK, SEK, CHF, GBP; USD is the home currency. Backtest window is data-bound: 1971-02 → 2024-04 (n=638 months; carry runs to 2026-09, n=667).

## Signals (formation at month-end t, held through month t+1)

- Fundamental indices (paper Sec. 2.2): each index cumulates the equal-weighted average monthly growth rate of its components. Activity index = IP, retail sales, inverse of unemployment (unemployment growth enters with a minus sign). Inflation index = CPI, PPI. Monthly growth = log difference of the level; quarterly series are repeated to monthly before differencing (so 2 of 3 months have zero growth). A month in which no component has a growth observation leaves the index level NaN (currency drops out — a fillna(0) version that extended levels flat past their data end was found and fixed in-session, 2026-10-27).
- Trend measure (paper Sec. 3.1): `z_{c,i,l,t} = ln(X_{c,i,t}) − ln(X_{c,i,t−l})`, lookbacks l = 1–60 months, indices i ∈ {activity, inflation}.
- Information lag (paper fn 6): portfolios formed at t use index values through t−3 (first weights May 1976 from Jan–Feb 1976 growth; returns from Jun 1976). Implemented as `z = L_{t−3} − L_{t−3−l}`.
- Excess return (paper eq. 2, CIP proxy — labeled deviation D2): `R_{c,t+1} = (S_{c,t+1} − F_{c,t})/F_{c,t}` in the paper (1M forwards); ours `rx = dlog(spot) + (r_f − r_US)/1200` from 3M rates (repo CIP convention, as in `pull_fx_g10.py` and `sandbox_strategy_fxmvfactors.py`).
- A currency can only be ranked at formation month t if its holding-month return rx[t+1] exists (the paper's Appendix Table 1 begin/end logic; e.g. CHF first forms 1999-07). Without this, pandas sum() turns all-NaN products into 0.0 returns for months before a currency's FX data exists (found and fixed in-session).

## Modes (one row per mode; modes are never collapsed)

| Mode | Substrategies | Note |
|---|---|---|
| `combo` | 120 (2 indices × 60 lookbacks) | Headline mode; paper's G10 combo |
| `activity` | 60 (activity × 1–60m) | Paper's activity combo |
| `inflation` | 60 (inflation × 1–60m) | Paper's inflation combo |
| `short` | 24 (both indices × 1–12m) | Paper's short-term combo |
| `medium` | 48 (both indices × 13–36m) | Paper's medium-term combo |
| `long` | 48 (both indices × 37–60m) | Paper's long-term combo |
| `carry` | — (benchmark) | Rank on forward premium `r_f − r_US`, dollar-neutral |

## Portfolio construction

- Each (index, lookback) substrategy: rank currencies by z; weights `w = κ_t (rank(z) − mean rank)`, κ scales to $1 long / $1 short, dollar-neutral (paper Sec. 3.2, Eq. 1, Asness–Moskowitz–Pedersen rank weighting). Currencies with NaN signals get zero weight; months with <2 signals get zero. Monthly end-of-month rebalance.
- Aggregation (paper Sec. 3.2): the 120 substrategies are combined by inverse past volatility — the paper uses EWMA vol of strategy returns on daily spot returns (RiskMetrics λ=0.94, 3-year burn-in equal-weighted, fn 7). Ours uses MONTHLY EWMA vol (λ=0.94, 36-month burn-in equal-weighted, min 12 obs) — labeled deviation D8 (no daily data for the DEM leg). A substrategy with no vol yet takes the cross-sectional median vol that month (R4).
- Carry benchmark: same rank weighting on the forward premium (3M rate differential).
- No transaction costs (paper's headline Sharpes are gross too; the paper reports 10bp costs take the 21-country combo 0.70 → 0.64).

## Validation (2026-10-27, lag-3 headline, gross of costs, 1971-02 → 2024-04, n=638)

Paper (1976–2017): 21-country combo Sharpe 0.70 (activity 0.39, inflation 0.66; short 1–12m 0.43, long 37–60m 0.80; skew −0.65, excess kurtosis 2.92); carry 0.57, momentum 0.25, value 0.42. Combo alpha vs carry/mom/value 1.36%/yr = 58% of mean return (~2.34%/yr). Carry alpha 2.83%/yr → 0.99% and insignificant once combo added. G10 combo (Sec. 4.7, our target): Sharpe 0.55, skew −0.61, excess kurtosis 2.48.

| Mode | Ours CAGR | Ours vol | Ours Sharpe | Ours MaxDD | Paper Sharpe |
|---|---|---|---|---|---|
| combo | 1.31% | 4.25% | 0.33 | −24.55% | 0.55 (G10) / 0.70 (21-ccy) |
| activity | 0.92% | 4.99% | 0.21 | −28.78% | 0.39 |
| inflation | 1.56% | 6.44% | 0.27 | −27.74% | 0.66 |
| short | 0.37% | 4.07% | 0.11 | −24.97% | 0.43 |
| medium | 1.29% | 4.68% | 0.30 | −26.36% | — |
| long | 1.82% | 4.87% | 0.40 | −27.65% | 0.80 |
| carry | 3.02% | 7.70% | 0.43 | −30.27% | 0.57 |

Paper-window slice 1976-01 → 2017-03 (n=495): combo CAGR 1.78%, vol 4.44%, Sharpe 0.42, MaxDD −13.76% (1980-01 → 2017-03: Sharpe 0.45). Subperiods: first half 1976–1996 Sharpe 0.43, second half 1996–2017 0.41, post-paper 2017–2024 0.19 (n=84). Paper-window skew −1.02, excess kurtosis 4.91 (paper G10: −0.61 / 2.48). Worst months: 1998-10 −7.39%, 2008-10 −6.92%, 1984-07 −5.06%. Best: 1995-08 +4.80%, 2022-03 +3.34%, 2003-06 +3.24%.

Verdict PARTIAL: the structure replicates — long > medium > short, inflation > activity, stable across halves, Table-2-style predictive coefficient b = 0.09% per 1-SD weight vs the paper's 0.13% (n=5381 currency-months, ~70% of the paper's signal strength), weight-sign disagreement combo vs carry 32.3% (paper 38%), EW combo (no inverse-vol) Sharpe 0.34 (aggregation is not the problem) — but the level is ~60–75% of the paper's G10 Sharpe and the headline subsumption claim FAILS: combo ~ carry alpha 0.29%/yr (t=0.56, Newey-West Bartlett lags=6), beta 0.34 (t=8.51), R²=0.391; carry ~ combo alpha 1.62%/yr (t=1.78) — the reverse of the paper (combo alpha 1.36%/yr significant; carry alpha → 0.99% insignificant).

Lag sensitivity (same code, LAG_M varied): paper-window Sharpe 0.56 at lag 0 (CAGR 2.35%), 0.51 at lag 1, 0.42 at lag 3. The paper's G10 0.55 is reproduced almost exactly at lag 0 (also short 0.42 vs paper 0.43, activity 0.40 vs paper 0.39), so the paper's headline numbers behave like a ~0–1 month effective information lag, contrary to fn 6's "small impact" remark for the 3-month lag. At lag 0 the carry control also softens (combo alpha 0.76%/yr, t=1.47; carry alpha after combo 1.25%/yr, t=1.26, insignificant — matching the paper's subsumption in the weak sense). The lag-3 headline above is the faithful implementation of the paper's stated rule; the lag-0 result is a documented sensitivity, not the headline.

## Results

| Mode | Mean | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| combo | +0.11%/mo | 1.31% | 0.33 | −24.55% |
| activity | +0.08%/mo | 0.92% | 0.21 | −28.78% |
| inflation | +0.13%/mo | 1.56% | 0.27 | −27.74% |
| short | +0.03%/mo | 0.37% | 0.11 | −24.97% |
| medium | +0.11%/mo | 1.29% | 0.30 | −26.36% |
| long | +0.15%/mo | 1.82% | 0.40 | −27.65% |
| carry | +0.25%/mo | 3.02% | 0.43 | −30.27% |

Drawdown anatomy (observed): (1) 1973-05 → 1976-11, −24.55%, recovered 1990-05 — post-Bretton-Woods grind, thin early cross-section; (2) 2008-07 → 2009-01, −13.76%, NOT recovered by 2024-04 (equity 1.993 vs ATH 2.153) — GFC unwind; post-GFC the strategy is essentially flat (+7.3% over 15.25y); (3) 1998-07 → 1998-12, −10.41%, recovered 2002-03 — LTCM/Russia crisis reversal.

## Implementation notes (deviations from the paper, labeled)

- D1: 9 traded currencies vs the paper's 21 (target is the paper's own G10 Sharpe 0.55).
- D2: 1M forwards → CIP proxy from 3M rates.
- D3: FRED DEX spot + DEM splice (×1.95583).
- D5: PPI = manufacturing PPI (PIEAMP02; the paper does not name the sub-aggregate in the main text).
- D8: daily EWMA vol → monthly EWMA vol (λ=0.94, 36m burn-in EW).
- D9: gross of costs.
- D10: window is data-bound (1971-02 → 2024-04).
- R1: index built by cumulating the equal-weighted average monthly growth rate (paper-literal; handles quarterly repeats, per-month partial availability, and the DEU→EUR splice with no level jump).
- R4: substrategy with no vol yet takes the cross-sectional median vol.
- Bugs found and fixed in-session (2026-10-27): (a) EUR spot splice unit error — DEM values needed ×1.95583 (without it the Dec-1998→Jan-1999 log change read +64% instead of the true −2.96%); (b) availability bug — pandas sum() of all-NaN products yields 0.0, creating fake zero returns for months before a currency's FX data existed (fixed by masking signals by next-month rx availability); (c) index cumsum fillna(0) extending levels flat past their data end, creating a degenerate 2024–26 tail (currencies ranking on z=0.0) — fixed by plain cumsum so dead currencies drop out.
