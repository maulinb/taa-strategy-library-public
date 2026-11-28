# Tactfolio — Chip Leader

- **URL:** https://tactfolio.com/s/tactfolio/chip-leader
- **Captured:** 2026-11-15 (text extraction via page fetch; re-fetched
  from the Nov 14, 2026 full read)
- **Author:** @tactfolio (practitioner strategy page)
- **Published:** Version 3, November 11, 2026. Live record starts
  Nov 11, 2026; all history before that is backtest.

## The rule (exact, as published)

Daily 3x/2x/0x Nasdaq ladder, signals and trades at the daily close:

1. **100% TQQQ** iff BOTH
   - the SMH/QQQ price ratio is above its 126-day average
     (semiconductor leadership), AND
   - the 2-year Treasury yield has risen no more than +0.4
     percentage points over the last 63 sessions (calm rates).
2. Else **100% QLD** iff no crash-sized down day in QQQ (worse
   than −2σ of the previous 63 sessions) in the last 21 sessions.
   The page renders this leg as a "shock cooling flag (63-session
   baseline, 21-session cooling) of QQQ is below 0.5".
3. Else **100% BIL**.

Universe: TQQQ, QLD, BIL, SMH, QQQ. No stop-loss stated.

## Published results (Feb 11, 2010 → Nov 13, 2026)

| | CAGR | Vol | Sharpe | MaxDD |
|---|---|---|---|---|
| Chip Leader | +49.65% | 38.93% | 1.23 (1.19 over T-bills) | −39.53% |
| SPY B&H | ~14.3% | — | — | −34% |
| TQQQ B&H | 39.9% | — | — | −82% |

$1 → $857.17. Since 2016: 61.4%/yr, MaxDD −39.5%. Costs:
20 bps → CAGR 41.74%; 40 bps → 31.81%. Current allocation
(Nov 13, 2026): 100% BIL.

## Author's caveats (as published, quoted)

- "The rules were chosen on the same history they are tested on,
  so the backtest flatters it."
- "It uses leverage, so it can lose a lot quickly."
- "Its live record starts on the date of this version" (Nov 11,
  2026) — everything before that is in-sample backtest.

## Capture artifacts

- `source.md` (this file)
- `page-text.md` — full text extraction of the strategy page
- `paper-page.pdf` — NOT captured: no working headless-Chrome PDF
  route in this environment (same gap as prior web-source
  promotions, e.g. BestFolio SmartStack); retry from an
  environment with a working Chrome if the standing web-source
  PDF rule must be satisfied.

## Library status

LABELED RECONSTRUCTION, verdict PARTIAL — our replication
(48.44%/1.24/−41.74% on yfinance; 49.15%/1.22/−41.74% on the
runner panel) matches the structure and is close on levels but
not exact (CAGR −1.2pp, MaxDD 2.2pp deeper; the MaxDD gap is
unexplained on both panels). No out-of-sample window exists;
the live record starts Nov 11, 2026. See
`strategy_chipleader.py` (root) and
`docs/specs/strategy_chipleader.md`.
