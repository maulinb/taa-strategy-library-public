# Algorithm Strat — Pre-Election Drift (preelection)

**Source:** Vojtko, Radovan & Cisár, Dominik (2020), "Pre-Election
Drift in the Stock Market", Quantpedia blog, Jan 2020.
**Implementation:** `strategy_preelection.py` (promoted to the repo
root 2026-10-31; paper-map row proposed at promotion, added by the
coordinator — this spec does not edit the map).
**Verdict:** VERIFIED — headline figures replicate to within 0.03pp
(mean), 3pp (flat total), or exactly (single-day extremes).

## 1. The bet

Long the S&P 500 for the six trading days into U.S. Election Day
(D−5 through D−0). The election date is fixed years in advance;
uncertainty peaks just before the vote and the market prices the
resolution — equities drift up ~0.39% a day on the five pre-election
days. Post-election days carry no drift (the uncertainty is gone)
and are excluded.

## 2. Paper findings (1950–2018, 35 elections)

| Fact | Value |
|---|---|
| Average return per election (D−5 to D−0) | +2.46% |
| Average performance p.a. | 1.23% |
| Flat performance since 1950 | +125.48% ($10k → $22.5k) |
| Max decline (worst single held day) | −2.47% |
| Max increase (best single held day) | +10.79% |
| Return-to-drawdown ratio | 0.50 |
| Daily drift | +0.39%/day pre-election; +0.41% incl. D0 |
| Events | 35 in 68 years; 210 anomaly days total |

## 3. Implementation (this build)

- **Universe:** S&P 500 index (^GSPC daily closes, cached at
  `data/GSPC_daily.csv`, 1950-01-03 → 2026-10-26). Tradable proxy:
  SPY (from 1993).
- **Election day:** Tuesday after the first Monday in November,
  every even year (Nov 2–8). Computed deterministically — no
  external calendar needed.
- **Closing day C:** election day if it is a trading day, else the
  next trading day. (The NYSE was closed on Election Day in
  1950–1968 for all federal elections and in the presidential
  years 1972/1976/1980 — 13 of the 35 paper-window events have no
  election-day close in Yahoo's ^GSPC series. For those events the
  window runs through the first trading session after the vote.)
- **Held days:** the 6 trading days ending on C. Entry at the close
  of the trading day before the window; exit at the close of C.
- **Modes (never collapsed — one row per mode; parameters are the
  `MODE_REGISTRY` values, read as a `.copy()` per construction):**

| Mode | Window | `start_off` | `end_off` | Held days |
|---|---|---|---|---|
| `preel_d5d0` | Headline — D−5 to D−0 | 5 | 0 | 6 |
| `preel_d5d1` | D−5 to D−1 (excl. election day) | 5 | 1 | 5 |
| `preel_d0` | Election day only | 0 | 0 | 1 |

  Held days = the trading days from `C − start_off` through
  `C − end_off` inclusive, where C is the closing day defined above
  (election day if a trading day, else the next trading day).
  Entry at the close of the trading day before the first held day;
  exit at the close of C. Uninvested capital earns 0.

- **Panel contract (§4.4):** `SELF_LOADING = True`. The strategy
  ignores the runner's price panel entirely and loads its own
  daily ^GSPC series (`data/GSPC_daily.csv` via `ensure_cache`,
  registered builder `data/pull_gspc_daily.py`); `Algo.prepare_panel`
  therefore returns the panel untrimmed for this strategy, and no
  warmup trimming applies — the full 1950→present series is needed
  because election windows reach back to 1950 and the per-event
  statistics are computed over the whole history. The strategy is
  event-driven (daily), not monthly: there are no month-end
  rebalances, so the last-trading-day month-end rule does not
  apply, and there is no weights panel B, so Convention A (no
  inner shift on B) is vacuous — same-day held returns are taken
  directly from the ^GSPC close-to-close series.

- **Costs:** none modelled (one round trip per even year).

## 4. Validation (paper window 1950–2018, n = 35; ours vs published)

| Mode | Per-event mean (ours / paper) | Flat (ours / paper) | Ann. mean (ours / paper) | Win rate |
|---|---|---|---|---|
| `preel_d5d0` | +2.44% / +2.46% | +128.29% / +125.48% | 1.22% / 1.23% | 85.7% |
| `preel_d5d1` | +1.90% / — | +91.20% / — | 0.96% / — | 82.9% |
| `preel_d0` | +0.51% / — | +19.39% / — | 0.26% / — | 71.4% |

Single-day extremes (headline, paper window): worst −2.47% on
1950-11-06 and best +10.79% on 2008-10-28 — **exact** matches to
the paper's table. Best event: 2008, +18.47%.

Full window (38 events to 2024): mean +2.17%, flat +122.03%, win
78.9% — the edge persists out of sample, slightly weaker.

## 5. Drawdowns (observed, full window)

- `preel_d5d0`: MaxDD −4.83%, peak 2018-11-06 → trough 2022-11-03,
  not yet recovered (2020 + 2022 windows both negative).
- `preel_d5d1`: MaxDD −6.56%, peak 2018-11-01 → trough 2022-11-03,
  not yet recovered.
- `preel_d0`: MaxDD −2.54%, peak 1974-11-05 → trough 1978-11-07,
  recovered 1982-11-02.

## 6. Risks and limits

- One event every two years: a drawdown is measured in years, and
  the sample is only 35 events — a single regime change (e.g.
  elections becoming less uncertain, or a contested-election shock
  inside the window) moves the statistics a lot.
- Standalone return is only ~1.2% p.a.; this is a sleeve for a
  calendar composite, not a strategy on its own.
- Companion (different build): the post-election D+1 SHORT
  multi-asset drift is `strategy_electiondrift.py` (Dujava 2026).

## 7. How to run

```bash
python3 strategy_preelection.py
```

Prints per-mode daily-series stats and per-event stats (mean, flat,
win, best/worst, worst/best event years) for the paper window and
the full window. Data: `data/GSPC_daily.csv` (yfinance ^GSPC).
