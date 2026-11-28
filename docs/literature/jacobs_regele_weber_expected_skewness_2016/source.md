# Source: Expected Skewness and Momentum — Jacobs, Regele & Weber (2016)

- **Paper:** Jacobs, Heiko, Tobias Regele & Martin Weber, "Expected Skewness
  and Momentum", SSRN 2600014, August 2016 draft (first draft May 2014), 40 pp.
- **URL:** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2600014
- **Retrieved:** 2026-10-28, via the SSRN cookie-jar trick: seed a cookie jar
  from the abstract page, then `curl Delivery.cfm?abstractid=2600014&mirid=1`
  with the abstract page as Referer (the `Delivery.cfm/<id>.pdf` form 404s).
  The download 302-redirects to a signed `download.ssrn.com` URL.
- **File:** `ssrn-2600014.pdf` (356,660 bytes, 40 pages, PDF 1.5) — verified
  with `pdftotext`: title page, abstract, and Tables 1–11 text-extractable.

## Attribution correction

This is **Jacobs, Regele & Weber — NOT Gulen & Petkova**. Ralitsa Petkova is
only thanked in the acknowledgements ("We wish to express our thanks to
Zilang Huang, Byoung-Kyu Min, Lubos Pastor, Ralitsa Petkova, and to the
seminar participants ... for helpful comments and valuable suggestions").
Do not attribute the paper to her.

## What the paper claims (US, 1927–2011, Table 2)

- Enhanced momentum (long low-skew winners / short high-skew losers):
  EW raw +1.90%/mo, FF3 alpha +2.55%/mo, 5-factor +2.58%/mo;
  VW raw +1.65%/mo, alphas 2.14–2.36%/mo.
- Regular momentum (mid-skew benchmark): EW 0.93% / VW 0.81% raw.
- Weakened momentum (opposite corners): EW +0.21%/mo (CAPM alpha 0.00%,
  FF3 0.12%).
- Big stocks: enhanced FF3 alpha +1.87%/mo (regular 0.97%, weakened 0.24%).
- Robustness (Table 7, VW raw): reverse sorts 1.70%, independent sorts
  1.46%, vol-orthogonalized 1.29%.
- Boyer et al. (2010) ESKEW variant: enhanced FF3 alpha 1.61%, weakened
  0.32% (1961+). DEFERRED in our build — needs daily FF3 factors, not
  cached in the repo.

## Our verdict (S&P 500 PIT, 2016-11 → 2026-09)

Honest NEGATIVE — the mechanism is inverted in this universe/window
(enhanced EW −0.57%/mo; weakened EW +1.15%/mo). See
`research/sandbox/sandbox_strategy_eskewmom.py` and `docs/specs/eskewmom.md`.
