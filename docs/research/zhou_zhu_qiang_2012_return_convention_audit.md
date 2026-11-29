# Zhou, Zhu & Qiang (2012) — return-moment convention audit

**Audit date:** 2026-11-29  
**Branch:** `main`  
**Status:** diagnostic finding; no strategy behavior changed.

## Finding: the retrospective optimizer and its realized backtest use different return conventions

In `research/sandbox/sandbox_strategy_zhou_zhu_qiang_2012.py`:

- `full_sample_paper_backtest()` builds realized risky and risk-free portfolio returns with simple percentage changes:
  `asset_ret = ASSET_TR.pct_change()` and `rf_ret = RF.pct_change()`.
- The same function estimates GMA moments with `log_excess_returns()`, which computes
  `diff(log(ASSET_TR)) - diff(log(RF))`.
- The reported portfolio mean, variance, CE, Sharpe, and drawdown are then computed from the simple-return portfolio series.

This means the optimizer's first moments are log-relative returns while the realized portfolio utility is evaluated on simple returns. The distinction is not just a display convention: for daily returns it changes the moment inputs and can change the optimal state weights. It is therefore a concrete candidate explanation for the Table 1 mismatch and must be resolved before attributing the mismatch to the [0,1] constraint or to GARCH settings.

## Required apples-to-apples diagnostic

Before changing the production/research strategy implementation, compare these variants on the exact same proxy panel and signal alignment:

1. **Arithmetic excess:** (r_t = R_{asset,t} - R_{f,t}), with (R_{asset,t}=TR_t/TR_{t-1}-1) and (R_{f,t}=RF_t/RF_{t-1}-1).
2. **Log-relative excess:** current implementation, (log(1+R_{asset,t})-log(1+R_{f,t})).
3. **Pure arithmetic risky return:** only if the original paper defines (R_t) as the market return rather than the excess return; keep the RF treatment in the objective explicit.

For each convention, report Table 2 conditional buy/sell/unconditional means and standard deviations, Table 1 unconstrained weights, constrained sell/buy weights, and realized strategy statistics. Hold fixed the same GARCH forecast series, dates, MA warm-up, signal lag, and sample mask. This isolates return convention rather than changing several assumptions at once.

## Guardrails

- Do not silently replace log returns with arithmetic returns until the paper's exact definition of (R_t) and the table's annualization convention have been checked against the primary PDF.
- Do not relax the equity [0,1] constraint to force a numerical match.
- Do not change signal timing or add a multi-session lag to fit Table 2.
- The 1,260-session GARCH window and 21-session refit cadence remain explicit proxy choices, not paper-specified parameters.
- The historical panel remains a public-data proxy, not a CRSP-identical replication.

## Next implementation step

Add a parameterized moment-input diagnostic (not a new strategy class) that runs the three return conventions on the same panel and emits a machine-readable comparison report. Add regression tests proving each convention's exact daily formula and that all variants use identical dates and lagged MA signals. Only after comparing those diagnostics to the paper should one convention be designated paper-faithful and wired into the full-sample replication. The causal, tradable variant must remain separately reported and must not inherit any full-sample look-ahead.
