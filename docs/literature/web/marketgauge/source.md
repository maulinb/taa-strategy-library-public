# MarketGauge (Mish Schneider) — Economic Modern Family + Market Phases — source record

- **Vendor:** MarketGauge.com — Michele "Mish" Schneider, Chief Strategist.
- **Captured:** 2026-11-24 (pages crawled 2026-11-24 ~11:10 UTC).
- **Primary pages:**
  - Family membership: https://marketgauge.com/resources/the-modern-family-how-you-can-stay-on-the-right-side-of-the-market/
  - Phase definitions: https://marketgauge.com/glossary-of-terms/ (Market Phases section)
  - Phase exposition (Mish podcast summary, naming variant): https://bettersystemtrader.com/trading-market-phases-mish-schneider/
  - Live usage example (Mish's Daily, 2022-07-21): https://articles.stockcharts.com/article/articles-mish-2022-07-mishs-daily-the-modern-family-928/

## What is published

- **The Economic Modern Family (MarketGauge's own page):** "a combination of one market index and 5 varying sectors and groups" — six ETF members:
  - IWM — Russell 2000, "Grandpa/Granddad" (the one index; leading indicator for follow-through in SPY/QQQ/DIA)
  - XRT — Retail, "Grandma" (controls the family budget; consumer spending)
  - KRE — Regional Banks, "Prodigal Son" (financial-system health)
  - IYT — Transportation, "Tran" (supply vs demand; Dow-theory echo)
  - IBB — Biotechnology, "Big Brother" (speculative money flow / sentiment)
  - SMH — Semiconductors, "Sister" (innovation / tech trend)
  - "Cousin Crypto" (Bitcoin) is named the newest member on the current page.
  - SPY, DIA, QQQ are NOT family members — they are the other major indices the family is read against. ITB appears in some third-party lists but is NOT on MarketGauge's family page.
- **Market phases (MarketGauge glossary — the only exhaustive published definition set).** Six phases from the stack of the 50 DMA vs the 200 DMA and price vs each:
  - Bullish: 50 DMA over 200 DMA, price over 50 DMA.
  - Warning: 50 DMA over 200 DMA, price under 50 DMA and over 200 DMA.
  - Distribution: 50 DMA over 200 DMA, price under 200 DMA.
  - Bearish: 50 DMA under 200 DMA, price under 50 DMA ("the reverse of a Bullish Phase").
  - Recovery: 200 DMA over 50 DMA, price over 50 DMA and under 200 DMA.
  - Accumulation: 200 DMA over 50 DMA, price above the 200 DMA and 50 DMA.
  - The glossary preamble says phases depend on how the averages are "stacked and sloped" and where price sits, but the six per-phase definitions themselves contain NO slope test and NO numeric threshold.
- **Slope language exists elsewhere, narratively only:** the Little Big View help page and tutorials describe phases with slope colour ("positively sloped", "50 DMA starting to flatten", "50 DMA turning negative while the 200 DMA remains positive"). No slope window, lookback, or threshold is published anywhere we could find.
- **Naming variant (Better System Trader exposition of Mish's teaching):** the same six configurations are named Bullish / Caution / Distribution / Bearish / Warning / Recovery — i.e. BST "Caution" = glossary "Warning" (50>200, price under 50 DMA); BST "Warning" = glossary "Recovery" (50<200, price over 50 DMA, under 200 DMA); BST "Recovery" = glossary "Accumulation" (50<200, price over both). The configurations agree; two names differ. We use the glossary names (MarketGauge's own published glossary).
- **Usage:** the family is read as a whole — "a family that trades together tends to stay together"; phases gauge "how aggressive or not to be on the long or short side". Mish's Daily publishes per-member phase calls (e.g. 2022-07-21: SPY "Confirmed Recuperation Phase", family broadly in recovery). Proprietary companions (TSI — Trend Strength Indicator, Real Motion) are named but not defined.

## What is NOT public

- Any numeric threshold: no slope definition, no confirmation/persistence rule ("fake phase change" is discussed qualitatively — time at the breach, volume, context — with no coded rule), no aggregation rule across members, no exposure mapping from phases to positions, no rebalance frequency.
- No published track record for a phase-driven strategy exists to validate against (MarketGauge's published performance claims concern other products, e.g. ETF Sector Plus, not a Modern Family phase model).

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_modernfamily.py — LABELED RECONSTRUCTION (Vermeulen class): the published six members and the glossary's six positional phase definitions are implemented literally; everything downstream (phase scores, aggregation, exposure mapping, daily evaluation) is OUR mechanization, stated in the file and pre-registered before grading.
- Cousin Crypto excluded: no phase history for most of the sample and no crypto leg in the traded modes; documented in the spec.
- Data note: KRE and IBB are not in data/taa_prices.csv; they are pulled from Yahoo adjusted closes by research/sandbox/pull_modernfamily_members.py into research/sandbox/data/modernfamily_members_daily.csv (the strategy fails loudly naming that builder if the cache is missing).
- Full-page PDFs outstanding: no PDF tool in this environment; page copies (paper-page.md) saved instead.
