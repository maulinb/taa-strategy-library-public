# Source: Kryptera — MOVE-Gated TLT

- **URL:** https://medium.com/@Kryptera/the-fear-gauge-and-the-bond-fund-b94e3edbbd33
- **Title:** "The Fear Gauge and the Bond Fund"
- **Author:** Kryptera (Medium)
- **Published:** 2026-10-24T12:01:01Z
- **Fetched:** 2026-10-28 (rule verified from free text in that session);
  free-portion text re-retrieved in the promotion session and saved
  verbatim in `page-text.md` (page copy crawled 2026-10-29 00:19 UTC).

## Rule verified from the free text

- Hold TLT while MOVE is below the average of every MOVE value seen up
  to that day (expanding mean); otherwise sit in cash.
- A fixed historical mean (~86) is quoted only as the thing NOT to use:
  it is known only in hindsight, so using it lets the future leak into
  the past. An expanding mean uses only what a trader could have known
  that morning.
- The author loaded MOVE history back to 1988 so the average was already
  stable when TLT launched — the free text ends mid-sentence at that
  point ("TLT launched in…").

## Published numbers

- NONE retrievable. Everything past the free portion, including ALL
  published CAGR/Sharpe/MaxDD figures, is paywalled. Every figure in
  the strategy file and spec is an OURS-ONLY measurement, never
  presented as the author's numbers. Do NOT fabricate author numbers.

## Retrieval note / PDF status

- **paper-page.pdf: NOT captured — no full-page PDF exists because the
  source is paywalled.** Only the free portion above was retrievable
  via text fetch; the remainder is behind Medium's paywall/JS loading.
  Do NOT treat this folder as having a paper-page.pdf until one is
  captured from a live browser session (subagents cannot operate the
  live browser).

## Build

- `strategy_movegatedtlt.py` (promotion package; sandbox original
  `research/sandbox/sandbox_strategy_movegatedtlt.py`) — modes
  `expanding_mean_cash` (headline, risk sleeve), `expanding_mean_tbill`,
  `fixed_mean86_cash` (CONTROL only — the hindsight rule the article
  rejects, never a tradable sleeve).
- Spec: `docs/specs/movegatedtlt.md`.
- Measured (TLT 2002-11-12–2026-10-22, 5,921 days): expanding_mean_cash
  3.26% / 10.30% / 0.317 / −27.62%, invested 69.6%, 168 switches;
  expanding_mean_tbill 4.05% / 10.30% / 0.393 / −21.34%, invested 69.6%,
  168 switches; fixed_mean86_cash 2.15% / 8.88% / 0.242 / −26.17%,
  invested 56.9%, 176 switches; TLT buy-and-hold 3.13% / 14.39% /
  0.218 / −48.35%.
- Verdict: PARTIALLY WORKS — risk sleeve, not a return engine.
  Promote as a risk sleeve only.
