# Algorithm Strat — Pre-Refunding Announcement Gains (prerefund)

**Source:** Wang, C. & Zhao, K. (2024), "Pre-Refunding Announcement
Gains in U.S. Treasurys", Apr 29 2024 (RFS R&R; Quantpedia Awards
2024, 1st Place — award per the Oct 28 2026 deep-hunt scout brief).
PDF: `docs/literature/wang_zhao_prerefunding_2024/wang_zhao_prerefunding_2024.pdf`
(OSF open access).
**Implementation:** `strategy_prerefund.py` (promoted to repo root;
paper-map row per mode to be added — see the promotion package).
**Verdict:** VERIFIED (ETF leg; rule replication on Yahoo ETF closes).

## 1. The bet

Long Treasuries for just the single trading day before each quarterly
Treasury Refunding Announcement (TRA) — 4 days a year — flat
otherwise. The Treasury announces next quarter's issuance plan (size
and maturity mix) at the TRA; the date is pre-scheduled but the
content is not, so investors demand a premium for holding duration
into the announcement. The paper's mechanism is uncertainty
reduction plus information production around the refunding cycle:
primary-dealer meetings and borrowing estimates in the days before
the TRA resolve refunding uncertainty, so prices rise (yields fall)
into the announcement. The effect grows with maturity and with
deficits, and it is pro-cyclical. Capital is idle ~98% of the year,
so this is a calendar sleeve — alongside the sandbox preelection /
taxday / eomtreas sleeves — not a standalone strategy.

## 2. Paper findings (CRSP Treasury bonds 1991Q4–2023Q4, 129 TRAs)

| Fact | Value |
|---|---|
| 10y note, pre-TRA day | +12.62bp vs +1.79bp on other days; 11% of annual return on 4 days |
| 30y bond, pre-TRA day | +24.33bp vs +1.93bp on other days (12x); ~20% of annual return on 4 days |
| 2y, pre-TRA day | +2.66bp vs +1.36bp (~2x unconditional) |
| ETF pre-TRA day (Table 2C) | SHY +3.33bp, IEF +15.11bp, TLT +23.87bp (vs +0.63 / +1.18 / +1.61bp) |
| ETF regression (Table 4A) | SHY +2.67bp***, IEF +13.87bp***, TLT +22.21bp** |
| Strategy Sharpe, pre-TRA days only (Table 7B) | SHY 6.46, IEF 6.08, TLT 4.71 (other-days Sharpe 0.71 / 0.36 / 0.24) |
| TRA day itself (Table 3A/4A) | ~zero/negative: 10y −2.96bp, 30y −5.65bp; IEF −6.16bp, TLT −9.64bp (all n.s.) |
| Subsamples (Table 8) | 1991–2002 weak/n.s. (10y +2.27bp); 2003–2023 strong (10y +13.14bp**) |
| By quarter (Table 15) | Q1 strongest (10y +23.70bp***, 30y +46.42bp***); Q2 NEGATIVE (10y −4.36bp, 30y −9.79bp, n.s.); Q3 +11.60/+25.48bp; Q4 +12.95*/+28.28** |
| FOMC overlap | 81 of 129 TRAs within a week of an FOMC meeting; effect survives FOMC controls |
| EOM | distinct from end-of-month Treasury effects (survives EOM fixed effects) |

**Annualisation warning:** Table 7's "Return" (IEF 37.54%, TLT
59.62%) is the mean pre-TRA-day return × 252 — a scaling
convention, NOT a calendar-time return. The honest calendar-time
return of a 4-days-a-year strategy with cash at 0 is ~0.6%/yr
(IEF) / ~1.1%/yr (TLT). Both conventions are reported in the
strategy's `main()` output.

## 3. Implementation (this build)

- **Universe:** TLT (20y+), IEF (7–10y), SHY (1–3y, control).
- **Event:** quarterly Treasury Refunding Announcement (primary
  release). The TRA date list is a hand-collected literal in the
  strategy file: 141 dates, 1991-10-28 → 2026-11-04. Table 1 Panel
  A of the paper covers 1991Q4–2023Q4 (129 dates); the 12
  post-2023 dates were hand-collected 2026-10-28 from U.S.
  Department of the Treasury press releases (see the strategy
  file's SOURCE block for per-date provenance). Never extend the
  list from a weekday rule — the cadence shifted twice (Monday
  3pm pre-2024; Wednesday 2024–2025; first Wednesday of
  Feb/May/Aug/Nov in 2026).
- **Signal:** calendar only. TRA trading day = first ETF trading
  day on/after the TRA date (covers the 2012-10-29 Sandy closure:
  NYSE shut Oct 29–30, so the TRA day maps to Oct 31 and the
  pre-TRA day is Fri Oct 26 either way). Pre-TRA day = the trading
  day immediately before it. Headline modes buy at the close two
  trading days before the TRA and exit at the close of the pre-TRA
  day, earning exactly the pre-TRA day's close-to-close return.
  Thru modes hold one more day and exit at the close of the TRA
  day. Uninvested capital earns 0.
- **Sample:** ETF calendar 2002-07-30 → 2026-10-28 (6,102 rows, fresh run 2026-10-29);
  96 events with ETF data (first pre-TRA day 2002-10-25, last
  2026-08-04). The 1991–2002 CRSP-bond leg is NOT replicable with
  ETFs and is not attempted. Paper window for validation:
  2002-10-25 → 2023-12-31 (85 events; the paper's ETF N=84 — the
  one-event gap is unidentified, candidates are the first event
  2002Q4 or the Sandy event 2012Q4).
- **Costs:** none modelled (one round trip per quarter; IEF/TLT
  spreads ~1bp).

### Modes

| Mode | Leg | Window | Meaning |
|---|---|---|---|
| `tlt` | TLT | pre-TRA day only | Headline — long end |
| `ief` | IEF | pre-TRA day only | Headline — 10y |
| `blend` | 50/50 TLT/IEF | pre-TRA day only | Headline — blended duration |
| `tlt_thru` | TLT | pre-TRA day + TRA day | Tests Fig. 1 "gains persist" reading |
| `ief_thru` | IEF | pre-TRA day + TRA day | Tests Fig. 1 "gains persist" reading |
| `blend_thru` | 50/50 TLT/IEF | pre-TRA day + TRA day | Tests Fig. 1 "gains persist" reading |
| `shy` | SHY | pre-TRA day only | 1–3y control |

## 4. Validation (paper window 2002-10-25 → 2023-12-31, N=85; ours vs published)

| Mode | Mean pre-TRA day (ours / paper) | Event-day Sharpe (ours / paper) | Win rate (ours) | t-stat |
|---|---|---|---|---|
| `ief` | +15.67bp / +15.11bp (Table 2C; regr. +13.87bp) | 6.37 / 6.08 | 68.2% | 3.70 |
| `tlt` | +25.31bp / +23.87bp (Table 2C; regr. +22.21bp) | 5.00 / 4.71 | 65.9% | 2.90 |
| `shy` | +3.31bp / +3.33bp | 6.91 / 6.46 | 71.8% | 4.01 |
| `blend` | +20.49bp / — (no published blend) | 5.52 / — | 65.9% | 3.20 |

Full window (96 events to 2026-08-05): `ief` +15.96bp / Sharpe
6.70; `tlt` +27.84bp / 5.62; `blend` +21.90bp / 6.05; `shy`
+3.28bp / 6.91. Calendar-time (cash = 0): `ief` CAGR 0.63%,
Sharpe 0.78, MaxDD −1.35%; `tlt` CAGR 1.10%, Sharpe 0.67, MaxDD
−4.14%; `blend` CAGR 0.86%, Sharpe 0.71, MaxDD −2.75%.

**Thru variants (full window):** `ief_thru` +15.58bp/event vs
`ief` +15.96bp; `tlt_thru` +25.77bp/event vs `tlt` +27.84bp.
The TRA-day leg adds ~nothing (IEF TRA-day mean −0.36bp, TLT
−1.97bp), so holding through the announcement dilutes the edge;
event-day Sharpe falls (IEF 6.70 → 4.90, TLT 5.62 → 3.67). The
Fig. 1 "gains persist into the announcement day" reading does NOT
survive close-to-close. In thru modes Q2 turns outright negative
(TLT thru Q2 −15.54bp/event, blend thru Q2 −7.61bp/event).

**Q2 check (paper window):** IEF Q2 +7.13bp, TLT Q2 +15.12bp —
POSITIVE, not negative as in the paper's Table 15 (CRSP 10y
−4.36bp, 30y −9.79bp), BUT Q2 is still the WEAKEST quarter for
both ETFs (Q1 +21.82/+31.29bp, Q3 +21.65/+38.00bp, Q4
+12.25/+17.24bp). The Q2-weakest ordering replicates; the
outright-negative Q2 does not in the ETF window (2002–2023).
Possible causes: CRSP bonds vs ETFs, or the 1991–2002 half of the
paper's sample driving the negative Q2 — flagged, not resolved.

**Out of sample 2024–2026 (N=11):** IEF +18.18bp (win 91%),
TLT +47.35bp (win 91%), event-day Sharpe 10.26 / 12.03 — the
effect is STRONGER after the paper's sample ends. Subsamples:
2010–2026 mean exceeds 2002–2009 for both IEF (+16.74 vs
+14.15bp) and TLT (+30.84 vs +20.91bp), consistent with the
paper's post-2003 intensification.

**Validation caveats:** Yahoo adjusted closes vs the paper's CRSP
bond returns / ETF series (same tickers); no transaction costs;
no risk-free subtraction in the event-day Sharpe (paper subtracts
the 1m T-bill rate — worth <0.05 of Sharpe on 4 days/yr); the
1991–2002 leg is not replicated (no ETF data).

## 5. Drawdowns (observed, full window, calendar-time equity, cash = 0)

- `tlt`: MaxDD −4.14%. Slow bleed of losing pre-TRA days, not one
  crash; worst single pre-TRA day 2012-07-27 (−188.6bp, euro-crisis
  summer) and 2015-05-01 (−134.6bp, the weak Q2 event). Recovery
  is measured in quarters — 4 events a year.
- `ief`: MaxDD −1.35%. Same 2012-07-27 episode (−72.1bp) is the
  worst single day; shallow because IEF's per-event vol is half
  of TLT's.
- `blend`: MaxDD −2.75%, worst day 2012-07-27 (~−130bp).
- Best pre-TRA days: 2011-07-29 (+121.0bp IEF / +197.9bp TLT —
  debt-ceiling summer, flight to quality into the Aug 1 2011 TRA);
  2009-07-31 (+100.8bp / +194.6bp).

## 6. Risks and limits

- The edge is 4 days a year: as a standalone strategy it earns
  0.6–1.1% CAGR with cash at 0. It only makes sense as a sleeve
  inside a calendar composite, or as an overlay on an existing
  duration position (the TRA window is when NOT to be out of it).
- Q2 is the weakest quarter and outright negative in the paper's
  CRSP sample and in the thru variants — a Q2-only sleeve would
  be a losing bet on the paper's numbers.
- The TRA-day leg is ~zero/negative close-to-close; do not hold
  through the announcement on the Fig. 1 intraday reading.
- The TRA date list is hand-maintained: each new quarterly
  refunding must be added from a Treasury press release (the
  cadence has shifted twice). A missed or wrong date silently
  drops or mistimes an event. The strategy code itself performs
  NO TRA_DATES integrity validation (no sorted / unique / count
  check) — that check lives only in the CI test
  (`tests/test_prerefund.py`: 141 dates, sorted, unique, 129
  through 2023-12-31). Do not read the code as validating the
  list.
- The 2026-11-04 TRA is scheduled (announced in the Aug 2026
  statement) but beyond the price data; it contributes no trade
  until the data catches up.

## 7. How to run

```bash
python3 strategy_prerefund.py
```

Prints per-mode paper-window and full-window event stats (mean
pre-TRA-day return, SD, win rate, t-stat, Table-7-convention
annualised mean/vol/Sharpe), calendar-time stats (CAGR / vol /
Sharpe / MaxDD / Calmar), by-quarter means, subsamples, and
worst/best events. Data: `data/taa_prices.csv` (registered builder
`data/pull_taa_prices.py`). Test: `tests/test_prerefund.py`.
