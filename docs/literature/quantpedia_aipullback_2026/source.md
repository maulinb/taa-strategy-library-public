# Testing an AI-Assisted Research Workflow for Multi-Asset Pullback Strategy Discovery — Quantpedia (2026)

- Blog: Quantpedia, 19 Jun 2026. https://quantpedia.com/testing-an-ai-assisted-research-workflow-for-multi-asset-pullback-strategy-discovery/ (read and verified in full 2026-10-24; page text captured in `page-text.md` in this folder — no PDF; the page is a Quantpedia article).
- Universe: six ETFs (SPY, EEM, IEF, FXE, GLD, DBC), Feb 2006–Dec 2025, EODHD data.
- Rule (verified from the page): close above 200-day SMA + last N daily returns negative → buy at close, exit next close (1-day hold). Dynamic EW across simultaneous signals; optional vol-targeted sizing (10% ÷ 21-day realised vol, capped 100%).

## What was implemented

- MA200 filter; N=2 (sweep-best) and N=3 (recommended) modes; dynamic EW and vol-targeted variants; EW buy-and-hold benchmark. Yahoo adjusted closes (data/taa_prices.csv).

## Deviations

- Yahoo adjusted closes vs EODHD; sample through Oct 2026 (blog ends Dec 2025); no transaction costs (blog also gross); panel hygiene per repo convention (all-NaN weekend rows dropped, per-ticker valid closes).

## SELECTION-BIAS FLAG

The study was produced with ChatGPT/Claude assistance and the "best" specification was chosen by a 600-backtest parameter sweep (MA length × down days × hold period), selecting on the minimum Sharpe ratio across the six ETFs. Headlines are best-of-sweep outputs of an AI-assisted workflow, not an out-of-sample validation.

## PAGE INCONSISTENCY (flagged, both built)

The rule text says "3 day row of negative returns" while Table 1/Figure 1's caption says "2 Down Days"; the sweep's best is 2-day and the recommended spec is 3-day. Both are built as separate modes.

## Validation (2026-10-24, Feb 2006–Oct 2026)

VERIFIED — independent Yahoo-data reconstruction reproduces the blog's numbers closely:

| Mode | Ours | Blog |
|---|---|---|
| dyn_ew_2d | 9.07% / 0.909 / −24.26%, invested 45.2% | 8.96% / 0.95 / −25.11%, invested <50% |
| voltarget_2d | 6.52% / 0.925 / −17.42% | 6.80% / 0.98 / −17.12% |
| dyn_ew_3d | 5.66% / 0.784 / −15.92%, invested 21.9% | MaxDD −13.69%, invested 21% |
| ew_bh | 6.31% / 0.608 / −33.41% | MaxDD −33.28% |

Blog trade counts (2,152 → 1,030 for 2→3 days) are portfolio-day counts; ours count ETF-day signals (3,659 → 1,466) — same ~2:1 ratio. Win rates: 56.2% (2-day), 58.3% (3-day); blog reports >56% in every sub-period for the 3-day spec.
