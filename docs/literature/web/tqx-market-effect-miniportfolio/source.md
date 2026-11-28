# Market Effect Mini-Portfolio (TradeQuantiX) — source record

Practitioner source (Substack newsletter, tradequantixnewsletter.com).
Three free posts form the "Market Effect" capstone series; the full
trading code is paywalled.

- **Part 1 — Holiday Seasonality (equities):**
  https://www.tradequantixnewsletter.com/p/market-effect-research-holiday-seasonality
  ("Market Effect Research: Holiday Seasonality"; ~Feb 2026; search
  index says last updated ~248 days before 2026-10-22.)
- **Part 2 — Holiday Seasonality (energy):**
  https://www.tradequantixnewsletter.com/p/market-effect-research-holiday-seasonality-8fd
  ("Market Effect Research: Holiday Seasonality - Part 2"; ~May 2026;
  last updated ~143 days before 2026-10-22.)
- **Capstone — mini-portfolio:**
  https://www.tradequantixnewsletter.com/p/building-the-market-effect-mini-portfolio
  ("Building the Market Effect Mini-Portfolio"; ~Jul 6, 2026;
  last updated ~108 days before 2026-10-22.)
- **Captured:** 2026-10-22 (rule-relevant extracts in paper-page.md,
  this folder; full-page PDFs still owed — capture pending a
  browser session).

## Claims relevant to the sandbox build

### Part 1 (SPY, federal holidays, 1993–2026, calendar-day measurement)
- Day-by-day average SPY returns from 20 calendar days out to 1 day
  out before each federal holiday, close-to-close.
- "From calendar day ~11 right up until 1 calendar day before the
  holiday" the bars look consistently positive; further out is noise.
- A 10-calendar-day pre-holiday window averaged roughly **2x a random
  window**.
- Post-holiday side reverts to average (no give-back on SPY).

### Part 2 (energy, trading-day offsets −10…+10)
- Universe: UGA (gasoline), USO (crude), XOP (oil & gas E&P equities).
  XLE deliberately excluded — mostly large-cap integrated majors; XOP's
  smaller producers showed a cleaner holiday pattern.
- "The best time to buy pre-holiday is around **8 market days** before
  the holiday" — the 8-day window was the top performer, roughly 3x a
  random window; cumulative average return rises from ~day −8 and
  tapers beyond.
- "Day +1, the first trading day after the holiday, is the most
  negative bar in the entire chart" (UGA) — price reverts as gasoline
  demand normalizes. Other energy names also sell off on day +1, some
  with a few days of follow-through.
- Mechanism: travel/gasoline demand builds into holidays; post-holiday
  give-back as demand reverts.

### Capstone (mini-portfolio)
- Five standalone systems combined: (1) holiday effect in equities,
  (2) holiday effect in energies (long + short), (3) turn-of-the-month,
  (4) Turnaround Tuesday. The author's example used
  **inverse-volatility sizing** with **~30% max exposure**; quoted
  example stats **~3.3% CAGR / −2.35% MaxDD / 1.96% vol** (an
  illustrative low-exposure overlay, not a standalone product).
- Author's framing: run as an OVERLAY on an existing portfolio, not a
  standalone strategy; institutional players ignore these effects
  because holding periods are long, returns low, and beta exposure is
  required — which is exactly why they persist for retail traders.

## What the sandbox build uses / excludes
Built (labeled partial reconstruction):
`research/sandbox/sandbox_strategy_tqxmarketeffect.py` — 5 modes:
(1) long UGA 8 trading days pre-holiday; (2) long UGA 10 trading days
pre-holiday; (3) short USO/UGA/XOP −1/3 each on the first 2 trading
days post-holiday (XLE excluded per the author; 1%/yr borrow cost
labeled); (4) long SPY on trading days inside the 10-CALENDAR-day
pre-holiday window (Part 1's own definition); (5) equal-1/3-slot
mini-portfolio wrapper of the three extractable systems.
Excluded: the TOM and Turnaround Tuesday systems — their scale-in
parameters are image-only and the full code is paywalled; the library
already carries rule replications of both effects
(strategy_turnmonth.py, strategy_turntuesday.py).

## Replication result (2026-10-22)
Every published research fact reproduced on our data: UGA day+1
−0.54%/d (most negative offset bar, exactly as stated); UGA pre-8d
5.0x base (author: ~3x); SPY calendar-10d 2.07x base (author: ~2x).
Mode backtests: holgas_long8 16.24%/0.93/−28.35%, holenergy_short
5.15%/0.53/−33.81% (net of borrow), holspy_long10 5.90%/0.75/−24.11%,
minifolio 9.77%/1.24/−10.41% (2008→2026; SPY mode from 1993).
VERDICT: VALIDATED-STRUCTURAL. Levels are not comparable to the
author's example (different construction). Full detail in the file's
docstring (WHERE TO FIND RESULTS).
