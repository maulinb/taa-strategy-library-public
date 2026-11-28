# Algorithm Strat: Mallik TQQQ Trend (mallik)

Source: Mallik (@RealTQQQTrader), published on YouTube (B The Trader),
"STEAL This Simple TQQQ Strategy That Made $1.1 Million".
https://www.youtube.com/watch?v=xoerEBGf5ZA — the rule's written record is
the imtaehyun/tripod-signal README.md (captured in
`docs/literature/web/tripod-signal/README.md`): "Mallik's published trend
rule is a single line: `NDX close > SMA(250)` → 100% TQQQ, else cash."
NOT a paper. This is the unsized base rule behind the tripod build's Vol
Target mode, and the control arm for the whole Tripod cluster.
Literature: `docs/literature/web/mallik-tqqq-trend/` (source.md + video
page text; no transcript is exposed on the video page).
Build: `research/sandbox/sandbox_strategy_mallik.py`.
Status: sandbox only. MIXED — the naked signal cuts the leveraged
drawdown but trails 3x buy-and-hold on return (see Validation).

## Data

- `data/taa_prices.csv` (daily Yahoo adjusted closes; registered builder
  `pull_taa_prices.py`).
- Signal index: QQQ adjusted closes as the Nasdaq-100 proxy (deviation D1 —
  the source judges on ^NDX, but the panel's NDX series ends 2023-05-23 while
  QQQ runs through 2026-10-26).
- Cash leg: BIL (deviation D2 — source says "cash"; BIL is the T-bill proxy,
  same choice as the tripod build; worth only +0.24pp CAGR here because the
  rule is invested most of the time).
- Backtest window: 2010-02-11 (TQQQ inception) to 2026-10-26 (4,202 sessions).
  The source's published 87% drawdown comes from the tripod repo author's
  lab on synthetic TQQQ over ~41y and CANNOT be matched with real ETFs — no
  synthetic series is fabricated here.

## Signals (DAILY — deviation from the library's month-end convention)

Read after each US close, trade the NEXT session. Primary fill in this
build: next-session-open, approximated by that session's close-to-close
return (weights shifted 1 session). Next-close fill (shifted 2 sessions)
is reported as a sensitivity — it costs 6.1pp of CAGR (see Validation).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Holdings |
|---|---|---|
| `mallik` | QQQ close > SMA(250) → 100% TQQQ, else 100% BIL | TQQQ / BIL |
| `tqqq_bh` | TQQQ buy-and-hold benchmark | TQQQ |
| `qqq_bh` | QQQ buy-and-hold benchmark | QQQ |

### Per-mode parameters — `mallik`

| Parameter | Value | Source status |
|---|---|---|
| MA length | 250 sessions | stated (the rule's single parameter) |
| MA kind | SMA | stated |
| Entry | close > SMA(250) → 100% TQQQ | stated |
| Exit | close ≤ SMA(250) → 100% cash | stated |
| Tolerance band / latch | none — the whole book flips on every cross | stated by absence; the whipsaw cost is the point of this build |
| Reference index | ^NDX (QQQ proxy in this build, D1) | inferred from the README |
| Cash leg | "cash" in source; BIL here (D2) | stated |
| Execution | read after close, trade next session | stated (tripod convention) |
| Signal flips | 90 whole-book flips, 5.39/yr (2010–2026) | measured in this build |

## Portfolio construction

- Binary, fully invested at all times: 100% TQQQ or 100% BIL. No partial
  weights, no vol sizing, no gates.
- No transaction costs in this build (the source is also gross).

## Validation (2026-10-27)

### Backtest, real ETFs, 2010-02-11 to 2026-10-26 (next-open fill, lag=1)

| Mode | Ours CAGR / Sharpe / MaxDD / MAR | Published | Notes |
|---|---|---|---|
| mallik | 33.17% / 0.839 / −63.14% / 0.525 | 87% MaxDD only (41y, synthetic TQQQ) | worst DD peak 2021-11-19 → trough 2023-03-09 |
| tqqq_bh | 41.69% / 0.879 / −81.66% / 0.511 | — | worst DD 2021-11-19 → 2022-12-28 |
| qqq_bh | 19.36% / 0.961 / −35.12% / 0.551 | — | identical to the tripod build's qqq_bh (cross-check) |

The measured −63.14% MaxDD is SMALLER than the published 87%, as expected:
the 2010–2026 window excludes 1987, 2000–02 and 2008, the episodes that
produce an 87% drawdown on a 3x Nasdaq rule. This is "consistent with the
published figure on the overlap window", NOT a replication of it. No CAGR
or Sharpe is published for this rule. The video title's "$1.1 Million"
claim carries no starting capital, window, or cost basis in the fetched
page text and is NOT validated against.

### What the control arm shows (cluster comparison, same window, lag=1)

| Rule | CAGR | MaxDD | MAR | Reading |
|---|---|---|---|---|
| mallik (naked signal) | 33.17% | −63.14% | 0.525 | highest CAGR, worst MaxDD of the sized variants |
| tripod (gears + VIX + DD gates) | 26.80% | −58.17% | 0.461 | −6.4pp CAGR for −5.0pp MaxDD |
| voltarget (latched vote + vol sizing) | 20.96% | −36.69% | 0.571 | −12.2pp CAGR for −26.5pp MaxDD, best MAR |
| tqqq_bh | 41.69% | −81.66% | 0.511 | the signal costs 8.5pp CAGR vs 3x B&H, buys 18.5pp MaxDD |

The naked signal is a drawdown reducer, not a return enhancer, versus 3x
buy-and-hold on this window. The cluster's gating/sizing inventions trade
CAGR for MaxDD at roughly 1:1 (Tripod) to 1:2 (Vol Target).

### Execution-timing sensitivity (same window, next-close fill, lag=2)

Mallik: 27.09% / 0.738 / −62.77% / MAR 0.432 (−6.1pp CAGR vs lag=1).
0%-cash sensitivity (source's literal "cash"): 32.93% / 0.835 / −63.85% /
MAR 0.516 — the BIL leg is worth +0.24pp CAGR here.

## Overlap with the existing library

Root `strategy_tqqquptrend.py` (BestFolio TQQQ/UPRO Trend SMA) is a
DIFFERENT rule (SPY vs 200-day SMA → defense sleeve, QQQ-vs-SPY 60-day
pick of TQQQ/UPRO, monthly month-end) and is NOT a duplicate — same
tickers, different signal, gates, and cadence. Root `strategy_gayedlrs.py`
(Gayed & Bilello 2016, leveraged ETF above its 200-day SMA, monthly) is
the closest relative but differs on every parameter that matters: 200-day
vs 250-day MA, monthly vs daily cadence, and a different leveraged-ETF
universe. Mallik is the one-line daily NDX rule with no band and no
sizing; neither file implements it.

## Promotion recommendation

RECOMMEND promotion only as a cluster control arm alongside the tripod
build, NOT as a standalone strategy: on its own it trails 3x buy-and-hold
by 8.5pp CAGR and still takes a −63% drawdown, so its value is diagnostic
(it prices what Tripod's and Vol Target's gating/sizing buy). If promoted,
carry the daily-cadence flag prominently and the lag=1 vs lag=2 fill
choice (6.1pp CAGR — the largest single judgement in the build). Do NOT
convert to month-end — that would be a different strategy. Promotion
packet: rename to `strategy_mallik.py`, add paper-map row (web-source
treatment — source is not a paper), literature already in
`docs/literature/web/mallik-tqqq-trend/`.
