# Zakamulin Existing-Implementation Audit — 2026-11-28

## Scope and repository refs

This audit compares the Zakamulin research branch with the existing strategy files on the repository's main branch. It is deliberately documentation-only: no production strategy, registry, paper map, base runner, or result-engine files were changed.

- Research branch: `research/zakamulin-paper-strategies`
- Research branch HEAD reviewed: `b3004db5af5ae1de8259b6ddc6b68cbc8c5f0217`
- Main HEAD reviewed: `ac82fa484e07013a25dcd82f3994ccac59e018b2`
- Existing implementations: `strategy_zakamulin_indrot.py`, `strategy_zakamulin_opt.py`
- Existing specs/tests: `docs/specs/strategy_zakamulin_indrot.md`, `docs/specs/strategy_zakamulin_opt.md`, `tests/test_zakamulin_indrot.py`, `tests/test_zakamulin_opt.py`

## Findings

### 1. SSRN 6792618 — Industry Rotation Using Market-State Similarity

A production-path strategy already exists: `strategy_zakamulin_indrot.py`. It is explicitly a **labeled reconstruction from the public CXO summary**, not a full-paper replication.

There are two competing specifications in the repository:

- Existing production-path reconstruction: one state variable, standardized market excess return; 120-month rolling z-score; nearest 20% from a 480-month history excluding the most recent 36 months.
- Research sandbox prototype: three state variables from the SSRN abstract (current market excess return, 12-month market momentum, and change in momentum), with provisional independent standardization and Euclidean distance.

The SSRN abstract explicitly says the market state contains all three variables. The CXO summary describes the one-variable standardization / nearest-neighbour procedure. The full PDF must settle whether the three-variable abstract is an overview while the empirical strategy uses a single standardized variable, or whether the secondary summary omitted dimensions. Until the full text is inspected, neither implementation should be promoted as a verified replication.

**Existing production-path issues documented in its own spec:**

1. The code writes weights to `W.iloc[m + 1]` even though the framework's `AlgoResult` applies `B.shift(1)`. Thus the runner-path return series applies an additional full-month delay relative to the strategy's private `_equity` accounting and `main()` output.
2. The actual candidate set is 445 dates when both ends are inclusive (`m-480 ... m-36`); 20% is 89 neighbours, not the docstring's 96. The `n_sim = 96` value is a minimum candidate-count gate, not the selected neighbour count.
3. The strategy loads French data itself but does not declare `SELF_LOADING = True`; its spec records this as a runner/data-contract gap.
4. The private `_equity` is not the same calculation path as the framework's `AlgoResult.equity`, so headline figures from `main()` must not be represented as runner-path results until timing is fixed and both paths are reconciled.

**Research-branch decision:** keep the three-variable sandbox prototype as a research comparator only. Do not create another production implementation or alter the existing strategy until the full PDF resolves the state vector and the timing/data-contract discrepancies are addressed.

### 2. SSRN 6376479 — Rethinking Trend Following: Optimal Regime-Dependent Allocation

A production-path strategy already exists: `strategy_zakamulin_opt.py`. Its own source and spec correctly label it a **reconstruction**, because the exact paper derivation and regime detector have not been verified from full text.

The existing implementation includes:
- 2-state and 4-state regime variants;
- expanding-window regime-to-next-month-excess-return pairs;
- a per-regime absolute Sharpe / relative signal-to-noise exposure formula;
- long/short and long-only variants;
- an additional multi-asset TAA mode explicitly identified as original research.

**Existing production-path issues documented in its own spec:**

1. It writes weights at month `m+1` and then `AlgoResult` applies its standard one-period lag. Its private `_equity` calculation uses same-month weights/returns, so `main()` figures and framework `AlgoResult.equity` are not equivalent.
2. `run_daily_direct(prices_daily)` forwards the daily price panel into a loader that treats a supplied panel as monthly returns. The normal overridden `run()` currently bypasses that argument, but the public method is unsafe.
3. The implementation's 60-month burn-in, 12-observation fallback, 2-/4-state definitions, and exposure formula are reconstruction choices, not confirmed paper details.
4. The multi-asset `zakamulin_opt_taa` mode is an original extension, not an author-tested portfolio.

**Research-branch decision:** do not build a duplicate 6376479 strategy. First use the existing source as the baseline, verify the PDF's equations and regime process, then create a focused correction/variant only where the paper warrants it. Keep the original reconstruction clearly labeled.

## 3. Next research priority

With 6792618 and 6376479 already represented in the production tree, the next distinct high-priority paper is:

**SSRN 7318318 — Rethinking Time-Series Momentum in Equity Portfolios: Common Signals, Long-Only Positioning, and No Need for Volatility Timing.**

The next candidates after that are 6910478 (momentum as volatility/risk timing) and 7116239 (momentum-augmented volatility forecasting). These should be screened against the existing volatility-managed and momentum implementations before any new code is created.

## 4. Execution and validation status

This audit was performed by reading GitHub source/spec/test files. It does not assert that tests were executed in a Python runtime. No new backtest, performance figure, or paper replication is claimed here.

The next engineering step is to resolve PDF text access for 6792618 and 6376479, then perform a controlled audit of the existing production paths. The repository's existing monthly execution convention must be followed: weights are decision-date indexed and `AlgoResult` applies the single one-period lag. Do not pre-shift weights or compare private same-month accounting against the framework's lagged equity.
