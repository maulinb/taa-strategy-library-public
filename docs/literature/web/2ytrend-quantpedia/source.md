# 2-Year Notes Momentum: Extracting Term Structure Anomalies from FOMC Cycles

- **URL:** https://quantpedia.com/2-year-notes-momentum-extracting-term-structure-anomalies-from-fomc-cycles/
- **Authors:** Cyril Dujava / Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_2ytrend.py

## What the source claims

- Practitioner blog: Cyril Dujava, Quantpedia, "2-Year Notes Momentum: Extracting Term Structure Anomalies from FOMC Cycles" (2026; sample July 1990 - January 2026). Full text read at build time (2026-10-13). Thesis: the FOMC moves in long persistent hiking/easing cycles, so the front end of the Treasury curve carries exploitable directional drift; simple price trend filters on 2-year note futures capture it without forecasting the policy cycle. - Replication status: RULES VERIFIED from the full article text. Instrument: CME 2-Year Treasury Note futures (TU1), continuous series via first-of-month roll with backward-ratio adjustment, end-of-month (EOM) sampling, execution at closing prices. Signals: ROC with lookbacks {1,2,3,6,9,12,24} months (long when cumulative window return positive, sh
