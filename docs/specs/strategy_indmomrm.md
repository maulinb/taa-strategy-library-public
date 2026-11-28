# strategy_indmomrm — Risk-Managed Industry Momentum (Grobys, Ruotsalainen & Äijö, 2018)

Builder-grade implementation spec. Source of truth for the code:
`strategy_indmomrm.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_indmomrm.py`.

## 1. Source

- **Paper:** Klaus Grobys, Joni Ruotsalainen & Janne Äijö (2018),
  "Risk-Managed Industry Momentum and Momentum Crashes",
  *Quantitative Finance* 18(10), 1715–1733. DOI
  10.1080/14697688.2017.1420211. Abstract on file:
  `docs/literature/grobys_risk_managed_industry_momentum_2018_abstract.html`
  (publisher PDF access-denied; SSRN delivery requires auth — no
  full PDF in the repo).
- **Replication status:** LABELED RECONSTRUCTION of the stated rule.
  The scaling formula `r*_t = (σ_target/σ̂_t)·r_t` with
  `σ_target = 12%` is taken from the paper's Barroso–Santa-Clara
  implementation as documented in the related working-paper draft.
- **Paper claims tested:** (a) risk-management benefits are robust
  across vol estimators; (b) NO Daniel–Moskowitz optionality for
  industry momentum (no time-varying beta, plain or managed);
  (c) crash mitigation — lower MaxDD / less negative skew.
  Verdict (§9): (a)+(b) VALIDATED, (c) PARTIAL.
- **Not a duplicate:** root `strategy_indmom.py` is Moskowitz &
  Grinblatt (1999) on sector ETFs — a different paper, untouched.
  `strategy_sector_mg99.py` is the French-panel Moskowitz &
  Grinblatt rule (top-3/bottom-3, 6-month overlapping holds, no
  risk management) — also a different rule.
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work set). The sandbox build already carried
  the recalibration fix of commit `7c88186` (Batch D2, §8 item 1);
  promotion changes were plumbing only (§8) — no rule, threshold,
  or universe changes.

## 2. Modes

| Mode | Kind | Formation | Vol window | Meaning |
|---|---|---|---|---|
| `indmom_plain_12_1` | `plain_12_1` | 12-1 | — | Plain industry momentum L/S quintile. The **control**: every validation claim is managed-vs-this. |
| `indmom_rm_12_1` | `rm_12_1_1m` | 12-1 | rolling 3 | Risk-managed 12-1, paper's headline estimator family. **Headline mode.** |
| `indmom_rm_12_1_3m` | `rm_12_1_3m` | 12-1 | rolling 6 | Risk-managed 12-1, longer vol window (robustness across estimators). Best Sharpe of the four. |
| `indmom_rm_12_7` | `rm_12_7_1m` | 12-7 | rolling 3 | Risk-managed Novy-Marx intermediate momentum. Best CAGR and best MaxDD of the four. |

Registry: `INDMOMRM_MODE_REGISTRY` in `strategy_indmomrm.py`,
aliased as `MODE_REGISTRY`. Modes are never collapsed — each mode
is its own row everywhere.

### Per-mode parameters — `indmom_plain_12_1`

| Parameter | Value |
|---|---|
| kind | `plain_12_1` |
| lookback_months (lb) | 11 |
| skip_months | 1 |
| vol scaling | none (multiplier ≡ 1.0) |
| tickers.universe | `french48` (French 48 VW panel, §3) |
| selection | formation return ≥ Q80 long, ≤ Q20 short (§5 step 4) |
| leg weights | longs +0.5 total, shorts −0.5 total, equal-weight within leg |
| min industries to form | 30 valid formation returns |
| first decision / first holding month | 1927-09-30 / 1927-10-31 |
| costs | 0 bp |
| cash | none (dollar-neutral book; net weight 0) |

### Per-mode parameters — `indmom_rm_12_1`

Identical to `indmom_plain_12_1` except:

| Parameter | Value |
|---|---|
| kind | `rm_12_1_1m` |
| vol window (nwin) | 3 monthly observations of the plain book |
| sigma_target | 0.12 (12% annualized) |
| scale | `clip(0.12 / σ̂, max 3.0)`, no lower clip; σ̂ = rolling std × √12 |
| scale timing | holding month t uses the scale computed through t−1 (§5 step 7); 1.0 while undefined |
| observed gross exposure range | 0.173 – 3.000 |

### Per-mode parameters — `indmom_rm_12_1_3m`

Identical to `indmom_rm_12_1` except:

| Parameter | Value |
|---|---|
| kind | `rm_12_1_3m` |
| vol window (nwin) | 6 monthly observations of the plain book |
| observed gross exposure range | 0.191 – 3.000 |

> **Naming note (do not "fix"):** the mode labels `1m` / `3m` are
> the paper's estimator names, inherited from the validated
> sandbox build. The window lengths the code actually uses are
> rolling **3** and **6** monthly observations of the plain
> portfolio's returns respectively (§5 step 6). The validated
> numbers in §9 are for exactly these windows.

### Per-mode parameters — `indmom_rm_12_7`

Identical to `indmom_rm_12_1` except:

| Parameter | Value |
|---|---|
| kind | `rm_12_7_1m` |
| lookback_months (lb) | 6 |
| skip_months | 6 (formation = months t−12..t−7, Novy-Marx intermediate) |
| vol window (nwin) | 3 monthly observations of the plain (12-7) book |
| observed gross exposure range | 0.153 – 3.000 |

## 3. Universe and ticker roles

- Universe = the **48 Kenneth French value-weighted industry
  portfolios** (columns of the daily panel, §4): Agric, Food,
  Soda, Beer, Smoke, Toys, Fun, Books, Hshld, Clths, Hlth, MedEq,
  Drugs, Chems, Rubbr, Txtls, BldMt, Cnstr, Steel, FabPr, Mach,
  ElcEq, Autos, Aero, Ships, Guns, Gold, Mines, Coal, Oil, Util,
  Telcm, PerSv, BusSv, Comps, Chips, LabEq, Paper, Boxes,
  Trans, Whlsl, Rtail, Meals, Banks, Insur, RlEst, Fin, Other
  (column names as in the cache file).
- Per-mode `tickers = {"universe": "french48"}` records the role
  (per-algorithm ticker-role convention): the universe is a data
  panel, not a ticker list. There is no cash ticker — the book is
  dollar-neutral and uninvested weight does not exist (net 0,
  gross = scale).
- Eligibility is data-driven (§5 step 3): an industry enters the
  sort once its compounded formation return is defined; the
  formation requires the full lb+skip monthly history with no
  NaN inside the rolling window (`rolling(...).apply(prod)`
  propagates NaN, and the sort row drops NaNs).

## 4. Data

- One strategy file: `data/french_48_industry_vw_daily.parquet` —
  daily % returns of the 48 VW industries. Current cache:
  1926-07-01 → 2026-08-31, 26,317 rows × 48 columns (includes
  Saturday rows from the pre-1952 NYSE calendar).
  Builder: `data/pull_french_industry_daily.py`, **already
  registered** in `data/ensure_cache.py` as
  `"french_48_industry_vw_daily.parquet": "pull_french_industry_daily.py"`
  — no new registration was needed for this promotion. The
  strategy calls `ensure_cache(...)` inside `_load_industries()`.
- Diagnostic-only file: `data/taa_prices.csv` (SPY column), also
  already registered (`"taa_prices.csv": "pull_taa_prices.py"`),
  loaded via `ensure_cache` inside `_optionality()` and used
  **only** by the `__main__` optionality check. SPY never enters
  the strategy's returns.
- Load (`_load_industries`): sentinel −99.99 → NaN; percent →
  decimal (÷100); duplicate index rows dropped (first kept),
  sorted; index normalized to `datetime64[ns]`; monthly returns
  compounded per §5 step 2.

## 5. Signal pipeline (monthly, month-end closes only)

Notation: `D` = daily decimal returns (48 industries); `mret` =
monthly returns (§step 2); decision month-end `dt`; holding month
`t` = the month after `dt`.

1. **Daily load.** As §4.
2. **Monthly returns.** `mret = month_end(1 + D, "prod") − 1`
   using `trading_calendar.month_end`: the `resample("ME").prod()`
   **values** labeled by the **last trading day present in each
   month** (§8 item 2). 1,202 monthly rows on the current cache.
3. **Formation momentum (RECALIBRATION-FIXED form).**
   `mom = mret.shift(skip).rolling(lb).apply(λx: Π(1+x) − 1)`
   with (lb, skip) per mode (§2). Formation ends at `dt − skip`
   and the book is held in `dt + 1`, so the skip is counted
   exactly once: 12-1 formation = `dt−11..dt−1` (one skipped
   month, `dt`); 12-7 formation = `dt−11..dt−6` (=
   holding−12..holding−7). A decision month is eligible once
   `dt ≥ mret.index[0] + (lb + skip + 2) months`; the first
   eligible decision is **1927-09-30** for every mode.
4. **Sort and legs.** At an eligible `dt`: drop NaN formation
   returns; if fewer than **30** industries remain, form no book
   that month (never triggered after warmup on current data —
   decision months are consecutive, 1,188 rows). Thresholds
   `hi = Q80(mom)`, `lo = Q20(mom)` (pandas quantile, inclusive):
   longs = `mom ≥ hi`, shorts = `mom ≤ lo`. Weights: longs
   `+0.5 / n_long` each, shorts `−0.5 / n_short` each — the
   plain decision book `W[dt]` (net 0, gross 1.0).
5. **Plain holding return.** `plain[t] = (mean(mret[t, longs]) −
   mean(mret[t, shorts])) / 2`, where longs/shorts are `dt`'s
   (t = the next index row after `dt`). First holding month:
   **1927-10-31**; 1,187 holding months on the current cache.
6. **Vol scale (managed modes).** On the plain series of the
   mode's own formation: `σ̂ = rolling(nwin).std(plain) × √12`
   (sample std; then `reindex(plain.index).ffill()` — an identity
   reindex kept verbatim from the validated build), with nwin = 3
   or 6 per §2. `scale = clip(0.12 / σ̂, upper=3.0)`; no lower
   clip. `scale[t]` uses plain returns through `t`.
7. **Managed return and decision weights.** Managed holding
   return: `ret[t] = scale[t−1] · plain[t]`, with the multiplier
   = 1.0 where `scale[t−1]` is undefined (warmup) — exactly the
   sandbox's `scale.shift(1).fillna(1.0) * plain`. Decision
   weights: `B[dt] = W[dt] · scale[dt]` (factor 1.0 where
   `scale[dt]` is undefined). `scale[dt]` is known at `dt`'s
   close (it uses plain returns through `dt`, i.e. through the
   holding month that ends at `dt`) — no lookahead. Plain mode:
   `B = W`, `ret = plain`.
8. **Outputs.** `B` = decision weights on the 1,188 eligible
   decision month-ends (the final row, 2026-08-31 on the current
   cache, earns outside the sample); `X = (1 + mret)` reindexed
   to B's index, NaN → 1.0; `returns` = the holding-month series
   of step 5/7; `equity = cumprod(1 + returns)`. **B is
   decision-date aligned (Convention A)** — no inner shift; the
   runner / §6 accounting applies the single `shift(1)`.

## 6. Accounting

- Monthly convention throughout: Sharpe = mean/std of monthly
  equity returns × √12 (sample std, as in the `__main__` block);
  CAGR from the equity span in years (days/365.25); MaxDD on the
  monthly equity curve.
- Runner accounting: `(B.shift(1) · (X − 1)).sum(axis=1)` on the
  monthly B/X reproduces `returns` on every holding month — the
  CI test asserts max abs diff < 1e-9 (measured ≤ 1.3e-16 for all
  four modes). No synthetic encoding is needed: the managed
  modes' scale is inside B itself (§5 step 7), and costs are 0 bp
  in every mode, so there is no per-period cost term to encode.
- Long/short note: B is dollar-neutral (net ≈ 0 every month,
  gross = 1.0 plain / scale ∈ [0.15, 3.0] managed). Runner-side
  FIFO tax stats clip negative weights to 0, so they describe
  the long leg only and are not meaningful for the book as a
  whole — disclosed here, as for the other L/S library books.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; data self-loads via `ensure_cache` (§4).
- The strategy's own contract is **compute-then-trim on the full
  monthly history**: formation and vol windows are computed on
  the complete 1926→ monthly frame, and only the outputs are
  sliced — B starts at the first eligible decision (1927-09-30),
  equity at the first holding month (1927-10-31). Trimming the
  panel before computing would destroy the warmup those windows
  consume. No weights are emitted before the first eligible
  decision (no zero-filling through warmup).

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Already in the sandbox (NOT a promotion change — verified
   present, do not revert):** the recalibration skip fix, commit
   `7c88186` (Batch D2). Formation was `shift(skip+1)` + next-month
   holding (skip counted twice); fixed to `shift(skip)`. Before →
   after (sandbox): rm_12_7 7.54%/0.54 → **9.14%/0.63**; rm_12_1
   8.66%/0.60 → **8.76%/0.62**; plain ~unchanged. The CI test
   asserts the fixed form in the source and the post-fix numbers.
2. **Month-end labels (the only promotion change that touches
   dates):** the sandbox compounded daily returns with
   `resample("ME").prod()` — monthly **values** labeled with
   **calendar** month-ends, 326 of 1,202 labels on non-trading
   days, violating AGENT_PROCEDURES §2.2. Root uses
   `trading_calendar.month_end(..., "prod")`: identical values,
   labels moved to the last trading day present. Isolated
   before/after prototype (run pre-promotion): monthly return
   values identical for all four modes (max abs diff 0.0), only
   the 326 labels moved; standalone CAGR/Sharpe/MaxDD/skew are
   therefore unchanged at printed precision (first/last labels
   1927-10-31 / 2026-08-31 are trading days in both builds).
   Unlike daily strategies there is no execution-day effect to
   recover here — B/X are monthly frames and the accounting
   shift is by row, not by date — the correction is label
   hygiene and §2.2 compliance, disclosed as such.
3. **Runner interface:** the sandbox `run()` returned a dict
   `{"equity", "returns"}` (not runner-consumable). Root returns
   `IndMomRmResults(B, X, equity, returns, weights)` with the
   real per-industry decision weights in B (§5 step 8, §6) —
   the same returns/equity values, plus the runner encoding.
   `weights` is B itself (no synthetic column anywhere).
4. **Optionality diagnostic correction (diagnostic only):**
   the sandbox compounded SPY daily `pct_change()` within each
   calendar month, which **drops** the return across in-month
   NaN holiday rows of the `taa_prices` master calendar (e.g.
   Feb-1993: +3.68% by that method vs the correct +1.07% close
   ratio). Root computes SPY monthly returns as close ratios on
   last-trading-day labels and aligns by calendar-month period
   (French vs SPY last trading days differ in 50 of 560
   label-overlapping months; 49 of the 403 regression months).
   Sandbox betas → root betas: plain
   −0.11/−0.05 → −0.11/−0.12; rm_12_7 +0.18/−0.05 → +0.11/−0.18.
   SPY never enters the strategy; the no-optionality verdict is
   unchanged under both methods.
5. **Registry hygiene:** `from_registry` copies the mode dict
   (`.copy()`) and the nested `tickers` dict; the instance keeps
   the copy as `self.config`; `DATA_SOURCES` declared
   (`parquet: ["french_48_industry_vw_daily.parquet"]`,
   `csv: ["taa_prices.csv"]`, all else empty);
   `SELF_LOADING = True` on the class.
6. Nothing else: formations, quintiles, leg weights, the vol
   windows, the 12% target, the 3.0 clip, the scale timing, and
   the 0 bp accounting are the sandbox logic verbatim.

## 9. Validation

Standalone `__main__`, current cache, monthly `_stats`
convention of §6. Sandbox and root builds print **identical**
CAGR/Sharpe/MaxDD/skew (the §8 item-2 prototype explains why:
identical return values, labels only):

| Mode | CAGR | Sharpe | MaxDD | Skew | First–last holding month |
|---|---|---|---|---|---|
| indmom_plain_12_1 | 3.76% | 0.45 | −59.38% | −2.79 | 1927-10-31 → 2026-08-31 (n=1,187) |
| indmom_rm_12_1 | 8.76% | 0.62 | −65.14% | −0.63 | 1927-10-31 → 2026-08-31 |
| indmom_rm_12_1_3m | 8.70% | 0.67 | −55.16% | −0.41 | 1927-10-31 → 2026-08-31 |
| indmom_rm_12_7 | 9.14% | 0.63 | −41.63% | −0.18 | 1927-10-31 → 2026-08-31 |

- **Claim (a) — benefits robust across estimators: PASS.**
  Managed Sharpe 0.62 / 0.67 / 0.63 vs plain 0.45, across both
  vol windows and both formations; managed CAGR +4.9 to +5.4 pp
  over plain.
- **Claim (b) — no optionality: PASS.** Root-diagnostic betas
  (up / down): plain −0.11 / −0.12; rm_12_1 −0.12 / −0.14;
  rm_12_1_3m −0.08 / −0.07; rm_12_7 +0.11 / −0.18. All ≈ 0 both
  ways (SPY available only from 1993-01, so the regression
  sample is 1993→2026).
- **Claim (c) — crash mitigation: PARTIAL.** Skew is repaired in
  every managed mode (−2.79 → −0.18…−0.63), but MaxDD improves
  only for rm_12_7 (−41.63% vs −59.38%) and rm_12_1_3m
  (−55.16%); rm_12_1's MaxDD is **worse** than plain (−65.14%).
- **Recalibration ledger cross-check:** the ledger's Batch D2
  figures (rm_12_7 9.14%/0.63, rm_12_1 8.76%/0.62) reproduce
  exactly. Note: figures of plain 8.82%/0.61 and rm_12_1_3m
  9.41%/0.62 circulated in the promotion brief do **not**
  reproduce anywhere — the sandbox docstring, the ledger, the
  sandbox re-run, and this root build all agree on plain
  3.76%/0.45 and rm_12_1_3m 8.70%/0.67. The brief's "3m is the
  best variant" gloss also needs the qualifier: rm_12_1_3m has
  the best **Sharpe** (0.67); rm_12_7 has the best CAGR (9.14%)
  and MaxDD (−41.63%).
- **Runner accounting:** §6 — asserted in
  `tests/test_indmomrm.py` (max diff ≤ 1.3e-16 measured).
  Scoped library-runner validation is run by the coordinator
  after promotion; its output lands in
  `data/final_summary_report.strategy_indmomrm.csv`.

## 10. Drawdown anatomy (observed, root build — identical return series to the sandbox measurements)

- **Depression-era grind (worst for plain and both 12-1 managed
  modes):** peak 1932-06-30 → trough 1940-11-30; plain −59.38%
  (recovered 1955-03), rm_12_1 −65.14% (recovered 1946-05),
  rm_12_1_3m −55.16%. Worst single months Jul/Aug-1932 (−22% to
  −35%). A decade of deflationary leadership re-sorting: losses
  arrive as churn, not a vol spike, so the scaler cannot help —
  and for the 3-observation window it amplifies (rm_12_1 worse
  than plain).
- **2008–09 momentum crash:** plain peak 2008-06-30 → trough
  2009-09-30, −30.23% (recovered 2016-01); calendar-2009 plain
  −20.2%. rm_12_1_3m peak 2008-06-30 → trough 2011-10-31,
  −36.65%. Apr-2009 is a worst-three month for both managed 12-1
  modes (−18.6% / −20.3%): the Daniel–Moskowitz spread reversal
  (2008's losers rebound hardest) — with betas ≈ 0 both ways,
  a spread event, not optionality. rm_12_7 largely dodged it
  (calendar-2009 −6.9%).
- **rm_12_7's worst:** peak 1982-06-30 → trough 1984-02-29,
  −41.63%, recovered 1989-07. Early-80s rate-shock leadership
  churn; the intermediate 12-7 formation holds older leadership
  longer and eats more of the reversal. Formation/estimator
  choice moves the tail; it does not remove it.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, vol scaling or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs
are worse than no docs — mark "needs review" rather than leaving
wrong numbers.
