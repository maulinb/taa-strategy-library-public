# Dolvin & Foltice (2023) — "Using the Volatility Index (VIX) as a Trading Indicator"

**Source:** Steven Dolvin and Bryan Foltice, *Journal of Beta Investment Strategies*, Vol. 14, Issue 4 (2023), p. 81.
**PDF status:** Paywalled (pm-research.com). Rules reconstructed from the published abstract (pm-research) and the AAII summary of the paper (aaii.com, article 61391). See DOWNLOAD_LOG.md.

## The rule (from abstract + AAII summary)

- When VIX is **at or below** a threshold → 100% stocks (SPDR S&P 500 ETF, SPY).
- When VIX is **above** the threshold → 100% 10-year Treasury bonds.
- Sample: 2000–2021. Closing prices used. No taxes or transaction costs in the paper.
- Thresholds tested: 15 through 59.
- Findings: excess **risk-adjusted** returns across a wide range of thresholds (15–59). Excess **raw** returns at high thresholds (40–59) and at lower thresholds (17–24) — the latter dependent on using leveraged stock exposure (SSO 2x / UPRO 3x) to increase portfolio efficiency.

## Implementation notes

- Binary stocks↔bonds rotation on VIX level. Implement the base rule over a grid of thresholds (e.g. 15–59) plus the leveraged variants (SSO/UPRO in place of SPY at low thresholds) as separate modes.
- Benchmark: SPY buy-and-hold over the same window.
- Our backtest uses month-end signals (repo standard); the paper's exact rebalance frequency is not confirmed from the abstract — label as labeled reconstruction.
