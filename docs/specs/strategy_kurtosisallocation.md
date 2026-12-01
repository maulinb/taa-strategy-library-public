# Braga, Riso & Zoia (2026) — Kurtosis allocation research specification

**Status:** Research-only optimizer and monthly/weekly adapter implemented; not registered as a production strategy.  
**Primary source:** Braga, Riso & Zoia (2026), *International Review of Financial Analysis* 109, article 104728, DOI 10.1016/j.irfa.2025.104728.  
**Foundation:** Braga, Nava & Zoia (2023), *Quantitative Finance* 23(3), 453–469, DOI 10.1080/14697688.2022.2145988.

## Mathematical definitions

For demeaned asset-return vector \(\tilde r_t\) and fully invested weights \(w\):

\[
\mu_{4,P}(w)=E[(w'\tilde r)^4],\quad Q_4(w)=\mu_{4,P}(w)^{1/4}
\]
\[
\sigma_P(w)=\sqrt{w'\Sigma w},\quad
R_{Mix,\lambda}(w)=\lambda\sigma_P(w)+(1-\lambda)Q_4(w)
\]

The fourth-moment gradient is:
\[
\nabla_w\mu_{4,P}(w)=4E[\tilde r(w'\tilde r)^3]
\]
Therefore:
\[
\nabla_w Q_4(w)=E[\tilde r(w'\tilde r)^3]/\mu_{4,P}(w)^{3/4}
\]
Euler contributions are \(c_i(w)=w_i\partial R/\partial w_i\). Risk parity equalizes these contributions; mixed-risk parity uses the gradient of the blended risk measure, not a blend of independently computed weight vectors.

## Implemented primitives

- Minimum fourth-root fourth-moment weights.
- Kurtosis-based risk-parity weights.
- Minimum mixed-risk weights and mixed-risk-parity weights.
- Volatility-only endpoints as controls.\n- Standard PGP: separate minimum-volatility and minimum-fourth-moment ideal targets, followed by the paper's normalized Minkowski deviation objective at configurable \\(\\lambda\\). The paper's \\(0.25, 0.50, 0.75\\) preferences are tested.
- Modified PGP (equation 21): first solve volatility and fourth-root-moment risk-parity problems to obtain target Euler-contribution vectors; then minimize normalized Euclidean distances from both target vectors, combined with the paper's Minkowski preference weights.
- Deterministic multi-start SLSQP on the long-only simplex; returns are centered and commonly rescaled for numerical conditioning.
- Research-only walk-forward adapter: monthly 60-return window / 3-month rebalance and weekly 52-return window / 4-week rebalance. Decisions are recorded at period close and applied to the following period through `AlgoResult` Convention A. Supported modes: minimum fourth moment, kurtosis risk parity, mixed minimum/risk parity, standard PGP, modified PGP, and volatility controls.

## Guardrails and limitations

- Caller must supply a trailing point-in-time return matrix; no look-ahead is possible inside this helper.
- Optimizer primitives do not load data. The research adapter handles monthly/weekly sampling, next-period execution, and optional transaction-cost sensitivity; zero costs remain the default.
- Risk-parity optimization is numerically non-convex; multi-start is a safeguard, not proof of global optimality. Log convergence and contribution error before strategy use.
- Fourth-moment estimates are outlier- and window-sensitive. Compare against equal weight, minimum variance, volatility risk parity, and paper benchmarks.
- Standard PGP is implemented from the paper's equation (20): minimize \\((|d_1/\\sigma_p^0|)^\\lambda+(|d_2/\\mu_{4,p}^0|)^{1-\\lambda}\\), where the two ideal targets come from separate minimum-risk problems. Modified PGP follows equation (21): ideal risk-contribution vectors are obtained from separate volatility and fourth-root-moment risk-parity problems, and the final objective minimizes normalized Euclidean distances to both vectors. The source's variance-versus-volatility notation in equation (20) remains a separate audit item.
- No paper replication is claimed. The paper uses seven MSCI equity total-return indices in EUR (MSCI EMU, UK, USA, Canada, Japan, Pacific ex-Japan, and Emerging Markets; July 2002–June 2022), monthly 60-month windows/3-month rebalances and weekly 52-week windows/4-week rebalances. The paper uses the Barclays 3-month Euribor Cash Index as the risk-free/MAR reference for performance ratios. These licensed index total-return series are not present in the repository, so ETF proxies must be explicitly labeled and cannot be called an exact replication. An exploratory proxy helper now converts dividend-adjusted USD ETF price levels to EUR using EURUSD=X (USD per EUR), then samples monthly or Friday-weekly returns without forward-filling gaps. It is not a substitute for licensed MSCI total-return data. EEM inception truncates the common sample; proxy tracking, domicile, withholding-tax, fee, and total-return methodology differences remain. A reproducible downloader is provided at `data/pull_braga_riso_zoia_proxy.py`; the proxy panel has not yet been downloaded or backtested.

## Validation plan

1. Unit tests: analytic gradient vs finite differences; Euler homogeneity; simplex constraints; equal risk contributions; deterministic repeatability.
2. Reproduce the paper's seven-index universe and currency convention.
3. Walk-forward weights computed only from trailing data and applied to the next holding period.
4. Report CAGR, volatility, Sharpe, Sortino, Calmar, MaxDD, realized fourth moment/kurtosis, turnover, concentration, solver failures, and controls.
