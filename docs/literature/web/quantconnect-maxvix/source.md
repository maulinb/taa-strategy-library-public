# The MAX Effect with VIX-Based Leverage Scaling — source record

- **Source:** QuantConnect Research #20886, "The MAX Effect with
  VIX-Based Leverage Scaling" (Derek Melchin / QuantConnect Research)
- **URL:** https://www.quantconnect.com/research/20886/the-max-effect-with-vix-based-leverage-scaling/
- **Underlying paper:** Bali, Cakici & Whitelaw (2011), "Maxing out:
  Stocks as lotteries and the cross-section of expected returns",
  Journal of Financial Economics 99(2), 427–446.
  DOI: 10.1016/j.jfineco.2010.08.014
- **Captured:** 2026-10-22 (full text fetched and verified line-by-line
  against the build spec the same day)
- **Access:** FREE, full text + code snippets published in the post.
- **Files here:** source.md (this ledger) + page-copy.md (full text
  capture) + paper-page.pdf (rendered capture of the page text).

## Claims ledger (verbatim from the post)

- Rule: monthly rebalance, first trading day, 08:00 ET. Universe: US
  equities with fundamentals; price > $5; market cap > $1bn; exclude
  REITs and depositary receipts; require 21-day average dollar
  volume ≥ $5m.
- Factor: MAX(5) = mean of the 5 largest daily returns over the
  trailing 21 trading days (adjusted prices).
- Portfolio: bottom-MAX decile, selection size =
  min(25, eligible // 10), equal-weight, long-only.
- Leverage overlay (QC's addition, not in Bali et al. 2011):
  L(VIX) = 1.5 if VIX ≤ 15; 1.5 − (VIX − 15)/15 × 0.5 for
  15 < VIX < 30; 1.0 if VIX ≥ 30. Re-checked intra-month on VIX
  crossings of 15/30 with pro-rata rescaling.
- Headline: Sharpe 0.57 (Jan 1998 – Jun 2026) vs SPY buy-and-hold
  Sharpe 0.335 over the same window. No CAGR/MaxDD headline.
- Robustness: grid top_returns 3–7 × portfolio size 15–35; 25/25
  cells beat SPY Sharpe; range 0.474–0.585; best region at
  top_returns 4–5 and size ~20.

## Bali et al. (2011) abstract (verbatim, RePEc, captured 2026-10-22)

"Motivated by existing evidence of a preference among investors for
assets with lottery-like payoffs and that many investors are poorly
diversified, we investigate the significance of extreme positive
returns in the cross-sectional pricing of stocks. Portfolio-level
analyses and firm-level cross-sectional regressions indicate a
negative and significant relation between the maximum daily return
over the past one month (MAX) and expected stock returns. Average
raw and risk-adjusted return differences between stocks in the
lowest and highest MAX deciles exceed 1% per month. These results
are robust to controls for size, book-to-market, momentum,
short-term reversals, liquidity, and skewness. Of particular
interest, including MAX reverses the puzzling negative relation
between returns and idiosyncratic volatility recently shown in
(Ang et al., 2006) and (Ang et al., 2009)."

Paper sample: Jul 1962 – Dec 2005, CRSP all-US stocks; original MAX
is the single maximum daily return (MAX(5) appears as a robustness
variant). Full text PAYWALLED (ScienceDirect) — no open PDF found
2026-10-22; see docs/literature/DOWNLOAD_LOG.md.

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_maxvix.py
  - maxvix_levered (as published) / maxvix_unlevered (1.0× control)
  - S&P 500 PIT, OHLCV panel 2015-02-27 → 2026-10-09 (the repo has
    no price+volume panel before 2015); deviations A1–A6 in the
    file docstring (cap filter proxied by membership; REIT via
    current-sector proxy; leverage financed at 0 with a 300bp
    sensitivity; leverage re-checked daily).
- Result: NEGATIVE on this stack — levered Sharpe (std, rf=0) 0.56
  vs SPY 0.73 same window (claimed gap +0.235, ours −0.17);
  low-minus-top MAX spread −14.21%/yr (t = −1.98), sign reversed vs
  the paper. Does not falsify the paper (1962–2005, all-US incl.
  small caps) or QC's full-universe run; falsifies portability to
  a large-cap universe in the 2015–2026 momentum-led bull.
- Validation: research/sandbox/data/maxvix_validation.csv
