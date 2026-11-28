# Source: Smirnov & Smirnov leveraged classic portfolio (via CXO Advisory)

- **Title (CXO, Oct 6, 2026 update):** "Classic Stocks-Bonds Portfolios with Leveraged ETFs"
- **Original source:** Mikhail Smirnov & Alexander Smirnov, March 2020 presentation package, "Robust Leveraged ETF Portfolios Extending Classic 40/60 Portfolios and Portfolio Insurance" (hosted on SSRN).
- **CXO URL:** https://www.cxoadvisory.com/volatility-effects/classic-stocks-bonds-portfolios-with-leveraged-etfs/
- **Capture date:** 2026-10-23. Free text saved alongside as `page-text.txt`.
- **paper-page.pdf:** NOT capturable in the worker environment (no wkhtmltopdf / headless Chromium / WeasyPrint / reportlab available). CXO's Oct 2026 findings are paywalled in any case; the free text (question, design, exact portfolio) is fully captured.

## The rule (complete, from CXO's free text)

A static, monthly rebalanced, partially 3X-leveraged portfolio:

- **40% TQQQ** (ProShares UltraPro QQQ, 3X Nasdaq-100)
- **20% TMF** (Direxion Daily 20+ Year Treasury Bull 3X)
- **40% TLT** (iShares 20+ Year Treasury Bond ETF, unleveraged)

Rebalance monthly back to 40/20/40. No signal, no timing — the regime work is done by the fixed mix of 3X equity + 3X long bonds + 1X long bonds. CXO's validation design (Oct 2026 update): monthly adjusted prices, February 2010 (TQQQ inception) through August 2026, rebalancing friction 0.5% of amount traded each month, Sharpe vs the average monthly 3-month T-bill yield.

CXO also notes a conservative variant from the Smirnovs' work: 20% TQQQ / 80% TLT, monthly rebalanced.

## Published numbers

**CXO's Oct 6, 2026 updated findings are PAYWALLED** (free text ends at "we find that:"). The numbers below are the Smirnovs' own results for this same focused portfolio as quoted in CXO's earlier FREE update of this article (Feb 5, 2021, captured via search snippet on 2026-10-23):

- Since mid-August 2005 (partly simulated, pre-inception for TQQQ/TMF): gross average annual return **24.5%**, annual volatility **22.8%**, maximum drawdown **−52%**.
- Since 2013: **32.0%** average annual return, **21.8%** volatility, MaxDD **−33%**.
- Since 2018: **39.2%** average annual return, **27.5%** volatility, MaxDD **−33%**.

Caveat: these are the authors' figures (the pre-2010 portion is simulated leveraged-ETF history), quoted by CXO in 2021 — they are the validation target a build would check against, alongside CXO's Feb 2010–Aug 2026 live-ticker window design.

## Feasibility note for our library (research lane's assessment)

- Trivially feasible: TQQQ, TMF and TLT are all in the repo's broad ETF daily panel from Feb 2010. Monthly rebalance, no fundamentals, no intraday data.
- Classification: this is a **static allocation, not a signal strategy** — its natural home is `lazy_portfolios.py` (as a mode/entry) or a small static strategy file. That placement call is Maulin's; the lane only flags that the exact 40/20/40 mix is absent from root strategies, the sandbox, and `lazy_portfolios.py` (verified by grep, 2026-10-23).
