# Source — Tax Day Trade (Moffitt, 2017, via Quantpedia)

- **Source paper:** Moffitt, Steven, "The Tax Day Trade: An
  Efficient Market Anomaly" (February 2, 2017). SSRN. Abstract
  (EconBiz): "We present the 'Tax Day Trade,' a one day trade
  that gains an average of 1/2%."
- **Quantpedia:** the "Tax Day Trade" strategy page exists but is
  login-gated (Premium) — the rule and numbers below are from
  Moffitt's paper as summarised by QuantInsti (Marwood, "Tax Day
  Trade — A Seasonal Advantage"), Wyatt Investment Research
  (2017, "Profit From This Secret 'Tax Day' Market Trend") and
  MarketCheese ("Tax Day Anomaly in the US Stock Market",
  1980–2021 study). The Quantpedia composite article ("Combining
  Calendar Strategies into the Trading Portfolio", Mesicek, Feb
  2026) confirms the component and its small contribution.
- **Status:** not in the library before this build (grep for
  "payday" / "tax day" across root + sandbox + REJECTED.md found
  nothing).

## Claims captured (secondary summaries, in text)

- Rule: buy the S&P 500 at the close on tax day (usually April
  15) and sell at the close one day later. Average gain ~0.5%
  per trade since 1980; consistent since 1980, unattractive
  before 1980.
- Mechanism: IRA contributions — 1974 ERISA established IRAs;
  1981 Kemp-Roth allowed all working taxpayers to create them.
  Last-minute contributors flood brokers on tax day; brokers
  place the orders the next day.
- Wyatt (2017): average daily gain 0.66% over 20 years, 0.30%
  over 10 years, 0.23% over the past 5 years; up-day probability
  70%, 70%, 80%. April 14–16 also bullish.
- Tax Day rule (Wikipedia "Tax Day", legalclarity.org): Apr 15,
  moved for weekends and D.C. Emancipation Day (Apr 16, observed
  since 2005) — Apr 15 Mon–Thu → Apr 15; Sun → Tue Apr 17;
  Fri → Mon Apr 18; Sat → Tue Apr 18. Exceptions: 2005 (IRS
  forgot the Emancipation shift — deadline stayed Apr 15);
  2020 → Jul 15, 2021 → May 17 (COVID).

## Implementation built from this source

`sandbox_strategy_taxday.py` — 2 modes (GSPC headline, SPY
tradable). Validation vs published: per-trade mean +0.44% vs
~+0.5%; win 65.8% vs 70%; Wyatt splits bracketed. Post-2017 the
edge is negative (−0.18%/trade). Verdict: PARTIAL.
See `docs/specs/taxday.md`.
