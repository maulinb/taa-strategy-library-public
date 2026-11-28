# "Leverage for the Long Run" — attribution note (2026-10-18)

## Finding: NOT a Tony Cooper strategy — do not rebuild

A task brief described "Tony Cooper 'Leverage for the Long Run' (200-day MA +
leveraged ETF)" as distinct from Gayed & Bilello (2016). Investigation shows
this is a misattribution:

1. **SSRN 2741701 is Gayed & Bilello**, not Cooper: "Leverage for the Long Run —
   A Systematic Approach to Managing Risk and Magnifying Returns in Stocks"
   (Michael A. Gayed & Charlie Bilello, 2016 Charles H. Dow Award winner).
   SSRN page confirms: "Gayed, Michael, Leverage for the Long Run ... (September
   17, 2026). Original research: 2016 Charles H. Dow Award Winner."

2. **The Seeking Alpha article** (id 4226165, "The Trading Strategy That Beat
   The S&P 500 By 16+ Percentage Points Per Year Since 1928") describes the
   same paper: "a trend-following strategy that has shown significant
   alpha/excess returns when paired with leveraged S&P 500 and Nasdaq 100
   ETFs. The most widely studied implementation of the strategy beats the S&P
   500 by an astonishing 16 percentage points per year." The 16pp figure
   matches the paper's Table 8: 3x LRS annual alpha of 16.0% (Oct 1928–Oct
   2015). Paywalled (403); could not verify byline, but the strategy content
   is unambiguously the Gayed/Bilello LRS.

3. **Tony Cooper** (Double-Digit Numerics) is known for "Easy Volatility
   Investing" (XIV/VXX systems) and general leverage research ("How Much
   Leverage Is Optimal?", fa-mag). No distinct Cooper "Leverage for the Long
   Run" 200-day-MA leveraged-ETF strategy could be found.

4. **Already in the library**: `strategy_gayedlrs.py` implements the Gayed &
   Bilello LRS (200-day SMA filter; `gayedlrs_sso` = 2x S&P 500/SSO vs BIL;
   `gayedlrs_qqq` = 2x Nasdaq-100/QLD vs BIL). Building from the Seeking Alpha
   summary would be a duplicate.

## Paper's Table 8 (Oct 1928–Oct 2015, 200-day LRS, 1%/yr leverage fee)

| Metric | S&P 500 | 1.25x LRS | 2x LRS | 3x LRS |
|---|---|---|---|---|
| Annual return | 9.1% | 12.5% | 19.1% | 26.8% |
| Annual vol | 18.9% | 15.5% | 24.9% | 37.3% |
| Sharpe | 0.30 | 0.53 | 0.51 | 0.47 |
| MaxDD | −86.2% | −59.0% | −78.7% | −92.2% |
| Annual alpha | 0.0% | 6.0% | 10.8% | 16.0% |

## Related
- arXiv 2504.20116 (Hsieh, Chang & Chen, 2025): "Compounding Effects in
  Leveraged ETFs: Beyond the Volatility Drag Paradigm" — saved as
  `arxiv-2504_20116_leveraged_etf_compounding.pdf`. LETF performance depends
  on return autocorrelation, not just volatility drag; daily-rebalanced LETFs
  enhance returns in momentum-driven markets.
