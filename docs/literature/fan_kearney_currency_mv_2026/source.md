# Fan, Kearney, Li & Liu (2026) — "Rethinking Currency Factors: The Case for Mean-Variance Optimisation"

- **Authors:** Minyou Fan (Queen's University Belfast), Fearghal Kearney (Queen's),
  Youwei Li (University of Hull), Jiadong Liu (Queen's).
- **Venue:** Journal of International Money and Finance 167 (2026), article 103636.
- **SSRN:** 5240833 — posted 7 May 2025, last revised 10 Jul 2026; date written 16 Mar 2025.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5240833
- **Full text (open):** University of Hull repository —
  https://hull-repository.worktribe.com/index.php/OutputFile/5720039
- **Capture status (2026-10-22):** the Hull PDF returned HTTP 403 to both direct
  download and the text-fetch service (bot wall), so no PDF is saved locally.
  The specification below was extracted verbatim from the search-indexed full
  text of that repository file (equations and parameters quoted from the
  indexed text on 2026-10-22). Retry the PDF download opportunistically and
  replace this note when it lands.

## Abstract (SSRN, verbatim)

"We show that a Bayesian mean-variance (MV) optimisation can substantially
enhance the performance of established currency factor strategies such as
carry, value, and momentum. We find that the improved performance is due to
the stronger cross-sectional predictability of the optimised strategies,
instead of the time series predictability. International diversification
plays an important role to the outperformance of the MV optimisation
approach. Our asset pricing tests suggest that the MV-optimised factors
subsume the abnormal return of the naïve currency factors."
Keywords: Currency factor, Foreign exchange, Portfolio management,
Mean-variance optimisation, International diversification. JEL: F31, G11, G12, G15.

## Specification extracted from the full text (Sec. 2)

- **Data:** Menkhoff et al. (2012a,b) dataset — 48 currencies (listed in the
  paper), spot + 1-month forward rates from Barclays Bank International /
  WM Reuters via Datastream; sample **November 1983 – December 2024**.
- **Excess return (Eq. 2):** rx^k_t = (i^k_{t-1} − i_{t-1}) − Δs^k_t ≈ f^k_{t-1} − s^k_t.
- **Transaction costs (Eq. 3):** one-way cost = **one-third of the 1-month
  forward bid-ask spread** (Neely & Weller 2013). Headline results are net.
- **Carry:** forward discount f − s (Lustig et al. 2011; Menkhoff et al. 2012a);
  long high, short low.
- **Momentum:** cumulative excess return over a **3-month formation period**
  (Menkhoff et al. 2012b); long winners, short losers.
- **Value (Eqs. 4–5):** RER_t = spot_t × P_t / P_{f,t} (P = US/domestic price
  level, P_f = foreign); V_t = log RER_t − log RER_{t−60} (5-year log real
  change), with spot_{t−60} = **average of spot rates between 4.5 and 5.5
  years ago** (Asness et al. 2013 smoothing), CPI indices as price levels.
  Long currencies whose RER has fallen most (cheap), short the most appreciated.
- **Naïve factors:** high-minus-low on a **50/50 split** (median split, 50% of
  the universe per leg), equal weight within leg.
- **MV layer (Sec. 2.3):** same currencies in each leg as the naïve factor;
  legs optimised **separately**; long weights sum to +1, short to −1;
  within-leg weights constrained to **[0, 0.5]**. Objective (Eq. 7):
  max_w w′μ_t − (γ/2) w′Σ_t w; the paper notes γ is "less consequential"
  because weights are normalised to sum to 1.
- **Bayes-Stein (Jorion 1986; DeMiguel et al. 2009b; Platanakis et al. 2021):**
  Σ_t = Σ_{s=t−M}^{t−1} (R_s − μ̂)(R_s − μ̂)′ / (M − N − 2) (Eq. 8);
  μ_t = (1 − φ̂_t) μ̂_t + φ̂_t μ̂_min,t · 1 (Eq. 9), shrinkage toward the sample
  global-minimum-variance portfolio mean;
  φ̂_t = (N + 2) / [(N + 2) + M (μ̂_t − μ̂_min)′ Σ_t^{−1} (μ̂_t − μ̂_min)] (Eq. 10).
  Following Maurer et al. (2022): μ and Σ estimated at each month-end from
  **daily excess returns over the preceding 252 trading days**; weights apply
  to the following month.

## Published results (Table 1 / Figure 1, net of costs)

- **Carry:** naïve Sharpe **0.69** → MV Sharpe **0.76** (Sharpe pair via the
  QuantSeeker weekly recap of the paper); cumulative $1 → **over $7.50 (MV)**
  vs **below $2.50 (naïve)** by end-2024 (Fig. 1 text, verbatim).
- **Value:** naïve Sharpe **0.19** → MV Sharpe **0.50** (QuantSeeker recap);
  cumulative $1 → **over $3.50 (MV)** vs a marginal/flat naïve (Fig. 1 text).
- **Momentum:** MV cumulative ends "significantly" above naïve (Fig. 1 text);
  exact terminal values / Sharpe pair not extractable from the indexed text —
  not invented.
- MV and naïve track closely **before 2000**; the MV divergence is post-2000
  (carry especially post-2003).
- Robustness, 19 liquid currencies (Ackermann et al. 2017 list), **naïve only**
  (Table 11 text): carry 3.539% avg return / Sharpe 0.648; value 1.292% /
  0.239; momentum 0.711% (insignificant).

## Our build

`research/sandbox/sandbox_strategy_fxmvfactors.py` — LABELED RECONSTRUCTION
on 10 G10 currencies (FRED spot + 3m-rate CIP forward proxy, OECD MEI CPI),
gross of costs; validation tests the MV ≥ naïve ordering per factor on the
identical subset. See that file's SOURCE / WHERE TO FIND RESULTS sections.
