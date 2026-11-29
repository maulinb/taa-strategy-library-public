# Algorithm Strat: Stop-Loss Momentum — Sadaqat, Butt & Demirer (2026) (slmom)

Source: Sadaqat, Butt & Demirer (2026), "Risk Mitigation of Momentum Strategy Using Stop-Loss Rules", SSRN 7511970, posted Sep 23, 2026, 32 pp. (preprint, not peer reviewed). Rule origin: Han, Zhou & Zhu (2016) stop-loss rule applied to five Asian markets.
Literature: `docs/literature/sadaqat_stoploss_momentum_2026/` (ssrn-7511970.pdf; source.md).
Build: `research/sandbox/sandbox_strategy_slmom.py`.
Status: sandbox only. LABELED US-PIT ADAPTATION (S&P 500, Feb 2016–Sep 2026), verdict PARTIAL — the stop-loss mechanism directionally transfers (mean, Sharpe, skew, worst-month and MaxDD all improve vs the plain control on the same panel, and the 15% threshold is best of the three tested), but magnitudes are far below the paper's Asian levels and no LS mode is statistically significant (best t=1.13).

## Data

- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily OHLCV 2015-01-02–2026-10-09, 786 tickers). Price returns (no dividends).
- PIT membership via `data.investable_universe.members_on("sp500", date)`; price ≥ $5 at formation; ≥20 names per sort.
- Trailing partial month dropped: the parquet ends 2026-10-09, so the Oct-2026 month-end bin is incomplete and is excluded; last holding month is Sep 2026.

## Signals (formation at month-end f, held through month f+1)

- 12-2 momentum: cumulative price return over months f−11..f−1 (11 months, most recent month skipped) = `me[f−1] / me[f−12] − 1`.
- Quintile sort at each month-end; long top quintile (winners), short bottom quintile (losers); equal weight; monthly rebalance.
- Stop-loss, checked on DAILY closes within the holding month vs the formation (month-end) price: a winner is sold the first day its cumulative return falls below −theta; a loser is covered the first day its cumulative return rises above +theta. The stock's realised return is capped at −theta (winner) / +theta (loser); the short leg's P&L is the negative of the loser stock return. Stopped-out proceeds sit in cash at 0% for the rest of the month — the paper does not state a proceeds treatment (§2.2.4, Eqs. 7–8, fn. 2 all silent), so cash is our labeled choice.
- Execution: positions formed at month-end close; holding-month return measured close-to-close from that formation close (no next-open lag — matches the paper's month-end-price payoffs). Stops use daily closes, not intraday prices (the paper's "at any point in a month" is intraday in principle; daily closes are the finest resolution in this panel).

## Modes (one row per mode; modes are never collapsed)

| Mode | Construction | Stop |
|---|---|---|
| `slmom_plain_ew` | 12-2 quintile WML, EW | None (control) |
| `slmom_15_ew` | 12-2 quintile WML, EW | 15% (paper rule) |
| `slmom_20_ew` | 12-2 quintile WML, EW | 20% (paper robustness, Table A1) |
| `slmom_30_ew` | 12-2 quintile WML, EW | 30% (paper robustness, Table A1) |
| `slmom_longonly_15` | Winners-only, EW | 15% ideal threshold fill (research sensitivity only) |
| `slmom_longonly_15_stopmarket` | Winners-only, EW | 15% daily OHLC stop-market; fills at stop unless opening gap is worse (investable execution variant) |

## Costs

Gross and net reported. Net = gross − 0.1% one-way slippage × actual monthly turnover (sum |w_t − w_{t−1}| across legs; mean ≈0.93/mo LS, ≈0.48/mo long-only — the 12-2 quintile sort is persistent, so turnover is far below full monthly churn).

## Validation (2026-10-24, S&P 500 PIT, N=128 months, Feb 2016–Sep 2026)

| Mode | Ours mean (gross) | t-stat | Sharpe | Skew | MaxDD | Worst mo | Avg-10-worst | Paper (Taiwan, EW) |
|---|---|---|---|---|---|---|---|---|
| slmom_plain_ew | +0.14%/mo | +0.33 | 0.101 | −0.038 | −34.96% | −17.08% | −9.23% | +0.3%/mo, t=0.94, skew −0.818, Sharpe 0.049 |
| slmom_15_ew | +0.46%/mo | +1.13 | 0.346 | +0.501 | −28.82% | −11.10% | −7.17% | +2.8%/mo, t=11.29, skew +0.976, Sharpe 0.591 |
| slmom_20_ew | +0.32%/mo | +0.76 | 0.232 | +0.182 | −32.30% | −12.32% | −8.33% | +2.0%/mo, t=7.81, Sharpe 0.409 |
| slmom_30_ew | +0.15%/mo | +0.34 | 0.105 | +0.013 | −36.96% | −14.49% | −9.06% | +1.2%/mo, t=4.33, Sharpe 0.226 |
| slmom_longonly_15 | +1.08%/mo | +2.66 | 0.816 | −0.124 | −19.60% | −12.87% | −8.28% | — (not in paper) |

Net of 0.1% one-way slippage: slmom_15_ew +0.36%/mo (t=0.90), Sharpe 0.275; slmom_plain_ew +0.05%/mo. Costs do not change any conclusion.

Stop trigger rates (share of positions stopped): 15% — winners 6.46%, losers 13.32% (paper: 9.72% / 10.61%); 20% — 2.61% / 6.96%; 30% — 0.70% / 2.40%. Same order of magnitude as the paper; losers trigger about twice as often as winners on this panel (the paper's rates are near-symmetric).

Legs (15% mode): W +1.08%/mo, L +0.62%/mo (paper: W +1.7%, L −1.1%). The US loser leg still rises on average even after stops — the crash-truncation works on the left tail, not on the leg mean.

Head-to-head, 15% SL vs plain control on the same panel: mean +0.46% vs +0.14%/mo (+0.31pp), Sharpe 0.346 vs 0.101, skew +0.501 vs −0.038, worst month −11.10% vs −17.08%, MaxDD −28.82% vs −34.96%, avg-10-worst −7.17% vs −9.23%. All five checks point the paper's way; none is statistically significant. The threshold ordering also matches the paper (15% > 20% > 30% > plain), but the gaps between thresholds are small.

## Verdict

PARTIAL. The mechanism transfers directionally — every diagnostic (mean, Sharpe, skew, worst month, MaxDD, avg-10-worst, threshold ordering) improves with the stop, and the Nov-2020 crash month shows the exact paper mechanism working (plain −17.08% → SL −5.45%). But the effect is ~1/6 of the paper's magnitude (+0.46% vs +2.8%/mo) and insignificant (t=1.13 vs the paper's 11.29), because on S&P 500 large caps a 15% single-month move is rare outside crises (trigger rates 6.5%/13.3%), the underlying conventional momentum is itself insignificant here (+0.14%, t=0.33), and the stop cannot fix a grinding drawdown (SL MaxDD still −28.82% over Mar 2020–Jan 2022). The long-only 15% mode (+1.08%/mo, t=2.66, Sharpe 0.816) is the only significant mode — but that is mostly the winner leg's market exposure, not the stop (its gross mean equals the W leg; the stop trims its worst months only modestly).

## Paper-number correction

The task brief's "conventional +0.5%/mo, t=1.80, skew −0.900, Sharpe 0.062" is the SIGN-based row of the paper's Table 1, not the conventional row. Per Table 1 the conventional WML is +0.3%/mo (t=0.94), skew −0.818, Sharpe 0.049 — consistent with the paper's §3 text ("0.3% per month, statistically insignificant"). All comparisons above use the corrected Table 1 values.


## Tradable execution variant added 2026-11-28

The original `slmom_longonly_15` is **not an executable fill model**: it assumes a fill exactly at the threshold even when a daily bar gaps through it. It is retained only as a paper-mechanics sensitivity.

A separate mode, `slmom_longonly_15_stopmarket`, now uses daily OHLC:
- Long positions trigger when the daily Low reaches the 15% stop.
- If the Open is already below the stop, the simulated sell fills at the Open; otherwise it fills at the stop.
- The stop is evaluated using daily OHLC, and the fill is a standard stop-market approximation. Intraday queueing, halts, spread, market impact and partial fills are not modeled.
- The existing 0.1% one-way slippage haircut still applies to portfolio turnover.

This is a more realistic, long-only strategy mode, but it remains a research backtest rather than a broker-connected trading system. Its full performance run is recorded below. The focused gap-fill unit tests are in `tests/test_slmom_stop_market_execution.py`; all five passed in GitHub Actions run `46265889941` (commit `27731dcb`). The helper is isolated in `research/sandbox/stop_execution.py` so these tests do not import the full strategy dependency stack. No post-change performance claim is made.


## Full gap-aware execution backtest — 2026-11-29

GitHub Actions run [46266995710](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46266995710), commit `2170fa2a24df640d4cad3d85b14f4964380a5173`, completed the full six-mode run using daily OHLC and point-in-time S&P 500 membership. Sample: 128 monthly observations, 2016-02-29 through 2026-09-30. The report artifact is `slmom-stopmarket-full-backtest`.

| Mode | Net CAGR | Net Sharpe | Gross MaxDD | Net mean/month |
|---|---:|---:|---:|---:|
| Plain 12-2 LS control | -0.87% | 0.036 | -34.96% | +0.05% |
| 15% stop LS, ideal threshold fill | 3.18% | 0.275 | -28.82% | +0.36% |
| 20% stop LS, ideal threshold fill | 1.35% | 0.163 | -32.30% | +0.22% |
| 30% stop LS, ideal threshold fill | -0.76% | 0.039 | -36.96% | +0.06% |
| Long-only 15%, ideal threshold fill | 11.70% | 0.779 | -19.60% | +1.03% |
| Long-only 15%, gap-aware stop-market | 8.47% | 0.580 | -21.51% | +0.79% |

The executable gap-aware long-only mode produced 9.10% gross CAGR, 8.47% net CAGR, 0.616 gross Sharpe, 0.580 net Sharpe, -21.51% gross MaxDD, and -14.58% worst month. It triggered on 8.79% of winner positions (the paper reports 9.72% for its different Asian universe). Compared with the ideal threshold-fill long-only variant, realistic daily OHLC gap handling reduced net CAGR from 11.70% to 8.47% and worsened gross MaxDD from -19.60% to -21.51%.

Interpretation: encouraging but preliminary US point-in-time adaptation, not a paper replication or a production-ready result. The long-only result is substantially exposed to the equity winner leg; the original paper's central WML result is much weaker in this US panel (15% stop LS net CAGR 3.18%, net Sharpe 0.275). The 128-month sample is short, price returns omit dividends, and 0.1% one-way turnover slippage is a simple cost proxy; no borrow fees, spread/impact, delisting proceeds, or intraday path/partial fills are modeled. The daily-bar stop-market simulation is conservative on opening gaps but cannot establish exact intraday execution. Do not promote solely on this run; next steps are robustness across start dates/universes, total-return data, and independent comparison against the sibling stop-loss implementation.
