# Source — Pre-Refunding Announcement Gains in U.S. Treasurys (Wang & Zhao, 2024)

- **Paper:** Wang, Chen & Zhao, Kevin (2024), "Pre-Refunding
  Announcement Gains in U.S. Treasurys", April 29, 2024 (first
  version March 18, 2024), RFS R&R. Chen Wang (University of Notre
  Dame, [email redacted]); Kevin Zhao (Office of Financial
  Research, kevin.zhao@ofr.treasury.gov).
- **Award:** Quantpedia Awards 2024, 1st Place (per the Oct 28 2026
  deep-hunt scout brief; not independently re-verified from the
  Quantpedia site in this build).
- **URL (OSF open access):**
  https://files.osf.io/v1/resources/xucf8_v1/providers/osfstorage/65f911e318cee3039a1a28cd?action=download&direct&version=6
  (fetched 2026-10-28; PDF saved as
  `wang_zhao_prerefunding_2024.pdf` in this folder).
- **Status:** not in the library before this build. The library's
  EOM Treasury sleeve (`sandbox_strategy_eomtreas.py`, Hartley &
  Schwarz 2019) is a DIFFERENT effect — the paper controls for EOM
  fixed effects and the pre-TRA effect survives.

## Claims captured (paper text + tables)

- Each quarter the Treasury unveils its refunding plan (next
  quarter's issuance size + maturity mix). Primary release
  typically Monday 3pm EST (paper's era), secondary release two
  days later (Wednesday 8:30am). Since Q4 1991 (earliest Quarterly
  Refunding Financing Estimate on the Treasury website).
- Abstract: "substantial positive returns on long-term Treasurys on
  the day before these Treasury Refunding Announcements (TRAs), a
  pattern persisting since the 1990s and intensifying over the last
  two decades amidst growing Federal deficits... Implementing a
  trading strategy focused solely on these four days per year yields
  a Sharpe ratio of over 4."
- Table 1 Panel A: full list of all 129 primary TRA dates Q4 1991–
  Q4 2023 (hand-collected by the authors from the Treasury
  website). Table 1 Panel B: 81 of 129 TRAs within one week of an
  FOMC meeting (45 TRA-before-FOMC, 36 TRA-after-FOMC).
- Table 2 Panel A (CRSP bonds, pre-TRA day mean): 1y +0.66bp, 2y
  +2.66bp, 5y +8.25bp, 7y +10.27bp, 10y +12.62bp, 20y +19.89bp,
  30y +24.33bp (other days +1.22/+1.36/+1.74/+1.92/+1.79/+2.22/
  +1.93bp). 10y: 11% of annual return on 4 days; 30y: ~20%.
- Table 2 Panel C (ETFs, pre-TRA day mean): SHY +3.33bp, IEI
  +17.96bp, IEF +15.11bp, TLH +14.60bp, TLT +23.87bp, SPY −0.46bp
  (other days +0.63/+2.33/+1.18/+1.12/+1.61/+4.49bp). ETF N=84
  pre-TRA days (SHY/IEF/TLT).
- Table 3 Panel A (bond regressions, pre-TRA coefficient): 2y
  +1.32bp*, 5y +6.51bp***, 7y +8.36bp***, 10y +10.83bp***, 20y
  +17.72bp***, 30y +22.40bp***. TRA-day coefficients negative
  (10y −2.96bp, 30y −5.65bp, n.s.); post-TRA positive but n.s.
- Table 4 Panel A (ETF regressions, pre-TRA coefficient): SHY
  +2.67bp***, IEI +15.84bp (n.s.), IEF +13.87bp***, TLH +13.51bp*,
  TLT +22.21bp**, SPY −4.72bp (n.s.). TRA-day: IEF −6.16bp, TLT
  −9.64bp (n.s.).
- Table 7 Panel B (ETF strategies, pre-TRA days only, annualised):
  SHY return 7.85% / std 1.21% / Sharpe 6.46; IEI 44.39% / 16.80% /
  2.64; IEF 37.54% / 6.18% / 6.08; TLH 36.36% / 9.34% / 3.89; TLT
  59.62% / 12.67% / 4.71. Other-days Sharpe 0.71 / 0.33 / 0.36 /
  0.23 / 0.24. Panel A (bonds): EW-average Sharpe 4.65 (30y 4.50).
  NOTE: Table 7 "Return" is the mean event-day return × 252 — a
  scaling convention, not a calendar-time return.
- Table 8 (subsamples): 1991–2002 pre-TRA coefficients weak/n.s.
  (10y +2.27bp); 2003–2023 strong (10y +13.14bp**). Effect
  intensifies post-2003.
- Table 15 (by quarter, CRSP bonds): Q1 pre-TRA 10y +23.70bp***,
  30y +46.42bp***; Q2 10y −4.36bp, 30y −9.79bp (n.s.); Q3 10y
  +11.60bp, 30y +25.48bp; Q4 10y +12.95bp*, 30y +28.28bp**. The
  Q2-vs-Q4 gap explains ~40% of the seasonal Treasury
  peak-to-trough return pattern.
- Fig. 1: intraday cumulative 10y returns around TRA — prices rise
  shortly after trading begins on the pre-TRA day, ~+10bp gain
  persisting into the announcement morning.
- Mechanism: uncertainty reduction + information production around
  TRAs; pro-cyclical (Table 9); distinct from EOM patterns and
  pre-FOMC drift.

## Post-2023 TRA dates (hand-collected 2026-10-28)

From U.S. Department of the Treasury press releases
(home.treasury.gov/news/press-releases/); each date is the
Quarterly Refunding Statement date (the primary release):

- 2024-01-31 — jy2062 (Jan statement: "next ... Wednesday,
  January 31, 2024"); jy2054 borrowing estimates: financing
  details 8:30am Wed Jan 31, 2024.
- 2024-05-01 — FRASER full text of jy2315, dated 5/1/2024.
- 2024-07-31 — jy2315 "next ... Wednesday, July 31, 2024".
- 2024-10-30 — jy2512 "next ... Wednesday, October 30, 2024";
  jy2688 borrowing estimates (Oct 30, 2024).
- 2025-02-05 — jy2697 (Oct 30, 2024 statement): "next ...
  Wednesday, February 5, 2025". NOT Jan 29 — there was no
  Jan 2025 TRA.
- 2025-04-30 — sb0010 "next ... Wednesday, April 30, 2025";
  sb0115 borrowing estimates (Apr 30, 2025).
- 2025-07-30 — sb0120 "next ... Wednesday, July 30, 2025".
- 2025-11-05 — sb0212 (Jul 30, 2025 statement): "next ...
  Wednesday, November 5, 2025"; CME econoday listing Nov 5, 2025.
  NOT Oct 29.
- 2026-02-04 — Reuters, Feb 4, 2026 ("announced on Wednesday").
- 2026-05-06 — sb0384 (Feb 2026 statement): "next ... Wednesday,
  May 6, 2026".
- 2026-08-05 — sb0590 statement (Aug 15, 2026 refunding, auctions
  Aug 11–13); first Wednesday of Aug 2026, matching the 2026
  first-Wednesday cadence (Feb 4 / May 6 / Aug 5 / Nov 4).
- 2026-11-04 — SCHEDULED: sb0590 "next ... Wednesday, November 4,
  2026" (also reported by economyglobal.com, Oct 2026). Beyond
  the price data (ends 2026-10-26); contributes no trade yet.

Cadence history: Mondays ~3pm EST pre-2024; Wednesdays 2024–2025;
first Wednesday of Feb/May/Aug/Nov in 2026.
