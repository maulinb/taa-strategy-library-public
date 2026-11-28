# Algorithm Strat: Short-Term Momentum × Turnover — Medhat & Schmeling (2022) (shorttermmom)

Source: Medhat & Schmeling (2022), Review of Financial Studies 35(3), 1480–1526, DOI 10.1093/rfs/hhab055 (CEPR DP 15857).
Literature: `docs/literature/medhat_schmeling_shorttermmom_2022/` (source.md; NO PDF — OUP paywall).
Build: `research/sandbox/sandbox_strategy_shorttermmom.py`.
Status: sandbox only. LABELED RECONSTRUCTION (S&P 500 PIT, 2015–2026), verdict MIXED — high-turnover momentum arm replicates in sign (~60%); low-turnover reversal arm FAILS (wrong sign).

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily OHLCV 2015-01-02–2026-10-09, 786 tickers; Volume = share volume). Price returns (no dividends).
- PIT membership via `data.investable_universe.members_on("sp500", date)`; price ≥ $5 at formation.
- Shares outstanding: latest PIT quarterly `weightedAverageShsOutDil` (`data/fundamentals_pit_q.csv`, acceptedDate ≤ formation month-end). VW modes: market cap = month-end close × latest PIT shares.

## Signals (formation at month-end f, held through month f+1)

- Share turnover TO = monthly share volume (sum of daily volume in month f) / shares outstanding.
- Prior-month return r1,0 = month-f return.
- Conditional double sort: first into turnover deciles, then into prior-month-return deciles within each turnover decile (paper's IA.5 ordering; paper uses NYSE breakpoints, ours uses full-cross-section deciles — labeled).
- Winner-minus-loser = top return decile minus bottom return decile within a turnover decile.

## Modes (one row per mode; modes are never collapsed)

| Mode | Turnover cell | Orientation | Weighting |
|---|---|---|---|
| `hi_wl_ew` | Top decile | W−L (momentum) | EW |
| `hi_wl_vw` | Top decile | W−L | VW |
| `lo_wl_ew` | Bottom decile | W−L (paper: −1.41%) | EW |
| `lo_rev_ew` | Bottom decile | Reversal (long losers / short winners) | EW |
| `both_ew` | Top + bottom | Hi W−L + lo reversal, averaged | EW |
| `both_vw` | Top + bottom | Hi W−L + lo reversal, averaged | VW |
| `all_wl_ew` | All stocks | Unconditional 1-month W−L (reference) | EW |

## Portfolio construction

- 1-month hold; monthly rebalance; legs each sum to 1 (dollar-neutral per arm); the both-arms modes average the two arm returns.
- No transaction costs.

## Validation (2026-10-24, S&P 500 PIT, N=140 months)

| Mode | Ours mean spread | t-stat | Paper (CRSP 1963–2018, VW) |
|---|---|---|---|
| hi_wl_ew | +0.81%/mo | +0.84 | +1.37%/mo (t=4.74) |
| hi_wl_vw | +0.80%/mo | +0.73 | +1.37%/mo |
| lo_wl_ew | +0.37%/mo | +0.75 | −1.41%/mo (t=7.13) — WRONG SIGN |
| lo_rev_ew | −0.37%/mo | −0.75 | +1.41%/mo implied — FAILS |
| both_ew | +0.59%/mo | +1.26 | — |
| both_vw | +0.59%/mo | +0.97 | — |
| all_wl_ew | +0.05%/mo | +0.11 | — |

Verdict MIXED: the high-turnover momentum arm replicates in sign at ~60% of the paper's magnitude (t=0.84 — the spread is very volatile on this sample). The low-turnover reversal arm does NOT replicate — wrong sign. The unconditional 1-month W−L is ~zero in this window, vs the strong reversal in the paper's 1963–2018 sample.

## Thin-cell caveat (material)

A turnover decile holds ~45–50 S&P stocks, so the within-cell return decile holds only ~5 stocks per leg (the paper's CRSP cells hold ~40 per leg). Arm volatilities and MaxDDs (−68% to −73% for single arms) are inflated by idiosyncratic risk; the combined both_ew (−33.84%) is the more meaningful risk read. A quintile×quintile variant would be the robustness check if this is promoted.

## Results

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| hi_wl_ew | 1.97% | 0.245 | −70.43% |
| hi_wl_vw | −0.79% | 0.214 | −68.53% |
| lo_wl_ew | 2.39% | 0.218 | −55.71% |
| lo_rev_ew | −6.26% | −0.218 | −72.60% |
| both_ew | 5.41% | 0.370 | −33.84% |
| both_vw | 4.10% | 0.285 | −39.79% |
| all_wl_ew | −1.10% | 0.032 | −49.77% |
