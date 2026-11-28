# QuanterLab — "Navigating Mean Reversion: Breaking Down the Base Mechanism" — source record

- **Article:** https://quanterlab.com/research/navigating-mean-reversion-breaking-down-the-base-mechanism
- **Title:** "Navigating Mean Reversion: Breaking Down the Base Mechanism" (subtitle: "RSI(2) mean reversion on the S&P 500, 2006 to 2025: dips, trading costs and the VIX")
- **Author:** Serhat Girgin (QuanterLab Research)
- **Registered:** Sep 24, 2026 (first walk); compiled Sep 26, 2026; study b345b7fc5960
- **Captured:** 2026-10-27
- **Full-page PDF:** not captured in this pass — no live-browser access in the sandbox build session; article copy saved as `article.md` (full text as fetched 2026-10-27).

## What the page claims

- Rule: PIT S&P 500 members, 2006–2025, one-year windows. Buy when RSI(2) < 10 AND close above 200-day MA; sell when close back above 5-day MA. Long only, buy at signal close. Each new dip takes 1/10 of free cash (book value), size held to exit; dips skipped when the book is full; a day's new dips share free cash equally.
- Variant arms: (a) every dip; (b) stressed-market dips only — VIX closed ≥ 20 the session before (level fixed from 1990–2005, when VIX averaged 19.45); (c) quiet slides — 3-day volume < 0.8× 50-day average volume and < half the fall overnight; (d) Hurst-exponent thirds over the prior year.
- Headline numbers (Table 1/2, 2006–2025): every-dip 14.2%/yr before costs vs SPY price 8.4% (Sharpe 0.92 pooled). At 0.1%/side costs every-dip keeps 3.6% (Sharpe 0.30) vs stressed-dips 5.1% (Sharpe 0.47) vs SPY 8.4% price (Sharpe 0.52). Stressed-dips cut trades ~70% (740/yr vs 2,480/yr). Quiet slides 1.3% at 0.1%/side; Hurst mean-reverting third 3.5%, trending third 2.7%.
- Lead concentrated in 2020–2022; excluding those years the two books grow at the same pace. In calm bull years the gated book sits almost idle (zero trades in 2017). In 2022 the gated book gained (+12.8%) while every-dip (−1.8%) and SPY (−19.9%) both lost. It did not protect in 2008 (−13.9% vs every-dip −12.0%).
- Post-dip bounce (Table 3, next-open): 20 days after a dip the stock was up +0.94% on average, only +0.06pp ahead of SPY. Stressed dips +2.13% vs calm dips +0.53% at 20 days. Most of the bounce is the market's.
- Paired comparison (Table 7): stressed led 12 of 20 windows; block bootstrap P(stressed beats every-dip) = 69.0%.
- Caveats (paper §4.2, carried verbatim into our docstring): edge is cost-fragile and 2020–2022-concentrated; prices leave out dividends for stocks and SPY alike; the book buys at the signal close (next open gives back a little); early-year vendor coverage is partial (345 members priced in 2006, 498 by 2021) which flatters early years; the VIX level was fixed pre-walk, not tuned; the stress design was registered after the first two designs were read (declared, trial count 12).
- SPY figures are PRICE-ONLY (no dividends) — labeled as such wherever quoted.

## Our replication

- Sandbox: `research/sandbox/sandbox_strategy_qlrsi2dips.py` (modes `ql_everydip`, `ql_stressed`, `ql_quietslides`, `ql_hurst`, `ql_hurst_trend`)
- Spec: `docs/specs/qlrsi2dips.md`
- Verdict (2026-10-27): GENUINELY WORKS as a replication — every paper claim tested reproduces on the 2015–2025 overlap window (our panel starts 2015; 2006–2014 not covered). At 0.1%/side: every-dip 4.39% CAGR / 0.37 pooled Sharpe / 2,482 trades/yr; stressed 6.86% / 0.65 / 617 trades/yr; SPY price 11.53% CAGR on our window. The strategy trails SPY after costs, exactly as the paper discloses.
- Promotion: NOT promoted — on Maulin's review. The VIX-gated mode (`ql_stressed`) is the interesting one.
