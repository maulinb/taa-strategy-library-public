# Source: Carlson (2025), "Tactical Allocation for Vanguard Investors"

- **Paper:** Thomas D. Carlson (Alpha Bet Strategies Initiative),
  "Tactical Allocation for Vanguard Investors: A Defensive Strategy for
  Retirement Portfolios", SSRN 5369659. Title page dated August 1, 2025;
  the existing root implementation's docstring records SSRN posting as
  August 12, 2025 (draft date vs posting date — not a discrepancy).
- **URL:** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5369659
- **Full text:** OBTAINED 2026-10-24 — uploaded PDF
  `~/workspace/user/files/ssrn-5369659.pdf`, verified complete (see
  "Verification record" below) and saved as `ssrn-5369659.pdf` in this
  folder. This is the Batch 1 archival paper for the ALREADY-BUILT root
  strategy `strategy_carlsonvanguard.py` (mode `tactical_vanguard`). No
  new strategy was built from it, and no root code was changed in this
  archival pass.
- **Related files already in the literature folder (different papers,
  NOT this one — do not conflate):**
  `docs/literature/14_carlson_defense_first.pdf` (Defense First) and
  `docs/literature/15_VanguardDuel.pdf` (Vanguard Dual). No folder or
  `source.md` for SSRN 5369659 existed before this archival pass.

## Verification record (2026-10-24)

- `pdfinfo`: 16 pages, letter (612 x 792 pts), PDF 1.3, 538,791 bytes,
  not encrypted. (The one `pdfinfo`/`pdftotext` stderr line,
  "Syntax Error: Can't get Fields array", is a benign AcroForm warning,
  not truncation.)
- `pdftotext -layout` extracts text from all 16 pages: pp. 1–5 body
  (abstract, §§1–5), Appendix A annual returns (2000–June 2025),
  Appendix B Portfolio Visualizer charts/report (PV run dated
  07/28/2025). Pages with little extractable text (pp. 8, 9, 15) are
  PV chart-image pages — confirmed by `pdfimages -list` (1500x832
  chart images on those pages). The final page ends mid-report but
  complete, with the full Trading Performance table (see below).
- SHA-256 of the archived copy matches the upload exactly:
  `9f07aa40a078d0c3658d9835f8bafef934dc4c4e50412c20f5097b7b3bc1fe5d`.
- Content check: title, author, and abstract on p. 1 match the SSRN
  5369659 citation; the body, §3 tables, Appendix A year-by-year
  returns, and Appendix B PV figures are all present. Verdict: REAL,
  COMPLETE PDF — not truncated.

## Claims extracted from the full text

### Construction (§2, the rules as written)

- Universe of four mutual funds, each with a defined economic role and
  inception date (§2.1):
  - Vanguard Wellington (VWELX, est. 1929) — growth/balanced.
  - Vanguard Wellesley Income (VWINX, est. 1970) — income/deflation.
  - Permanent Portfolio Fund (PRPFX, est. 1982) — inflation/stagflation.
  - Vanguard Market Neutral (VMNFX, est. 1998) — market-neutral,
    near-zero equity correlation.
  - All described as available with no transaction fees on Vanguard;
    VMNFX noted (§4.4) as carrying a $50,000 minimum, implying an
    ~$200,000 minimum portfolio at 25% per fund.
- Signal (§2.2): each fund is assigned a 25% allocation. Momentum is an
  equal-weight blend of 1-month, 3-month, 6-month, and 12-month total
  returns. If a fund's blended momentum is lower than that of 90-day
  T-bills, its 25% slot is shifted to 90-day T-bills (e.g. Vanguard
  Federal Money Market Fund). Only funds with trend strength are held;
  the portfolio can therefore hold 0–100% in funds, remainder in
  T-bills. This is four independent absolute-momentum gates, NOT a
  top-N ranking.
- Cadence: "evaluated bimonthly" (abstract, §2.2/§3) and "rebalancing
  every two months" (§3); §2.3 recommends rebalancing "only when fund
  selection changes, and never more than bimonthly".
- Assumptions (§2.3): no transaction costs or slippage modeled (NTF
  funds, end-of-day NAVs); tax effects not modeled (best suited to
  IRAs/qualified plans); signals use end-of-month NAVs, while live
  last-day decisions would use the previous day's NAV ("infrequent and
  unlikely to materially affect results").

### Headline results (§3, Jan 2000 – Jun 2025, monthly total returns)

| Statistic | Dual momentum | Equal weight (same 4 funds) | Vanguard 60/40 (VBINX) |
| --- | --- | --- | --- |
| CAGR | 6.16% | 6.68% | 6.54% |
| Volatility | 4.09% | 6.13% | 9.78% |
| Sharpe ratio | 1.02 | 0.78 | 0.51 |
| Sortino ratio | 1.85 | 1.19 | 0.74 |
| Best year | 13.49% | 15.39% | 21.67% |
| Worst year | -1.87% | -12.17% | -22.21% |
| Max drawdown | -4.34% | -19.43% | -32.57% |
| SPX correlation | 0.55 | 0.79 | 0.98 |

- Crisis periods (§3.2): Dotcom (2000–2002) -2.22%; Subprime
  (2007–2009) -1.23%; COVID-19 (Q1 2020) -4.34% — vs VBINX -22.39% /
  -32.57% / -12.34% respectively.
- Appendix A annual returns for the tactical model include: 2008
  -0.93%, 2018 -1.87% (the worst calendar year), 2021 13.49% (the best
  year), 2022 -1.72%, 2025 (to June) 4.12%.
- Appendix B (Portfolio Visualizer) Trading Performance corroborates
  the headline: annualized trading return without costs 6.16%; after
  costs (25 bps/trade assumption) 5.62%; 298 total trades, 219
  rebalancing trades, average annual turnover 98.55%. The headline
  6.16% is therefore a PRE-COST figure.

## Read-only check vs `strategy_carlsonvanguard.py` (2026-10-24)

**Finding: CONFIRMED — no material contradiction.** The full text
confirms every element of the existing implementation's construction:

- Universe VWELX / VWINX / PRPFX / VMNFX — matches exactly.
- Four independent 25% sleeves, each gated by its own
  absolute-momentum-vs-T-bill test, remainder to T-bills — matches
  exactly (code: `slot_weight 0.25`, per-fund `score > hurdle` else
  cash leg).
- Score = equal-weight average of 1/3/6/12-month absolute total
  returns — matches exactly (code: `lookbacks [1, 3, 6, 12]`).
- Bimonthly evaluation — matches (code evaluates at month-ends and
  holds through the following month).
- Window Jan 2000 – Jun 2025 and headline 6.16% / 4.09% / 1.02 /
  worst year -1.87% — matches the numbers already recorded in the
  code docstring and in `data/paper_algorithm_map.csv`. The code's
  measured paper-window result (even-month parity: 6.04% CAGR /
  3.81% vol / 1.30 no-rf Sharpe / worst year -2.15%) remains a close
  match; the Sharpe gap is already explained in the docstring (paper
  1.02 implies a ~2% risk-free rate; the library reports a no-rf
  Sharpe).
- No-cost, no-tax backtest — matches (code models neither).

**Two flagged ambiguities the full text does NOT resolve** (both
already flagged in the code docstring; neither is a contradiction,
and neither was silently "fixed" here):

1. **Hurdle units.** The paper says only that blended momentum is
   compared against "90-day T-bills" (§2.2). It never states whether
   that means the annualized T-bill rate, a 90-day holding-period
   return, or a horizon-matched return. The code's literal level
   comparison (average of 1/3/6/12-month total returns vs annualized
   FRED DTB3) therefore remains OUR interpretation, still correctly
   labeled as such in the docstring. The alternative
   horizon-normalized reading (already tested, strictly worse on all
   four stats) is likewise not ruled in or out by the text.
2. **Bimonthly parity.** The paper says "bimonthly" but never states
   WHICH months (even vs odd month-ends) or the starting month. The
   code's even-month parity (Feb/Apr/Jun/Aug/Oct/Dec), calibrated to
   the published CAGR, therefore remains OUR calibrated choice, still
   correctly labeled as such.

**Two minor nuances (documented, not contradictions):**

- **PV monthly-rebalance quirk (§2.3).** The paper discloses that the
  Portfolio Visualizer simulation "correctly evaluates fund selection
  bimonthly" but "also rebalances monthly using the most current fund
  selection (software feature)", while recommending bimonthly-only
  rebalancing in practice, and calls the extra rebalance "immaterial
  to the backtest results". The code follows the RECOMMENDATION
  (bimonthly rebalancing, weights held through the off month), not
  the PV software quirk. Per the paper's own "immaterial" assessment,
  this does not explain or undermine the close headline match.
- **VMNFX availability.** The paper (§§2.1, 4.4) presents all four
  funds as available on Vanguard (NTF, VMNFX $50k minimum). The code
  docstring's note that "VMNFX is closed to new investors (per build
  spec)" comes from the build spec, NOT from this paper, and affects
  live implementation (a substitute would be needed), not the
  backtest. Not a backtest contradiction; left for Maulin's direction
  if live use is ever considered.

**Status consequence:** the code docstring's "Status: labeled
reconstruction from the SSRN abstract + build-spec rule statement
(full paper text not on file)" is now STALE in one respect — the full
paper text IS now on file, in this folder — but the "labeled
reconstruction" characterization of the two ambiguities above
remains accurate. Updating that docstring line is left to the parent
batch (this archival pass changed no root code, per instructions).
Likewise `data/paper_algorithm_map.csv` was NOT edited, per
instructions.

## Archival status

- Files created in this pass (UNCOMMITTED, for parent batch-commit):
  - `docs/literature/carlson_vanguard_2025/ssrn-5369659.pdf` (real
    PDF bytes, SHA-256 verified above — a tracked file committable to
    main, not left only in the upload folder).
  - `docs/literature/carlson_vanguard_2025/source.md` (this file).
- Files NOT changed: `strategy_carlsonvanguard.py`,
  `data/paper_algorithm_map.csv`, and everything else. No deletions,
  no commits.
