# S&P 500 12-1 momentum (arrabitoster) — source record

- **Article:** https://medium.com/@arrabitoster/a-momentum-strategy-on-the-s-p-500-delivered-23-cagr-from-2016-to-2026-e33d2a6ded32
- **Published:** ~2026-04-21
- **Captured:** 2026-10-21
- **Author:** @arrabitoster (practitioner source)

## What the article claims

"A simplified long-only portfolio built on the 100 largest current S&P 500 constituents, rebalanced quarterly from 2016 to 2026."

Construction (quoted):
- "the universe is a fixed set built from the 100 largest current S&P 500 constituents"
- "the signal is a standard 12–1 momentum measure"
- "the portfolio is long-only"
- "the selected names are held equal-weight"
- "rebalanced quarterly"

Results (quoted): "From the first rebalance on 2016–01–04 to the last rebalance on 2026–01–02, this simplified long-only implementation delivered… Starting from 100,000, the portfolio reached 817,685, corresponding to a 23% CAGR, a Sharpe ratio of 0.83, a Sortino ratio of 1.08, and a maximum drawdown of -35%."

The article calls this "a strong gross result" that "remained interesting even after fixed commissions and a simplified tax drag" — the headline figures are GROSS.

Notable: the article never states N (number of names held) — "the selected top-ranked assets" with no count. The fixed current-constituent universe bakes in survivorship bias by construction (the author's method, not an oversight to fix).

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_arrabitomom.py
- Modes: amom_n10 (baseline, N=10 labeled assumption), amom_n5, amom_n20 (sensitivity), amom_pit_n10 (PIT-membership comparison)
- Validation (smoke run 2026-10-21, gross, 41 quarterly rebalances):
  - amom_n10: $100K→$1,540,264; **31.12% / 1.10 / 1.39 / -35.07%**
  - amom_n5: 44.98% / 1.26 / 1.67 / -37.59%
  - amom_n20: 25.66% / 1.07 / 1.35 / -35.36%
  - amom_pit_n10: $100K→$375,230; **14.14% / 0.67 / 0.81 / -32.44%**
- vs published 23% / 0.83 / 1.08 / -35%: **PARTIAL**
  - MaxDD replicates exactly (-35.07% vs -35%) at every N.
  - Published 23% CAGR sits at N≈25–30 in our replication (diagnostic: N=25→23.69%, N=30→23.26%); baseline N=10 overshoots at 31.12%.
  - Sharpe does not match under daily (1.05–1.10) or monthly (1.30–1.38) conventions vs 0.83 — author convention unknown.
  - Headline finding: fixed-universe survivorship contributes ~+17pp CAGR at N=10 (31.12% fixed vs 14.14% PIT).
- Fixed-100 universe: data/arrabitomom_fixed100.csv (top-100 by mcap as of 2026-04-21, the article vintage) + data/arrabitomom_prices.parquet; builder data/build_arrabitomom_universe.py.

## Capture note

Full-page PDF: not generated — no browser/PDF toolchain in this environment (best effort; the complete article text is preserved in paper-page.md).
