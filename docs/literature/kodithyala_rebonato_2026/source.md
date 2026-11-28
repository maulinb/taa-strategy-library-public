# Kodithyala & Rebonato (2026) — full-text source record

## Citation

- **Authors:** Siddartha Kodithyala (Emerson HS) and Riccardo Rebonato
  (EDHEC Business School, corresponding author:
  [email redacted]).
- **Title:** "Can One Volatility-Manage Fixed-Income Portfolios?"
- **Date written:** September 23, 2026 (title page of the PDF).
- **Source:** SSRN Working Paper 7526798
  (https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7526798).
- **File in this folder:** `kodithyala_rebonato_2026.pdf` — 44 pages,
  2,521,074 bytes, PDF 1.7, produced by pdfTeX-1.40.28, created
  2026-09-23. SHA-256
  `0bec9ac165a97f8a18a31efb8044dfcb2f5a6ac509118f830b79279982a12bc5`
  (identical to the uploaded copy at `~/workspace/user/files/ssrn-7526798.pdf`).
- **Verification (2026-10-24):** `pdfinfo` reports 44 pages, not
  encrypted; `pdftotext` extracts 84,130 words from p. 1 (title +
  abstract) through p. 44 (end of the reference list). The PDF is
  COMPLETE — it is not truncated. This supersedes the 2026-10-22
  download-log entry that recorded the PDF as not downloadable
  (anonymous SSRN Delivery.cfm returned a JavaScript challenge page
  at that time); the abstract page saved earlier is
  `docs/literature/kodithyala_rebonato_2026_abstract.html`.
- **Related literature copies:** the QuantSeeker community recap the
  library build was based on is at
  `docs/literature/web/quantseeker-vxtlt-overlay/` (source.md +
  page-text.md); the implementation is
  `strategy_vxtlt_overlay.py` (root, promoted 2026-10-22).

## What the paper actually does (full text, not the abstract)

### Data and universe

- Daily Gurkaynak–Sack–Wright (Federal Reserve) continuously
  compounded zero-coupon Treasury yields, maturities 1–30 years, plus
  the MOVE index and Fed Funds rates, **4 Apr 1988 – 22 May 2026**
  (9,904 × 32 panel).
- MOVE = weighted basket of 1-month options on 2y/5y/10y/30y
  Treasuries, weights 0.2 / 0.2 / 0.4 / 0.2, in basis points (Eqs. 1–2).
- Bond prices from yields: P = exp(−y·(T−t)) (Eq. 3).
- Benchmark ("unconditional") strategy: a daily self-financing excess
  return — long a T-maturity bond funded by shorting a Δt-maturity
  bond, Δt = one business day (Eqs. 4–5). Assumed ~zero trading cost
  for the benchmark itself (§3.1).

### Signal — the change in MOVE, not its level

- Standardized change (Eq. 6): z_t = (ΔMOVE_t − μ̂_{t−1}(ΔMOVE)) /
  σ̂_{t−1}(ΔMOVE), where μ̂/σ̂ are the EXPANDING-window mean/SD of
  daily ΔMOVE estimated through t−1 only. First **252 observations**
  are the initial estimation (burn-in) window; the window then
  expands. This is exactly the no-peek-ahead standardization the
  library's `_zscores` implements (expanding mean/SD shifted by 1).
- A plain Moreira–Muir level-of-volatility rule does NOT raise
  Treasury Sharpe ratios (Introduction; consistent with Harvey et
  al. 2018 for government bonds). The predictive content is in the
  CHANGE.
- Predictive regression (Eq. 7): next-day excess return on z_t.
  All 29 maturity slopes negative; 27 unadjusted p < 0.05, 26 survive
  Benjamini–Hochberg. With full controls (Eq. 8: MOVE level, own
  lagged return, yield level, 10y−2y slope, Fed Funds rate; HAC(5)):
  all 29 still negative, 24 p < 0.05, 23 survive BH. Median β moves
  only −1.48e−4 → −1.38e−4. Selected full-control β (Table 4):
  2y −0.000046 (t −3.07), 5y −0.000107 (t −3.30), 10y −0.000164
  (t −3.23), 20y −0.000149 (t −2.38), **30y −0.000108 (t −1.72,
  p 0.086 — NOT significant with controls)**. I.e. the effect is
  weakest at the long end.
- Tail vs body (Eqs. 10–12, pre-set c = 1.5): median body slope
  −0.000075 vs tail slope −0.000180; all 29 tail slopes negative,
  but the body-vs-tail difference is rejected for 0/29 maturities
  (also at c ∈ {0.75…2.50} and HAC bandwidths 1/5/10/20). The paper
  is explicit that linear-regression evidence for "large changes
  carry most of the information" is statistically weak; the tail
  case is instead made with a copula/corner-count analysis (§2.3),
  which finds excess mass in the up-down / down-up corners
  (large +ΔMOVE with large negative return and vice versa).

### Conditional (vol-managed) construction — Eqs. 23–24

- Notional held in the T-maturity bond:
  N_t = (1 − η)·N_{t−1} + η·(1 − scale·z_t),
  η = 1 / (1 + exp[−ν·(|z_t| − δ)]).
- **TWO-SIDED and STICKY, not one-sided binary:** a large positive
  z cuts the notional toward (1 − scale·z) < 1; a large negative z
  RAISES it above 1 (leverage); small |z| leaves the notional almost
  unchanged because η ≈ 0 and the (1−η)·N_{t−1} term persists. ν
  smooths the binary (Heaviside) update; ν = ∞ is the hard cutoff.
- Parameter grid (NOT optimized — results shown over the whole
  grid, performance varies smoothly): δ ∈ [0.5, 1.5] (sigmoid
  midpoint; η = 0.5 at |z| = δ, η ≈ 1 only for |z| ≳ δ + 0.25),
  scale ∈ [0.20, 0.40] (a standardized move of 5σ / 2.5σ drives the
  target notional to zero), ν ∈ {5, 10, 20} (results barely depend
  on ν). At scale = 0.20 the notional is < 0.30 or > 1.60 only 2%
  of days and never negative in practice; at scale = 0.40 the 1st /
  99th percentiles are −0.21 / +2.05 (Table 27), mean |ΔN| 0.17–0.20
  per day — about a third of Moreira–Muir (2017) leverage (max ~6).
- Rebalance: daily (Δt = one business day); the notional is
  re-decided every close from that day's realized ΔMOVE and applied
  to the NEXT day's excess return (Eq. 7 timing: return is for a
  strategy "put in place after the realization of the standardized
  change … has become known").
- Costs: bulk analysis uses a **half-tick bid–offer spread** on
  on-the-run 5y/10y Treasuries (a tick = 1/32 of a point);
  robustness doubles it to a **full tick** (§4.1). No 2.5bp TLT
  toggle cost and no DTB3−50bp cash leg exist in the paper — those
  are QuantSeeker-post conventions adopted by the library build.

### Headline numbers (the paper reports NO absolute CAGR / Sharpe / MaxDD)

- Timing α (regression of conditional on unconditional returns,
  Eq. 18, Table 18): 5y α = +1.21% annualized (t 2.10); 10y α =
  +2.10% annualized (t 2.31). Both positive and significant.
- Sharpe-ratio DIFFERENCE ΔSR (conditional − unconditional),
  averaged over δ ∈ [0.5, 1.5] × scale ∈ [0.20, 0.40]:
  - No costs: 5y +0.09…+0.26 (Table 20; e.g. ν=10, scale 0.30,
    δ=1.0: +0.192); 10y +0.09…+0.26 (Table 22; ν=10, scale 0.30,
    δ=1.0: +0.203). ALL grid cells positive for both maturities.
  - Half-tick costs: 5y +0.03…+0.145 (Table 21; ν=10, scale 0.30,
    δ=1.0: +0.121); 10y +0.10…+0.20 (Table 23; ν=10, scale 0.30,
    δ=1.0: +0.157). ALL grid cells still positive.
  - Full-tick costs (robustness, Tables 25–26, resampled
    percentiles): 10y ΔSR positive even at the 0.1th percentile
    (+0.058); 5y negative only at the 0.1th percentile (−0.005).
- Statistical significance: 1,024 stationary-bootstrap resampled
  histories (mean block length 256, Crump–Gospodinov procedure):
  NOT ONE resample gives a negative ΔSR, with or without
  half-tick costs, for either maturity (Fig. 24, Tables 25–26).
- Drawdowns (averaged over maturities, excess-return strategy
  scale — NOT comparable to a 60/40 portfolio): conditional vs
  unconditional average drawdown length 41 vs 59 days, average
  severity 0.0124 vs 0.0151, maximum drawdown 0.130 vs 0.146,
  maximum length 806 vs 802 days. No statistically significant
  difference in the drawdown distributions; "if anything" slightly
  better for the conditional strategy (§4.1).
- Abstract's "for every maturity" claim: the ΔSR grids are shown
  only for 5y and 10y; Fig. 19 shows cumulative profit / profit
  difference for all maturities (averaged over the δ × scale grid,
  no costs), and the α regressions are 5y/10y only. The "every
  maturity" Sharpe claim rests on the abstract + Fig. 19, not on
  per-maturity ΔSR tables.
- Failure mode (§4.1): losing days' signals are symmetric around
  zero (1st/99th percentiles −3.25/+3.16) — the investor is equally
  likely to lose adjusting notional up as down. The strategy works
  just as well when Fed Funds rates are in their lowest decile
  (ZIRP/QE periods included).

## What this means for the library build (re-validation, 2026-10-24)

- The library build (`strategy_vxtlt_overlay.py`) replicates the
  QuantSeeker POST's variant (a), not the paper: 60/40 SPY/TLT host
  (monthly rebalance), VXTLT in place of MOVE, ONE-SIDED binary
  gate (z > c ⇒ bond sleeve to cash for exactly one session, else
  full TLT), c ∈ {1, 1.5, 2}, 2.5bp per toggle, cash at DTB3−50bp.
  Its docstring says so explicitly ("This is NOT an exact
  replication of the paper").
- What the full text CONFIRMS in the build: the z-standardization
  (expanding mean/SD through t−1, 252-day burn-in) is exactly Eq. 6;
  the sign (Δvol up ⇒ next-day Treasury returns down); the
  direction and rough size of the risk-adjusted gain (library
  VXTLT c=1 Sharpe delta +0.12 sits inside the paper's with-cost
  ΔSR range +0.03…+0.20); the no-peek-ahead and low-leverage
  properties; and the long-end weakness that explains why the
  labeled MOVE-on-TLT modes underperform (TLT is the long end,
  where the 30y β is insignificant with controls).
- What the full text CORRECTS about the build's framing: (i) the
  paper's rule is two-sided, partial, and sticky (Eqs. 23–24) —
  the library's one-sided cash-or-full binary is the post's
  simplification, not the paper's rule; (ii) the paper's δ is a
  sigmoid midpoint over [0.5, 1.5], not a hard cutoff at {1, 1.5,
  2}; (iii) the paper publishes no absolute CAGR/Sharpe/MaxDD, so
  the library's "ours vs published" numbers are vs the POST, not
  vs the paper — there is no paper-level CAGR/Sharpe to match or
  miss. No docstring number is contradicted by the full text.
- MOVE modes are NOT a fair test of the paper and their negative
  result does NOT contradict it: they pair the paper's index with
  the post's TLT host (long end, weakest effect) AND with the
  post's one-sided binary rule (no lever-up, no partial/sticky
  notional). A paper-faithful test would need constant-maturity
  Treasury portfolios and Eqs. 23–24.
- Proposed (NOT implemented — root changes need branch + PR +
  Maulin's explicit merge): add labeled paper-faithful modes to
  `strategy_vxtlt_overlay.py` implementing Eqs. 23–24 on the
  bond sleeve — N_t = (1−η)·N_{t−1} + η·(1 − scale·z_t),
  η = 1/(1+exp[−ν·(|z_t| − δ)]), δ ∈ {0.5, 1.0, 1.5}, scale ∈
  {0.20, 0.30, 0.40}, ν = 10, z from the existing `_zscores`
  (expanding, t−1, 252 burn-in) — with the sleeve weight allowed
  to exceed 40% (lever-up, capped by the Eq. 23 target) and to
  persist across days, reusing the existing B/X runner encoding
  with the sleeve split TLT vs DTB3 cash replaced by a scalar
  notional. Expected effect: a genuine paper-faithful ΔSR test
  on the 60/40 host; direction unknown ex ante because the host
  (TLT) is the paper's weakest maturity. Alternatively — and
  more faithfully — build it on constant-maturity Treasury
  portfolios (Gurkaynak–Sack–Wright yields), which the repo does
  not currently carry as a cache. No fix to the existing 7 modes
  is warranted: their numbers reproduce exactly and their
  post-replication labeling is accurate.
