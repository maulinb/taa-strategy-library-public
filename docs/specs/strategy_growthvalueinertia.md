# strategy_growthvalueinertia — Growth-Value Inertia (Salotra & Pinsky, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_growthvalueinertia.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_growthvalueinertia.py`
(not committed to main — the sandbox file lives only in the Nov 19
sweep worktree; the promotion moved it to root directly).

## 1. Source

- **Source:** Gourav Salotra & Eugene Pinsky, "Inertia or
  Reversal? Cost-Aware Optimization of Growth-Value Rotation
  with Exchange-Traded Funds", *Risks* 14(11), 262 (2026),
  published Nov 11, 2026 (received Oct 3, revised Nov 1,
  accepted Nov 9, 2026). Open access (MDPI).
  https://www.mdpi.com/2227-9091/14/11/262
  DOI: 10.3390/risks14110262.
  PDF: `docs/literature/salotra_pinsky_2026_growth_value_inertia.pdf`
  (38 pp., pdfinfo-verified title/authors, created Nov 11, 2026).
  Replication package: public repository snapshot at commit
  `991241587dbfd5b7ca0f0d04c40d8d3026533a6a` (paper §3.1).
- **Replication status:** VALIDATED. The rule as implemented
  reproduces the two headline published figures (Russell 1000:
  12.47% CAGR / 0.62 Sharpe; Russell 2000: 11.74% / 0.51)
  within 0.02pp / 0.01 on the paper's own window, and every
  other triplet within 0.25pp CAGR / 0.01 Sharpe (§9).
- **Not a duplicate:** root `strategy_sector_salotra.py` is the
  SAME authors' RL commodity-sector-rotation paper (Risks
  14(11), 188) — a different paper, different rule, different
  universe, untouched. Do not confuse the two Salotra papers.
- **Promotion:** 2026-11-19, at Maulin's direction ("Holm
  disclosure was the other to promote" — the two are pead +
  Salotra). Promotion changes are plumbing only (§8) — no rule,
  threshold, universe, or cost changes.

## 2. Modes

| Mode | Triplet | Direction | Meaning |
|---|---|---|---|
| `r1000_inertia` | Russell 1000 (IWF/IWD) | +1 inertia | **Headline mode.** Hold last month's winning style. |
| `r2000_inertia` | Russell 2000 (IWO/IWN) | +1 inertia | **Headline mode.** Hold last month's winning style. |
| `r1000_reversal` | Russell 1000 (IWF/IWD) | −1 reversal | Diagnostic: hold last month's *losing* style. |
| `r2000_reversal` | Russell 2000 (IWO/IWN) | −1 reversal | Diagnostic: hold last month's *losing* style. |
| `sp500_inertia` | S&P 500 (IVW/IVE) | +1 inertia | Hold last month's winning style. |
| `sp600_inertia` | S&P SmallCap 600 (IJT/IJS) | +1 inertia | Hold last month's winning style. |
| `midcap_inertia` | Russell Midcap (IWP/IWS) | +1 inertia | Rotation-only (benchmark IWR absent from panel). |

Registry: `MODE_REGISTRY` in `strategy_growthvalueinertia.py`
(also `MODES = {"GrowthValueInertiaAlgo": [...]}` for the
runner's planner). Modes are never collapsed — each mode is
its own row everywhere (7 modes, 7 paper-map rows).

### Per-mode parameters — `r1000_inertia`

| Parameter | Value |
|---|---|
| triplet | `r1000` — growth `IWF`, value `IWD`, benchmark `IWB` |
| direction | +1 (inertia: hold the winning style) |
| signal | month-end spread x_k = R_Value − R_Growth over the completed month (§5) |
| holding | 100% value if x_k > 0, 100% growth if x_k < 0; x_k = 0 retains the preceding target |
| execution | next trading day's close (paper principal: next open — D1) |
| costs | 2 bps one-way on both legs via the paper's Eq. (4) ledger (§5 step 6) |
| first decision month | Oct 2001 (first completed month) |
| first held month | Nov 2001 |
| initial holding | 50/50 growth/value at the Sep 28, 2001 close |

### Per-mode parameters — `r2000_inertia`

Identical to `r1000_inertia` except:

| Parameter | Value |
|---|---|
| triplet | `r2000` — growth `IWO`, value `IWN`, benchmark `IWM` |

### Per-mode parameters — `r1000_reversal`

Identical to `r1000_inertia` except:

| Parameter | Value |
|---|---|
| direction | −1 (reversal: hold the *losing* style) |

### Per-mode parameters — `r2000_reversal`

Identical to `r2000_inertia` except:

| Parameter | Value |
|---|---|
| direction | −1 (reversal: hold the *losing* style) |

### Per-mode parameters — `sp500_inertia`

Identical to `r1000_inertia` except:

| Parameter | Value |
|---|---|
| triplet | `sp500` — growth `IVW`, value `IVE`, benchmark `IVV` |

### Per-mode parameters — `sp600_inertia`

Identical to `r1000_inertia` except:

| Parameter | Value |
|---|---|
| triplet | `sp600` — growth `IJT`, value `IJS`, benchmark `IJR` |

### Per-mode parameters — `midcap_inertia`

Identical to `r1000_inertia` except:

| Parameter | Value |
|---|---|
| triplet | `midcap` — growth `IWP`, value `IWS`, benchmark None (rotation-only; `IWR` absent from the panel, D3) |

Shared rule parameters (all modes): COST_BP = 0.0002 (2 bps
one-way; paper also tests 0/1/5/10 — not built); START =
2001-09-28; FIRST_DECISION = 2001-10-31; PAPER_END =
2026-09-30; PERIODS = 12.

## 3. Universe and ticker roles

- Per-mode `tickers` (role → ticker) in `MODE_REGISTRY`, per
  the ticker-role convention: `{"growth": ..., "value": ...,
  "benchmark": ...}` (`midcap_inertia` has no `benchmark` key).
- Triplet legs (paper Table 1, verified against the saved PDF):
  IWF/IWD (R1000), IWO/IWN (R2000), IWP/IWS (Midcap),
  EFG/EFV (EAFE — not built), IVW/IVE (S&P 500),
  IJT/IJS (S&P 600). All buildable legs are present in the repo
  panel from 2000–2001.
- NOT built: S&P MidCap 400 growth/value (IJK/IJJ absent) and
  MSCI EAFE growth (EFG absent). Russell Midcap is
  rotation-only (benchmark IWR absent). No proxies are invented
  for missing legs.
- No cash leg: the rule is always 100% in one equity style.

## 4. Data

- `data/taa_prices.csv` — daily adjusted closes
  (1980–2026-11-19 in the attempt-34 vintage, 13,471 rows;
  paper-window validation on the 2026-11-10 vintage, 13,462 rows).
  Only the triplet legs plus `BIL` are read (`_load_daily`).
- `data/french_ff5_monthly.parquet` — Fama/French 5 factors
  monthly; only `RF` is used, for the paper-style Sharpe
  (§6): daily T-bill = BIL daily returns where available,
  else French monthly RF/21.
- The strategy self-loads both files by raw path
  (`_load_daily`, `_tbill_daily`); it does NOT use
  `ensure_cache` (the panel is the repo's shared price file,
  not a per-strategy cache). `DATA_SOURCES` declares
  `parquet: ["french_ff5_monthly.parquet"]`,
  `csv: ["taa_prices.csv"]`, all else empty.
- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; data self-loads as above.

## 5. Signal pipeline (monthly, month-end labels)

Notation: `g` = growth leg, `v` = value leg; decision
month-end `t`; execution day `d` = first trading day after `t`.

1. **Load.** Daily adjusted closes for the triplet legs
   (`_load_daily`), from `START` (2001-09-28). Daily returns
   `rets = px.pct_change(fill_method=None)`.
2. **Monthly spread.** Month-end closes `me =
   px.resample("ME").last()`; monthly returns `mret =
   me.pct_change(fill_method=None)`; spread `x_k = mret[v] −
   mret[g]` (R_Value − R_Growth, compounded daily total
   returns of the completed month).
3. **Decision.** At each decision month-end `t` (first: Oct
   2001): if `x_k != 0`, the new target is value (weight 1.0)
   when `direction * sign(x_k) > 0`, else growth (weight 0.0);
   a zero spread retains the preceding target.
4. **Execution (D1).** The trade executes at the NEXT trading
   day's close (paper principal: next open — the repo panel is
   closes-only). The old portfolio earns the execution day's
   return at the pre-trade (drifted) weight before any
   reallocation.
5. **Drift.** Within each day, the value weight drifts by the
   day's leg returns: `w *= (1+rv) / (w*(1+rv) + (1−w)*(1+rg))`.
6. **Costs (paper Eq. 4).** On a rebalance day the retained
   wealth fraction `q` solves `q = 1 − c·(|q·w_target − u| +
   |q·(1−w_target) − (1−u)|)` by fixed-point iteration
   (`_solve_q`, 100 iterations, tol 1e-15), where `u` is the
   drifted pre-trade value weight and `c` = 2 bps. A full
   switch retains `(1−c)/(1+c)`; no switch retains 1.0.
   Net daily return = `(1 + port_return) * q − 1`.
7. **Outputs.** Daily equity = cumprod of net daily returns
   (from the Sep 28, 2001 close at the 50/50 initial mix);
   monthly returns = month-end equity pct_change. Switches
   counted when the target changes (136/302 decisions for
   R1000/R2000 = 5.4/yr, matching the paper's Table 7
   half-turnover of 5.4/yr).

## 6. Accounting

- **Standalone validation** (`run_validation`): paper window
  Oct 2001 → Sep 30, 2026 (equity from the Sep 28, 2001
  close). CAGR from the daily equity span (365.25/days);
  paper-style Sharpe = daily excess returns vs the T-bill
  (BIL / French RF/21) × √252; monthly Sharpe vs zero and
  monthly MaxDD reported alongside.
- **Runner accounting (synthetic encoding):** the library
  runner recomputes returns from B/X with no per-month cost
  term, so `run()` returns a synthetic single-column B/X —
  B = 1.0 on `"GROWTHVALUEINERTIA"`, X = 1 + `r_net` (the
  mode's own NET monthly returns, costs included), indexed by
  holding month, **plus a leading flat row** at the month
  before the first holding month (X = 1.0) so the runner's
  `B.shift(1)` reproduces the standalone net equity exactly
  (sadekdivmom / momentum2 precedent). The B/X rebuild equals
  `res.returns` exactly on the common index (max abs diff
  0.0, verified in the promotion trial for all 7 modes).
  The real per-leg month-end weights are `res.real_weights`
  (growth/value columns). The dashboard allocation chart and
  turnover/tax stats derived from constant synthetic B are
  not meaningful for this strategy — disclosed here, as for
  the other synthetically-encoded library books.
- **Sharpe conventions differ by surface, by design:** the
  paper-window validation uses the paper-style daily Sharpe
  vs T-bill (§9 table, first Sharpe column); the standalone
  `_stats` monthly Sharpe is mean/std vs zero; the runner
  rows use the library-wide CAGR/Vol convention
  (`taa_common.metrics`, proposal #34). Do not compare
  Sharpes across conventions without saying which one.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; data self-loads via §4.
- The strategy's own contract is **compute-then-trim on the
  full history**: the daily simulation runs from Sep 28, 2001
  (the first decision needs the Oct 2001 completed month);
  monthly returns start Nov 2001 (Oct 2001 is earned at the
  50/50 initial mix and is the first monthly return). No
  weights are emitted before the first decision; no
  zero-filled returns — the returns series simply starts at
  its first valid month (Oct 2001).

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Root location + path fix.** The sandbox computed
   `_ROOT` as the parent of `research/sandbox/`; at root that
   formula points OUT of the repo (`_ROOT = _HERE` now).
   Without this fix the promoted file would not find
   `data/taa_prices.csv` at all.
2. **Runner interface (the blocking fix).** The sandbox
   `run()` raised `NotImplementedError` if the runner passed a
   panel (it always does: `algo.run(sub)`), and passed raw
   month-end PRICES as AlgoResult X (the runner rebuilds
   `(B.shift(1) * (X − 1))`, so raw ~$100–400 prices would
   read as ~10000% monthly returns). Root `run()` accepts and
   ignores the panel (SELF_LOADING) and returns the synthetic
   single-column NET B/X of §6, with `res.returns` the true
   net monthly series and `res.real_weights` the real
   month-end growth/value weights. (The sandbox's standalone
   validation never exercised this path — its smoke test read
   only `res.returns`/`res.stats`.)
3. **Registry hygiene.** `MODES =
   {"GrowthValueInertiaAlgo": [...]}` declared (silences the
   runner's "no MODES declaration" warning); `DATA_SOURCES`
   declared (§4); `SELF_LOADING = True` on the class (was
   already set in the sandbox).
4. **Docstring.** "Six modes" → "Seven modes" (the sandbox
   text miscounted its own 7-entry registry — reconciled
   against `MODE_REGISTRY`, 7 modes); WHERE TO FIND RESULTS
   updated from the sandbox's "no row / save on promotion"
   placeholders to the promoted locations; RUNNER ENCODING
   paragraph added to SOURCE; `sandbox_strategy_sadekdivmom`
   reference corrected to the root filename.
5. Nothing else: spread definition, execution timing, cost
   ledger, tickers, windows, and validation are the sandbox
   logic verbatim — the root standalone prints the sandbox's
   validation table exactly (§9).

## 9. Validation

Paper window (Oct 2001 → Sep 30, 2026, 2 bps,
`python3 strategy_growthvalueinertia.py` — identical output
from the sandbox and root builds; data vintage 2026-11-10):

| Mode | CAGR | Sharpe (paper-style) | Published CAGR / Sharpe | $100 → | Benchmark CAGR / Sharpe (published) |
|---|---|---|---|---|---|
| r1000_inertia | 12.45% | 0.62 | 12.47% / 0.62 | $1,882 vs $1,875 | IWB 10.32% / 0.53 (10.39% / 0.53) |
| r2000_inertia | 11.73% | 0.52 | 11.74% / 0.51 | $1,601 | IWM 9.48% / 0.43 (9.56% / 0.43) |
| r1000_reversal | 7.36% | 0.37 | — (diagnostic) | $590 | IWB 10.32% / 0.53 |
| r2000_reversal | 6.43% | 0.31 | — (diagnostic) | $474 | IWM 9.48% / 0.43 |
| sp500_inertia | 11.53% | 0.59 | 11.34% / 0.58 | $1,533 | IVV 10.30% / 0.53 (10.37% / 0.53) |
| sp600_inertia | 11.11% | 0.50 | 11.20% / 0.50 | $1,393 | IJR 10.33% / 0.47 (10.42% / 0.47) |
| midcap_inertia | 11.62% | 0.56 | 11.38% / 0.55 | $1,563 | — (no benchmark in panel) |

- Every triplet within 0.25pp CAGR and 0.01 Sharpe of
  published. Headline CAGRs within 0.02pp, headline Sharpes
  within 0.01, benchmark Sharpes exact.
- Switches: 136/302 decisions (R1000/R2000), 140 (S&P 500),
  144 (S&P 600), 150 (Midcap) = 5.4/yr, matching the paper's
  Table 7 half-turnover (5.4/yr). Terminal-wealth ratio
  (R2000 inertia vs IWM) 1.66 vs 1.63 published.
- Full window → Nov 19, 2026 (daily, paper-style Sharpe;
  re-run Nov 2026 on the attempt-34 vintage — paper-window
  figures above reproduced exactly):
  R1000 11.91% / 0.60, R2000 11.51% / 0.51, R1000 reversal
  7.20% / 0.37, R2000 reversal 6.10% / 0.30, S&P 500 11.02% /
  0.56, S&P 600 10.96% / 0.49, Midcap 11.12% / 0.54.
- **Full-history runner rows** (attempt 34, full-library run
  Nov 20, 2026, data through 2026-11-19; all 7 modes OK, 0 omitted;
  net of costs; span 2001-09-30 → 2026-11-30 monthly
  labels; promotion-trial figures were R1000 12.07% /
  R2000 11.72% on the Nov 10 vintage — the −0.17/−0.22pp
  move is the Nov 13→19 selloff, systematic vintage drift,
  not code): r1000_inertia CAGR
  11.90% / Sharpe (CAGR/Vol) 0.77 / MaxDD −47.54% / Vol
  15.39%; r2000_inertia 11.50% / 0.58 / −49.02% / 19.83%;
  r1000_reversal 7.19% / 0.45 / −55.86% / 16.07%;
  r2000_reversal 6.09% / 0.30 / −58.13% / 20.49%;
  sp500_inertia 11.01% / 0.72 / −48.35% / 15.32%;
  sp600_inertia 10.95% / 0.57 / −53.09% / 19.32%;
  midcap_inertia 11.11% / 0.64 / −52.30% / 17.34%.
  Runner CAGR and MaxDD match the standalone Algo-path
  monthly figures to ≤0.01pp on every mode (the runner's
  Sharpe is the library-wide CAGR/Vol convention — NOT the
  standalone mean/std monthly Sharpe — see §6). Trial note:
  the first FILE_FILTER attempt hung in the freshness
  top-up (236 stale tickers, Yahoo retries under
  `TAA_OFFLINE=1`); `--skip-preflight` is the documented
  escape hatch for a frozen-vintage trial, and the
  top-up is the full run's job, not the promotion trial's.
- **B/X rebuild check:** max abs diff 0.0 between the
  runner-formula rebuild `(B.shift(1) * (X − 1))` and
  `res.returns` on the common index, all 7 modes;
  `run(panel)` accepted (panel ignored).

### Statistical qualifications — the Holm disclosure (mandatory)

The paper itself concedes (authors' own §7 qualifications,
carried verbatim in the docstring, this spec, and the
paper-map rows — promote as a validated replication, NEVER
as a significant-alpha strategy):

- Family-level stationary-bootstrap SPA p = 0.055 (R1000)
  and 0.022 (R2000) at 2 bps; **NEITHER survives Holm
  adjustment across the seven triplets at 5%**;
  Benjamini-Hochberg q = 0.191 / 0.151 (no discovery at
  10% FDR). Pooled test of the six US overlays p = 0.027.
- **NO monthly strategy has a significant six-factor
  intercept** (R1000: +1.37%/yr, t insignificant).
- The authors: "economically interesting, statistically
  qualified evidence"; IRs of 0.36–0.38 imply ~27–31 years
  of returns are needed for a conventional t of two;
  "decades of data are needed to confirm it." The fixed
  monthly comparator "benefits from retrospective attention
  to a successful rule." The expanding-window plug-in /
  screened selectors do NOT beat fixed monthly inertia.

## 10. Drawdown anatomy (observed, r1000_inertia, paper window, daily equity)

- **Worst:** peak 2007-10-31 → trough 2008-11-20, −50.87%,
  recovered 2011-07-07. GFC: the rule is always 100% in one
  equity style, so it rode the full crisis; the style choice
  moderated the fall only slightly vs the −51.04% monthly
  MaxDD of the IWB benchmark itself. The long recovery (2.7
  years) is the equity market's, not a rule failure.
- **Second:** peak 2020-02-19 → trough 2020-03-23, −31.55%,
  recovered 2020-06-08. COVID cliff; the monthly signal
  cannot react within the month, and the March decision came
  after the damage. Recovery followed the V-shaped rebound.
- **Third:** peak 2022-01-12 → trough 2022-06-17, −21.27%,
  recovered 2023-06-30. 2022 rate shock: growth fell harder
  than value, so the rule's value tilt cushioned it somewhat,
  but a grinding 6-month drawdown still accumulated; recovery
  took a year.
- Common thread: the rule is always 100% in one equity
  style, so its worst drawdowns track the equity market's own
  crashes (2008–09, 2020, 2022) with only the style choice
  moderating them. There is no cash leg and no filter.
  No published MaxDD comparator — the paper does not headline
  one in the extractable text; do not claim a MaxDD match.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe,
rebalance cadence, execution timing, or data sources MUST
update, in the same change: this spec (§§2–9), the file's
7-section docstring, and the paper-map rows'
`results_comparison` if the validation story changes. Stale
docs are worse than no docs — mark "needs review" rather
than leaving wrong numbers. The fragile parts: (a) the
next-close execution (D1) — if the repo ever gains opening
prices for these ETFs, switch to next-open and re-validate;
(b) the Table 1 tickers — verified against the saved PDF
Table 1 (Nov 19, 2026); (c) the statistical qualifications
in §9 are part of the result — never promote this as a
significant-alpha strategy; the paper itself says no market
survives multiple-testing adjustment and no six-factor
intercept is significant.
