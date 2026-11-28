# Algorithm Strat: Nasdaq Leverage Tripod + Vol Target (tripod)

Source: imtaehyun/tripod-signal (GitHub, 2026), "Daily signal dashboard for a
disclosed Nasdaq trend-following leverage rule."
https://github.com/imtaehyun/tripod-signal — created 2026-09-13, updated
2026-10-27. Tripod rule published by YouTube channel 송팀장, 2026-09-01
(repo is an independent reimplementation); Vol Target trend signal by
Mallik (@RealTQQQTrader, YouTube) + repo author's vol sizing. NOT a paper.
Literature: `docs/literature/web/tripod-signal/` (source.md + README.md +
params.py + ADRs 0002/0004/0005 + paper-page.pdf text rendering).
Build: `strategy_tripod.py` at the repo root (promoted 2026-10-31 from
`research/sandbox/sandbox_strategy_tripod.py`, sandbox copy retained as a
record; promotion files are uncommitted pending the coordinator's
commit/push — this spec update is part of that promotion package).
Status: PROMOTED 2026-10-31. VERIFIED — independent replay matches the
source's own code (see Validation). Verdict: PARTIALLY WORKS (Vol Target
consistent with published numbers on the tradable overlap window; Tripod
26.80% vs the author's 24.7% next-session backtest — consistent on
differing windows; trade stats reproduce exactly). CORRECTION 2026-10-27
(deep hunt): the author's Tripod return figures (24.7% next-session /
44.3% same-close) were stated in the repo's CONTEXT.md, missed in the
seed capture; this spec previously said no return figures existed.
COVERAGE CAVEAT (do not drop): ours covers 2010+ only and excludes
1987, 2000–02, and 2008, while the published Vol Target window is ~41y
on synthetic TQQQ — treat as "consistent on the overlap window", NOT
as a replication.

## Data

- `data/taa_prices.csv` (daily Yahoo adjusted closes; registered builder
  `pull_taa_prices.py`).
- Signal index: QQQ adjusted closes as the Nasdaq-100 proxy (deviation D1 —
  the source judges on ^NDX, but the panel's NDX series ends 2023-05-23 while
  QQQ runs through 2026-10-26). NDX-based replays are validation-only.
- T-bill leg: BIL (deviation D2 — source holds SGOV, not in the panel;
  worth ~0.05pp/yr: BIL 13.6bp vs SGOV 9bp expense ratio).
- VIX: `^VIX` daily closes, 1990-01-02–.
- Backtest window: 2010-02-11 (TQQQ inception) to 2026-10-26 (4,202 sessions).
  The source's published Vol Target window is ~41y on synthetic TQQQ and
  CANNOT be matched with real ETFs — no synthetic series is fabricated here.
- Panel hygiene (repo convention): all-NaN weekend rows dropped; rolling
  stats computed per ticker on valid closes only; VIX forward-filled onto
  the signal calendar (4 filled sessions in the source's own data).

## Signals (DAILY — deviation from the library's month-end convention)

Both rules are read after each US close and traded the NEXT session.
Primary fill in this build: next-session-open, approximated by that
session's close-to-close return (weights shifted 1 session). Next-close
fill (shifted 2 sessions) is reported as a sensitivity — it changes
results materially (see Validation); the source's deployed variant decides
at 15:45 ET and trades the same close (ADR 0005), which is NOT implemented
here (needs intraday prices).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Holdings |
|---|---|---|
| `tripod` | 250d MA regime + VIX10 + 52w DD → 4 gears | TQQQ / QQQ+QLD / BIL |
| `voltarget` | 4 latched MAs voted, vol-sized TQQQ weight | TQQQ + BIL |
| `qqq_bh` | QQQ buy-and-hold benchmark | QQQ |

### Per-mode parameters — `tripod`

| Parameter | Value | Source status |
|---|---|---|
| MA length | 250 sessions | INFERRED (transcript mixes "250" and "251") |
| MA kind | SMA | INFERRED (source unspecified) |
| Up band | close > MA × 1.01 → up | stated |
| Down band | close < MA × 0.95 → down | stated |
| Between bands | carry previous regime (hysteresis) | stated |
| VIX window | 10-day average of VIX closes | stated (NOT daily VIX) |
| VIX hot | ≥ 28 de-gears 3x → 1.5x (uptrend) | stated; "NOT an optimum — his chosen risk size" |
| VIX panic | ≥ 18 → 100% cash (downtrend) | stated |
| Drawdown lookback | 252 sessions (trailing high close) | stated |
| Drawdown basis | closing high | INFERRED |
| Drawdown trigger | < −9% de-gears 3x → 1.5x (uptrend) | stated |
| Reference index | ^NDX (QQQ proxy in this build, D1) | INFERRED |
| Execution | read after close, trade next session | stated |

Gears: G3 = up AND VIX10 < 28 AND DD ≥ −9% → 100% TQQQ (3.0x);
G15_UP = up AND (VIX10 ≥ 28 OR DD < −9%) → 50% QQQ + 50% QLD (1.5x);
G15_DOWN = down AND VIX10 < 18 → 50% QQQ + 50% QLD (1.5x);
CASH = down AND VIX10 ≥ 18 → 100% BIL (0x). If today's gear equals
yesterday's, do nothing. G15_UP and G15_DOWN hold the identical book —
moving between them requires no orders (5 occurrences in 35y).

### Panel contract (AGENT_PROCEDURES §4.4)

SELF_LOADING: this strategy does NOT use the runner's panel. `run()`
loads `data/taa_prices.csv` directly (via `ensure_cache`, registered
builder `pull_taa_prices.py`) and computes signals on the FULL
untrimmed history — the 250-day SMA, 252-session drawdown lookback,
and 60-day vol window all need pre-window history — then trims
returns to TQQQ inception (2010-02-11). Trimming the panel to the
common valid period BEFORE signal computation would delay or distort
the first signals and is not permitted for this strategy. Warmup rows
before the first live signal carry zero weight (no position), never a
filled or forward-filled signal.

### Per-mode parameters — `qqq_bh`

| Parameter | Value | Source status |
|---|---|---|
| Holding | 100% QQQ, every session | benchmark (no signal) |
| Signal / thresholds | none | n/a |
| Window | same return window as the other modes (from 2010-02-11) | benchmark |

### Per-mode parameters — `voltarget`

| Parameter | Value | Source status |
|---|---|---|
| MA lengths | [50, 100, 200, 250] SMA | stated |
| Latch bands | on above MA × 1.01, off below MA × 0.99, carry between | stated |
| Vote | share of legs on → 0 / 0.25 / 0.5 / 0.75 / 1.0 | stated |
| Vol windows | [20, 60] days, annualised stdev of simple daily returns, mean of the two | stated |
| Vol floor | 0.05 | stated (never binds in practice) |
| target_vol | 0.35 | stated — a RISK BUDGET, not an optimum |
| ETF leverage | 3.0 (TQQQ) | stated |
| raw | vote × target_vol / (3 × rvol), clamped [0, 1] | stated |
| Weight step | snapped to 5pp grid | stated |
| Rebalance band | adopt only once ≥ 10pp from current holding | stated |
| Max weight | 1.0 (never more than 100% in TQQQ) | stated |
| Idle leg | SGOV in source; BIL here (D2) | stated |

## Portfolio construction

- Tripod: fully invested in exactly one gear at all times (no partial
  weights, no cash drag beyond the CASH gear's T-bill leg).
- Vol Target: weight = fraction in TQQQ, remainder in BIL. The idle leg
  earning T-bills is worth 1.99pp CAGR / 0.08 MAR vs 0% cash at
  target_vol 0.35 (source measurement).
- No transaction costs in this build (the source is also gross).

## Validation (2026-10-27)

### Tripod trade-frequency stats (source's six statistics)

| Statistic | Source (35y) | Source's own code (35.8y, run 2026-10-27) | This build, NDX 1991–2023 | This build, QQQ 2000–2026 |
|---|---|---|---|---|
| Span | 35.7y | 35.8y | 33.3y (panel NDX ends 2023) | 26.6y |
| Trades/yr | 7.93 (8.07 gear keys) | 7.9 | 8.31 (8.46 gear keys) | 6.98 (7.06) |
| Median gap | 6d | 6d | 6d | 6d |
| Zero-change years | 5 (2001, 2002, 2013, 2014, 2017) | same 5 | same 5 | same 5 |
| Longest quiet | 1,001d (~2y7m) | 1,001d | 1,001d | 1,003d |
| Downshifts | 55 | 142 | 140 | 95 |

Five of six reproduce without fitting. Downshifts do NOT reconcile
(source 55 vs ~140) — a counting-convention difference documented by
the source itself (of ~127 contiguous episodes outside 3x, ~55 last
≥ 4 days; the source appears to merge brief round trips without saying
so). Left documented, not fitted.

### Vol Target trade stats

| Statistic | Source prose | Source's own code (40.1y) | This build, NDX | This build, QQQ |
|---|---|---|---|---|
| Changes/yr | ~21.9 | 23.95 | 23.84 | 23.83 |
| Longest quiet | 387d | 412d | 412d | 412d |
| Avg weight | — | 48.9% | 48.1% | 50.6% |
| Avg leverage | 1.9x | 1.47x | 1.44x | 1.52x |
| Fully-cash days | 51.5% * | 12.8% | 13.6% | 17.4% |

\* The 51.5% reconciles as the average CASH-LEG SHARE (1 − avg weight ≈
51%), not the share of fully-cash days. The 1.9x avg leverage does NOT
reconcile with the repo's own code at target_vol 0.35 (it would need avg
weight ~63%, i.e. target_vol ~0.50) and is treated as stale prose; the
code-measured 1.44–1.47x is authoritative.

### Backtest, real ETFs, 2010-02-11 to 2026-10-26 (next-open fill, lag=1)

| Mode | Ours CAGR / Sharpe / MaxDD / MAR | Published | Notes |
|---|---|---|---|
| tripod | 26.80% / 0.753 / −58.17% / 0.461 | none published | worst DD peak 2015-07-20 → trough 2016-06-27 |
| voltarget | 20.96% / 0.790 / −36.69% / 0.571 | 18.1% / — / −40.4% / 0.45 (41y, synthetic TQQQ) | worst DD peak 2011-02-16 → trough 2011-12-21 |
| qqq_bh | 19.36% / 0.961 / −35.12% / 0.551 | NDX B&H 14.2% (41y) | worst DD 2021-12-27 → 2022-11-03 |

Vol Target on the 16.7y overlap window beats the published 41y numbers —
but the windows are not comparable (ours excludes 1987, 2000–02, 2008).
Treat as "consistent with the published numbers on the overlap window",
NOT as a replication.

### Execution-timing sensitivity (same window, next-close fill, lag=2)

Tripod: 34.22% / 0.875 / −58.14% / MAR 0.589. Vol Target: 21.08% /
0.786 / −46.81% / MAR 0.450. The driver is mean-reversion on the day
after a gear change: after de-gear decisions TQQQ averages +1.79% the
next day (n=95, median +1.78%); after re-gear decisions −1.17% (n=91).
The rules are systematically one day late relative to the bounce — the
same phenomenon the source's ADR 0005 prices at ~8pp of MaxDD per unit
of average leverage for its 15:45 same-close decision. The edge is
heavily execution-timing dependent; the lag=1 numbers above are the
conservative (next-open) reading.

## Overlap with the existing library

Root `strategy_tqqquptrend.py` (BestFolio TQQQ/UPRO Trend SMA, 2024) is
a DIFFERENT rule and is NOT a duplicate — verified by reading it:
SPY vs 200-day SMA (no tolerance band) → defense sleeve
(CTA/KMLM/UGL/IEI/IEF) or QQQ-vs-SPY 60-day relative performance to
pick TQQQ/UPRO; monthly month-end signals. Tripod/Vol Target use
daily signals, NDX (not SPY) regimes with hysteresis bands, VIX and
drawdown gates, and vol-sized continuous weights. Same tickers
(TQQQ/QLD/QQQ), different gears/gates/sizing/cadence.

## Promotion recommendation

PROMOTED 2026-10-31 (this package), with the daily-cadence flag
carried prominently: both signal modes are DAILY rules in a month-end
library, so promotion keeps them as daily-signal strategies with the
flag in the dashboard. Do NOT convert to month-end — that would be a
different strategy. Promotion packet: `strategy_tripod.py`,
`tests/test_tripod.py`, this spec, paper-map row proposed to the
coordinator (web-source treatment — source is not a paper),
literature already in `docs/literature/web/tripod-signal/`.
Open items for his call: (1) the QQQ-proxy (D1) vs sourcing a
continuous ^NDX series past 2023; (2) the lag=1 vs lag=2 fill choice
(affects Tripod CAGR by 7.4pp — the largest single judgement in the
build); (3) whether the 15:45 intraday variant (ADR 0005) is ever
in scope for the library.
