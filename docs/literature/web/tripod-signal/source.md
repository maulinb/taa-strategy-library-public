# Source: imtaehyun/tripod-signal — Nasdaq Leverage Signal

- **URL:** https://github.com/imtaehyun/tripod-signal
- **Capture date:** 2026-10-27 (repo cloned in full; commit
  `5c2a2bdcfdf54aef5f816fe70ceb44ff6709543e`, 59 commits)
- **Created:** 2026-09-13; **last updated at capture:** 2026-10-27T01:41Z
- **License:** MIT
- **Type:** GitHub repo / daily signal dashboard. NOT a paper.

## What it is

A daily dashboard for two fully-disclosed rules answering "how much
Nasdaq leverage should I carry today?"

- **Rule 1 — Tripod** (트라이팟): 250-day MA regime + 10-day average VIX
  + 52-week drawdown → one of four gears (TQQQ 100% / QQQ 50% + QLD
  50% / cash). Published in full by the Korean YouTube channel 송팀장
  on 2026-09-01; this repo is an independent reimplementation.
- **Rule 2 — Vol Target** (변동성 타겟): four latched MAs voted, then
  divided by realised volatility → a TQQQ weight, rest in SGOV.
  Trend signal from Mallik (@RealTQQQTrader, YouTube); the volatility
  sizing is the repo author's own.

## Claims (as published in the README)

- Tripod: ~8 trades/yr. Six trade statistics over a 35-year backtest:
  span 35y, 8.1 trades/yr, median gap 6 days, 5 zero-change years
  (2001, 2002, 2013, 2014, 2017), longest quiet stretch 2y7m,
  downshifts 55. The repo reproduces five of six without fitting;
  downshifts do NOT reconcile (repo: 142) — documented as a
  counting-convention difference.
- Vol Target (lab, ~41y, synthetic TQQQ, target_vol 0.35): SGOV leg
  18.1% CAGR / −40.4% MaxDD / 0.45 MAR; cash-at-0% leg 16.2% /
  −43.5% / 0.37; full T-bill-rate leg 18.2% / −40.3% / 0.45.
  NDX buy-and-hold 14.2%. Block bootstrap 90% CI on MAR differences
  ±0.07.
- No return figures for Tripod (the repo deliberately refuses to
  model synthetic TQQQ/QLD in the dashboard). No Sharpe published
  for either rule.
- Four parameters are the reimplementer's INFERENCE, not the source's
  statement: 52-week-high basis (closing high), MA length (250),
  MA kind (SMA), reference index (^NDX). See ADR 0002.
- `target_vol` 0.35 is a risk budget, not an optimum.

## Files in this folder

- `source.md` — this file.
- `README.md` — verbatim copy of the repo README at capture (includes
  the Korean text; the PDF rendering below drops Hangul glyphs).
- `paper-page.pdf` — best-effort text rendering of the README as PDF
  (matplotlib, 2026-10-27). NOT a browser print — the repo is a
  GitHub page, captured as its README text. Korean (Hangul) glyphs
  are missing from this rendering; see `README.md` for the full text.
- `params.py` — verbatim copy of `scripts/params.py` (every threshold
  both rules depend on).
- `0002-unspecified-parameters.md`, `0004-second-strategy.md`,
  `0005-intraday-decision.md` — verbatim copies of the repo's ADRs
  for the four inferred parameters, the Vol Target design, and the
  15:45 intraday-decision variant.

## Build

- Sandbox: `research/sandbox/sandbox_strategy_tripod.py`
  (modes: `tripod`, `voltarget`, plus `qqq_bh` benchmark).
- Spec: `docs/specs/tripod.md`.
- Status: sandbox only. NOT promoted; no paper-map row (source is
  not a paper).
