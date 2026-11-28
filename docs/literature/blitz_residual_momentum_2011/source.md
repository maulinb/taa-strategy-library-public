# Residual Momentum — Blitz, Huij & Martens (2011) — RE-VALIDATION of sandbox strategy_idiomom.py

- Paper: David Blitz, Joop Huij, Martin Martens (2011), "Residual Momentum", Journal of Empirical Finance 18(3), 506–521, DOI 10.1016/j.jempfin.2011.01.003.
- Upload verified 2026-10-24: `ResidualMomentum-2011.pdf`, 61 pages (accepted manuscript), 356,559 bytes; byte-identical copy filed here (sha256 db0ebbbe9de1d46deccef39cc4160416a5df39fd46b5a5ca4045df5b3ec227ee).
- NOTE: the same bytes were already in the repo as the flat file `docs/literature/blitz_2011_residual_momentum.pdf` (tracked since Oct 15, same sha256). That file is left untouched (no deletion without the owner's approval); this folder adds the source.md the re-validation required and a properly-named copy.
- Existing build: `research/sandbox/strategy_idiomom.py` (quarantined Oct 16, 30ee102; QUARANTINE.md reason: "drift-cagr"). Its docstring says its rules were verified via Kakushadze & Serur (2018) §3.7 — a secondary source. This note replaces that provenance with DIRECT full-text verification.
- Task scope: re-validation ONLY. No change was made to strategy_idiomom.py. Proposed fixes below are unapplied and need the owner's call, especially since the file is quarantined.

## Line-by-line: full text vs sandbox implementation

| Element | Paper (full text) | Sandbox (strategy_idiomom.py) | Verdict |
|---|---|---|---|
| Factor model | FF3 time-series regression per stock, Eq. (1): excess return on Mkt-RF, SMB, HML + alpha | OLS of monthly excess returns on FF3 (36 months), alpha estimated but NOT subtracted | CONFIRM |
| Regression window | 36-month rolling window, "from t−36 until t−1" (t = first holding month; i.e. 36 months ending at the formation month-end) | Slice [i−37, i−1) = 36 months ending at signal-month − 2 | CONTRADICTS by 2 months (see F1) |
| Formation window | 12-1M: "preceding 12 months excluding the most recent month" = 11 monthly residuals, t−12..t−2 (holding-month coordinates) | FORM_WIN=12, slice [i−13, i−1) = 12 months ending at signal-month − 2 | CONTRADICTS by 1 month length + 1 month staleness (see F1) |
| Residual definition | Residual ε from Eq. (1); estimated alpha EXCLUDED ("alpha may reflect extreme returns in months t−36 to t−13" / long-term reversal contamination) | "Formation residuals (alpha NOT subtracted — Kakushadze §3.7)" | CONFIRM |
| Signal | 12-1M residual return STANDARDIZED by its standard deviation over the same period (Table 2 note; cf. Gutierrez & Pirinsky 2007). Non-standardized variant also tested: 11.88%/13.28%/0.89 (1M) — standardizing "helps slightly" | mean(residuals) / std(residuals) (ddof=1) | CONFIRM (mean vs sum differs only by constant 1/N with complete histories, so ranking-identical; with MIN_FORM=8 partial histories it can differ — minor, see F1 note) |
| Skip month | Most recent month skipped (short-term reversal; Jegadeesh 1990 / Lehman 1990) | SKIP=1 (but see window finding: effective skip is 2 months vs the paper's 1, in trade-date terms) | INTENT CONFIRM, IMPLEMENTATION OFF BY ONE (F1) |
| Deciles / weights | Mutually exclusive deciles; top (bottom) decile = highest (lowest) 10%; EQUAL weights | Decile (len//10) or top-30; equal weight | CONFIRM |
| Headline construction | Long-SHORT top-minus-bottom decile spread (return differential) | longshort_ff3, dollar-neutral ±0.5 weights | CONFIRM in structure (the ±0.5 scaling halves return AND vol vs the paper's full spread; Sharpe-invariant; the file's vol comparison vs its own ±0.5 ablation is apples-to-apples) |
| Holding periods | Monthly, quarterly, semi-annual, yearly with Jegadeesh-Titman OVERLAPPING portfolios | Monthly rebalance only (1M holding) | COVERAGE GAP, not an error: the 1M row (the paper's headline row) is built; 3M/6M/12M rows are unbuilt (see F3, optional) |
| Universe | CRSP NYSE/AMEX/Nasdaq domestic primary stocks; excl. closed-end funds, REITs, unit trusts, ADRs, foreign; price ≥ $1 filter (stocks excluded during months priced below $1); COMPLETE 36-month return history required | S&P 500 PIT members; price ≥ $5 NOT implemented; MIN_EST=24 (not complete 36); MIN_FORM=8 | RELAXATIONS (see below) |
| Sample | Stock data from Jan 1926; portfolio returns Jan 1930–Dec 2009 | S&P 500 PIT, Mar 1998–Oct 2026 | Different window by design (labeled D1) |
| Costs | Main results gross (no transaction-cost model in Tables 2–3) | Gross of costs | CONFIRM — "gross of costs" is NOT a deviation from the paper's main results |
| Headline numbers (1M, standardized) | Residual: return 11.20%, vol 12.49%, Sharpe 0.90, alpha 10.85%, P(>0) 66%. Total: 10.26%, 22.70%, 0.45, alpha 7.98%, P(>0) 63%. Vol ~45% lower, Sharpe ~double | Long-short (S&P PIT 1998–2026): residual Sharpe 0.10, vol 7.25% vs total-mom ablation −0.17, vol 13.06% (ratio 55% — matches paper's 12.49/22.70 = 55%) | RELATIVE CLAIM CONFIRMS; absolute premium ~zero on S&P PIT post-1998 (post-publication decay, not a refutation of the 1930–2009 CRSP result) |
| Crash claim | Total MaxDD ~85% (1930s, 19-year recovery) and >80% post-2000; residual worst drawdown less than half as severe; post-2000 residual ~40% | Long-short MaxDD −28.60% (header) vs ablation −77.07% | DIRECTION CONFIRMS (but see the internal MaxDD inconsistency, F2) |
| Large-cap robustness (§5, Table 8) | "Results based on our sample of large-cap stocks are NOT materially different" (factor R² lower: 31–33% vs 34–48%; SMB exposures smaller) | S&P 500 PIT large-cap universe | STRENGTHENS the sandbox: D1 now has paper-side support (see "Resolved") |

## What the full text RESOLVES (labeled deviations that improve)

- (R1) D1 universe: the paper's own large-cap robustness check (§5, Table 8) says results are "not materially different" for large caps. The S&P PIT choice is no longer just a labeled deviation — it is a paper-supported proxy. The docstring should cite Table 8.
- (R2) Provenance: "verified via Kakushadze §3.7" is superseded. The rules are now verified against the full text directly; the SOURCE block should say so.
- (R3) D4 gross-of-costs: not a deviation from the paper's main results at all (Tables 2–3 are gross). Keep the note, but reword it as "matches the paper's main-result basis" rather than a deviation.

## What the full text CONTRADICTS (proposed fixes, NOT applied)

- (F1) WINDOW STALENESS + LENGTH — the material finding. In holding-month coordinates (t = first holding month, formation at end of t−1): the paper's regression is months t−36..t−1 (36 months ending AT the formation month-end) and its formation residuals are months t−12..t−2 (11 values ending one month before the holding month). In the sandbox's coordinates (signal month-end i = formation month-end, weights applying from the next trading day, so t = i+1): the paper-equivalent slices are regression [i−35, i+1) and formation [i−11, i). The code uses regression [i−37, i−1) (ends 2 months early) and formation [i−13, i−1) (12 values, ends 1 month early). The code's own comment ("windows end at t−2") is inconsistent with the paper's "t−36 until t−1" under this reading. The secondary source (Kakushadze §3.7: "36-month regression → 12-month formation") is what the sandbox implemented — the full text refines it to 11 formation months.
  - Precise proposed fix: EST slice [i−35, i+1); FORM slice [i−11, i); FORM_WIN 12 → 11; loop start index EST_WIN+SKIP (37) → 36; ablation momentum P(t−1)/P(t−13) (12 returns) → P(t−1)/P(t−12) (11 returns ending one month before the holding month). Then re-measure ALL modes + ablation and update the docstring numbers. Expected effect: small (one-month-fresher betas, one fewer formation month) but it is a genuine spec deviation, and the re-measurement — not the fix alone — is what would confirm the size.
  - Caveat: the paper's month-index convention should be pinned down (t = holding month, as argued above) before changing code. If the owner prefers the Kakushadze reading, F1 should be recorded as a rejected proposal, not applied.
  - Related minor: with MIN_FORM=8 partial histories, mean/std vs the paper's sum/std can rank differently; under the fix, either require complete 11-month formation histories or keep the relaxation labeled.
- (F2) DOCSTRING FIXES (no code change): (a) D2 contradicts itself — "the long-short analog is documented but not built (see D3 below... actually the longshort mode IS included...)". The full text confirms longshort_ff3 IS built and IS the faithful paper analog: rewrite D2 to say so, with long-only legs as extensions. (b) Internal MaxDD inconsistency: header validation says longshort_ff3 MaxDD −28.60%, DRAWDOWN ANATOMY says −27.45% for the same mode/window — one figure is stale; re-measure once and align both. (c) Sample window precision: "1926–2009 CRSP" should read "stock data from 1926; portfolio returns Jan 1930–Dec 2009". (d) SOURCE provenance: replace "verified via Kakushadze §3.7" with direct full-text verification + Table 8 citation for D1.
- (F3) COVERAGE (optional, only if the owner wants it): add 3M/6M/12M overlapping-holding modes to match Table 2's other rows (paper 12M: total alpha 0.56% insignificant vs residual alpha >4% significant — the paper's "longer-lived phenomenon" claim is currently untested in the sandbox).

## Relaxations that stand (labeled, no change proposed)

- MIN_EST=24 vs the paper's complete-36-month requirement; MIN_FORM=8 vs complete formation history; no $1 price filter (near-moot on S&P PIT, but unimplemented); S&P PIT vs broad CRSP (now paper-supported per R1); CAPM modes (not in Blitz 2011 — labeled Chaves-style variants, no action); long-only legs (extensions of the paper's long-short headline, already labeled D2/D3 subject to F2a).

## Quarantine note

- This re-validation neither clears nor worsens the QUARANTINE.md entry ("drift-cagr"): that reason concerns drift/CAGR measurement, which is separate from spec fidelity. The window finding (F1) is a new, independent item for the owner's call; it does not by itself resolve the quarantine reason.

## Verdict

- CONFIRM with one material correction (F1) + doc fixes (F2). The sandbox implements the right construction (FF3 residuals, alpha excluded, standardized signal, deciles, EW, long-short headline) and the paper's RELATIVE claims (half vol, double Sharpe, crash dampening) replicate directionally on S&P PIT — but its estimation/formation windows are staler and longer than the full text specifies, and its docstring carries a self-contradictory D2 plus a stale MaxDD figure. No new strategy file; not counted as a new build.
