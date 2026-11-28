# Seven Leveraged Tactical Strategies — source record

- **Blog post:** https://bestfolio.app/blog/leveraged-tactical-strategies-release
- **Title:** "Seven Leveraged Tactical Strategies: How They Work, What Breaks Them"
- **Author:** BestFolio Research (practitioner source); strategies 5–7 below
  are David Alan Carter's (Cash Trigger, White Knuckle) and an r/LETFs
  classic (Buy the Dip), implemented by BestFolio.
- **Published:** 2026-05-22
- **Corrected:** 2026-09-06, 2026-09-24 (note), 2026-10-18, 2026-10-22
- **Captured:** 2026-10-22 (full text in paper-page.md, this folder)

## The seven strategies in the post

1. **TQQQ/UPRO Trend SMA** — already in the library as root
   `strategy_tqqquptrend.py`. The post publishes both offense legs in
   prose (QQQ wins 60d → TQQQ 25% / UPRO 10% / CTA 32.5% / KMLM 32.5%;
   SPY wins → CTAP 50% / MATE 50%; defense CTA 15 / KMLM 15 / UGL 10 /
   IEI 20 / USMV 20 / ZROZ 20) and they match the root file exactly —
   confirmed DUPLICATE (see the 2026-10-22 addendum in
   research/sandbox/REJECTED.md). Standard: 15.44% / −33.14% / 0.74,
   1985–2026.
2. **Low Initiative LETF V2** — basket weights not published (watchlist).
3. **A-RVol Shifter** — already in the library (`strategy_rvolshifter.py`).
4. **RPEA** — two spec gaps remain (watchlist).
5. **Buy the Dip** → built: `research/sandbox/sandbox_strategy_buythedip.py`
6. **White Knuckle (Carter)** → built:
   `research/sandbox/sandbox_strategy_whiteknuckle.py`
7. **Cash Trigger (Carter)** → built:
   `research/sandbox/sandbox_strategy_cashtrigger.py`

## Rules + claims for the three built strategies (verbatim from the post)

### Cash Trigger (Carter) — §7
- "When SPY is above its 200-day SMA, hold 100% SPY. When SPY is below,
  rotate to the bond ETF with the best 3-month return from TLT, JNK,
  MUB, SHY. Monthly rebalance."
- Published: **1987–2026: 11.71% CAGR / −26.26% MaxDD / 0.76 Sharpe /
  1.21 Sortino / 0.45 Calmar.**
- Post's own caveats: 200-day whipsaws (2015/2018/2020, 5–7% each); in
  2022 the rotation "pointed at TLT for most of the year, and TLT was
  the worst bond holding for most of the year."

### Buy the Dip — §5
- Daily RSI/SMA hysteresis state machine on QQQ, priority order:
  Oversold (RSI(14) < 29.7) → 100% TQQQ; Overheated (RSI > 80.8) →
  100% SQQQ; Momentum (QQQ above 200-day SMA + 3%) → TQQQ 20% / DBMF
  30% / UGL 10% / USMV 20% / ZROZ 20%; Fallback (everything else) →
  the Momentum sleeve with the TQQQ slice swapped for intermediate
  bonds. "Hysteresis bands of about plus-or-minus 0.5 around each
  trigger."
- Published (Standard): **1985–2026: 24.90% CAGR / −76.23% MaxDD /
  0.93 Sharpe / 1.56 Sortino / 0.33 Calmar.** The post attributes the
  −76.23% MaxDD to the October 1987 crash through 3x leverage.
- Labeled assumption (ours): the fallback sleeve's "intermediate bonds"
  fund is not named in the post; we use IEI at the carried-over 20%
  weight (assumption A1 in the strategy file).

### White Knuckle (Carter) — §6
- Monthly. "50% in a leveraged risk-parity core (inverse-volatility
  weighted across SPXL 3x S&P, TQQQ 3x Nasdaq, TMF 3x long bonds),
  50% in a momentum rotation that picks the single best 3-month return
  from an 8-candidate hedge universe (EUO, IVOL, UUP, USDU, YCS, SPXL,
  TQQQ, TMF). Monthly rebalance." No trend filter.
- Published: **2019–2026 only: 11.95% CAGR / −49.07% MaxDD / 0.44
  Sharpe / 0.68 Sortino / 0.24 Calmar** — "the Sharpe of 0.44 is the
  lowest in the release for a reason"; the short window is because the
  hedge-sleeve funds did not exist earlier (IVOL incepted May 2019).
- Labeled parameter (ours): the inverse-volatility lookback is not
  stated in the post; our headline mode uses trailing 60 trading days
  (~3 months, matching the rotation horizon) — assumption A1 in the
  strategy file, with a 252-day ablation mode.

## Methodology notes from the post

- "CAGR and Max Drawdown are nominal (not real), gross of taxes, with
  reinvested distributions."
- Sharpe is monthly and measured above cash (per the 2026-10-18 /
  2026-10-22 correction notes and BestFolio's methodology page). Our
  sandbox files report daily Sharpe at rf=0 and say so.

## Capture note

Full-page PDF: not generated — no headless browser/PDF toolchain in
this environment (checked 2026-10-22: no wkhtmltopdf, weasyprint,
chromium, pandoc, reportlab or fpdf). The complete article text is
preserved in paper-page.md, per the web-literature precedent
(bestfolio-golden-ratio-dual-gate).
