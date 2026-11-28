# Implementation Spec — Silicon vs. Satoshi (Donchian Rotation, QQQ/BTC)

**File:** `strategy_siliconsatoshi.py` (class `SiliconSatoshi`)
**Source:** Cyril Dujava (Quantpedia), "Silicon vs. Satoshi: Tactical Asset
Rotation Between NASDAQ-100 and Bitcoin" (2 July 2026);
https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/;
saved PDF snapshot at `docs/literature/web/siliconsatoshi-quantpedia/paper-page.pdf`
(captured 2026-10-17).
**Replication status:** labeled reconstruction of a practitioner research
note (not a peer-reviewed paper); implemented from the public rules as
stated in the article.
**Spec scope:** all 14 modes of `SILICON_SATOSHI_MODE_REGISTRY` — the
7 paper modes (0% cash) plus the 7 `_bil` library-principle twins
added Nov 20, 2026 (same rule, cash in BIL).

## 1. Modes

| Mode | Variant | Lookback(s) | Cash |
|---|---|---|---|
| `ss_a_w20` | A (QQQ priority) | 20-day Donchian | 0% (paper) |
| `ss_a_w10` | A | 10-day | 0% (paper) |
| `ss_a_w30` | A | 30-day | 0% (paper) |
| `ss_a_ens1030` | A | 10/20/30-day signal-average ensemble (the paper's recommended diversification across horizons) | 0% (paper) |
| `ss_b_w05` | B (BTC priority) | 5-day | 0% (paper) |
| `ss_b_w25` | B | 25-day | 0% (paper) |
| `ss_b_ens1030` | B | 10/20/30-day ensemble | 0% (paper) |
| `ss_a_w20_bil` | A | 20-day | BIL (3m T-bill rate) |
| `ss_a_w10_bil` | A | 10-day | BIL |
| `ss_a_w30_bil` | A | 30-day | BIL |
| `ss_a_ens1030_bil` | A | 10/20/30-day ensemble | BIL |
| `ss_b_w05_bil` | B | 5-day | BIL |
| `ss_b_w25_bil` | B | 25-day | BIL |
| `ss_b_ens1030_bil` | B | 10/20/30-day ensemble | BIL |

Variant A: QQQ > BTC > cash. Variant B: BTC > QQQ > cash.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Leg |
|---|---|---|
| `equity` | QQQ | "silicon" — Nasdaq-100 leg |
| `crypto` | BTC-USD | "satoshi" — Bitcoin leg |
| `cash` | CASH | fallback state in the paper modes — the implicit remainder, earns **0%** (matching the paper's 0% risk-free assumption) |
| `cash` | BIL | fallback state in the `_bil` modes — an explicit B column (`B[BIL] = 1 − w_QQQ − w_BTC`) earning the 3-month T-bill rate via the BIL fund (library cash principle, Nov 20, 2026) |

**Note:** `CASH` is not a tradable ticker; it is the implied uninvested
remainder in the paper modes (B only carries the QQQ and BTC columns).
In the `_bil` modes B carries an explicit BIL column and X carries
BIL's relatives from the panel (BIL is in DATA_SOURCES yahoo, so the
runner panel includes it; `run()` raises loudly if BIL is missing
from the panel rather than silently running a 0%-cash twin).
`required_tickers()` returns `[QQQ, BTC-USD]` for paper modes and
`[QQQ, BTC-USD, BIL]` for `_bil` modes. BIL starts 2007-05-30; the
window starts 2014 (BTC binds), so no truncation.

## 3. Data inputs and point-in-time timing

- **Prices:** daily QQQ and BTC-USD closes from Yahoo Finance.
- **Deviations D1–D2:** the paper uses Bitfinex hourly BTC resampled to daily
  bars (we use Yahoo daily closes); the paper's backtest keeps BTC's weekend
  bars, but the library runner uses a weekday-only calendar, so weekend
  breakouts/resolution are missed.
- **No transaction costs** (D4; the paper also reports gross of costs).

## 4. Signal computation (per date t)

For each lookback w: breakout indicator
`bo_t(w) = 1 iff close_t > max(close_{t−w} … close_{t−1})` — **strict**:
a close exactly equal to the channel high is NOT a breakout.

- **Variant A:** `in_QQQ = bo_QQQ`; `in_BTC = (~bo_QQQ) & bo_BTC`; else cash.
- **Variant B:** `in_BTC = bo_BTC`; `in_QQQ = (~bo_BTC) & bo_QQQ`; else cash.
- **Ensembles:** the per-lookback target allocations are averaged
  (fractional positions allowed), matching the paper's "averaging signals
  from the 10, 20, and 30-day variants".

Weights are never emitted before the signal is defined for all lookbacks
(each leg needs w+1 valid observations per lookback).

## 5. Execution timing

**Convention A:** the signal computed on date t's close is a decision for
t; the runner applies weights with a 1-day shift, so positions take effect
at t+1 (no lookahead).

## 6. Warmup

`min_history_days = max(lookbacks) + 10` (e.g. 40 for the 30-day modes).
Plus the per-lookback full-window requirement in §4.

## 7. Panel contract

**Runner default panel (no `prepare_panel` override).** `run()` reads QQQ
and BTC-USD from the supplied price frame (raises if either is missing),
dedupes the index, forward-fills, and computes. No self-loading.
In `_bil` modes it additionally requires BIL in the panel (raises
if missing).

**Start-date note (dual cash, Nov 20, 2026):** the runner trims each
equity curve to the first date with a non-zero position
(`trim_to_first_position`). The paper modes hold nothing during
warmup (B is all-zero until the first breakout), so their reported
start is the first breakout day; the `_bil` modes hold BIL from the
first valid signal date, so their reported start is that date
(13–14 days earlier — e.g. ss_a_w20 starts 2014-10-28, ss_a_w20_bil
2014-10-15). The `_bil` start is the strategy's own warmup end
(first date with w+1 valid observations); the extra ~2 weeks are
real BIL-earning days, not an artifact — but the CAGR windows differ
by those days, so compare the twins with the starts in mind. The
delta is dominated by the cash yield (52–71% of days in cash), not
by the start shift (~0.005% equity).

## 8. Reference results (for validation, not for fitting)

Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-10 panel;
14 ran, 0 omitted). Paper modes bit-identical to the pre-change trial:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `ss_a_w20` | 33.99% | 1.36 | −23.16% |
| `ss_a_w10` | 36.78% | 1.40 | −26.80% |
| `ss_a_w30` | 36.23% | 1.46 | −20.75% |
| `ss_a_ens1030` | 35.86% | 1.45 | −20.41% |
| `ss_b_w05` | 61.06% | 1.74 | −25.77% |
| `ss_b_w25` | 44.08% | 1.55 | −27.74% |
| `ss_b_ens1030` | 46.35% | 1.61 | −27.81% |

`_bil` modes (same window; starts 13–14 days earlier per the §7 note):

| Mode | CAGR | Sharpe | MaxDD | ΔCAGR vs paper twin |
|---|---|---|---|---|
| `ss_a_w20_bil` | 35.65% | 1.42 | −22.40% | +1.66pp |
| `ss_a_w10_bil` | 38.34% | 1.47 | −23.88% | +1.56pp |
| `ss_a_w30_bil` | 38.08% | 1.54 | −20.25% | +1.85pp |
| `ss_a_ens1030_bil` | 37.63% | 1.52 | −17.49% | +1.77pp |
| `ss_b_w05_bil` | 62.51% | 1.79 | −25.80% | +1.45pp |
| `ss_b_w25_bil` | 45.95% | 1.62 | −27.00% | +1.87pp |
| `ss_b_ens1030_bil` | 48.25% | 1.68 | −26.57% | +1.90pp |

The deltas are 15–19× the "10bps" expectation: the strategy sits in
cash 52–71% of days (mean BIL weight 52.3–71.2%) at a realized
1.87–1.95%/yr BIL yield, and cash earned during long idle stretches
compounds through later leg returns (cash share × yield ≈ 1.0–1.3pp;
the measured +1.45–1.90pp includes that compounding interaction).

Published figures from the article (2019–2025 window; these are the
**paper's** numbers, not ours):

- Variant A 20-day: 39.5% CAGR / 1.68 Sharpe / −17.6% MaxDD.
- Variant B 5-day: 47.06% CAGR / 1.422 Sharpe / −23.94% MaxDD (worst
  published drawdown; mechanism: simultaneous breakdown of both legs forces
  cash only AFTER both channels fail; re-entry whipsaws on failed
  breakouts).
- Variant B 25-day: 34.48% CAGR / 1.302 Sharpe / −17.98% MaxDD (best
  drawdown).
- Benchmark context (2019–2025): 50/50 QQQ/BTC −59.03%; 100% BTC −76.63%;
  100% QQQ −35.62%.

## 9. Known deviations / ambiguity flags

1. **Lookback-set mismatch:** the module docstring header says "lookbacks
   5/10/15/20/25/30/40/50 days", but the registry implements only
   5, 10, 20, 25, 30 (plus the 10/20/30 ensembles). Follow the CODE
   (the registry) in case of conflict; the docstring list is aspirational.
2. Yahoo BTC-USD daily closes instead of Bitfinex hourly bars (D1).
3. Runner panel is weekday-only; the paper's effective calendar is
   also QQQ's, but it samples BTC at QQQ's 16:00 ET close (D2) — see
   item 6 for why that distinction drives the MaxDD gap.
4. Cash earns 0% (D3, matches the paper); no transaction costs (D4).
5. `CASH` is the implied remainder, not a ticker column — backtest code
   must account for it as 1 − invested. In the `_bil` modes the
   remainder is an explicit BIL column instead (added Nov 20, 2026).
7. **Dual cash (Nov 20, 2026):** the `_bil` modes are a library-principle
   variant, NOT the paper's rule — the paper models the risk-free rate
   at 0%. The paper modes keep 0% cash bit-identically.
6. **KNOWN DISCREPANCY — MaxDD gap (audited 2026-11-17):** ours vs
   published on the paper window (2019-01-01 → 2025-12-31): A20
   35.75% CAGR / −23.16% MaxDD vs 39.53% / −17.59%; B05 48.90% /
   −25.77% vs 47.06% / −23.94%; B25 34.71% / −27.74% vs 34.48% /
   −17.98%. The rotation logic was audited line-by-line against the
   article and is faithful to the stated rule (strict close > max of
   prior w closes, priority ordering, T+1 execution, no double lag in
   the runner). Tested variants — BTC channels on the native 7-day
   calendar, union-calendar compounding, sticky Donchian state with
   lower-channel exit, ±1-day BTC signal shifts — all read worse than
   the root. A 2026-11-16 sandbox rebuild with same-day BTC alignment
   reproduced the published MaxDDs exactly (A5 −19.51%, A20 −17.56%,
   B5 −23.94%) on the same Yahoo price file, but was deleted as a
   duplicate before its construction could be diffed. The rule is
   extremely BTC-timing-sensitive (one-day BTC signal lag → A20 MaxDD
   −51.6% in our harness). Attributed cause: BTC sampling — the paper
   samples Bitfinex hourly BTC at QQQ's 16:00 ET close; the library
   panel carries Yahoo BTC-USD daily closes (00:00 UTC) and drops
   weekend rows for all strategies. Not closable from inside the
   strategy; no logic change made.
   **Decision (Nov 18, 2026): BOTH closing routes are DEFERRED — no
   hourly Bitfinex source wired; runner calendar exemption out of
   scope. The MaxDD gap stays an annotated known discrepancy; do not
   re-open either route without Maulin's direction.**

## 10. Pseudocode

```
INPUT: daily QQQ, BTC-USD closes (runner panel)
for each lookback w:
    bo_eq[t]  = close_t(QQQ) > max(close_{t-w}..close_{t-1}(QQQ))
    bo_cr[t]  = close_t(BTC) > max(close_{t-w}..close_{t-1}(BTC))
    if variant A: in_eq = bo_eq;        in_cr = (~bo_eq) & bo_cr
    if variant B: in_cr = bo_cr;        in_eq = (~bo_cr) & bo_eq
w_eq = mean(in_eq over lookbacks); w_cr = mean(in_cr over lookbacks)
# cash = 1 - w_eq - w_cr (implicit, earns 0% in paper modes;
# explicit BIL column in _bil modes, earning the 3m T-bill rate)
# Runner B.shift(1): positions take effect t+1.
```
