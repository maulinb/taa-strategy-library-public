# Source notes — Parajuli (2022), "Does the Delay in Firm-Specific Information Cause Momentum?"

## Paper
- Author: Bharat Raj Parajuli (Monash Business School; [email redacted]).
- Title: "Does the Delay in Firm-Specific Information Cause Momentum?"
- Venue: FMA 2022 conference paper (Lyon). Not a journal publication as of the
  2022 draft; check for a published version before promotion.
- PDF: `parajuli_fsid_momentum_2022.pdf` in this folder — downloaded 2026-10-22
  from https://www.fmaconferences.org/Lyon/Papers/Fsid_and_mom_Raj_Parajuli_FMA_2022.pdf
  (open access, conference proceedings; verified PDF magic bytes, 678,205 bytes,
  4450 text lines extracted).

## What was extracted (all from the PDF text, 2026-10-22)
- FSID construction: D3-Hou-Moskowitz-style measure, 60-month rolling window of
  monthly returns; base model = own first lag + contemporaneous + 6 lags of
  market (+ industry in the headline variant); extended model adds own lags 2-6;
  FSID = sum_{n=2..6} n*|t(beta_n)| / (|t(gamma_1)| + sum_{n=2..6} |t(beta_n)|).
  Headline FSID moments: mean 1.347, sd 0.251, range 0.101-2.157.
- WOI variant (eqs. 6-8, market lags only, no industry) and WOIM variant
  (eqs. 9-11, own lags only) — paper reports "very similar" results.
- Portfolio design: 2 size groups x 10 FSID deciles x 10 BHR6M(-1,-6) deciles,
  6-month buy-and-hold, VW and EW; $1 price filter; 1967-2020 CRSP.
- Headline numbers: Table IV (VW) big-firm (H-L) 3.53%/6mo (t=4.26);
  Table XIII (EW) ~5.40%/yr big firms.
- Correlation fingerprint (Table II): corr(FSID, beta_1)=0.343 (highest of the
  six lag coefs), corr(FSID, BHR6M)=0.003, corr(FSID, beta_UMD)=0.004.

## Sandbox implementation
- `research/sandbox/sandbox_strategy_fsidmom.py` — labeled reconstruction
  (FSID_WOI headline; S&P 500 PIT panel; FSID terciles; EW legs; D1-D7 labeled).
- Verdict 2026-10-22: HONEST NEGATIVE — no FSID differential on large caps
  ((H-L) -0.47%/yr, t=-0.17); base 6/6 momentum itself negative on the panel.
  See the file's WHERE TO FIND RESULTS.
