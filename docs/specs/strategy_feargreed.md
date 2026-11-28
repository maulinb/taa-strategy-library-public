# Implementation Spec — CNN Fear & Greed Momentum / Contrarian Systems (SPY, SSO)

**File:** `strategy_feargreed.py` (class `FearGreed`)
**Source:** practitioner backtest (Substack), "CNN Fear and Greed Index
Strategy: Reddit Backtest Revisited" (~2026-10-01; revisits an August 30,
2024 Reddit post).
URL: https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit.
Saved: `docs/literature/web/feargreed-backtest/paper-page.pdf` (PDF snapshot,
2026-10-17).
**Replication status:** RULE REPLICATION of a practitioner's published
backtest post (NOT a peer-reviewed paper). The author rebuilt his original
WealthLab run in Python and checked every trade against it; the post gives
full trade statistics plus a data/rules appendix. Paper-map status: "verified
replication (contrary items documented)".
**Spec scope:** all three modes. This is the ONLY library file trading the
CNN Fear & Greed Index (sentiment momentum, not price momentum).

## 1. Modes

| Mode | Rule | Vehicle |
|---|---|---|
| `feargreed_trend` | Trend system (the post's headline): buy at the next decision after the F&G Index closes at a 50-day high (ties included); sell after it closes at a 15-day low (ties included). One position at a time; SHY cash when flat | SPY |
| `feargreed_contrarian` | "Couch-cushion" contrarian: buy F&G < 25, sell F&G > 75 (hysteresis band 25–75) | SPY |
| `feargreed_trend_sso` | Identical trend signals traded in SSO (2x S&P 500) — tests the author's "a system this calm can be scaled up" claim | SSO |

## 2. Universe (exact tickers and roles)

| Mode | `equity` | `cash` |
|---|---|---|
| `feargreed_trend` | SPY | SHY |
| `feargreed_contrarian` | SPY | SHY |
| `feargreed_trend_sso` | SSO | SHY |

Roles come from each mode's `tickers` dict (`{"equity": ..., "cash": ...}`);
logic reads `self.equity` / `self.cash` from it, never literals.

## 3. Data inputs and point-in-time timing

- **Signal data:** CNN Fear & Greed daily closes from
  `data/feargreed_cache.csv` (built by `data/pull_feargreed.py`, registered
  in `data/ensure_cache.py`), covering **2011-01-03 → 2026-10-14**. The cache
  merges CNN's live dataviz endpoint (full precision, ~1yr window, needs
  browser headers) with a daily GitHub-Actions archive for 2011-01-03
  onward. **The 2011–2024 archive history is integer precision** while the
  author's WealthLab run used full-precision CNN closes — tie cases at the
  50-day-high/15-day-low boundary can fire a day early/late vs the original
  trade list (documented deviation #3).
- **Price legs:** taken from the passed-in price panel when the equity/cash
  columns are available (`df[c] = prices_daily[c].reindex(df.index)`),
  otherwise from the cache's own SPY/SSO/SHY columns.
- **No zero-filling through the warmup:** the backtest starts at the first
  date where the F&G index AND both price legs exist
  (`valid = df[["fear_greed", equity, cash]].dropna()`).
- **Trend signal:** `entry = (fg >= rolling(50, min_periods=50).max())`
  (needs a FULL 50-day window — the source's dropped day-2 warmup trade is
  excluded the same way); `exit = (fg <= rolling(15, min_periods=15).min())`.
  Ties included on both.
- **Contrarian signal:** `entry = (fg < 25.0)` (strict); `exit = (fg > 75.0)`
  (strict) — a hysteresis band: between 25 and 75 the prior position stands.
- **State machine** (one position at a time): weight = 1.0 from the
  entry-signal close through the exit-signal close, 0.0 otherwise. When entry
  and exit fire on the same day, **entry wins if flat, exit wins if long**.

## 4. Signal computation (per close t)

1. Compute the entry/exit booleans for the mode's rule on the F&G close at t
   (ties included for trend; strict 25/75 bands for contrarian).
2. Run the state machine forward: `holding` flips on entry (if flat) /
   exit (if long); `w[t] = 1.0 if holding else 0.0`.
3. `B = {equity: w, cash: 1 − w}` on the valid index.

## 5. Portfolio construction

- **Binary:** 100% equity or 100% SHY. One position at a time; no partial
  sizing, no leverage beyond the SSO vehicle itself.
- The trend system sits in cash ~76% of the time (in-market 24.0%
  measured); the contrarian system is in-market 57.6% (>2× the trend system).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 50-day-high / 15-day-low ties | Included — a close exactly equal to the trailing max (min) fires entry (exit) |
| Same-day entry + exit | Entry wins if flat; exit wins if long |
| Contrarian band edges | Strict `< 25` buy, strict `> 75` sell; 25–75 holds prior |
| Warmup | Full 50-day F&G window required before any trend entry |

## 7. Warmup, validity, and start of track record

- **Warmup is internal to the signal data:** the F&G cache starts 2011-01-03;
  the first ~49 days cannot produce a trend entry (`min_periods=50`).
- The backtest starts at the first date with F&G + both price legs valid
  (2011-01-03 in practice).
- **Panel contract:** DEFAULT — `prepare_panel` is NOT overridden; the
  runner hands this strategy the standard trimmed panel. This is correct:
  the binding constraint is the strategy's own F&G cache (starts
  2011-01-03, loaded internally via `ensure_cache`), not the price panel;
  the runner panel only needs to cover the equity/cash legs from 2011 onward
  (SPY from 1993, SSO from 2006-06-21, SHY from 2007-11-30 — all covered by
  the default common-valid trim). If a leg is missing from the panel, the
  strategy falls back to the cache's own price columns. No pre-trim history
  is needed for any signal. (The class is not formally flagged
  `SELF_LOADING` — the signal is self-loaded but the price legs honor the
  runner panel when present; reviewer may consider the flag for clarity, but
  behavior is correct either way.)

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** event-driven (signal changes), not calendar —
  ~3 trades/year for the trend system; contrarian holds average ~120 days.
- **Signal → execution:** the close-t decision is recorded at t; Convention
  A — the runner's `B.shift(1)` applies the one-day execution lag, so the
  signal is executed against day t+1's close-to-close total return. This
  approximates the source's "next open" fill (deviation #2: overnight gaps
  on entry/exit days are included here, excluded there).
- **Between signals:** position held constant. No intra-signal trading.
- **Costs:** none modeled (matches the source: no commissions/slippage/taxes,
  no interest on cash).
- **Cash treatment:** cash earns **SHY total return** (repo cash convention)
  — deviation #1 from the source, which assumes zero interest on cash, so
  this implementation's CAGR runs slightly hotter in every mode.

## 9. Worked example (trend mode)

F&G closes: …, 62, 64, 64, 61 with trailing-50d max = 64 → the second 64
(close ≥ trailing max, tie included) fires ENTRY at that close; weight = 1.0
from that close onward. Later F&G prints 30 with trailing-15d min = 30 →
close ≤ trailing min fires EXIT; weight = 0.0 (100% SHY) from that close.
Executed (runner Convention A) against the following days' SPY returns.

## 10. Reference results (for validation, not for fitting)

2011-01-03 → 2026-10-14, runner Convention A, SHY cash (from
`data/paper_algorithm_map.csv`; trade list in `data/feargreed_validation.csv`):

- `feargreed_trend`: **7.40% CAGR / 1.18 Sharpe / −9.38% MaxDD** — 49 trades
  (pub 51), 71.4% win (pub 70.6%), avg trade +2.01% (pub +2.05%; winners
  +3.37% / losers −1.38% vs pub +3.46% / −1.35%), 3.1 trades/yr, avg hold
  19.5d (pub 18.6d), in-market 24.0% (pub 24%), best +12.39% Dec-2011 →
  Feb-2012 (pub +11.0%), worst −4.09% (pub −3.7% Feb-2023). Signal-ON days:
  SPY +25.9%/yr @ 12.3% vol (pub +29.9% @ 12.2%); signal-OFF: +11.0%/yr @
  18.2% vol (pub +11.7% @ 18.3%). OOS since the Aug-2024 post: 6 trades,
  5W/1L, +17.1% compounded (pub 7 trades, 5W/2L, +17.1%). **NOT replicated:**
  2022 was −2.6% (pub +1.2%) — the source's "no losing years" claim fails
  under Convention-A execution.
- `feargreed_contrarian`: **9.70% CAGR / 0.69 Sharpe / −28.32% MaxDD** — 17
  closed trades (pub 18), 15W/2L = 88.2% win (pub 17W/1L), avg trade +7.55%,
  avg hold 119.9d, in-market 57.6%, MaxDD −28.32% (pub −28.6% in 2020); big
  loss −9.22% Dec-2021 → Dec-2022 (pub −11.1%); long since Oct-2025, +17.6%
  so far (pub +17.3%). Made more money than the trend system.
- `feargreed_trend_sso`: **12.85%/yr / 1.06 Sharpe / −16.65% MaxDD** (pub
  12.5%) vs SPY buy-and-hold 14.19% (pub 14.1%), MaxDD ~half of SPY B&H's
  −33.72% (pub: "about half the drawdown"); worst day −11.57% on 2020-06-11
  (pub −11.6% — exact match); biggest losing trade −8.20% (pub −7.7%); OOS
  since Aug-2024 +32.1% compounded (pub +32.3%).

## 11. Known deviations from the source post

1. **Cash earns SHY total return** (source assumes zero interest on cash) —
   our CAGR runs slightly hotter in every mode.
2. **Convention-A close-to-close execution** vs the source's next-open fill —
   overnight gaps on entry/exit days are included here, excluded there
   (explains part of the 2022 discrepancy).
3. **Integer-precision 2011–2024 F&G archive** vs the author's full-precision
   CNN closes — boundary tie cases can fire a day early/late (explains the
   49-vs-51 trade count and small trade-stat deltas).

## 12. Pseudocode

```
INPUT: F&G daily closes fg[2011-01-03..] (self-loaded cache); price legs
       SPY/SSO/SHY from the runner panel when available, else the cache
idx = first date with fg, equity, cash all valid        # 2011-01-03
if rule == trend:
    entry[t] = (fg[t] >= max(fg[t-49..t]))               # full 50d window
    exit[t]  = (fg[t] <= min(fg[t-14..t]))               # full 15d window
else:
    entry[t] = (fg[t] < 25.0);  exit[t] = (fg[t] > 75.0)
holding = False
for t in idx (chronological):
    if holding and exit[t]:   holding = False            # exit wins if long
    elif not holding and entry[t]: holding = True        # entry wins if flat
    w[t] = 1.0 if holding else 0.0
B = {equity: w, cash: 1 - w}                             # Convention A:
                                                         # runner shifts 1 day
portfolio daily return: r(d) = w(d-1)×(P_eq(d)/P_eq(d-1) − 1)
                               + (1−w(d-1))×(P_cash(d)/P_cash(d-1) − 1)
```
