# RSI25 — Connors & Alvarez (2009), High Probability ETF Trading

- Book: Larry Connors & Cesar Alvarez, "High Probability ETF Trading: 7 Professional Strategies to Improve Your ETF Trading" (Connors Research, 2009), RSI25 chapter. Commercial book — NO PDF.
- Rule verified from secondary summaries of the book: TradingMarkets ("Market Moves to Neutral Ahead of Fed Press Conference", 2014) and TradingTips ("What Short Term Trading Strategies Really Work?").
- Verified book figures: RSI(4) < 25 + close above 200-day MA to enter; exit when RSI(4) closes above 55; no stop loss. Backtest on 20 of the most liquid ETFs (each since inception, up to ~15 years at publication): 77% of 786 buy signals were winners, average gain +1.06%, average holding period just over 6 days.
- Recap: Quantified Strategies 2025 recap of the RSI25 system (headlines quoted in the task brief: 76% win rate; 5-position portfolio 8.5% CAGR since 2000, 16.2% MaxDD, profit factor 1.76; aggressive add-a-unit if RSI < 20; exit 55 favoured over Connors' original 75). The recap page itself could not be re-located verbatim in this session — those figures are UNVERIFIED and are NOT validation targets for this build.

## What was implemented

- Wilder's RSI(4); 200-day SMA guard; entry RSI(4) < 25; exit RSI(4) > 55 (base) or > 75 (original); aggressive variant adds a second unit when RSI(4) < 20; SPY and QQQ sleeves + EW portfolio mode; daily signals, next-open execution (repo convention).

## Deviations (labeled reconstruction)

- Universe SPY/QQQ only (book: 20 liquid ETFs; the brief's 5-position portfolio cannot be matched with 2 ETFs). Next-open execution vs the book's signal-close trades. Adjusted closes. No transaction costs.

## Validation (2026-10-24, SPY/QQQ 1993–2026)

PARTIAL — per-trade edge replicates in direction at ~1/3 the book's size:

| Mode | Ours | Book |
|---|---|---|
| spy_exit55 | 201 trades, 67.7% win, +0.30% avg trade, 5.2d hold, PF 1.54; 1.67% CAGR / 0.310 / −12.65% | 77% win, +1.06% avg trade, ~6d hold |
| spy_aggr | 75.1% win, +0.50% avg trade, PF 1.65; 2.71% / 0.322 / −23.43% | — |
| spy_exit75 | 57.8% win, +0.18% avg trade, 15.8d hold; 0.69% / 0.123 / −30.55% | original exit 75 (worse — confirms the recap's preference for 55) |

## Distinction from strategy_rsi2.py

That file is Connors' RSI(2) system (2-period RSI, probability-weighted entry at RSI < 5/10/15, exit above the 5-day MA). This build is the RSI(4) system from a different book: different RSI length (4 vs 2), fixed thresholds (25/55 vs probability weights), different exit (RSI-based vs price-based).
