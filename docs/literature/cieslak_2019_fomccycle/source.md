# Source — Stock returns over the FOMC cycle (Cieslak, Morse, Vissing-Jorgensen 2019)

- **Paper:** Journal of Finance 74(5), October 2019. PDF: `cieslak-morse-vissing-jorgensen-2019-fomc-cycle.pdf` in this folder (author's Haas page, Feb 12, 2018 draft, downloaded 2026-11-09).
- **Summary used:** Clifford S. Ang, CFA Institute Journal Review, 14 May 2020. https://rpc.cfainstitute.org/research/cfa-digest/2020/05/dig-v50-n5-2 (read 2026-11-08).
- **PDF:** in this folder (see Paper line). The Journal of Finance published version is paywalled; the author's draft is the copy held. Duplicate check: not strategy_prefomc.py (Lucca-Moench announcement day) and not strategy_2ytrend.py (2-year rate of change, no meeting calendar).
- **Week definition in the summary:** week 0 is days -1 to 3, week 2 is days 9 to 13, week 4 is days 19 to 23, week 6 is days 29 to 33, in FOMC-cycle time. Even weeks have the premium. Odd weeks do not.
- **Sample:** 1994-2016, 184 scheduled meetings, Ken French market excess returns.
- **Published strategy results:** always-long Sharpe 0.45 and $1 grows to $7.68. Even weeks: Sharpe 0.92 and $1 grows to $15.22. Odd weeks: $1 falls to $0.51.
- **Implementation choice:** trading-day offsets, cycle resets at the next scheduled meeting's day -1. SPY and lagged DTB3 stand in for the French series. 2020-03-03 and 2020-03-15 are in data/fomc_dates.csv as scheduled=1 but were unscheduled cuts and are excluded.
