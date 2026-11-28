# Algorithm Strat: Chronological Turnover Ordering — CTO, Li (2024) (cto3)

Source: Yihan Li (2024), "Trading on trends: How the ordering of historical volume predicts Chinese stock returns?", *International Review of Financial Analysis* 95(PC), 103518, DOI 10.1016/j.irfa.2024.103518.
Literature: `docs/literature/li_cto3_2024/` (source.md and page-text.md; NO PDF — Elsevier paywall; design and headlines verified from the ScienceDirect article text).
Build: `research/sandbox/sandbox_strategy_cto3.py`.
Status: sandbox only. LABELED US-PIT ADAPTATION (S&P 500, 2016–2026), verdict honest NEGATIVE — the long–short CTO3 spread is zero-to-negative and the decile profile is flat; no ordering gradient transfers to US large caps.

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily OHLCV 2015-01-02–2026-10-09, 786 tickers; Volume = share volume). Price returns (no dividends).
- Daily turnover = daily Volume / PIT shares outstanding (latest quarterly filing, `acceptedDate` ≤ observation date, from `data/fundamentals_pit_q.csv`; step-function denominator). Shares panel built per ticker with `searchsorted` — a pivot + `reindex(method='ffill')` silently yields all-NaN because ffill propagates the value at the nearest preceding index label, which is NaN for a ticker with no filing that day (found and fixed during this build).
- PIT membership via `data.investable_universe.members_on("sp500", date)`; price ≥ $5 at formation; ≥70% valid daily turnover observations in the window.
- VW modes: market cap = month-end close × latest PIT quarterly shares outstanding.

## Signals (formation at month-end f, held through month f+1)

- CTO = Pearson correlation between past daily turnover and elapsed time since each turnover observation (elapsed largest for the oldest observation; `_corr_with_elapsed` copied exactly from `sandbox_strategy_cro.py`). High CTO = distant turnover high, recent turnover low.
- CTO3: daily turnover of the 3 calendar months ending at f (~63 trading days). CTO1: calendar month ending at f. CRO3: same 3-month window of daily price returns (return-ordering control).
- Execution: formation at month-end f on data through f; holding month is f+1, month-end close to next month-end close. Gross and net of 0.1% one-way slippage (net = gross − 0.20%/mo for long–short modes on full monthly re-sorts of both legs, − 0.10%/mo for long-only).

## Modes (one row per mode; modes are never collapsed)

| Mode | Signal | Weighting | Kind |
|---|---|---|---|
| `cto3_ls_ew` | CTO3 | Equal weight | Decile long–short (paper rule) |
| `cto3_ls_vw` | CTO3 | Value weight (PIT mcap) | Decile long–short (paper rule) |
| `cto3_cro3_ew` | CRO3 | Equal weight | Decile long–short (return-ordering control) |
| `cto3_ls_ew_1m` | CTO1 | Equal weight | Decile long–short (1-month negative control) |
| `cto3_longonly_ew` | CTO3 | Equal weight | Long top decile only (investable) |

## Portfolio construction

- Deciles on eligible stocks at each month-end (median 475 names per formation); long top decile / short bottom decile; 1-month hold; monthly rebalance; legs each sum to 1 (dollar-neutral for LS modes).

## Validation (2026-10-24, S&P 500 PIT, gross)

| Mode | Ours mean | t-stat | Paper (China A-shares 2000–2021) |
|---|---|---|---|
| cto3_ls_ew | −0.14%/mo | −0.71 | CTO3 EW +1.479%/mo |
| cto3_ls_vw | −0.16%/mo | −0.49 | CTO3 VW +1.319%/mo |
| cto3_cro3_ew | +0.07%/mo | +0.22 | CRO3 EW +1.111%/mo |
| cto3_ls_ew_1m | +0.07%/mo | +0.35 | CTO1/CRO1 ineffective in China (non-monotonic) |
| cto3_longonly_ew | +0.75%/mo | +1.69 | — (investable variant, no paper number) |

Directional checks (paper): CTO3 > CRO3 — NO (−0.14% vs +0.07%); CTO3 (3m) > CTO1 (1m) — NO (−0.14% vs +0.07%); EW > VW — YES (−0.14% vs −0.16%, both negative). The decile profile is flat: top-CTO3 decile +0.75%/mo vs bottom decile +0.87%/mo mean next-month return. Net of 0.1% one-way slippage all four LS modes are negative (−0.34%, −0.36%, −0.13%, −0.13%/mo).

Verdict honest NEGATIVE: the CTO3 long–short does not transfer to US S&P 500 large caps — the sign is wrong, the magnitude is ~−10% of the paper level, and two of the three directional checks fail. The 1-month control is not weaker than the 3-month rule here, and the return-ordering control (CRO3) is not weaker than CTO3, the opposite of the paper's China ordering. The long-only top decile (+0.75%/mo, Sharpe 0.497) is just a diversified large-cap basket earning the market's mean return, not a CTO edge (bottom decile earns more). Likely causes: S&P 500 turnover is dominated by index flows rather than the attention-driven trading the paper's mechanism needs, and the China effect is a retail-attention phenomenon in a market with far wider turnover dispersion.

## Results (gross; net of 0.1% one-way slippage in parentheses)

| Mode | N | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| cto3_ls_ew | 139 | −1.97% (−4.30%) | −0.209 (−0.510) | −35.09% (−46.49%) |
| cto3_ls_vw | 139 | −2.86% (−5.18%) | −0.144 (−0.320) | −48.82% (−50.80%) |
| cto3_cro3_ew | 139 | −0.01% (−2.39%) | 0.063 (−0.123) | −44.85% (−51.25%) |
| cto3_ls_ew_1m | 140 | +0.50% (−1.89%) | 0.102 (−0.200) | −24.83% (−35.73%) |
| cto3_longonly_ew | 139 | +7.64% (+6.36%) | 0.497 (0.431) | −31.80% (−32.03%) |

Worst months: cto3_ls_ew Jun 2020 −8.30% (post-COVID rebound, short leg rallied); cto3_ls_vw May 2026 −15.00%; cto3_longonly_ew Mar 2020 −22.81% (COVID crash, market beta).
