# Source: Portfolio Construction with Hierarchical Momentum

- **Paper:** Antonello Cirulli, Michal Kobak, Urban Ulrych, "Portfolio Construction
  with Hierarchical Momentum", *The Journal of Portfolio Management* 50(4),
  February 2024, pp. 136–149.
- **DOI:** https://doi.org/10.3905/jpm.2023.1.570
- **Publisher full text:** https://www.pm-research.com/content/iijpormgmt/50/4/136.full.pdf
- **Working paper:** SSRN 4125072 (posted 7 Jun 2022, revised 13 Feb 2024),
  https://ssrn.com/abstract=4125072
- **EPFL Infoscience record:** https://infoscience.epfl.ch/entities/publication/0b7716c3-dac6-48a3-aa55-4e793896210a
- **Capture date:** 2026-10-19
- **PDF status:** the publisher PDF is paywalled. Direct fetch of the
  `.full.pdf` URL returned an HTML login page (not the paper); SSRN has the
  download button disabled ("no available download"); the Wayback Machine
  holds no archived copy of the PDF; EPFL Infoscience was rate-limited at
  capture time. `paper-page.pdf` is therefore NOT present. `paper-page.md`
  is a text extraction of the full publisher text (read in full 2026-10-19,
  2,482 lines incl. methodology, Exhibits 6/7/8/A4/A7, appendix) — labeled
  as an extraction, not the publisher PDF. Re-fetch the PDF manually if a
  binary copy is needed.

## Claims (verified against the full text, 2026-10-19)

- Rule: MSCI ACWI constituents (23 DM + 24 EM), PIT membership, ≥5y history,
  no >2-week trading halt in trailing 5y (Bloomberg + MSCI, Jun 1997–Aug 2022).
- Distance d(Ai,Aj) = 1 − ρij on 5y weekly LOG returns, local currency.
- **Linkage: AVERAGE** (following Raffinot 2018 — "because of its simplicity
  and robustness"); dendrogram sliced to exactly n = 450 clusters
  (appendix: n ∈ {150,300,450,600,750} → Sharpe 0.76/0.80/0.81/0.80/0.78).
- Momentum = 12m cumulative total return (incl. dividends), local currency;
  highest-momentum stock per cluster; negative-momentum picks → zero weight;
  equal-weight survivors; long-only; monthly rebalance; 20 bps/trade;
  USD unhedged; all metrics net of costs.
- OOS net results — HM: cum 659.74%, mean 10.38%/yr, vol 12.87%,
  Sharpe 0.81, Sortino 1.06, MaxDD −50.75%, turnover 635.25%/yr, ~300 picks.
- Benchmark Sharpes: max-momentum 0.65, time-series momentum 0.64,
  hierarchical-Raffinot 0.40, mean-variance 0.67, equal-weight 0.61,
  cap-weight 0.47. Ledoit-Wolf Sharpe-difference test: HM significant vs all
  at 10% except HR (p = 12.01%).
- FF5+MOM alpha: +1.87%/yr (t = 1.69), significant at 10% — the only
  strategy with significant positive alpha.
- HM outperformance concentrated after the GFC; book expands in crises
  (2008–2009) as correlations rise.

## Sandbox build

- `research/sandbox/sandbox_strategy_hierarchicalmom.py`
  (modes `hiermom_450`, `hiermom_200`) — LABELED RECONSTRUCTION on the
  repo's PIT US index-union universe (no PIT ACWI history available).
