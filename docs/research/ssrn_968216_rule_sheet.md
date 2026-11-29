# Zhu & Zhou (2009) — Technical Analysis: Asset Allocation Rule Sheet

**Working-paper source:** Yingzi Zhu and Guofu Zhou, “Technical Analysis and Theory of Finance,” SSRN 968216 (September 17, 2007).
**Published version:** “Technical analysis: An asset allocation perspective on the use of moving averages,” *Journal of Financial Economics* 92(3), 519–544 (2009), DOI 10.1016/j.jfineco.2008.07.002.

- SSRN working paper: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=968216
- Published article record: https://ideas.repec.org/a/eee/jfinec/v92y2009i3p519-544.html
- Publicly readable working-paper text: https://www.scribd.com/document/986210845/Technical-Analysis-and-Theory-of-Finance

## Why this is an implementable candidate

Unlike the purely binary MA rule, this paper derives a generalized moving-average (GMA) allocation that combines a fixed equity exposure with an incremental exposure when the MA signal is positive. In the model-uncertainty section, the authors derive a rolling, sample-moment estimator that does not require the investor to specify the true predictive model.

## Core signal and allocation

The simple signal is:

- Compute the geometric moving average of the stock price over the preceding L interval.
- Set eta[t] = 1 when current price S[t] is above the geometric MA G[t], otherwise 0.
- The GMA allocation is xi_fix[t] + xi_mv[t] * eta[t].

The paper emphasizes that the MA should augment a fixed allocation rather than be used as a pure 100%-or-zero timing rule. The fixed-plus-MA variants outperform the pure MA alternatives in the paper's calibrated utility comparisons.

## Estimated GMA under model uncertainty

In Section 6, equations (55)–(59), the authors show that the GMA parameters can be estimated from expanding sample moments without specifying the full return-predictability model.

Let r[t] be the risk-free return, R[t] the stock return, and eta[t] the MA signal. Define:

- b0 = E[R[t] - r[t]]
- b1 = E[eta[t] * (R[t] - r[t])]
- b2 = E[eta[t]]
- sigma2 = stock-return variance

Then the estimated allocation coefficients are:

- xi_mv = (b1 / b2 - b0) / (sigma2 * (1 - b2))
- xi_fix = b0 / sigma2 - b2 * xi_mv

The allocation is xi_fix + xi_mv * eta[t]. The paper says to estimate the moments using the sample available at time t, making the estimator feasible as a rolling strategy. For a no-look-ahead daily implementation in this repository, estimate coefficients at close t using completed returns through t paired with the lagged MA signal from t-1, form the close-t MA signal, and let the base runner apply the single next-session lag.

## Implementation cautions

- The paper's theoretical allocation is unconstrained and may imply leverage or negative exposure. Any long-only or exposure cap is an explicit implementation overlay and must be reported separately.
- b2 near zero or one makes the coefficient formula unstable; require a minimum history and handle degenerate signals explicitly.
- The paper's derivation is in continuous time. A daily discrete implementation is a rule reconstruction; document the mapping from simple daily returns to the paper's instantaneous return moments.
- The geometric moving average is the tractable theoretical specification. The paper reports that arithmetic and geometric MA results are close in its simulations.
- Use total-return returns for performance, but document the paper's discussion of ex-dividend prices for the MA signal.
- The paper's main evidence is expected-utility / certainty-equivalent comparisons under calibrated models, not a directly comparable ETF CAGR/MaxDD table.

## Published findings / interpretation

The paper uses S&P 500 monthly data from December 1926 to December 2004 and three predictive variables (dividend yield, term spread, payout ratio) for calibrated model comparisons. It reports that adding an MA component to fixed strategies improves utility, with the Fix2+MA variant strongest among the tested suboptimal rules. Under model uncertainty, estimated GMA is more robust than dynamic strategies estimated under incorrect models. Pure MA strategies are generally inferior to fixed-plus-MA strategies in the paper's calibrated comparisons.

## Status and next implementation

**Rule reconstruction implemented in the sandbox; not a numerical replication.** Module: `research/sandbox/sandbox_strategy_zhou_ssrn968216.py`. Tests: `tests/test_zhou_ssrn968216_sandbox.py`. The implementation uses expanding moments, pairs each completed return with the prior close's MA signal, remains in RF during warm-up, and leaves the theoretical allocation unconstrained. It does not currently implement a leverage cap or rolling-window estimator. The daily-frequency application is a discrete-time rule reconstruction of a paper whose calibrated utility comparisons are primarily monthly; it is not a matched numerical replication. Implemented features include:
1. Geometric MA signal and configurable L.
2. Expanding or rolling moment estimates b0, b1, b2, sigma2 using only prior completed returns/signals.
3. GMA target weight and an optional, clearly separate exposure-cap overlay.
4. Tests for no-lookahead, warm-up, degeneracy, and the repository's one-session lag.
5. A report distinguishing unconstrained paper rule from any long-only adaptation.

Do not present an ETF proxy run as a replication of the paper's calibrated-model utility tables.

## Live SPY implementation and validation — 2026-11-29

The executable implementation now supports a separate ex-dividend signal-price series, optional position bounds, one-way turnover costs after return-induced drift, and limited-liability liquidation at a 100% loss. The default `weight_bounds=None` preserves the paper's unconstrained theoretical GMA; `weight_bounds=(0, 1)` is an explicitly non-paper long-only trading overlay.

Dedicated workflow [46235293910](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46235293910) completed:
- 10 focused tests passed (the follow-up adds the limited-liability regression test).
- Current SPY live panel: 7,019 daily observations, 1999-01-04 to 2026-11-27, with cash dividends and daily RF.
- Paper-unconstrained GMA: -23.23% CAGR, -0.194 Sharpe, -99.98% MaxDD before costs. At 10, 25 and 50 bps the account hits the -100% limited-liability stop; no post-ruin recovery is allowed.
- Long-only overlay: 3.65% CAGR / 0.187 Sharpe / -34.73% MaxDD gross; at 25 bps 2.72% / 0.112 / -45.60%.
- 200-day geometric MA benchmark: 5.68% CAGR / 0.366 Sharpe / -20.00% MaxDD.
- Buy-and-hold: 6.59% CAGR / 0.321 Sharpe / -56.47% MaxDD.

**Research conclusion: no-go for production.** The unconstrained paper strategy is effectively catastrophic on this live SPY sample, and the bounded long-only overlay underperforms the simple geometric 200-day MA on CAGR, Sharpe, and drawdown. The code is retained as a completed, testable paper implementation and a negative result; do not promote it as a live strategy. This is a single-asset SPY application of a theoretical paper, not an exact reproduction of the paper's original sample.
