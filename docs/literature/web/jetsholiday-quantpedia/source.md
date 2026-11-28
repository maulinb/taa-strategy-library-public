# Do Airline Stocks Take Off Around U.S. Holidays?

- **URL:** https://quantpedia.com/do-airline-stocks-take-off-around-u-s-holidays/
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_jetsholiday.py

## What the source claims

- Post: Pauchlyova, M. (Quantpedia, Sep 2026). "Do Airline Stocks Take Off Around U.S. Holidays?" - URL: https://quantpedia.com/do-airline-stocks-take-off-around-u-s-holidays/ - Status: RULE REPLICATION on the same window. We implement the post's exact three holiday-window rules; our sample runs May 2015 -> Oct 2026 (the post runs to May 29, 2026). - What we implemented: jetsholiday_pre - long JETS over D-4 -> D-1 (buy at the close of D-5, exit at the close of D-1). Published: 7.14% p.a., Sharpe 0.76, MaxDD -14.61%. jetsholiday_full - long JETS over D-4 -> D+8 (buy at the close of D-5, exit at the close of D+8). Published: 16.00% p.a., Sharpe 0.93, MaxDD -32.81%. jetsholiday_spread - long JETS / short USO over D-3 -> D+3 (enter at the close of D-4, exit at the close of D+3). Published: 8.3
