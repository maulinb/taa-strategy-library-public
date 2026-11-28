# Algorithm Strat: Kryptera MOVE-Gated TLT — "The Fear Gauge and the Bond Fund" (Kryptera, Medium, Oct 24, 2026) (movegatedtlt)

Source: Kryptera, Medium, Oct 24, 2026 — https://medium.com/@Kryptera/the-fear-gauge-and-the-bond-fund-b94e3edbbd33
Literature: `docs/literature/` (NO PDF — web source, paywalled past the rule; article text verified from the Medium URL, 2026-10-28).
Build: `strategy_movegatedtlt.py` (promotion package; sandbox original `research/sandbox/sandbox_strategy_movegatedtlt.py`).
Status: promotion package, not yet committed. LABELED RECONSTRUCTION of a fully specified rule; verdict PARTIALLY WORKS — the headline expanding-mean gate beats TLT buy-and-hold on all three metrics (CAGR 3.26% vs 3.13%, Sharpe 0.317 vs 0.218, MaxDD −27.62% vs −48.35%) but the CAGR edge is only +0.13pp, so the win is risk, not return. The T-bill cash variant is the clear winner (4.05% / 0.393 / −21.34%). The fixed-86 control is worse on return (2.15% CAGR), confirming the article's point against a fixed mean. No published numbers were recoverable (paywall) — all figures are ours-only measurements.

## Data

- `data/vxtlt_overlay_cache.csv` via `ensure_cache` (TLT Yahoo adjusted closes + ^MOVE + DTB3 from FRED, 2002-07-30–2026-10-22). Evaluation window 2002-11-12–2026-10-22 (first day both TLT and MOVE exist), 5,921 trading days. MOVE: mean 86.9, min 36.6, max 264.6; expanding mean at end 86.9.
- Labeled deviation (D1): the author "loaded MOVE history back to 1988 so the average was already stable when TLT launched". The pre-2002 MOVE stretch is not available free — Yahoo ^MOVE starts 2002-11-12. Our expanding mean therefore starts 2002-11-12 and is noisy in its first months (it starts at the first observed MOVE value, ~120); by 2003 it is stable to within a few points, so the deviation bites mainly in late 2002 / early 2003.

## Signals (daily; signal at close t, position from day t+1)

- Gate_t (expanding modes): expanding mean of ALL MOVE values through day t (inclusive). Gate_t (fixed control): constant 86.0.
- In TLT on day t+1 iff MOVE_t < gate_t; otherwise in cash. Next-day execution, no lookahead. First position day is the second day of the window (day 1 has no prior signal).
- Cash earns 0% in the `*_cash` modes (literal "sit in cash") or DTB3/252 per day in the `*_tbill` modes (DTB3 = FRED 3-mo T-bill rate, % p.a., forward-filled). The fixed-86 control gained its `*_tbill` twin Nov 20, 2026 (dual cash: fixed_mean86_tbill 3.02%/0.340/−21.34% vs fixed_mean86_cash 2.15%/0.242/−26.17%, +0.87pp CAGR).
- Costs: none stated in the article; none applied. Gate switches 168 times (expanding modes) / 176 times (fixed control) over the window — infrequent enough that a small per-trade cost would not change the verdict.

## Modes (one row per mode; modes are never collapsed)

| Mode | Universe | Gate | Cash | Invested |
|---|---|---|---|---|
| `expanding_mean_cash` | TLT | MOVE_t < expanding mean of MOVE through t | 0% | 69.6% of days |
| `expanding_mean_tbill` | TLT | MOVE_t < expanding mean of MOVE through t | DTB3 | 69.6% of days |
| `fixed_mean86_cash` | TLT | MOVE_t < fixed 86 (hindsight mean; control) | 0% | 56.9% of days |
| `fixed_mean86_tbill` | TLT | MOVE_t < fixed 86 (hindsight mean; control) | DTB3 | 56.9% of days |

## Portfolio construction

- Single sleeve: 100% TLT while the gate admits, cash otherwise. No leverage, no stop loss, no pyramiding.

## Validation (2026-10-28, TLT 2002-11-12–2026-10-22; repo stats: CAGR by calendar years, Sharpe = CAGR/vol)

| Mode | Ours CAGR / Vol / Sharpe / MaxDD | Invested / Switches |
|---|---|---|
| expanding_mean_cash (headline) | 3.26% / 10.30% / 0.317 / −27.62% | 69.6% / 168 |
| expanding_mean_tbill | 4.05% / 10.30% / 0.393 / −21.34% | 69.6% / 168 |
| fixed_mean86_cash (control) | 2.15% / 8.88% / 0.242 / −26.17% | 56.9% / 176 |
| fixed_mean86_tbill (control) | 3.02% / 8.88% / 0.340 / −21.34% | 56.9% / 176 |
| TLT buy-and-hold (same window) | 3.13% / 14.39% / 0.218 / −48.35% | — |

Published numbers: PAYWALLED, not retrievable from the free text — nothing to validate against. All figures above are ours-only measurements, never the author's numbers.

What the numbers say: the gate is a genuine risk reducer — MaxDD nearly halved (−27.62% vs −48.35%), Sharpe +0.10 — at no return cost (CAGR +0.13pp). But the return edge is within noise, so the headline rule is a risk-management sleeve, not a return engine. The cash choice matters more than the gate choice: earning T-bills while out adds +0.79pp CAGR and cuts MaxDD a further 6.3pp. The fixed-86 control confirms the article's PIT point — the hindsight mean gives back 1.11pp CAGR versus the expanding mean at a similar MaxDD — and its T-bill twin (added Nov 20, 2026) shows the same cash effect on the control gate: +0.87pp CAGR (3.02% vs 2.15%), MaxDD 4.83pp shallower (−21.34% vs −26.17%), with cash at 43.1% of days, so the delta is ~cash share × the T-bill rate.

On the expanding mean's "adaptation" (wording correction, no number change): do not describe the expanding mean as adapting quickly to a permanently re-rated MOVE regime. It drifts only at 1/N — year-end expanding mean 82.9 (2021) → 84.7 (2022) → 86.5 (2023) → 86.9 (2026) — despite the post-2022 MOVE shock, while MOVE yearly means fell back to 76.4 by 2026. Re-entry in practice therefore comes from MOVE falling below the slow-moving mean, not from the mean rising to meet a higher MOVE regime. A permanently higher MOVE regime would take many years to become the new normal under an expanding mean.

## Drawdown anatomy (observed)

- Worst (headline): peak 2020-08-04 → trough 2026-09-23, −27.62%. A six-year underwater stretch: the 2022 rate-shock grind, then a slow bleed as TLT never re-attained its Aug 2020 high through Sep 2026. The gate exited late (MOVE rose through the mean gradually) and re-entered on mid-grind MOVE dips, catching further legs down; the expanding mean drifted up through 2022, re-admitting TLT at higher MOVE levels. The T-bill variant's worst episode is the same peak but trough 2021-03-18 (−21.34%) — T-bill income carried it back above the 2020 peak, while literal-cash never recovered it.
- Second (headline): peak 2012-07-25 → trough 2013-08-21, −20.48% (taper tantrum). Buy-and-hold's own episode on the same dates is −20.66% — the gate barely helped; the fall was too fast for a daily close-based gate to dodge.
- Third (headline): peak 2010-09-07 → trough 2011-02-10, −20.40% (2010–11 bond selloff, QE2-era rate backup).
- Buy-and-hold's worst is −48.35% (peak 2020-08-04, trough 2023-10-19). Every gate episode is a subset of a buy-and-hold episode; the gate never invents a drawdown, only softens TLT's own. Asymmetry: the gate's worst episode is shallower but longer (trough Sep 2026 vs Oct 2023 for buy-and-hold), because sitting in 0% cash forfeits recovery compounding.

## Relation to strategy_vxtlt_overlay.py

NOT a duplicate. The root file's D7 MOVE modes use ^MOVE only as a z-score overlay (dMOVE z > 1/1.5/2) on the bond sleeve of a 60/40 portfolio — different rule, different universe, different execution. This file is a standalone TLT in/out gate on the MOVE LEVEL versus its expanding mean, per the Kryptera article.
