# Source — Cultural Calendars and the Gold Drift (Vojtko & Dujava, 2025)

- **Article:** Dujava, Cyril (Quantpedia), "Cultural Calendars and
  the Gold Drift: Are Holidays Moving GLD ETF?", July 2025.
- **URL:** https://quantpedia.com/cultural-calendars-and-the-gold-drift-are-holidays-moving-gld-etf/
  (read in full 2026-10-27; rule + window in text; Tables 1/3 and
  all equity curves are images).
- **Source paper:** per the QuantSeeker weekly recap, "Cultural
  Calendars and the Gold Drift: Are Holidays Moving GLD ETF?
  (Vojtko and Dujava)". The recap's summary figures (global
  strategy 2.3% p.a., Sharpe 0.71) are the only numeric targets
  available in text — they are SECONDARY, labelled as such.
- **Status:** not in the library before this build (grep for
  "cultural" / "gold drift" across root + sandbox found nothing).

## Claims captured (article text)

- Thesis: gold's dual role as wealth reservoir and status symbol
  means major wealth-oriented festivals produce concentrated
  buying pressure and a persistent drift in GLD, globally
  pervasive across four cultural zones.
- Festivals (bolded = in the strategy): Christmas and Easter
  (Christian); Eid al-Fitr and Eid al-Adha (Muslim); Diwali and
  Akshaya Tritiya (Hindu); Lunar New Year and Mid-Autumn Festival
  (East Asian).
- Festival dates from timeanddate.com, validated against
  Wikipedia. Sample Jan 2005 – Jul 2025, GLD from EODHD.
- Event window D−3/D−5 to D+3/D+5 for the initial analysis;
  simple strategy: buy close D−2, hold D−1, D0, D+1, liquidate
  close D+2, per region.
- All four regional strategies positive; Sharpe outstanding for
  Christmas; MaxDDs modest. Global "Global Holiday Drift" (long
  GLD inside any region's D−1 to D+2 window): Sharpe 0.71,
  slightly higher annualised return than the regional averages.
- Alternative wider window (D−2 to D+2) performs worse (more
  noise, higher vol, larger MaxDDs).

## Implementation built from this source

`sandbox_strategy_golddrift.py` — 5 modes (global headline +
4 regional). Festival dates frozen as literals (from the
`holidays` package v0.107, verified against known dates).
Validation vs the secondary 2.3%/0.71: global 0.95%/0.29 on the
article window; Christmas (+0.46%/window) and Lunar (+0.77%)
positive, Eid (−0.06%) and Diwali (−0.02%) not. Verdict: MIXED
(leans negative). See `docs/specs/golddrift.md`.
