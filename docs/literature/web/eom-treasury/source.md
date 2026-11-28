# Source — Predictable End-of-Month Treasury Returns (Hartley & Schwarz, 2019)

- **Paper:** Hartley, J. & Schwarz, K. (2019), "Predictable End-of-Month
  Treasury Returns", SSRN 3440417, November 22, 2019.
- **URLs:**
  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3440417
  - PDF (author's site, fetched 2026-10-27): https://www.kristaschwarz.com/EOM.pdf
- **Local copy:** `docs/literature/hartley_schwarz_eom_treasury_2019.pdf`
  (550 KB, 1,791 lines of extracted text, read in full 2026-10-27).
- **Found via:** backward snowball from the Quantpedia article "The
  End-Of-Month Effect in Value-Growth and Real-Estate-Equity Spreads"
  (Dujava, Oct 2025; `sandbox_strategy_eomspread.py`), which cites
  Hartley & Schwarz (2019) in its literature section.
- **Status:** not in the library before this build (grep for "hartley"
  matched only the unrelated Patrick Schwarz 2025 vol-managed paper,
  `strategy_schwarzvol.py`). No login gate; freely available PDF.

## Claims captured (paper prose; Tables 1/3/7/8 are image-only in the PDF)

- Buy a zero-coupon Treasury t trading days before month-end, sell at
  the last-day close, financed at the GC repo rate. Excess returns
  largest/most significant over the last 3–5 days; the entirety of
  the term premium is earned at the end of the month (excess returns
  over all other days ~0).
- 10-year note over the last 3 days: +0.25%/month average excess
  return (~3pp annualised).
- 30-year on-the-run, last 2 days: 4.5% annualised excess return.
  Longest-maturity futures held only over the last few days:
  annualised excess returns can exceed 3pp.
- Sharpe ratios ~1 across maturities for the EOM strategies; best
  risk–reward at 2- and 5-year maturities; optimal window final 2–3
  trading days.
- Excess returns positive 55–70% of months; positive in every
  5-year subperiod 1990–2018; no structural break (Bai–Perron p > 0.25).
- Mechanism: insurer net purchases concentrated on index-rebalancing
  dates (Bloomberg Barclays U.S. Treasury Index rebalances on the
  final trading day); window dressing / balance-sheet adjustment
  within the month, not quarter-end.
- Spillover confirmed to Treasury futures and interest-rate swaps
  (Section 4); on-the-run estimates match off-the-run (Table 7).
- Costs: off-the-run bid–ask 2–3bp vs ~25bp/month at the 10y.

## Implementation built from this source

`sandbox_strategy_eomtreas.py` — ETF proxy (IEF/TLT/SHY over BIL),
6 modes. Validation vs the prose figures above: headline `eom_ief3`
mean monthly excess +0.238% vs paper +0.25%; monthly Sharpe 1.20 vs
~1; win rate 66.4% vs 55–70%. Verdict: VERIFIED (labelled
reconstruction, prose-figure validation). See `docs/specs/eomtreas.md`.
