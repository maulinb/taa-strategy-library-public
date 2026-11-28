# Triple RSI: 90% Claimed, 89.9% on SPY — Nullius Research

- **URL:** https://nulliusresearch.substack.com/p/triple-rsi-90-claimed-899-on-spy
- **Authors:** Nullius Research
- **Published:** 2026-11-14T18:53:43+00:00
- **Captured:** 2026-11-24
- **PDF:** none — no live browser available at promotion time to render a full-page PDF (recorded gap, same as the vermeulen promotion)
- **Used by:** strategy_triplersi.py

## What the source claims

- Nullius Research (Substack), "Triple RSI: 90% Claimed, 89.9% on SPY. Before 1993: 70.6% and No Gain." (2026-11-14). An independent replication of the Quantified Strategies Triple RSI rule, with pre-set hypotheses documented on GitHub before opening any data, a random-entry control group, and a pre-1993 out-of-sample test.
- The rule, quoted verbatim from the source: filter close above the 200-day average; entry 5-day RSI below 30, down 3 days in a row, below 60 3 days ago, buy at the close; exit 5-day RSI crosses above 50, at the close. No stop, no target, no costs mentioned.
- The source's two published versions of the QS numbers do not match each other (article Feb 2026: 103 trades / 90% / 1.2% / PF 4; video Sep 2026: 83 trades / ~90% / ~1.4% / PF not stated). "I cannot tell from the sources why their two counts differ."
- Nullius replication (SPY daily closes, without dividends, 2bp per round trip, first 250 days warm-up; 1994-2026): **89 trades, 89.9% win (95% range 81.9-94.6%), +1.29% avg net per trade (+0.89 to +1.66%), profit factor 6.08.** Condition funnel: 6,186 days above 200-day average → RSI below 30: 490 → down 3 days: 192 → below 60 3 days ago: 119 → skipped (trade open): 30 → 89 trades. Average trade 4.9 days, longest 15; in the market 433 of 8,256 days (~5%); worst trade −7.4%; deepest drop inside a trade 13.8%. Compounded, $100,000 → $307,364 (buy-and-hold same days, without dividends: +1,499%).
- Against the random-entry control (same uptrend, same holding time, 10,000 runs): rule +1.29% vs control 5th-95th −0.14% to +0.48%; percentile 100.0 — none of the 10,000 random runs reached the rule. A second control with the rule's own exit also gave percentile 100.0. At 0 and 4bp costs the average was +1.31% and +1.27%. **With dividends: 91 trades, 90.1%, +1.38%.**
- By date: to Feb 20, 2026: 87 trades, 90.8%, +1.34%, PF 6.77. To the video date: 89 trades, 89.9%, +1.29%. By decade: 1990s 18 trades / 94.4% / +2.01%; 2000s 18 / 94.4% / +1.58%; 2010s 33 / 90.9% / +1.02%; 2020s 20 / 80.0% / +0.81%. "The average got smaller each decade."
- Pre-set checks (all four "not rejected"): 90% winners (range runs to 94.6%); 1.2% per trade (range runs to +1.66%); profit factor 4 (measured 6.08); RSI conditions pick better days than chance (percentile 100.0). "Not rejected is not 'it works'. It held on 89 trades in the period where it was shown."
- **Pre-1993 failure (the source's own headline caveat):** same rules on the S&P 500 price index 1950-Jan 1993: 143 trades, 70.6% win, **−0.03% avg net per trade**, PF 0.97, percentile vs control 4.2; worst trade −19.1%; $100,000 → $91,787. Random days in the same uptrend did better than the rule in 95.8% of runs. "Before that period, the same rules did not beat a random day in the same trend."
- Author's own limits: "89 trades is below the 100 I normally require"; "The RSI type (Wilder), the exact cross rule and skipping signals during an open trade are my translation. Costs are an assumption." The 1950-1993 test uses the index, not an ETF. Code, hypothesis documents, noise check and all trades on GitHub: github.com/nullius-research/strategy-validation (folders `triple-rsi` and `results/triple-rsi`).

## What we implemented

- The same four-condition rule (see strategy_triplersi.py SOURCE, D1-D4): Wilder's RSI(5), three consecutive daily RSI declines, RSI < 60 three days ago, 200-day MA filter, close execution both ends, no stop/target, signals skipped while a trade is open.
- Status: LABELED RECONSTRUCTION (practitioner blog backtest, no paper). Rule fully specified; independently replicated trade-by-trade by this source.

## Validation vs this source

- Ours, Nullius window 1994-2026 (adjusted closes, i.e. with dividends): 91 trades vs 89, win 89.0% vs 89.9%, avg/trade +1.36% vs +1.29%, PF 6.86 vs 6.08. Against the source's WITH-DIVIDENDS variant (91 / 90.1% / +1.38%) the trade count matches exactly, the average within 0.02pp, the win rate within 1.1pp (one trade). KNOWN DISCREPANCIES D5a/D5c in the strategy docstring. CORRECTION at promotion: the sandbox docstring quoted the Nullius PF as "~5.5"; the live page states 6.08.
