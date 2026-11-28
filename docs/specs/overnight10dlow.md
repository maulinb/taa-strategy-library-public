# Algorithm Strat: Overnight 10-Day Low Dip-Buy — Kryptera, Medium, 21 Oct 2026 (overnight10dlow)

Source: Kryptera, "The Strategy That Only Works 7% of the Time (And Why That's the Point)", Medium, 2026-10-21. https://medium.com/@Kryptera/the-strategy-that-only-works-7-of-the-time-and-why-thats-the-point-76a34a956942
Build: `research/sandbox/sandbox_strategy_overnight10dlow.py`.
Status: sandbox only. LABELED RECONSTRUCTION of the article's stated rule; verdict HONEST NEGATIVE — the article's three claims reproduce (Sharpe ties B&H, CAGR loses badly, 7% in market), and the strategy is not promotable as a return vehicle: 1.64% CAGR vs 10.69% B&H on the article window.

## Data

- `data/donchian_ohlc_SPY.csv` — daily Yahoo **adjusted** OHLC for SPY, 1993-01-29 to 2026-10-27, no nulls. True opens from the same adjusted pull as the closes, so overnight legs (Open_{t+1}/Close_t) are on one consistent basis — no raw-Open / adjusted-Close mixing, no split/dividend artefacts in the leg.
- Cross-check: the file's closes match `data/taa_prices.csv` SPY adjusted closes to ~1bp max. The repo's other SPY OHLC file, `data/spy_ohlc_daily.parquet` (1999-01-04 onward), is UNADJUSTED and is NOT used here (its closes diverge from adjusted closes by up to ~62% cumulatively through splits/dividends).
- Panel hygiene: duplicate dates dropped (keep first); any NaN in Open/Close raises loudly rather than running on a broken panel.
- Sample start: first signal date is 1993-11-11 (200 trading days of warmup for the 200-day MA). Article window = 1993-11-11 to 2025-12-31 (8,089 trading days); full window to 2026-10-27 (8,295 days).

## Signals (daily; no lookahead — the signal uses closes known at day t's close, the leg uses the next trading day's open)

- Trigger: close_t **strictly below** the minimum close of the prior N−1 trading days (a tie is NOT a new low).
- Regime filter: close_t **above** the 200-day simple moving average of closes (SMA computed on the same adjusted closes, min_periods = 200).
- Trade: buy the signal-day close, sell the next trading day's open. Exactly one night per trade. No stop-loss, no profit target, no indicator stack, no holding-period extension.
- Sizing: 100% of equity per trade (fully invested on signal nights, flat otherwise — no leverage, no partial sizing).
- Daily strategy return: on the realisation day t+1, `Open_{t+1}/Close_t − 1 − 0.0006`; 0.0 on all flat days. Equity compounds the daily series in calendar time.
- Costs: 1bp fees + 2bp slippage per fill, entry and exit = 6bp (0.06%) per round trip, exactly as the article states.

## Modes (one row per mode; modes are never collapsed)

| Mode | N (closing-low lookback) | 200-day MA filter | Hold | Trades (article window) | Time in market |
|---|---|---|---|---|---|
| `overnight10dlow` | 10 (headline) | Yes | 1 night, close → next open | 601 | 7.4% |
| `overnight05dlow` | 5 (sensitivity) | Yes | 1 night, close → next open | 1,138 | 14.1% |
| `overnight20dlow` | 20 (sensitivity) | Yes | 1 night, close → next open | 306 | 3.8% |

The N=5 / N=20 modes are this build's own sensitivity check, NOT the author's sweep (the article swept other N but publishes no sweep table). Do not quote them as published. No grid-search was run to find a winner — these are the only two alternates tested.

## Portfolio construction

- Single-asset (SPY only), binary in/out: 100% long SPY overnight on signal nights, 100% cash (0% return, not BIL) otherwise. No short leg, no second asset, no rotation.
- No dividends are double-counted: adjusted closes/opens already reflect them; the overnight leg is a pure price ratio on the adjusted series.

## Validation (2026-10-28; repo stats convention — `utils_plotting.compute_stats`: CAGR annualised by calendar years, Sharpe = CAGR/vol)

| Mode | Ours CAGR / Sharpe / MaxDD (article window, to 2025-12-31) | Published (article, 1993–2025) |
|---|---|---|
| overnight10dlow | 1.64% / 0.648 / −6.35% (ann. mean 1.66%, vol 2.53%) | Ties B&H on Sharpe, loses badly on CAGR, 7% in market |
| overnight05dlow | 1.69% / 0.519 / −11.93% (vol 3.25%) | — (not published) |
| overnight20dlow | 0.75% / 0.369 / −6.13% (vol 2.03%) | — (not published) |

SPY buy-and-hold on the same article window: CAGR 10.69% / vol 18.80% / Sharpe 0.569 / MaxDD −55.19%. Full window (to 2026-10-27): headline 1.79% / 0.702 / −6.35% (626 trades, 7.5% in market, win rate 61.2%); B&H 10.85% / 0.581 / −55.19%.

Headline trade detail (article window): 601 trades, win rate 60.6%, avg trade +0.089% net (+0.149% gross), avg win +0.406%, avg loss −0.398%. Best trade +4.03% (realised 7 May 2010, flash-crash bounce); worst −4.05% (realised 2 Aug 2024, weak-jobs gap-down).

The article's claims reproduce: (1) time in market 7.4% vs published 7%; (2) Sharpe 0.648 vs B&H 0.569 — same ballpark, a tie within noise (ours slightly above, not exactly equal); (3) CAGR 1.64% vs 10.69% — loses badly, as claimed.

## Drawdowns (observed)

- Worst: peak 4 Oct 2018 → trough 27 Oct 2020, −6.35%, recovered 30 Nov 2021 (~3.1 years). A slow grind: 2018–2020 averaged ≈0% per trade while the 200-day filter stayed passed — the overnight bounce decayed and 6bp/trade costs plus small losses bled the equity a few bp at a time.
- Second: peak 17 Oct 1997 → trough 27 Oct 1997, −4.36%, recovered 29 Jul 1998. A crash leg: worst trade −3.29% realised 27 Oct 1997 (the −7% circuit-breaker day). The trade is long into the open with no stop, so bad overnight news is taken in full.
- The 200-day filter switches the strategy OFF for whole years: zero trades in 2001 and 2008 (equity flat through all of 2008), 8 trades in 2022. It dodged the GFC entirely — and sat out the recoveries too.
- Edge decay: win rate / avg trade by decade — 1990s 63.9% / +0.14%, 2000s 68.6% / +0.12%, 2010s 52.7% / +0.04%, 2020s 62.2% / +0.07%. Thinner since the 2010s.

## Caveats (do not remove)

- Costs are decisive: gross of the 6bp/trade the headline mode is CAGR 2.78% / Sharpe 1.080 / MaxDD −4.41% — costs cut ~1.1pp of CAGR and ~0.43 of Sharpe (601 trades × 6bp = 36pp cumulative drag). Any live implementation must clear that cost bar; the article's own cost assumption is what makes the net Sharpe merely tie B&H instead of beating it.
- "New 10-day closing low" (strictly below the prior 9 closes) and "200-day MA" (SMA of closes) are the standard readings of the article's prose — the article never states them explicitly, and its full code block was truncated in the fetched text. If the author's code used `<=` or an EMA, figures would shift slightly; the 7% / Sharpe-tie / CAGR-loss conclusions would not.
- The strategy's return is capped by construction: flat 93% of days means the CAGR can never approach B&H no matter how good the hit rate is. Its only honest use is as a low-correlation diversifier / Sharpe-per-unit-exposure curiosity, not a return vehicle. Do not promote on return grounds.
