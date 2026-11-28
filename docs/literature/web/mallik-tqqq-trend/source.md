# Source: Mallik (@RealTQQQTrader) TQQQ Trend — via B The Trader (YouTube)

- **URL:** https://www.youtube.com/watch?v=xoerEBGf5ZA
- **Capture date:** 2026-10-27 (video page text fetched; no transcript is
  exposed on the page and no PDF is obtainable without a live browser).
- **Title:** "STEAL This Simple TQQQ Strategy That Made $1.1 Million"
- **Channel:** B The Trader. Guest: Mallik — "a six figure trader and
  engineer who's mastered the process of backtesting." Follow:
  https://x.com/RealTQQQTrader
- **Type:** YouTube video. NOT a paper.

## What it is

Mallik's published trend rule, in one line (written record: the
imtaehyun/tripod-signal README.md, captured at
`docs/literature/web/tripod-signal/README.md`):

> "Mallik's published trend rule is a single line: `NDX close >
> SMA(250)` → 100% TQQQ, else cash. It works, and it takes an **87%
> drawdown** doing it, because it reads direction and never reads size."

The repo's CONTEXT.md (same folder) adds: "only its trend signal is
his; the sizing is not, and his own rule has no sizing at all." The
Vol Target rule in the tripod build keeps this signal and adds the
volatility sizing on top; this build implements the unsized signal
alone, as the control arm for the cluster.

## Claims (as published)

- The ONLY published performance figure is the **87% maximum
  drawdown** (tripod-signal README, author's lab on synthetic TQQQ,
  ~41y). No CAGR, no Sharpe, no trade count published.
- The video title claims the strategy "Made $1.1 Million" — no starting
  capital, window, or cost basis is given in the fetched page text. It
  is a title claim, NOT treated as a published backtest figure, and NOT
  validated against.
- No transcript is available from the fetched page text; the rule text
  above is the repo's written record of it, not a transcript quote.

## Files in this folder

- `source.md` — this file.
- `video-page.txt` — verbatim video page text as fetched 2026-10-27
  (title, description, links). No transcript; no PDF (no live-browser
  print was possible in this run).

## Build

- Sandbox: `research/sandbox/sandbox_strategy_mallik.py`
  (modes: `mallik`, `tqqq_bh`, `qqq_bh`).
- Spec: `docs/specs/mallik.md`.
- Status: sandbox only. NOT promoted; no paper-map row (source is
  not a paper).
- Sibling build: `research/sandbox/sandbox_strategy_tripod.py`
  (Tripod + Vol Target — the two rules built on top of this signal).
