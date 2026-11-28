# Durian & Vojtko — "Avoid Equity Bear Markets" (TrendYCMacro) — source record

- **Paper:** Ladislav Ďurian & Radovan Vojtko, "Avoid Equity Bear Markets
  with a Market Timing Strategy", SSRN 4397638 (26 pp., posted 4 Apr 2023,
  last revised 28 Jul 2023; revised version extends sample to Jun 2023).
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4397638
- **Full text (open):** Quantpedia 3-part series + "Revisiting" post —
  fetched in full 2026-10-23 for the watchlist recheck:
  - Part 1: https://quantpedia.com/avoid-equity-bear-markets-with-a-market-timing-strategy-part-1/
  - Part 2: https://quantpedia.com/avoid-equity-bear-markets-with-a-market-timing-strategy-part-2/
  - Part 3: https://quantpedia.com/avoid-equity-bear-markets-with-a-market-timing-strategy-part-3/?a=6080
  - Revisiting: https://quantpedia.com/avoid-equity-bear-markets-with-a-market-timing-strategy-revisiting-our-research/?a=6080
- **Status in library:** ALREADY BUILT + VERIFIED as root
  `strategy_trendycmacro.py` (paper map: "verified"; ours 8.18%/0.69/−19.35%,
  vol 11.88%, 2008-03-28→2026-10-09, vs authors' 6.59% excess / 0.56 /
  −25.13%, vol 11.87%, 1927–2023). The Quantpedia full text confirms the
  built rule matches the unbiased (HOUSE) version. This folder completes
  the literature record; no new build.

## Final rule (TrendYCMacro, unbiased version)

Monthly, month-end evaluation; universe = Fama-French MKT vs RF (library:
SPY vs BIL). Stay/enter long only per:

- **Trend** = Naive AND RR both positive:
  - Naive: MKT price > 200-day SMA.
  - RR(0.5, 0.5): Rachev ratio over latest 200 days > 1, where RR =
    CVaR of the α=0.5 best returns / CVaR of the β=0.5 worst returns
    (α = β = 0.5), on returns relative to rf.
- **YC**: 10-year Treasury yield > 3-month Treasury yield.
- **Macro signals** (each: YoY growth in prior month t−1 positive; FRED):
  RSALES (Real Retail Sales Growth), INDPROD (Industrial Production
  Growth), HOUSE (Housing Starts Growth — replaced the forward-biased
  Shiller-interpolated DIVIDEND signal in the Revisiting post).
- **Final rule:** long MKT iff (Trend AND YC both positive) OR (RSALES,
  INDPROD, HOUSE jointly positive). Practical condition from the
  Revisiting post: the macro leg only *maintains* a position — it is
  evaluated only if invested last month; re-entry requires the
  Trend+YC leg. Otherwise hold RF/cash.

## Published numbers (excess of RF)

- Unbiased TrendYCMacro, 1927–2023 (revised paper): ann. excess return
  **6.59%**, Sharpe **0.56**, MaxDD **−25.13%**, vol 11.87%, Calmar 0.26,
  time-in 66.67%.
- Original sample Apr 1927–Jun 2022 tables: TrendYCMacro 7.05% / 11.83%
  vol / −25.13% / Sharpe 0.60 / Calmar 0.28 / time-in 65.70%; MKT 6.56% /
  18.55% / −84.63% / 0.35; Naive 6.30% / 12.06% / −54.97% / 0.52.
  Component rows: Trend 5.91% / −42.87% / 0.51; RR(0.5,0.5) alone 6.57% /
  −50.63% / 0.50; NaiveYC 6.25% / −41.28% / 0.55; TrendYC 5.92% /
  −40.37% / 0.54.
