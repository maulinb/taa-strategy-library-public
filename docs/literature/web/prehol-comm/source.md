# Source — Pre-Holiday Effect in Commodities (Dujava, Quantpedia, 2024)

- **Article:** Dujava, Cyril (Quantpedia), "Pre-Holiday Effect in
  Commodities", October 2024.
- **URL:** https://quantpedia.com/pre-holiday-effect-in-commodities/?a=6080
  (read in full 2026-10-27; rule + holiday list in text; all
  performance tables and equity curves are images).
- **Status:** not in the library before this build as a commodity
  strategy. The library's `strategy_preholiday.py` is the EQUITY
  pre-holiday effect (Ariel 1990, SPY, single pre-holiday day) —
  different universe, window, and source.

## Claims captured (article text)

- Hypothesis: increased demand for crude oil before U.S. holidays
  causes a short-term price drift (holiday fuel consumption).
- Universe: USO (from 2006-04-10) and UGA (from 2008-02-26);
  sample to 2024-08-30; Yahoo Finance adjusted closes.
- Holidays: 9 major U.S. holidays — New Year's Day, MLK Jr. Day,
  Presidents' Day, Memorial Day, Juneteenth, Independence Day,
  Labor Day, Thanksgiving Day, Christmas Day.
- D−4 to D−1 is the most profitable holding stretch (histogram
  D−5 to D+5); D+1 shows sell-off/profit-taking (not traded).
- Rule: enter long at close of D−5; hold D−4, D−3, D−2; exit at
  close of D−1.
- Qualitative results: USO equity curve "steadily rising with
  acceptable volatility"; worst drawdown "in the months leading
  to the 2022 Russian invasion of Ukraine, but surged afterwards";
  UGA "performance almost doubled, while risk metrics improved
  slightly" (less liquid, wider spreads).

## Implementation built from this source

`sandbox_strategy_preholcomm.py` — 2 modes (USO headline, UGA).
Published numbers are image-only: no numeric validation possible.
Directional prose checks pass (UGA ann. mean 2.03× USO; Sharpe
and MaxDD both better). Verdict: VALIDATED-STRUCTURAL.
See `docs/specs/preholcomm.md`.
