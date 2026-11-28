# Ballast: the right sleeve with no stocks in it depends on what sits next to it — source record

- **Blog post:** https://bestfolio.app/blog/ballast-sleeves-tactical-portfolio
- **Strategy card:** https://bestfolio.app/strategies/defensive-rotation
- **Published:** 2026-10-09
- **Captured:** 2026-10-19
- **Author:** BestFolio Research

## What the post claims

250 ballast candidates (no equities: Treasuries, TIPS, T-bills, gold,
managed futures, commodities, the dollar, corporate bonds) judged 3 ways:
on their own, next to tactical strategies, and next to plain US stocks.
The 3 lenses disagree. 7 sleeves published as the "Defensive Rotation"
family (monthly rebalance).

Blog table (return/yr, worst DD, excess Sharpe over T-bills — all 2004+):

| Ballast | Return/yr | Worst DD | Ex. Sharpe |
|---|---|---|---|
| IEF, TIPS or bills, 12m momentum (default) | 3.3% | -10.4% | 0.34 |
| IEF or bills, 12m momentum | 3.4% | -10.4% | 0.35 |
| IEF or bills 70%, gold 15%, managed futures 15% | 4.7% | -9.4% | 0.58 |
| 7-asset trend basket | 3.2% | -6.1% | 0.43 |
| Defense First risk-off leg | 6.5% | -15.0% | 0.61 |
| IEF | 3.0% | -23.9% | 0.23 |

Notable details:
- Top-two 60/40 (2 best of IEF/TIP/BIL by 12m return): the max-CAGR
  walk-forward optimizer picks exactly this every month ("same returns,
  month for month. No need for the optimizer").
- IEF-or-bills 12m: 2022 +1.4% (IEF itself lost 15.2%); the 3-asset
  version lost 4.9% in 2022 because TIPS fell too.
- HAA risk-off leg (IEF or bills on the 13612 score): worst daily -10.9%.
- 7-asset trend basket: IEF, TLT, TIPS, gold, managed futures,
  commodities, dollar — each held while above its 10-month average, else
  cash; "never fell more than 6.1%" since 2004; excess Sharpe 0.40+ in
  both halves (1988-2004, 2004-2026).
- Managed futures stand-ins: "the BTOP50 index, then DBMF, before KMLM.
  Until 15 October 2026 a Rydex fund stood in for managed futures from
  2008 to 2020. Our backtests now use the index for those years."
- Managed futures worst daily: -20.4% (Mar 2023, chart caption).
- Key finding: next to tactical strategies, only Treasury/TIPS/bill
  rotations keep up with IEF (gold/MF/trend ballasts cost 0.2-2 pts of
  withdrawal rate); next to plain stocks, the 70/15/15 blend is best
  (3.38% withdrawal rate at 20% DD limit vs 3.02% IEF-or-bills, IEF fails).
- "One all-rounder": best of IEF/TIP/BIL by 12m return each month.
- Picks: next to tactical = IEF or bills 12m; next to a stock index =
  70/15/15; lowest drawdown on its own = trend basket; not sure = default.

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_defrot_ballast.py
- 5 modes: defrot_top2_6040, defrot_ief_or_bills_12m, defrot_haa_riskoff,
  defrot_ballast_701515, defrot_trend7
- NOT duplicated: default sleeve (strategy_defensiverotation.py) and
  Defense First risk-off leg (strategy_defensefirst.py).
- Validation (smoke run 2026-10-19, real-data windows, excess Sharpe
  over BIL):
  - defrot_ief_or_bills_12m: 3.25%/0.34/-10.40%, 2022 +1.40% — MATCH
    (blog 3.4%/0.35/-10.4%, 2022 +1.4%)
  - defrot_haa_riskoff: 2.77%/0.26/-10.40% — MATCH on drawdown
    (blog chart: worst daily -10.9%)
  - defrot_top2_6040: 2.66%/0.27/-7.17% — CLOSE vs the default's row
    (3.3%/0.34/-10.4%); the 60/40 blend is structurally lower-return
    and lower-drawdown than the 100%-best default; no separate
    published row for top-two.
  - defrot_ballast_701515: 3.98%/0.45/-9.98% — CLOSE (blog
    4.7%/0.58/-9.4%); gap = shorter window (starts 2008-06, misses
    2004-2008) + RYMFXx1.2 vs BTOP50 proxy. Character replicates:
    2008 +11.1%, 2022 +4.7%, 2020 +11.6%.
  - defrot_trend7: 3.12%/0.33/-9.62% — CLOSE on CAGR (blog 3.2%),
    GAP on MaxDD (blog -6.1%): our worst drawdown is 2011-09 ->
    2014-04 (diversifier-slot whipsaw on real ETF data; 52% avg cash
    through it). The "never below -6.1%" claim does NOT replicate on
    real data.
- Deviations: BTOP50 has no public ticker → MF chain is KMLM <- DBMF <-
  RYMFX x1.2 (BestFolio's own stand-in until 2026-10-15); 13612U is the
  library's equal-weighted HAA convention; real data only (no synthetics).
