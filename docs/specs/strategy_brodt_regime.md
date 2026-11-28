# Implementation Spec — Macro Regime-Based Factor Timing (Brodt 2025)

**File:** `strategy_brodt_regime.py` (class `BrodtRegimeTiming`)
**Source:** Brodt, L.J. (2025), "Macro Regime-Based Factor Timing", SSRN
5131498. Author's replication repo:
https://github.com/lorenzjbrodt/macro-factor-timing
**Replication status:** FAITHFUL RECONSTRUCTION of the paper's rule-based
timing rule, with one labeled substitution (claims-based growth leg —
see §12). Re-implemented from the documented rule; the repo's code was
not copied. Validated against the paper's published performance table.
**Validation:** paper (ISM growth leg, Jul 1963–Feb 2026, net 30bps):
Top-3 EW 6.9% ann / 0.99 Sharpe / 13.0% MaxDD; Proportional 5.8% / 1.09 /
10.3%; Long-Short 2.3% / 0.24 / 30.8% (honest negative); EW factor
benchmark 5.0% / 1.41 / 9.8% (the EW benchmark has a HIGHER Sharpe than
the timing rules — timing adds raw return, not Sharpe). Ours (claims
leg, Jul 1968–Aug 2026, net 30bps): Top-3 EW 7.31% / 1.01 / −17.5%;
Proportional 6.47% / 1.15 / −10.5%; Long-Short 2.77% / 0.28 / −40.2%.
Regime-factor dispersion check passed (MKT-RF 19.6% Goldilocks vs −2.3%
Stagflation; BAB 20.5% vs 4.4% Overheating; MOM 14.7% Stagflation vs
4.9% elsewhere).
**Spec scope:** the three registry modes below.

## 1. Modes

| Mode | `portfolio_type` | Rule (per month) |
|---|---|---|
| `brodt_top3_ew` | `top3_ew` | 1/3 each to the 3 factors with highest conditional expected return |
| `brodt_proportional` | `proportional` | Weight ∝ positive conditional ER (negatives → 0; renormalized) |
| `brodt_longshort` | `long_short` | Long top-3 (1/3 each), short bottom-3 (−1/3 each) — DOCUMENTED NEGATIVE |

All modes: 1-month implementation lag, monthly rebalance, 30bps one-way
costs, first 60 months zeroed (paper's `MIN_HISTORY_MONTHS`).

## 2. Universe (exact tickers and roles)

Roles are the 10 long-short equity factors; values are column names in
`data/brodt_factors.parquet`:
- `mkt`→Mkt-RF, `smb`→SMB, `hml`→HML, `rmw`→RMW, `cma`→CMA, `mom`→Mom,
  `str`→ST_Rev, `bab`→BAB, `qmj`→QMJ, `tsmom`→TSMOM.
- `self.investable` = the 10 factor column names. Factor "tickers" are
  NOT downloadable; `required_tickers()` returns `["^GSPC"]` so the
  runner's price frame is non-empty. The strategy builds its own daily
  factor panel (see §3).

## 3. Data inputs and point-in-time timing

- **Factors** (self-loaded): `data/brodt_factors.parquet` — monthly
  long-short factor returns (decimal), month-start index. Sample from
  Jul 1963 (FF5 start); TSMOM only from 1985 (9-factor timing before
  that). Sentinel guard: |return| > 1.0 masked out.
- **Macro** (self-loaded): `data/brodt_macro.parquet` — `initial_claims`,
  `cpi_yoy`. Both builders registered in `data/ensure_cache.py`.
- **Daily panel** (self-built): factor return streams compounded to
  tradable indices (`cumprod × 100`), reindexed to business days with
  forward-fill through the last factor month + MonthEnd(1).
- **Causality:** conditional expected returns use data STRICTLY before
  the signal month (no lookahead); 1-month implementation lag: weights
  for month *t* are decided from regime(t−1).

## 4. Signal computation (per month T)

**Regime classification** (`classify_regimes`):
- `growth_up(T) = (initial_claims.diff(3) < 0)` — 3-month change in
  Initial Claims; falling claims = rising growth.
- `infl_up(T) = (cpi_yoy.diff(3) > 0)`.
- Quadrants: (up, down) = Goldilocks; (up, up) = Overheating;
  (down, up) = Stagflation; (down, down) = Deflation.
- Regimes are month-start-indexed; NaN where macro history is
  insufficient.

**Conditional expected return** (`_conditional_er`, end_period =
signal month):
- Expanding-window mean factor return over prior months sharing the
  current regime, using data strictly before `end_period`.
- **Min 6 in-regime months** (`MIN_REGIME_MONTHS`); fewer → return all
  zeros → equal-weight fallback over factors with any data through the
  signal month.

**Weight generation** (`generate_signals`, `lag = 1`):
- For month index i (date t): signal month = index[i−1].
- If regime(signal month) is NaN → zero row (skip).
- `er` = conditional ER for regime(signal month), data strictly before
  the signal month.
- If all `er` == 0: equal-weight over factors with data.
- Else: `_weights_top3` (`er.nlargest(3)` → 1/3 each; ties → first in
  factor-column order), `_weights_proportional` (positive part
  renormalized; all-nonpositive → equal-weight over available), or
  `_weights_long_short` (top-3 +1/3, bottom-3 −1/3).
- **First 60 months carry zero weight** (paper's warmup); the equity
  curve starts at the first nonzero-weight month.

**Decision-date labeling (Oct 12 2026 audit fix):** monthly weights are
re-labeled to the decision date — the last calendar day of month t−1 —
so the runner's `B.shift(1)` earns month t's factor return with month
t's weight. Previously the month-start labels made the runner one month
stale.

## 5. Portfolio construction (per month T)

- As §4 per `portfolio_type`. Weights always sum to 1.0 (long-only
  modes); long-short mode is ±1/3 legs (gross 2.0 — the paper's
  construction).
- Daily execution: decision-date weights forward-filled onto the daily
  factor-index panel; `fillna(0.0)` for leading gaps.
- **Costs:** `res.fee = 0.0015` applied to |dW| — equals the paper's
  30bps-one-way on turnover = Σ|dW|/2 exactly. The paper skips the
  initial-entry turnover; we charge it (one month, negligible). Fee
  twins (2026-11-20): the 0.0015 fee is charged on the `<mode>_net`
  twins only; the plain modes declare `res.fee = 0` and are GROSS of
  costs. Canonical runner numbers below are the plain (gross) modes;
  net numbers come from the `_net` twins (and from `main()`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3/bottom-3 ties | `nlargest/nsmallest` → first in factor-column order |
| Fewer than 6 in-regime months | Zeros → equal-weight fallback (not the weight fn) |
| All conditional ER ≤ 0 (proportional) | Equal-weight over available factors |
| NaN regime at signal month | Zero row (skip) |
| Pre-1985 TSMOM | Excluded from the available set (NaN-aware) |

## 7. Gates/filters

The 6-in-regime-month minimum and the EW fallback are the only gates.
No vol targeting, no factor exclusion beyond data availability.

## 8. Warmup, validity, and start of track record

- **Warmup:** 60 months zeroed (paper's expanding-window warmup) +
  regime/macro history for the 3m changes. `compute_valid_start_date`
  = first nonzero-weight month → **1968-07-01**.
- **Panel contract (Oct 18, 2026) — CODE FOLLOW-UP PENDING:** functionally
  **self-loading** — `run(S)` ignores the runner's panel and always
  builds the strategy's own daily factor panel (Oct 12 2026 audit fix:
  the old `S_clean` path raised `KeyError` on factor column names,
  silently omitting all three modes from library runs). The runner's
  default trim is a no-op on this strategy (it trims a panel the
  strategy never reads). Recommended: declare `SELF_LOADING = True`
  explicitly; the attribute is currently absent. Runner/strategy change
  → branch + PR + Maulin's merge per §7.1. DO NOT modify code in this
  task.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Weights for month *t* decided from regime
  (t−1) (1-month implementation lag), labeled to the decision date
  (end of month t−1).
- **Signal → execution:** the relabeled decision-date weights are
  forward-filled onto the daily panel; the runner's `B.shift(1)` aligns
  them to earn the correct month's factor returns (Oct 12 fix).

## 10. Worked example (`brodt_top3_ew`)

Signal month = March 2009: claims.diff(3) < 0 (claims falling →
growth_up), cpi_yoy.diff(3) < 0 (infl_up False) → Goldilocks.
Conditional ER (expanding means in past Goldilocks months, data strictly
before March 2009): Mkt-RF +1.6%/mo, BAB +1.4%, Mom +0.9%, … → top-3 =
Mkt-RF, BAB, Mom at 1/3 each for April 2009 (labeled to 2009-03-31;
runner shift earns April's factor returns).

## 11. Reference results (for validation, not for fitting)

Nov 20, 2026 full-library run (attempt 34; `data/final_summary_report.csv`, File =
`strategy_brodt_regime.py`; 1968-07-01 → 2026-08-31; **GROSS** of the
30bps one-way cost — the plain modes; the `<mode>_net` twins charge it):

- `brodt_top3_ew`: **9.28% CAGR / 1.23 Sharpe / −16.22% MaxDD**
- `brodt_proportional`: **7.57% CAGR / 1.31 Sharpe / −10.29% MaxDD**
- `brodt_longshort`: **5.94% CAGR / 0.60 Sharpe / −22.02% MaxDD**

Pre-#218 figures (9.41/1.24/−15.00; 7.74/1.32/−10.10; 6.61/0.67/−29.14)
are superseded — PR #218 mapped calendar month-end labels to last
trading days (attempt-34 comparison, Nov 21, 2026).

Net-of-cost from `main()` (charges the fee — now also the `<mode>_net`
runner rows): 8.29% / 1.10 / −17.0%; 6.83% / 1.18 / −10.4%;
3.90% / 0.39 / −27.2%. The paper's net figures
(6.9/0.99/−13.0; 5.8/1.09/−10.3; 2.3/0.24/−30.8) are the validation
target — Sharpe ranking and magnitudes match; the claims leg runs
slightly hotter than the paper's ISM leg.

## 12. Known deviations from the paper

1. **Growth leg substitution:** the repo's `run.py` classifies growth
   with ISM Manufacturing PMI > 50, but FRED retired the NAPM series
   (now 404s). We use the claims-based variant the repo README's
   methodology section describes (growth_up = 3m change in Initial
   Claims < 0). Labeled substitution, not the exact headline input.
2. **EW fallback:** restricted to factors with data (paper spreads 1/10
   over all columns incl. pre-1985 NaN TSMOM — the engine zero-fills
   those anyway; warmup months are excluded by min_history).
3. **Costs:** framework fee 0.0015 on |dW| = paper's 30bps-one-way on
   turnover = Σ|dW|/2 exactly; we charge the initial-entry turnover
   (one month, negligible). Fee twins (2026-11-20): plain modes declare
   0 (gross); `<mode>_net` twins declare 0.0015 — see §5.
4. **Long-short leg:** kept as a documented negative (paper Sharpe 0.24,
   ours 0.39 net / 0.60 gross, attempt 34) — shorting low-conditional-ER factors systematically
   fades regime mean-reversion.

## 13. Pseudocode

```
INPUT: monthly factor returns (1963+); monthly initial_claims, cpi_yoy
regime(T): growth_up = claims.diff(3)<0; infl_up = cpi_yoy.diff(3)>0
           -> Goldilocks/Overheating/Stagflation/Deflation
for each month t (index i):
    s = t - 1 month                        # 1-month implementation lag
    if regime(s) is NaN: w[t] = 0; continue
    er = mean factor return over months < s with regime == regime(s)
         (expanding window; require >= 6 in-regime months else zeros)
    if all er == 0: w[t] = 1/N over factors with data
    else: w[t] = top3_ew(er) | proportional(er) | long_short(er)
w[:60 months] = 0                          # paper warmup
relabel w.index to end of month t-1 (decision date)
build daily factor-index panel; ffill w to daily; fee = 0.0015 on |dW| (_net modes; 0 on plain modes)
runner B.shift(1) earns month t's factor return with month t's weight
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none material — the decision-date relabeling (Oct 12 fix) is verified
against `run_daily_direct`; the GROSS-vs-net distinction for the
reference table is stated explicitly in §5/§11.
