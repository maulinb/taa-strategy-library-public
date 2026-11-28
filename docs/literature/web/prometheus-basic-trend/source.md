# Prometheus "Basic Trend Following: Primer" — source record

- **Author:** Prometheus (@AahanPrometheus / @prometheusmacro), founder @prometheusmacro
- **Thread:** "Basic Trend Following: Primer", X, Feb 7, 2026 (23 tweets, thread ID 2020234019108266368; X itself is login-walled, so the thread was read via ThreadReader — no direct x.com URL is asserted here)
- **ThreadReader unroll:** https://threadreaderapp.com/thread/2020234019108266368.html
- **PDF of the unroll:** https://github.com/tradingstrategy-ai/docs/raw/refs/heads/master/articles/basic-trend-following-primer.pdf (serves the same ThreadReader unroll text; verified 2026-11-08 — the PDF URL returns the unroll, not a separate document)
- **Captured:** 2026-11-08 (full thread text saved in `thread-text.md` in this folder)
- **Strategy file:** `strategy_prometheustrend.py` (promoted 2026-11-08)

## Rules + claims (verified against the retrieved thread text)

- Step 1 — Benchmark/beta: 60% stocks / 15% bonds / 15% gold / 10% bitcoin (tweet 4). "The weights (60/15/15/10) are far from optimal" — a re-organisation of the classic 60/40, splitting the bond allocation; stocks/gold/bitcoin is the Paul Tudor Jones basket plus bonds.
- Step 2 — Two-speed binary trend (tweets 9–11): two lookbacks, 1 month and 6 months. Both rising → full position; opposed → half position; both negative → flat. No shorts (cost/management; assets have upward drift). "Rising" = price rising over the period — no moving average mentioned. Lookbacks "aren't 'optimal' in any way" and "not a religion" — the reader is invited to change them.
- Step 3 — Risk parity (tweets 12–15): weight each asset inverse to its volatility, equal expected returns assumed ("asset weight = expected/vol relative to rest of universe"). The binary trend signal scales the risk-parity weight (full / half / 0%).
- Step 4 — Dynamic leverage / vol cap (tweets 16–21): max volatility 15% ("generally the mid point between most assets long-term vol"). Target vol scaled by the number of positive trend signals: 8 signals (2 per asset) → 8 vol levels; all 8 positive → 15% vol, 4 positive → 7.5%, 0 positive → 0% (cash).
- Claim (tweet 22, the thread's ONLY performance claim — no published numbers exist): "It performs pretty well. Outpaces beta. And cuts the drawdowns quite a bit."

## Validation verdict (ours, 2026-11-08)

PARTIAL — labeled RISK-MANAGED DIVERSIFIER, NOT a beta-beater. Drawdown claim confirmed (base MaxDD −13.55% vs beta −26.27% over Apr 2015–Oct 2026, 139m); "outpaces beta" NOT confirmed in the unlevered build (base 12.51% vs beta 17.68% CAGR; Sharpe 1.07 vs 1.08) nor in the levered diagnostic (16.44% vs 17.68%). The build does NOT lever (step-4 scale capped at 1.0, remainder in BIL) — a material, labeled deviation from the thread's leverage rule; see the strategy file's SOURCE section and `docs/specs/strategy_prometheustrend.md`.

## Retrieval note (2026-11-08)

The full thread text was retrieved from the ThreadReader unroll (both the threadreaderapp.com page and the tradingstrategy-ai PDF URL serve the same unroll text) and is saved verbatim in `thread-text.md`. Tweet 22's chart image is not retrievable as text and is not reproduced. NO full-page PDF of the thread could be produced from this environment (no live browser / headless Chromium available to this worker); the PDF URL above is recorded so a PDF can be fetched later if access allows. Precedent: eomspread / trinitypub also ship without a paper-page.pdf, recorded not hidden.
