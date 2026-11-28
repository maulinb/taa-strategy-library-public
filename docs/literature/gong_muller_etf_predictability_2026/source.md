# Source record — Gong & Müller (2026), "On the predictability of ETF returns with technical predictors"

- **Paper**: Zihan Gong & Sebastian Müller (Technische Universität München,
  TUM School of Management), "On the predictability of ETF returns with
  technical predictors", *Journal of Empirical Finance*, vol. 88 (2026).
- **Working paper**: SSRN 6725706, posted 6 May 2026, 52 pages.
- **URL**: https://dx.doi.org/10.2139/ssrn.6725706
- **Capture date**: 2026-10-19
- **Published version**: Journal of Empirical Finance, Volume 88, Issue C
  (2026), article S0927539826000447 (per IDEAS/RePEc listing).

## Full-text status (honest record)

The complete 52-page working-paper PDF is gated behind SSRN login:
anonymous requests to the SSRN delivery endpoint
(`papers.ssrn.com/sol3/Delivery.cfm/6725706.pdf?...`) return the abstract
page HTML, not the PDF (verified 2026-10-19 with curl; the saved
`abstract-page.html` in this folder is that response). No open copy was
found on the authors' TUM pages, ResearchGate, or arXiv after targeted
searches. **No `paper-page.pdf` is included for this entry** — this is a
documented gap, not an oversight. If Maulin (or a future run) obtains the
PDF via SSRN login, save it here as `paper-page.pdf` and upgrade the
sandbox build's SOURCE status from "labeled reconstruction" to "rule
replication".

## Verified claims (methodology triangulated from three independent sources)

1. SSRN abstract page (primary): Random Forest trained on technical
   indicators from international stock data; applied to rank ETFs by
   probability of outperformance. Long-short decile spread 0.76%/mo gross
   (t-stat = 2.76); 0.63% after market risk adjustment. Predictability
   strongest at short horizons, decays with longer holding. Volatility and
   momentum indicators contribute most. Stronger in less-efficient markets
   and lower-liquidity ETFs. Robust across portfolio construction methods
   and alternative models; OOS 2011–2022, extended to 2024.
2. "The ETF Portfolio Strategist: 13 MAY 2026" (etfps.substack.com)
   research review: 172 indicators in four families — momentum (e.g. rate
   of change), volatility, trend (e.g. exponential moving average),
   volume; volatility + momentum dominate, trend + volume add less. ~40
   years of individual stock data; 9,000+ international equity ETFs ranked;
   top 10% long / bottom 10% short each month; edge concentrated in the
   first month. China ETFs 0.87% vs US ETFs 0.48%; low-liquidity ETFs 0.91%
   vs 0.52%. Cumulative LS return ~+150% by 2022, ~+300% through 2024.
3. QuantSeeker "Weekly Research Recap" summary: same headline numbers;
   "cross-sectional patterns in individual stocks appear to carry over
   into ETF returns."

## What was NOT verifiable (reconstruction choices in the sandbox build)

- The exact 172-indicator list (not public without the PDF).
- Random Forest hyperparameters and the exact refit cadence/window.
- Whether the target is a return regression or an outperformance
  probability classification (abstract says "probability of
  outperformance"; reviews describe return ranking — build uses
  next-month-return regression, documented).

## Local artifacts

- `abstract-page.html`: SSRN abstract page as served to anonymous users.
- `source.md`: this file.
- Sandbox implementation:
  `research/sandbox/sandbox_strategy_etf_rf.py` (labeled reconstruction).
