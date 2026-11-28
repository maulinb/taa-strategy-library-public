# Implementation Spec — Arnott Factor Momentum (Arnott et al., RFS 2023)

**File:** `strategy_arnottfactormom.py` (class `ArnottFactorMom`)
**Source:** Robert D. Arnott, Mark Clements, Vitali Kalesnik &
Juhani T. Linnainmaa, "Factor Momentum", Review of Financial
Studies 36(8), 2023, pp. 3034–3070. DOI 10.1093/rfs/hhad006.
(Author-list note: the published RFS version lists Arnott,
Kalesnik, Linnainmaa & Ramadorai; the 2019 working paper lists
Arnott, Clements, Kalesnik & Linnainmaa. The rule and numbers
below are the working-paper / RFS rule as summarised in
§Source; the RFS full text is paywalled and was NOT re-read from
the publisher in this environment.)
**Replication status:** LABELED RECONSTRUCTION of the 5-factor
version. The paper's 51-factor headline (top/flop 8 of 51 anomaly
long-shorts, +10.5%/yr) is NOT built: its 51-factor universe is
not in any cached repo panel, and reconstructing 51 anomaly series
is out of scope. The 5-factor version uses only the cached French
monthly factor panel, so it is exactly buildable.
**Spec scope:** all three modes. Parameters live in
`ARNOTTFACTORMOM_MODE_REGISTRY` (`MODE_REGISTRY` alias);
`from_registry` reads it; `ArnottFactorMom.run()` reads the mode
config, never literals.
**Literature:** no full paper PDF in `docs/literature/` — the RFS
full text is paywalled; the build was validated against the
secondary summary at https://www.intalcon.com/magazine/
momentum-on-the-meta-level (verified 2026-11-07 against the
working paper's p. 40) and the RePEc abstract at
https://ideas.repec.org/a/oup/rfinst/v36y2023i8p3034-3070..html
(recorded gap: no publisher PDF re-read).

## 1. Modes

| Mode | Formation | Holding | Legs | Role |
|---|---|---|---|---|
| `ff5_cs_1m` | prior 1-month return | 1 month | CS top 1 long / bottom 1 short | **Headline** — the paper rule on the 5-factor universe |
| `ff5_ts_1m` | prior 1-month return | 1 month | TS sign: long every positive, short every negative | Paper-adjacent diagnostic (RFS abstract: CS momentum is distinct from TS momentum) |
| `ff5_cs_12m` | trailing 12-month compounded return | 1 month | CS top 1 long / bottom 1 short | Diagnostic testing the paper's 1-month-strongest claim |

All modes: monthly rebalance; month-end signal at month-end `t`
on data through `t`; position held during month `t+1`; gross of
transaction costs and short-borrow costs (paper convention).

Per-mode parameter table (every parameter lives in the registry
entry; the code reads `self.config`):

| Parameter | `ff5_cs_1m` | `ff5_ts_1m` | `ff5_cs_12m` |
|---|---|---|---|
| `formation` | `"1m"` | `"1m"` | `"12m"` |
| `holding_months` | 1 | 1 | 1 |
| `legs` | `"cs_top1_bottom1"` | `"ts_sign"` | `"cs_top1_bottom1"` |
| Long leg | top 1 by formation return, weight +1.0 | every factor with formation return > 0, weight +1/n_long | top 1 by formation return, weight +1.0 |
| Short leg | bottom 1 by formation return, weight −1.0 | every factor with formation return < 0, weight −1/n_short | bottom 1 by formation return, weight −1.0 |
| Empty-leg rule | n/a (CS always has a top and a bottom) | if either leg is empty, hold NO position that month (all-zero weights, 0% excess return — cash at RF); 29 of 757 months (25 all-positive, 4 all-negative) | n/a |
| Tie-break | factor order (registry `tickers` order): first wins for both legs | n/a (strict > 0 / < 0) | factor order, as `ff5_cs_1m` |
| Published target | ~8%/yr average return, 1963–2016 | none published for the 5-factor TS version | none published; paper finds 1-month formation strongest |

## 2. Universe and data (exact roles)

| Role | Factor series | Description |
|---|---|---|
| `market` | Mkt-RF | Market excess return |
| `size` | SMB | Small minus big |
| `value` | HML | High minus low (book-to-market) |
| `profitability` | RMW | Robust minus weak (operating profitability) |
| `investment` | CMA | Conservative minus aggressive (investment) |

- **Data:** `data/french_ff5_monthly.parquet` (758 months,
  1963-07 → 2026-08), loaded via
  `ensure_cache("french_ff5_monthly.parquet")` (registered cache,
  builder `data/pull_french_panels.py`). Values are percent/100
  → decimals. The panel must have no missing values; a missing
  value raises `ValueError` (refuses to build).
- **Self-loading:** `SELF_LOADING = True`. The runner's ETF price
  panel cannot contain French factor series, so `run()` loads the
  parquet itself and ignores any `price_df` passed in.
- **Roles:** the factor list and order come from the mode config's
  `"tickers"` dict (`run()` passes
  `list(self.config["tickers"].values())` to `_load_factors`);
  there is no module-level factor list. All five series are
  already zero-investment long-short returns, so there is no RF
  leg and no leverage.
- **No UMD/momentum factor** in the universe (the paper's
  51-factor version includes it; the 5-factor version does not).

## 3. Signal computation (per formation month-end `t`)

1. **Formation return** (`_formation_returns`):
   - `1m`: the factor return of month `t` itself.
   - `12m`: the COMPOUNDED trailing 12-month return,
     `prod(1 + r over months t−11..t) − 1`. If fewer than 12 months
     of history precede `t`, the formation return is NaN for all
     factors (warmup; no position).
2. **Weights** (`_weights_for_month`), decided at month-end `t`:
   - `cs_top1_bottom1`: `+1.0` on the highest formation return,
     `−1.0` on the lowest. Exact ties broken by factor order
     (registry `tickers` order); no exact tie occurs in the cached
     panel. If any formation return is NaN, all-zero weights.
   - `ts_sign`: `+1/n_long` on every factor with a positive
     formation return, `−1/n_short` on every factor with a
     negative one. If either leg is empty, all-zero weights
     (assumption A3 in the file docstring).
3. **No lookahead:** the formation month's return is fully known
   at the month-end formation. Factor returns are
   month-end-to-month-end, so there is no intra-month timing
   choice.
4. **Signal uses the RAW prior-month factor return** (not
   risk-adjusted, not z-scored). Ranking is cross-sectional
   across the five factors each month, never against a factor's
   own history.

## 4. Portfolio construction and the runner contract

- **B (weights):** one row per formation month-end, columns in
  registry `tickers` order. `B[t]` is decided at month-end `t`
  from data through `t` and earns the factor returns of month
  `t+1`. Rows before the first nonzero position are dropped
  (12m warmup).
- **X (price relatives):** `1 + factor return`, aligned to `B`'s
  index.
- **Direct return:** `port_ret = (B.shift(1) * (X − 1)).sum(axis=1)`,
  dropping rows where no position was held (the first row after
  the shift). Spread return = long-leg return minus short-leg
  return (per $1 long / $1 short — assumption A1). The
  half-spread convention (return on $2 gross capital) gives
  +3.79%/yr on the paper window, far from the published ~8%, so
  the long-minus-short convention is the paper's.
- **Runner-rebuild identity (verified in `run_validation`):**
  returns rebuilt from `.B`/`.X` as
  `(B.shift(1) * (X − 1)).sum(axis=1)` must match the direct
  spread exactly (max |diff| = 0.00e+00 on re-verification), and
  `AlgoResult` equity must match the direct equity curve
  (max |diff| = 0.00e+00). `run()` returns an
  `ArnottFactorMomResults` carrying `.B`, `.X`, `.port_ret`,
  `.equity` and `.algo_result`.
- **Costs:** none modeled — gross of transaction costs and
  short-borrow costs (paper convention, assumption A2). The top
  factor changes 72% of months and the bottom 74%, so a live
  version re-trades almost fully every month; costs would cut
  the realised premium materially.
- **No volatility scaling, no risk targeting** — the paper's
  construction. Equal weight within legs (trivially one factor
  per leg in the CS modes; equal-weighted legs in the TS mode).

## 5. Validation — ours vs published (re-verified Nov 11, 2026)

Re-run of the sandbox validation at promotion, cached panel
unchanged: figures identical to the sandbox build. Gross, 0 bps.
Sharpe (mean/vol) is arithmetic-mean based, rf = 0; library
Sharpe is CAGR/vol (`utils_plotting.compute_stats`).

### Headline `ff5_cs_1m` vs published ~8%/yr average return

| Window | n | Ann. mean | CAGR (lib) | Vol | Sharpe mean/vol (lib) | MaxDD | t-stat | Pos. months |
|---|---|---|---|---|---|---|---|---|
| Paper 1963-08 → 2016-12 | 641 | **+7.57%** vs ~8% (gap −0.43pp) | +6.14% (6.13%) | 17.91% | 0.42 (0.34) | −38.88% | 3.09 | 56.9% |
| Full 1963-08 → 2026-08 | 757 | +7.57% | +6.14% (6.14%) | 17.87% | 0.42 (0.34) | −38.88% | 3.37 | 57.5% |
| Post-paper 2017-01 → 2026-08 | 116 | +7.58% | +6.17% (6.42%) | 17.74% | 0.43 (0.36) | −26.29% | 1.33 | 60.3% |

(1+mean)^12−1 on the paper window = +7.84%/yr (gap −0.16pp).
Subperiods (sandbox-measured): 1963–1980 +11.23%/yr mean
(+10.32% CAGR); 1981–2000 +8.75%/yr; 2001–2016 +2.11%/yr
(+0.83% CAGR) — the premium nearly disappeared for 16 years,
then held post-paper.

### Diagnostic `ff5_ts_1m` (no published 5-factor TS number)

| Window | n | Ann. mean | CAGR (lib) | Vol | Sharpe mean/vol (lib) | MaxDD | t-stat | Pos. months |
|---|---|---|---|---|---|---|---|---|
| Paper 1963-08 → 2016-12 | 641 | +8.01% | +7.47% (7.50%) | 12.59% | 0.64 (0.60) | −27.91% | 4.65 | 56.2% |
| Full 1963-08 → 2026-08 | 757 | +7.66% | +7.14% (7.16%) | 12.29% | 0.62 (0.58) | −27.91% | 4.95 | 56.1% |
| Post-paper 2017-01 → 2026-08 | 116 | +5.71% | +5.30% (5.30%) | 10.46% | 0.55 (0.50) | −12.94% | 1.70 | 56.0% |

Empty-leg months (all five factors same sign): 0% on the paper
window; 29 of 757 months on the full window.

### Diagnostic `ff5_cs_12m` (no published 5-factor 12m number)

| Window | n | Ann. mean | CAGR (lib) | Vol | Sharpe mean/vol (lib) | MaxDD | t-stat | Pos. months |
|---|---|---|---|---|---|---|---|---|
| Paper 1963-08 → 2016-12 | 630 | +7.63% | +5.88% (5.86%) | 19.58% | 0.39 (0.30) | −57.16% | 2.82 | 57.9% |
| Full 1963-08 → 2026-08 | 746 | +8.52% | +6.88% (6.87%) | 19.24% | 0.44 (0.36) | −57.16% | 3.49 | 58.6% |
| Post-paper 2017-01 → 2026-08 | 116 | +13.32% | +12.50% (12.89%) | 17.25% | 0.77 (0.75) | −18.80% | 2.40 | 62.1% |

First held month 1964-07 (12-month warmup). Similar mean to the
1m mode on the paper window but worse risk (vol 19.6% vs 17.9%,
MaxDD −57.16% vs −38.88%) — consistent with the paper's finding
that 1-month formation is strongest.

### Verdict: PARTIALLY WORKS (headline mode)

The 1-month cross-sectional rule reproduces the published ~8%/yr
average return to within half a point on the exact paper window,
with a significant t-stat — the effect is real in these data. It
is only "partially" because (a) the 51-factor headline (10.5%/yr)
cannot be checked from cached data, (b) the CAGR (6.14%) sits
well below the average return (vol drag at 17.9% vol), (c) the
premium nearly disappeared in 2001–2016 (+2.11%/yr mean), and
(d) the strategy is gross of the heavy monthly turnover and
short-borrow costs a live version would pay. No gap was tuned
away: the −0.43pp mean gap is reported as-is and is plausibly
French-data vintage noise (assumption A6).

## 6. Drawdown anatomy (full window 1963-08 → 2026-08, observed)

### `ff5_cs_1m`

1. Feb 2000 → Sep 2000, **−38.88%**, recovery Nov 2008
   (~8y 9m). WHIPSAW / MOMENTUM CRASH at the tech-bubble turn.
   Mar 2000 alone −27.15%: long SMB (up +18.54% in Feb) and
   short RMW (down −18.93% in Feb); in March SMB fell −15.53%
   and RMW rose +11.62% — both legs reversed in the same month.
2. May 2014 → Oct 2016, **−38.26%**, recovery Jan 2021.
   GRINDING BEAR in the premium itself (2001–2016 mean only
   +2.11%/yr) — slow bleed, no single catastrophic month.
3. Sep 1974 → Jan 1975, **−28.72%**, recovery Oct 1980.
   Oct 1974 alone −19.01%: long CMA (−2.91%) vs short Mkt-RF
   (+16.10%) — the market-factor snap-back after the 1973–74
   crash punished the short leg.

### `ff5_ts_1m`

1. Feb 2000 → Sep 2000, −27.91%, recovery May 2003.
2. Sep 2011 → Nov 2016, −26.37%, recovery Apr 2021.
3. Sep 1974 → Nov 1974, −17.85%, recovery Feb 1976.

### `ff5_cs_12m`

1. Feb 2000 → Jan 2001, −57.16%, recovery Sep 2002.
2. Sep 1974 → Sep 1975, −44.88%, recovery Nov 1980.
3. Feb 2009 → Oct 2009, −38.71%, recovery Jan 2014.

## 7. Known discrepancies and gaps (do not hide)

- **51-factor headline not checked.** Published 10.5%/yr (51
  factors, top/flop 8) has no buildable universe in the cached
  panels. Only the 5-factor ~8%/yr target is validated.
- **−0.43pp mean gap** on the headline paper window (+7.57% vs
  ~8%/yr), plausibly French-data vintage noise (A6). Reported
  as-is; nothing was tuned to close it.
- **CAGR ≪ mean** (6.14% vs 7.57%) — vol drag at 17.9% vol; the
  paper's headline is an average return, not a CAGR.
- **Gross of costs** (A2): ~72–74% monthly leg turnover plus
  short borrow would cut the live premium materially.
- **Premium regime-dependent:** 2001–2016 mean +2.11%/yr; the
  strategy can bleed for years with no crash month.
- **RFS full text not re-read** (paywalled); rule and numbers
  rest on the working paper via the verified secondary summary.
- **Mkt-RF dominance:** the market factor is the top factor in
  272/757 months and the bottom in 209/757 — the spread is
  frequently a bet on/against the market factor itself.

## 8. Maintenance

Any change to logic / thresholds / universe / rebalance / data
MUST update the matching docstring sections in
`strategy_arnottfactormom.py` and this spec: any change to the
formation window, holding period, leg construction, or the spread
definition (A1) → PAPER-UNIQUE ITEMS + SOURCE validation targets
+ WHERE TO FIND RESULTS; any change to the cost convention (A2)
or the empty-leg rule (A3) → assumptions A2/A3 + SOURCE
validation targets; new validation run → WHERE TO FIND RESULTS
(replace the measured-numbers lines with the new run's figures,
do not delete the published targets). Stale docs are worse than
no docs; mark "needs review" over wrong. Data refresh
(`ensure_cache` rebuild) re-downloads the French panel and can
move measured figures slightly — re-run the smoke test
(`python3 strategy_arnottfactormom.py`) and update the
validation lines if they move.
