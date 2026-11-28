# Source: Xu, Li, Singh & Park (2025) — "Cross-asset time-series momentum strategy: A new perspective"

- **Paper:** Dezhong Xu (Griffith Business School, Griffith University),
  Bin Li (Griffith), Tarlok Singh (Griffith) & Jung Chul Park
  (University of South Florida), "Cross-asset time-series momentum strategy:
  A new perspective", *Accounting & Finance* 65(3), 2025, pp. 2387–2419.
- **DOI:** 10.1111/acfi.70001 (open access, CC BY-NC-ND; Wiley Online Library
  download stamp 24/10/2026 on the filed copy).
- **Preprint:** SSRN 4424602 (49 pp., sample to April 2021). The preprint
  already contains the same GSCI-IND rule as the published version; it is
  filed separately at `docs/literature/ssrn-4424602.pdf` and is NOT
  duplicated here.
- **PDF in this folder:** `xu_li_singh_park_2025.pdf` (33 pages,
  1,135,859 bytes), byte-identical to the user-provided upload:
  sha256 `8a8c45a087038b07442f31356f7e6896b4cdd996dec5a3dbc592c0628ef3adb1`
  (verified against the upload after copying).
- **Filed:** 2026-10-24, re-validation only (item 8 of a multi-paper run).
  No root code was changed in this step.

## What the published paper actually does (I-XTSM)

- **Target asset:** the US S&P 500 index (DataStream), plus a tradable
  replication test on SPY (bid/ask, Feb 1996–Dec 2023, dividends excluded).
  It is a SINGLE US index — not 25 global equity portfolios.
- **The "25" is portfolios, not assets:** lookback K and holding period H
  each in {1, 3, 6, 12, 24} months give 25 (K, H) portfolios of the one
  S&P 500 strategy. For H > 1, overlapping positions are averaged in the
  Jegadeesh–Titman manner so each month has one return. No volatility
  scaling. Sample: January 1990–December 2023 (408 monthly observations);
  $1 compounded per portfolio.
- **Cross-asset signal:** the S&P GSCI Industrial Metals sub-index
  (GSCI-IND; copper, aluminium, zinc, lead, etc.), NOT OVX. The string
  "OVX" does not occur anywhere in the published text. OVX / crude-oil
  volatility belongs to a different paper the authors cite and build on:
  Fernandez-Perez, Indriawan, Tse & Xu (2023), *Journal of Banking and
  Finance* 154, 106704 — a different Xu (Y. Xu) and a different strategy.
- **Cross-asset horizon is fixed at 1 month:** for every (K, H) portfolio
  the stock signal is the past K-month S&P 500 return, but the GSCI-IND
  signal is ALWAYS the past 1-month GSCI-IND return (Jacobsen et al. 2019:
  monthly industrial-metals changes predict; annual ones do not).
- **Formation detail:** the lookback is described as t−K to t−1 and
  footnote 2 says the most recent month is excluded (skip-one-month, as in
  Jegadeesh–Titman / Carhart); portfolios built without the skip earn
  less, results "available from the authors upon request".
- **Regime map (Table 2, p. 2393) — the paper's exact rule:**
  - stock +, GSCI-IND + → Call (long S&P 500 for H months)
  - stock −, GSCI-IND − → Put (SHORT S&P 500 for H months)
  - stock +, GSCI-IND − → Call (LONG — a bullish stock market with a
    waning uptrend still stays long)
  - stock −, GSCI-IND + → Jump out (risk-free asset for H months — the
    only cash state; this is the momentum-collapse avoidance leg)
  - In short: long whenever the STOCK signal is positive, short when both
    are negative, cash only on stock-negative / metals-positive.
- **Jump-out asset:** risk-free asset / Treasury bills (1/3/6/12/24-month
  T-bill rates are the paper's risk-free variables), not an ETF.
- **Costs:** 0.5% per trade (Jegadeesh–Titman convention), Table 10.
  SPY bid/ask test, Table 11. The paper states index-trading costs are in
  practice much lower and monthly rebalancing keeps the drag small.

## Headline published numbers (S&P 500 index, $1 start, Jan 1990–Dec 2023)

- Benchmark buy-and-hold terminal value: **$7.02**.
- Best I-XTSM portfolio **(K=12, H=3): $23.37** (Table 3), vs best TSM
  (12,3) $13.75 and best XTSM (bond cross-asset, 12,1) $7.70 — XTSM ends
  BELOW buy-and-hold. Other I-XTSM cells: (12,1) $21.12, (1,1) $2.38,
  (1,3) $2.33, (6,3) $10.73.
- With 0.5%/trade costs (Table 10): I-XTSM (12,3) still **$13.90** vs
  buy-and-hold $7.02. On SPY bid/ask, Feb 1996–Dec 2023 (Table 11):
  I-XTSM (12,3) **$8.18**, again the best cell.
- Sharpe (Table 9): mean of yearly annualised Sharpe ratios — HOLD 0.70,
  TSM 1.88, XTSM 0.61, **I-XTSM 2.64**; full-period Sharpe — HOLD 0.21,
  TSM 0.79, XTSM 0.36, **I-XTSM 1.16**. Information ratio (vs HOLD):
  TSM −0.07, XTSM −0.33, **I-XTSM +0.33** (mean yearly) / +0.24
  (full period). Figure 3: Sortino 55.75, maximum drawdown −0.13,
  Calmar 0.71 for I-XTSM (highest Sortino/Calmar, lowest MaxDD of the four).
- Alpha (Table 8, (12,3) portfolios, Fama–French six factors): with
  I-XTSM as regressor, TSM's residual alpha is only 0.97% (t = 0.83,
  insignificant, R² = 62.73%) — i.e. I-XTSM explains TSM's excess return;
  I-XTSM's own alpha vs HOLD is 9.38% (t = 5.07) in one specification.
- Driver (Tables 4–5): industrial metals (copper, nickel, zinc) and
  GSCI-IND have the strongest predictive power for future stock returns,
  especially at the 3-month horizon (GSCI-IND t = 3.14, R² = 12.45%;
  copper/nickel/zinc 3-month R² = 10.09% / 7.22% / 9.32%). Signals (signs
  only) beat raw values in the signal regressions.
- Robustness claimed: similar results in 1990–2005 and 2006–2023
  sub-samples, in expansions and recessions (stronger in recessions),
  during COVID-19, and under the bootstrap shuffle test (profitability
  vanishes on shuffled series, so it is timing, not luck). Sub-sample /
  business-cycle / TSH tables are NOT printed ("available upon request").
- **No "~45% Sharpe uplift" figure exists in the published paper** (and
  none in the preprint either). The closest published Sharpe comparisons
  are the Table 9 figures above. Any "45%" claim in repo docs is
  unattributed and must not be quoted as the paper's claim.

## What the existing root build implements (strategy_ixtsm.py, UNCHANGED)

- `ixtsm_1m`: month-end SPY 1-month return > 0 AND OVX 1-month change < 0
  → 100% SPY, else 100% SHY.
- `ixtsm_12m`: same gate with 12-month lookbacks on BOTH legs.
- `ixtsm_metals`: the 1-month OVX gate PLUS a DBB 1-month return > 0
  requirement, else SHY.
- Long-only throughout (no short leg); monthly signals, H = 1 only
  (weights forward-filled to the next month-end); no skip-one-month;
  no transaction-cost haircut; backtest gated by OVX history
  (from 2007-05-10), so 2007-06-30 / 2008-05-31 starts.
- Its docstring claims: "25 global equity portfolios, 1990–2023 (34-year
  OOS), ~45% Sharpe uplift, 1-month primary / 1–12-month extended,
  industrial metals drive profitability, OVX is a negative predictor".
  The "industrial metals drive profitability" sentence is the only part
  of that summary the published paper supports — and even there, the
  paper's mechanism (metals ARE the cross-asset) differs from the build's
  (metals are a third AND-gate on top of OVX).

## Re-validation verdict (published version vs root build) — 2026-10-24

**Overall: CONTRADICTS on the core signal. The root build is not an
implementation of Xu et al. (2025); it is an implementation of the
Fernandez-Perez et al. (2023) OVX idea carrying Xu et al.'s name,
citations and headline claims.**

- Cross-asset identity: CONTRADICTED. Published = GSCI-IND return
  (positive predictor: metals up → stay long). Root = OVX change
  (negative predictor: oil vol down → go long). Different asset, opposite
  sign convention, different cited paper.
- Regime map: CONTRADICTED in the mixed states. Published longs on
  (stock +, metals −) and shorts on (−, −); root goes to cash in BOTH
  cases. Only (+, +) → long and (−, +) → cash coincide (the latter for
  a different reason: paper's jump-out vs root's failed AND-gate).
- Cross-asset horizon: CONTRADICTED for `ixtsm_12m`. Published always
  uses 1-month GSCI-IND whatever K is; root uses a 12-month OVX change.
- "1-month primary / 1–12-month extended": PARTLY CONFIRMED in form,
  contradicted in substance. The paper does span K = 1…24, but with the
  fixed 1-month cross-asset leg and H = 1…24, not a 12-month cross leg.
- Universe / "25": CONTRADICTED as stated. Paper = one US index × 25
  (K, H) portfolios; root docstring/paper-map say "25 global equity
  portfolios". The root's single-SPY universe is actually the right
  shape for the paper (one US index) — the docstring wording is wrong,
  not the choice of SPY.
- Sample / "OOS": CONTRADICTED as stated. Paper = Jan 1990–Dec 2023
  in-sample backtest (408 months), not a 34-year out-of-sample test.
  (Out-of-sample R² is used only for the predictive regressions.)
- "~45% Sharpe uplift": NOT IN THE PAPER. Unattributed; do not quote.
  The root's own +38% (both horizons, SPY/OVX vs plain TSMOM,
  2007→2026) is a property of the OVX gate, not a replication of any
  published Xu et al. number.
- Costs: CONFIRMED as a robustness claim, NOT implemented. Paper
  survives 0.5%/trade (Table 10) and SPY bid/ask (Table 11); root applies
  no cost haircut (its docstring discloses this).
- Momentum-collapse avoidance: CONFIRMED as a paper claim (2009
  drawdown avoided via jump-out; Fig. 1 discussion), but the root's
  evidence for it (cash by Sep-30-2008) comes from the OVX gate, not
  from the paper's jump-out rule.
- Industrial metals as driver: CONFIRMED as a paper finding, MISAPPLIED
  in the build. Paper: GSCI-IND is the cross-asset. Build: DBB is an
  extra gate on top of OVX. The DBB proxy idea itself (DBB for GSCI-IND,
  Bloomberg-only index) is reasonable for a corrected build.
- No-volatility-scaling, monthly cadence, SPY as tradable proxy:
  CONFIRMED (paper explicitly rejects volatility scaling, rebalances
  monthly, and runs the SPY bid/ask test).

## Proposed fixes (PRECISE, NOT APPLIED — root changes need branch + PR + owner merge)

Option A (recommended — make the file what its name and citations claim):
in `strategy_ixtsm.py`, `IXTSM._compute_monthly_signals` (lines ~251–283)
and `IXTSM_MODE_REGISTRY` (lines ~197–224):

1. Replace the `^OVX` leg with a GSCI-IND leg proxied by DBB (the
   existing `dbb_cache.csv` / DBB ticker already in the file): cross
   signal = sign(past 1-month DBB return), evaluated at 1 month for
   EVERY mode regardless of the stock lookback K.
2. Replace the AND-gate with the Table 2 regime map (long-only version
   of the paper, with the deviation disclosed): stock K-month return > 0
   → 100% SPY (whether DBB 1-month is up or down); stock < 0 AND DBB
   1-month > 0 → 100% SHY (jump-out); stock < 0 AND DBB 1-month < 0 →
   100% SHY in the long-only library version (paper: short SPY — state
   this as the explicit long-only deviation, as the current docstring
   already does for the short leg).
3. Rebuild the mode set on (K, H) lines: at minimum a (12,3) mode — the
   paper's best portfolio ($23.37) — plus (1,1) and (12,1) for
   comparability; H > 1 requires the Jegadeesh–Titman overlapping-average
   construction the paper uses, not a single forward-filled weight.
   The current `ixtsm_12m` (12-month OVX leg, H = 1) does not correspond
   to any paper portfolio and should be renamed or removed, not relabelled.
4. Add the skip-one-month formation option (footnote 2) and a 0.5%/trade
   cost variant (Table 10) so the paper's cost robustness can actually
   be checked; keep the no-cost run as the base case and label it.
5. Rewrite the docstring SOURCE / PAPER-UNIQUE ITEMS sections and the
   `data/paper_algorithm_map.csv` ixtsm row: cross-asset = GSCI-IND
   (DBB proxy), regime map as above, universe = one US index × 25
   (K, H) portfolios, sample Jan 1990–Dec 2023, headline (12,3) $23.37
   / Table 9 Sharpe 2.64 (mean yearly) / 1.16 (full period) / MaxDD
   −13%; DELETE the "~45% Sharpe uplift", "25 global equity portfolios",
   "34-year OOS" and "OVX negative predictor" claims for this file.
   Also update `docs/literature/DOWNLOAD_LOG.md` line 141 (the
   "labeled reconstruction, PDF blocked" entry is now superseded by the
   filed published PDF in this folder) and the docstring's
   WHERE TO FIND RESULTS literature line.

Option B (if the OVX gate is to be kept — do NOT keep it under this
paper's name): re-attribute the current code to Fernandez-Perez,
Indriawan, Tse & Xu (2023), JBF 154, 106704, rename the file/modes
accordingly, and build a separate, correct GSCI-IND I-XTSM under the
Xu et al. (2025) citation. Keeping OVX code under the Xu et al. (2025)
citation misattributes both papers.

## What the published version ADDS vs the preprint (SSRN 4424602)

- Sample extended Jan 1990–Apr 2021 → Jan 1990–Dec 2023 (408 months);
  headline I-XTSM (12,3) $20.82 → **$23.37**; buy-and-hold $8.32 → $7.02
  (different end-date/index vintage — quoted as printed in each version).
- Same GSCI-IND rule, same Table 2 regime map, same (12,3) best
  portfolio in both versions. The published version is therefore a
  CONFIRMATION of the preprint's rule, not a revision of it — which
  means the root build's OVX rule disagreed with the preprint too, not
  only with the published version. The "labeled reconstruction from the
  spec" account in the root docstring does not survive this check: the
  SSRN PDF was already in `docs/literature/ssrn-4424602.pdf` (49 pp.)
  and already specified GSCI-IND.
