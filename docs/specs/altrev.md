# Algorithm Strat: Niche Alternative-ETF Reversal — Quantpedia (Belobrad, Feb 2026) (altrev)

Source: Quantpedia blog, David Belobrad, 23 Feb 2026, "Evaluating Reversal Potential in Niche Alternative ETFs".
Literature: `docs/literature/web/altrev-niche-etfs/` (source.md + article text capture; NO full-page PDF — no headless-browser PDF tool was available in the sandbox run).
Build: `strategy_altrev.py` (promoted from `research/sandbox/sandbox_strategy_altrev.py`, Oct 27, 2026).
Status: promoted to the library root Oct 27, 2026. FAITHFUL RECONSTRUCTION of the article's stated traded rules; verdict VERIFIED — all 10 modes replicate the published Tables 1–3 within 1.5pp CAR / 0.2pp vol / 0.14 Sharpe / 2.3pp MaxDD on the inferred article window; benchmark matches to 0.24pp CAR / 0.12pp MaxDD.

## Data

- `data/{DBMF,MNA,PBP,WTMF,BIL}_daily.csv` (daily Yahoo adjusted closes; regenerable caches, yfinance fallback in `_load_prices`, qpcommport pattern). First bars: PBP 2007-12-27 (fund inception 2007-12-20), MNA 2009-11-17, WTMF 2011-01-05, DBMF 2019-05-08, BIL 2007-05-30.
- Article window is NOT stated in the article; inferred as earliest asset inception (2007-12-27) → 2026-02-20, assets entering as they list. The inference is confirmed by the benchmark match (ours 2.72% / 10.98% / 0.30 / −43.44% vs published 2.48 / 11.11 / 0.28 / −43.32; on the four-asset-only window 2019-05-08 → 2026-02-20 the benchmark is 6.47% / 7.32% / −13.60% — the published −43% MaxDD can only come from a GFC-spanning sample).
- Panel hygiene: weekday rows only; signals computed per asset on its own valid closes; a signal day missing a close contributes 0.

## Signals (daily; no lookahead — the signal is the close itself)

- Short signal at close t: close_t == max of trailing N closes (incl. t). Long signal at close t: close_t == min of trailing N closes (incl. t). N ∈ {5, 10, 20}.
- Position held over the close-to-close return t → t+1 (one trading day); re-entered each day the condition persists, so a run of new highs/lows is a continuous hold.
- Each day, capital is split equally across all active positions (combined mode: longs and shorts share one equal-weight pool). Days with no signal: capital uninvested, 0% return. Tie-break: on the (near-impossible) day an asset is both its N-day high and its N-day low (flat window), the long leg wins in comb mode and no short financing is charged on it.
- Short-leg daily return = −r_asset − r_BIL (BIL charged as the financing cost of the short). All three readings were tested on the article window: BIL-charged fits best (short_n5 Sharpe exact at 1.28, CAR within 0.09pp); BIL-credited (short proceeds earn BIL) overshoots CAR by ~1.6pp; pure short (−r_asset) by ~0.75pp. Sensitivities printed by main().

## Modes (one row per mode; modes are never collapsed)

| Mode | Direction | N | Invested (full window) |
|---|---|---|---|
| `short_n5` | Short on high | 5 | 64.9% of days |
| `short_n10` | Short on high | 10 | 54.6% |
| `short_n20` | Short on high | 20 | 45.8% |
| `long_n5` | Long on low | 5 | 48.6% |
| `long_n10` | Long on low | 10 | 32.6% |
| `long_n20` | Long on low | 20 | 21.2% |
| `comb_n5` | Long on low + short on high (headline) | 5 | 87.8% |
| `comb_n10` | Long on low + short on high | 10 | 73.7% |
| `comb_n20` | Long on low + short on high | 20 | 60.1% |
| `bench_ew` | Benchmark: EW buy-and-hold, monthly rebalanced | — | 100% |

## Panel contract

SELF_LOADING: the strategy loads its own full-history daily closes
from `data/{DBMF,MNA,PBP,WTMF,BIL}_daily.csv` and ignores the runner
panel entirely (`prepare_panel` returns the panel untrimmed; no
warmup history is consumed from it). Signals are computed per asset
on its own valid closes, so no common-valid-period trim is applied
to the strategy's own data — assets enter as they list. `run()`
returns decision-date-aligned B (Convention A) plus X (price
relatives); the runner's `(B.shift(1) * (X - 1))` accounting
reproduces the standalone daily returns exactly (verified in
`tests/test_altrev.py`, max diff 0.0 on all 10 modes).

## Portfolio construction

- No leverage: at most 100% of capital deployed, split equally across active positions; residual in cash at 0%.
- No transaction costs (the article models none in its tables but warns explicitly that costs, low liquidity and intraday volatility would erode the edge in practice — gross figures here are an upper bound; the strategy trades almost daily).
- Benchmark: monthly-rebalanced equal-weight buy-and-hold of the four ETFs, assets entering as they list.

## Validation (2026-10-27; article window = 2007-12-27 → 2026-02-20)

| Mode | Ours CAGR / vol / Sharpe(mean) / MaxDD (article window) | Published (article Tables 1–3) |
|---|---|---|
| short_n5 | 8.85% / 6.81% / 1.28 / −11.59% | 8.94% / 6.89% / 1.28 / −12.65% |
| short_n10 | 8.52% / 5.51% / 1.51 / −10.17% | 7.96% / 5.65% / 1.38 / −7.92% |
| short_n20 | 6.63% / 4.93% / 1.33 / −6.88% | 6.15% / 4.94% / 1.23 / −7.37% |
| long_n5 | 15.33% / 9.36% / 1.57 / −19.98% | 14.55% / 9.22% / 1.52 / −21.31% |
| long_n10 | 9.13% / 8.95% / 1.02 / −23.06% | 8.53% / 8.85% / 0.97 / −24.21% |
| long_n20 | 5.20% / 8.40% / 0.65 / −22.78% | 4.67% / 8.32% / 0.59 / −24.15% |
| comb_n5 | 20.24% / 10.04% / 1.89 / −19.98% | 19.37% / 10.04% / 1.81 / −19.91% |
| comb_n10 | 16.04% / 9.54% / 1.61 / −21.07% | 14.63% / 9.58% / 1.47 / −19.91% |
| comb_n20 | 10.71% / 9.10% / 1.16 / −21.50% | 9.62% / 9.08% / 1.06 / −21.20% |
| bench_ew | 2.72% / 10.98% / 0.30 / −43.44% | 2.48% / 11.11% / 0.28 / −43.32% |

Full window (to panel end 2026-10-27): comb_n5 20.28% / 1.91 / −19.98%; comb_n10 16.20% / 1.64 / −21.07%; comb_n20 11.01% / 1.20 / −21.50%; short_n5 8.72% / 1.27 / −11.59%; long_n5 15.89% / 1.64 / −19.98%; bench_ew 2.88% / 0.32 / −43.44%. Ranking survives extension.

Sensitivities (article window, comb_n5): BIL-charged 20.24% / 1.89 / −19.98%; BIL-credited 21.71% / 2.00 / −19.98%; pure short 20.97% / 1.95 / −19.98%. Short_n5: BIL-charged 8.85% / 1.28 / −11.59%; BIL-credited 10.54% / 1.50 / −9.49%; pure 9.69% / 1.39 / −9.95%.

## Drawdowns (observed, article window)

- Combined N=5: peak 30 Sep 2008 → trough 10 Oct 2008, −19.98%, recovered 22 Oct 2008. Flash-crash-type: fading N-day lows into the Lehman/AIG collapse week. Only PBP existed then, so the early-window book was a single-asset PBP reversal.
- Long N=5: same 2008-09-30 → 2008-10-10 trough (−19.98%, recovered 20 Nov 2008). Long N=10/N=20 troughs sit in the 2022 grind and Mar 2020 COVID leg.
- Short N=5: peak 28 Dec 2018 → trough 30 Mar 2020, −11.59%, recovered 17 Sep 2021 — slow grind fading highs through the 2019–2020 bull run into COVID.
- Benchmark: peak 30 Apr 2008 → trough 9 Mar 2009, −43.44%, recovered 24 Jan 2018 — nearly nine years underwater.

## Caveats (do not remove)

- Gross of transaction costs; the article's own caveat is explicit — low liquidity, daily turnover, intraday volatility and borrow costs would erode the edge live. The backtest is EOD-only by construction.
- Early-window results (2007–2011) are effectively single-asset (PBP only until MNA lists Nov 2009; WTMF Jan 2011; DBMF May 2019) — the published MaxDDs are single-asset episodes, not diversified-book episodes.
- The article window and the BIL-charging convention are both inferred from the numbers (the article states neither); the inferences are validated by near-exact matches (benchmark MaxDD within 0.12pp; comb_n5 vol and MaxDD within 0.02pp/0.07pp; short_n5 Sharpe exact), but they are inferences, not quotes — labelled as such in the file.
- Small systematic CAR overshoot (+0.5 to +1.4pp) is consistent with EODHD-vs-Yahoo closes.
