# Source — Correlation Acceleration (Mesicek / Quantpedia, 2026-11-06)

- **Author:** David Mesicek, Junior Quant Analyst, Quantpedia.
- **URL:** https://quantpedia.com/correlation-acceleration-detecting-market-stress-through-rising-etf-correlations/
- **PDF:** not obtainable. The source is an HTML article. No PDF was committed. Duplicate check: not strategy_correlation.py (Varadi / Roncalli / Choueifaty). See the strategy SOURCE section.
- **Fetched:** 2026-11-08. Full article text read. Page copy: `page-text.md` (captured 2026-11-09). No PDF; the page is the source.
- **Rule:** Nine sector ETFs (XLB XLE XLF XLI XLK XLP XLU XLV XLY). corr20 and corr60 are the average of the 36 pairwise Pearson correlations of daily returns. If corr20 > X * corr60 at the close, hold at most -1 SPY for the next session. As an overlay on +1 SPY the book goes flat. Signals do not stack.
- **Published overlay table (date range not stated):** SPY cumulative 823%, MaxDD -55.08%, vol 18.94%, Sharpe 0.52. X=1.15: cumulative 923.97%, MaxDD -39.44%, vol 17.17%, Sharpe 0.58. The article says not to treat one X as optimal; the region 1.12-1.25 is the reported robust band. X=1.17 and 1.19 are the peak cumulative cells and were not used as the headline.
- **Cash:** the combined-return identity is SPY_return + strategy_return, with strategy_return equal to 0 or -SPY. Flat earns 0.
