# The Alpha Engineer — source record

- **Post:** https://thealphaengineer.substack.com/p/multifactor-investing
- **Title:** "Multifactor Investing: 5 Factors Combined Over 15 Years" (Part 2 of a series with Toby of The Intellectual Edge)
- **Published:** 2026-10-18
- **Captured:** 2026-10-18
- **Part 1:** linked from the post (factor definitions, single-factor backtests); Part 3 covers testing without overfitting.

## What the page claims
- Multifactor ranking: each factor ranks every stock 0–100; the model takes a weighted average of factor ranks and re-ranks. A stock reaches the top only by scoring well on several fronts at once (ranking, not screening).
- Test setup: Russell 3000, stocks above $3 with ≥$100k average daily volume, 2011-01-01 → 2025-12-31. Every 4 weeks, rank all stocks into 5 equal-weighted buckets (B5 = top). Trading costs excluded. Benchmarks: average stock 9.97%/yr, iShares Russell 3000 ETF 13.32%/yr.
- **2-factor (value EBIT yield + momentum 12-1, 50/50):** top bucket **13.42%/yr** vs value alone 12.54%, momentum alone 11.88%. Bottom bucket 4.97%.
- **3-factor (+ quality = gross profitability, equal thirds):** top bucket **14.02%/yr**; buckets monotonic 4.07% / 8.63% / 10.28% / 12.22% / 14.02%. Bottom bucket 4.07%.
- All factor weights chosen equal BEFORE running tests (anti-overfit discipline).
- Tests run late Sep / early Oct 2026 on Portfolio123 (data revisions can shift reruns).

## Our replication
- Sandbox: research/sandbox/sandbox_strategy_alphaengineer.py
- Promoted: strategy_alphaengineer.py (ae_vm, ae_vmq)
- Note (Oct 18, 2026): our ae_vm measured 11.56% vs post 13.42%; ae_vmq 13.18% vs 14.02%. Momentum-alone beat the composites in our build (non-monotonic ladder) — under active investigation; Part-1 factor definitions (growth, size) were not retrievable for the 5-factor version.
