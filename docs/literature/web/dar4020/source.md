# The Best Defensive Strategies: Two Centuries of Evidence — source record

- **Paper:** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5815464
- **Authors:** Guido Baltussen, Martin Martens, Lodewijk van der Linden
- **Posted:** 1 Dec 2025 (SSRN 5815464); written 25 Nov 2025. Financial Analyst Journal 2026 (per searcher).
- **Captured:** 2026-10-18
- **PDF status:** SSRN blocks anonymous PDF download (delivery endpoint returns the abstract page; no session). Abstract page saved as `abstract-page.html` in this folder. Full-page PDF snapshot (`paper-page.pdf`) still needed — requires the live browser.

## What the abstract claims
- Downside-protection ("defensive") strategies tested over 220+ years of global financial history, across regimes where equity-bond portfolios suffer.
- Traditional defensive equity factors — low-risk, quality, value — consistently provide effective downside protection; gold and put options prove less drawdown- or cost-effective.
- "Multi-asset defensive strategies, particularly a return-enhanced version of the Defensive Absolute Return (DAR) portfolio introduced by Cavaglia et al. (2022) and trend-following, provide the most effective downside protection."
- DAR and trend-following are complementary: they diversify each other across stages of drawdowns.
- Investors can improve defensive properties and total portfolio outcomes of traditional portfolios using this deep-sample evidence.

## DAR construction (per the verified academic summary)
- Monthly cadence; 24 factors incl. trend factors; benchmark = 60/40 index.
- Each month-end: 60-month rolling correlation of each factor's monthly returns vs 60/40.
- Return-enhanced DAR: LONG the 40% of factors most negatively correlated to 60/40, SHORT the 20% most positively correlated, equal-weighted within each leg. (Original Cavaglia/Hua/Fan/Wang 2022: symmetric 33%-terciles, near-zero long-run return by construction; the 40/20 asymmetry creates net long factor-premia exposure.)
- Headline numbers are CONDITIONAL: in the 10% worst 60/40 months DAR delivers positive average returns, works more often than not, reacts immediately at drawdown starts (structurally negative 60/40 beta).

## Our replication
- Sandbox: research/sandbox/sandbox_strategy_dar4020.py (modes `dar4020` 40/20, `dar4020_sym` 33/33 negative control).
- 24 factor ETFs, dynamic 60-month-history entry (12 -> 24 factors), price-only, T+1, 0.1%/trade, 1%/yr borrow.
- Validation 2010-08-31 -> 2026-10-18: dar4020 worst-decile months avg +0.63%/mo (PASS >0), hit rate 65% (PASS >50%), corr -0.25 / beta -0.11 (negative PASS); full-window CAGR -1.96% / Sharpe -0.39 / MaxDD -37.21% (expected insurance-premium profile, not a failure). Symmetric control -5.33% CAGR unconditionally, confirming the 40/20 asymmetry is the enhancement.
