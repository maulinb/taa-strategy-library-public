# Source: Chibane, Dobrynskaya & Ouzan (2026), "Value booms"

- **Paper:** Chibane, Messaoud, Victoria Dobrynskaya & Samuel Ouzan, "Value
  booms", Journal of Banking & Finance 190(C), 2026.
- **DOI:** 10.1016/j.jbankfin.2026.107745 — PII S0378426626001196
- **Full text:** PAYWALLED (ScienceDirect). Captured 2026-10-21.
- **URLs:**
  - https://www.sciencedirect.com/science/article/pii/S0378426626001196
    (article page; abstract + introduction sections retrieved 2026-10-21)
  - https://ideas.repec.org/a/eee/jbfina/v190y2026ics0378426626001196.html
    (RePEc listing with the published abstract)
- **Precursor (empirics only):** Chibane & Ouzan (2019), "Value Bubbles",
  NEOMA working paper — its 1926–2018 findings (value premium ≈3×
  unconditional after negative market return; vanishes after positive) are
  subsumed by the 2026 paper. The DYNAMIC SWITCH is from the 2026 JBF
  version.

## Claims ledger (from the published abstract + retrieved sections)

1. The US value premium is approximately **three times its unconditional
   counterpart following two years of negative market returns**, whereas it
   **largely disappears following two years of positive market returns**.
   (ScienceDirect intro: "approximately three times its unconditional
   counterpart following two years of negative market returns, whereas it
   largely disappears following two years of positive market returns.")
2. The monthly value premium following sustained market losses is on
   average **three times higher than the unconditional value premium**.
3. **Value booms coincide with momentum crashes** (e.g. Jul/Aug 1932:
   momentum −90%, BE/ME value +142%); controlled for momentum exposure —
   the pattern is **not merely a manifestation of momentum crashes**
   (Daniel & Moskowitz 2016).
4. **Dynamic switching strategy (the implementable rule, Section 4):**
   invest in WML (winner-minus-loser momentum) when the **cumulative market
   return over the past two years is positive**, and in VMG (value-minus-
   growth, BE/ME) when this return is **negative**.
5. Over 1928–2022 the switching strategy delivers an **average annual
   return of 18.52%**, vs **5.51%** standard value, **13.92%** standard
   momentum, **9.59%** "combo" (equal-weighted value+momentum).
6. Risk-adjusted: switching produces the **highest Sharpe ratio** (with
   lagged-price BE/ME); the abstract states the switch **improves the
   Sharpe ratios of standard value and momentum strategies by over
   threefold and 60%, respectively**.
7. Robust across alternative value definitions (BE/ME with lagged and
   updated prices, D/P, long-term reversal, FE/ME of Gonçalves & Leonard
   2023), investor-sentiment measures, and international markets (20
   developed countries, Kenneth French library data).
8. Reconciliation: unconditional BE/ME premium weakened in recent decades
   (Fama & French 2021) — confirmed; but value stays economically
   meaningful when conditioned (esp. sentiment-conditioned FE/ME).

## Build notes

- The full text is paywalled; the sandbox implementation
  (`research/sandbox/sandbox_strategy_valueboom.py`) is a LABELED
  RECONSTRUCTION from the published abstract + the retrieved introduction
  sections + the 2019 precursor's empirics. The switch rule itself
  (two-year trailing market-return sign → WML vs VMG) is stated verbatim in
  the retrieved Section 4 text.
- In the sandbox build, VMG ≈ French HML and WML ≈ French UMD
  ("Mom"), and the market condition uses the cumulative total market
  return (Mkt-RF + RF).
