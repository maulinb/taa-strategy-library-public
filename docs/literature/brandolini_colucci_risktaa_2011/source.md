# Brandolini & Colucci (2011) — "A Risk Based Approach to Tactical Asset Allocation"

## Source record

- **Paper:** Dario Brandolini & Stefano Colucci (Symphonia Sgr),
  "A Risk Based Approach to Tactical Asset Allocation", November 2011
  (listed as Nov 28, 2011 by The Capital Spectator).
- **Type:** practitioner working paper (not peer-reviewed), hosted on SSRN.
- **Capture date:** 2026-10-19.
- **PDF status:** NO freely downloadable PDF found. Searched SSRN abstract
  pages, ResearchGate, author copies, and general web (8+ targeted
  searches 2026-10-19). The SSRN download sits behind its gate; the
  companion paper by the same authors is at
  https://papers.ssrn.com/abstract=1968117 (confirms their SSRN presence).
- **Best freely available summary (saved as paper-page.pdf in this folder):**
  CXO Advisory, "Stable Expected Shortfall Tactical Asset Allocation
  Framework" (Steve LeCompte, Dec 9, 2011):
  https://www.cxoadvisory.com/volatility-effects/stable-expected-shortfall-tactical-asset-allocation-framework/
  NOTE: paper-page.pdf is a rendering of that CXO Advisory summary page,
  NOT the paper itself. Kept per the paper-saving rule ("if gated, save
  the best freely available summary and note it").

## Claims (from the CXO Advisory summary of the paper)

- Purely risk-based TAA framework; the allocation variable is expected
  shortfall, re-estimated weekly per asset, to buffer volatility clusters.
- Universe (USD-denominated indexes): S&P 500, TOPIX, DAX, MSCI UK,
  MSCI France, Italy Comit Globale, MSCI Canada, MSCI Emerging Markets,
  Reuters-Jefferies CRB, Merrill Lynch U.S. Treasuries 7–10y.
- Strategic: 70% equities (GDP-weighted, GDP re-measured every 5 years) /
  10% commodities / 20% U.S. Treasuries.
- Tactical: each week, shift each equity/commodity asset's allocation
  partially to a risk-free alternative (U.S. treasuries or cash) "to the
  degree its one-month expected shortfall for the worst 5% of observations
  falls below a target of -6%". Rebalance simultaneous with signals.
- Costs: top-down annual TER 2% active vs 0.6% passive (per one author:
  ~0.7% trading frictions + 1.3% management fee).
- Sample: daily total returns as available (mostly since late 1980s),
  capital-gains-only before; 1974–1999 calibration, 2000–Aug 2011 OOS.
- Findings: improves OOS gross risk-adjusted returns for every asset
  class; diversified portfolio: equity-like returns, lower vol and
  drawdown; exactly one negative year net of costs (2002, -4.8%) vs four
  for the passive mix.
- CXO cautions: weekly multi-asset ES rebalancing is complex to implement;
  OOS period favorable to market timing ("The 2000s: A Market Timer's
  Decade?"); ES target / allocation spec may impound data-snooping bias;
  2% TER may understate real costs; index-vs-tradable tracking error.

## Cross-references

- Quantpedia "Asset Class Trend-Following" page, "Other papers" section:
  "Colucci, Brandolini: A Risk Based Approach to Tactical Asset
  Allocation" (abstract only):
  https://quantpedia.com/strategies/asset-class-trend-following
- The Capital Spectator listing (Dec 2011):
  https://www.capitalspectator.com/2011/12/page/4/
- paperswithbacktest/awesome-systematic-trading README multi-asset table:
  "A Risk Based Approach to Tactical Asset Allocation" — Sharpe 1.06,
  t-stat 6.4, vol 5.0%, 37 years tested
  (https://github.com/paperswithbacktest/awesome-systematic-trading).
  No implementation file exists in that repo's static/strategies/
  (verified via GitHub API 2026-10-19).

## Sandbox implementation

- research/sandbox/sandbox_strategy_brandolini_risktaa.py
  (LABELED RECONSTRUCTION — shift formula, GDP tables, cash-vs-Treasuries,
  and ES horizon scaling are documented assumptions; see file docstring
  deviations D1–D6).
