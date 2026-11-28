# Source — Pre-Election Drift in the Stock Market (Vojtko & Cisár, 2020)

- **Article:** Vojtko, Radovan & Cisár, Dominik (2020),
  "Pre-Election Drift in the Stock Market", Quantpedia blog,
  January 2020.
- **URL:** https://quantpedia.com/pre-election-drift-in-the-stock-market/
  (read in full 2026-10-27; rule + performance table are in text;
  Figures 1–3 are images).
- **Status:** not in the library before this build. The library's
  `strategy_electiondrift.py` is the DIFFERENT, later Dujava (Oct
  2026) D+1 SHORT multi-asset drift — this build is the distinct
  PRE-election LONG drift. Grep for "pre-election" across root +
  sandbox found no dedicated build (only a passing mention that
  did not resolve to a file).

## Claims captured (article text)

- Election day: "the Tuesday next after the first Monday in the
  month of November" — Nov 2–8, every even year; presidential and
  midterm elections treated as one event.
- Analysis: S&P 500, 1950–2018, 35 elections. Days after elections
  not statistically significant; focus on days before + election
  day. Drift +0.39%/day pre-election, +0.41% with election day.
- Three strategies: D−5–D−1, D−0, combined D−5–D−0. Best is
  D−5–D−0: +2.46% per election on average; annualised ~180%
  (figurative); flat +125.48% since 1950; $10k → $22.5k over 210
  days; max decline −2.47%; max increase +10.79%; return-to-
  drawdown 0.50.
- Conclusion: "belongs to the more significant seasonal/calendar
  anomalies… though one strong capability stands next to a big
  disability. The strategy needs its time… In the last 68 years,
  the pre-election drift occurred only 35 times… Pre-Election
  Drift can only be a very small part of an investor's overall
  strategy."

## Implementation built from this source

`sandbox_strategy_preelection.py` — 3 modes (D−5–D−0 headline,
D−5–D−1, D−0). Validation vs published on all 35 paper-window
events: per-event mean +2.44% vs +2.46%; flat +128.29% vs
+125.48%; p.a. 1.22% vs 1.23%; single-day extremes −2.47% /
+10.79% exact. Verdict: VERIFIED. See `docs/specs/preelection.md`.

## Data note (election-day market closures)

Yahoo's ^GSPC series has no close on election day for 1950–1968
(all federal elections) and the presidential years 1972/1976/1980
— the NYSE was closed on Election Day in those years. The build
closes the window on the first trading day on/after election day
for those 13 events; all 35 paper-window events are covered.
