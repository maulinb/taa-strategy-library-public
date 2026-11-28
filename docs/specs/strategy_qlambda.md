# strategy_qlambda — Q-Lambda Inverse-Risk Objective (El Khatib & Mukhamedova, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_qlambda.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_qlambda.py`.

## 1. Source

- **Paper:** El Khatib, Y. & Mukhamedova, F. (2026), "An alternative
  strategy for balancing profit maximization and risk reduction",
  *PLoS ONE* 21(5): e0348577. DOI: 10.1371/journal.pone.0348577.
  Published 2026-05-15. Open access (CC-BY). PDF:
  `docs/literature/el_khatib_mukhamedova_2026.pdf` (verified present,
  15 pp.) plus `.txt` extraction alongside it.
- **Replication status:** LABELED RECONSTRUCTION. The paper's rule set
  is fully public (objective, universe, estimation window, costs,
  rebalance, solver protocol). Two choices the paper leaves open are
  labeled assumptions (A1/A2, §5), and the solver is a disclosed
  deviation (D1, §8): the paper's 6,000-draw simplex sampler is
  replaced by deterministic scipy SLSQP.
- **Paper claims (Table 1, 2000-01 → 2025-08, 25 bp costs):**
  Q(λ=1) 9.5% gross / 15.2% vol / 0.56 Sharpe / −50.7% MaxDD /
  33.3%/mo turnover / 8.5% net; the λ ∈ {0.5, 2} variants print
  identical statistics to one decimal. Controls: Max Sharpe
  11.1/17.3/0.59/−58.2/30.7/10.2; Markowitz 9.5/15.5/0.55/−53.2/33.5/8.5;
  1/N 9.3/18.1/0.51/−55.8/0.0/9.3; Risk Parity
  9.4/17.7/0.53/−55.4/0.8/9.4.
- **Promotion:** 2026-10-22 at Maulin's direction (daily-sweep
  VALIDATED-STRUCTURAL build), from the sandbox file. Promotion
  changes were plumbing only (§8). Verdict: VALIDATED-STRUCTURAL
  (§9).

## 2. Modes

Registry: `QLAMBDA_MODE_REGISTRY` in `strategy_qlambda.py`, aliased
as `MODE_REGISTRY`. Seven modes: three Q_lambda objectives (the
paper's headline family) and four controls (the paper's benchmarks
ii–v). Modes are never collapsed — each mode is its own row
everywhere modes are displayed.

| Mode | Objective | λ | Meaning |
|---|---|---|---|
| `qlambda_l1` | `qlambda` | 1.0 | **Headline.** Paper's "Q (PR + 1/σ)": max μ′w + 1/σ(w) |
| `qlambda_l05` | `qlambda` | 0.5 | λ sensitivity (paper: identical stats) |
| `qlambda_l2` | `qlambda` | 2.0 | λ sensitivity (paper: identical stats) |
| `qlambda_maxsharpe` | `maxsharpe` | — | Control (ii): max μ′w / √(w′Σw) |
| `qlambda_markowitz` | `markowitz` | — | Control (iii): min variance s.t. rolling return target (A1) |
| `qlambda_ew` | `ew` | — | Control (iv): 1/N equal weight |
| `qlambda_riskparity` | `riskparity` | — | Control (v): equal risk contributions (D2) |

All modes share the common parameters of §2.1; only `objective` and
`lam` differ. (Implementation detail: `from_registry` passes
`lam = cfg["lam"] or 1.0`, so control modes carry `lam=1.0` on the
instance; `lam` is read only by the `qlambda` objective and is inert
for the controls.)

### 2.1 Common parameters (every mode)

| Parameter | Value |
|---|---|
| universe | the six French 2×3 portfolios (§3), roles per §3 |
| estimation window `EST_WINDOW` | trailing 60 months of **excess** (RF-subtracted) returns |
| μ̂ | column means of the 60-month excess-return window |
| Σ̂ | sample covariance (`pandas .cov()`, ddof=1) of the same window |
| constraints | long-only simplex: w ≥ 0, Σw = 1 |
| solver (optimizer modes) | scipy SLSQP from an equal-weight start, bounds [0,1]⁶, equality Σw = 1, `maxiter=1000`, `ftol=1e-12`; result clipped to [0,1] and renormalized |
| jitter (D3) | 1e-10 added to Σ̂'s diagonal before optimizing |
| rebalance | monthly, at month-end (§5) |
| costs `COST_BPS` | 0.0025 (25 bp) × turnover, charged to the next held month (§6) |
| first-rebalance turnover seed (A2) | w₋₁ = 1/N |

### Per-mode parameters — `qlambda_l1` (headline)

| Parameter | Value |
|---|---|
| objective | maximize `μ̂′w + 1.0 / √(w′Σ̂w)` over the long-only simplex |
| lam | 1.0 |
| tickers | §3 role map (identical in all seven modes) |
| paper Table 1 target | 9.5% gross / 15.2% vol / 0.56 / −50.7% MaxDD / 33.3%/mo / 8.5% net |
| our paper-window result | 10.63% gross / 15.13% vol / 0.61 / −47.74% / 7.0%/mo / 10.43% net (§9) |

### Per-mode parameters — `qlambda_l05`

Identical to `qlambda_l1` except:

| Parameter | Value |
|---|---|
| lam | 0.5 |
| paper Table 1 target | 9.4 / 15.2 / 0.56 / −50.7 / 33.2 / 8.5 |
| our paper-window result | 10.64 / 15.13 / 0.61 / −47.74 / 7.0 / 10.44 (≡ l1 to rounding — the λ-insensitivity fingerprint) |

### Per-mode parameters — `qlambda_l2`

Identical to `qlambda_l1` except:

| Parameter | Value |
|---|---|
| lam | 2.0 |
| paper Table 1 target | 9.5 / 15.2 / 0.56 / −50.7 / 33.3 / 8.5 |
| our paper-window result | 10.63 / 15.13 / 0.61 / −47.74 / 7.0 / 10.43 (≡ l1) |

### Per-mode parameters — `qlambda_maxsharpe`

Identical common parameters; objective differs:

| Parameter | Value |
|---|---|
| objective | maximize `μ̂′w / √(w′Σ̂w)` (Sharpe ratio on estimated excess moments), same SLSQP protocol |
| paper Table 1 target | 11.1 / 17.3 / 0.59 / −58.2 / 30.7 / 10.2 |
| our paper-window result | 12.17 / 17.46 / 0.62 / −57.29 / 10.9 / 11.85 |

### Per-mode parameters — `qlambda_markowitz`

Identical common parameters; objective differs:

| Parameter | Value |
|---|---|
| objective | minimize `w′Σ̂w` subject to `μ̂′w ≥ target` (implemented as SLSQP maximization of `−w′Σ̂w` with the extra inequality constraint), same solver protocol |
| target (A1, labeled) | `mean(μ̂)` = the equal-weight portfolio's estimated excess return, μ̂′w_EW |
| paper Table 1 target | 9.5 / 15.5 / 0.55 / −53.2 / 33.5 / 8.5 |
| our paper-window result | 10.85 / 15.28 / 0.60 / −49.36 / 14.7 / 10.41 |

### Per-mode parameters — `qlambda_ew`

Identical common parameters; no optimization:

| Parameter | Value |
|---|---|
| weights | w = 1/6 in every name, every month (turnover 0.0%/mo after the seed month) |
| paper Table 1 target | 9.3 / 18.1 / 0.51 / −55.8 / 0.0 / 9.3 |
| our paper-window result | 9.31 / 17.98 / 0.49 / −53.93 / 0.0 / 9.35 (near-exact — harness proof) |

### Per-mode parameters — `qlambda_riskparity`

Identical common parameters; optimizer differs:

| Parameter | Value |
|---|---|
| objective | equal risk contributions: wᵢ(Σ̂w)ᵢ equal across the six names |
| solver (D2) | Spinu-style cyclic iteration from 1/N, 500 iterations: `w ← w·√(target_RC / RC)`, renormalized each step, where `target_RC = (w′Σ̂w)/6` |
| paper Table 1 target | 9.4 / 17.7 / 0.53 / −55.4 / 0.8 / 9.4 |
| our paper-window result | 9.51 / 17.43 / 0.50 / −53.46 / 0.8 / 9.52 (near-exact, turnover 0.8%/mo exact) |

## 3. Universe and ticker roles

The universe is a **data panel, not traded tickers**: the six Ken
French 2×3 size/book-to-market portfolios (value-weighted, monthly
total returns). Per-mode `tickers` dicts map data roles to the French
column names; the strategy logic reads the columns through the role
map (`_load_panel` resolves roles in this fixed order) and never
hard-codes a column name in the signal code:

| Role | French column | Meaning |
|---|---|---|
| `small_growth` | `SMALL LoBM` | small-cap, low book-to-market |
| `small_neutral` | `ME1 BM2` | small-cap, mid book-to-market |
| `small_value` | `SMALL HiBM` | small-cap, high book-to-market |
| `big_growth` | `BIG LoBM` | big-cap, low book-to-market |
| `big_neutral` | `ME2 BM2` | big-cap, mid book-to-market |
| `big_value` | `BIG HiBM` | big-cap, high book-to-market |

B and X columns are the six French column names, in the role order
above. There is no cash/defensive leg: the book is always fully
invested in the six equity portfolios (every B row sums to 1).

## 4. Data

- `data/french_6port_2x3_monthly.parquet` — monthly total returns in
  **decimals** (French publishes percent; the builder divides by
  100 and maps the −99.99/−999 sentinels to NaN), DatetimeIndex
  named `Date`, month-END labels, `datetime64[ns]`. Current cache:
  1926-07-31 → 2026-08-31, 1,202 months. Builder
  `data/pull_french_2x3_monthly.py` (Ken French data library,
  `6_Portfolios_2x3_CSV.zip`, no credentials; update-and-append —
  new months only, history is not rewritten). **Already registered**
  in `data/ensure_cache.py`:
  `"french_6port_2x3_monthly.parquet": "pull_french_2x3_monthly.py"`.
  The parquet itself is a regenerable cache and is **not committed**;
  the builder script is committed.
- `data/french_ff5_monthly.parquet` — FF5 monthly panel; only its
  `RF` column is used (one-month T-bill, in **percent**, month-START
  labels in the cache). Builder `data/pull_french_panels.py`, also
  already registered in `data/ensure_cache.py`. `_load_panel`
  converts: labels shifted to month-end (`+ MonthEnd(0)`), RF
  divided by 100, reindexed to the 2×3 panel's index, forward-filled,
  remaining NaN (pre-1963-07, before RF history begins) filled with
  0.0 — labeled in the code; the validation window (2000+) is
  unaffected.
- The strategy calls `ensure_cache(...)` for both files inside
  `_load_panel`. Both indexes are de-duplicated (last kept), sorted,
  and normalized to `datetime64[ns]` at load.
- **Panel contract: self-loading monthly French data.** The class
  declares `SELF_LOADING = True` and the module declares
  `DATA_SOURCES` (both parquets, no yahoo/fmp/fred/csv). `run()`
  ignores the runner's price panel entirely; `Algo.prepare_panel`
  returns the runner panel untrimmed for this class, by the
  base-class SELF_LOADING exemption. The strategy's own contract is
  **compute-on-full-panel**: estimation windows reach back 60 months
  from each rebalance, so the full 1926→ panel is loaded and the
  track record is an output slice (first held month 1931-07-31),
  never a pre-trimmed input.

## 5. Signal pipeline (monthly)

For each rebalance month-end `t` in the panel index from the 60th
month on (`R.index[59:]`; first rebalance 1931-06-30 on the current
cache):

1. **Estimation window:** the trailing 60 months of **excess**
   returns ending at `t` inclusive: `Rex = R − RF` (row-wise),
   `win = Rex.loc[:t].iloc[-60:]`.
2. **Moments:** `μ̂ = win.mean()`, `Σ̂ = win.cov()` (ddof=1).
3. **Weights** by mode objective (§2), with Σ̂ jittered by
   `1e-10·I` (D3) for the SLSQP modes. SLSQP starts from 1/N every
   month (no warm start); the returned vector is clipped to [0,1]
   and renormalized to sum 1.
4. **Turnover** at `t`: `to[t] = Σ|w_t − w_{t−1}|`, with `w₋₁ = 1/N`
   before the first rebalance (A2).
5. **Holding (Convention A):** weights decided at month-end `t` are
   held over month `t+1`. In code: `B1 = B.shift(1)`; held months
   are `B1`'s non-NaN index (1931-07-31 → 2026-08-31, 1,142 months on
   the current cache). The turnover cost of the `t` rebalance is
   deducted from the `t+1` held return — the paper's formula
   `r_net = w′r − 0.0025·turnover`, with the turnover likewise
   shifted (`to.shift(1)`).

No signal uses data after `t`: the estimation window ends at `t`
and the held return is month `t+1`'s. Month-ends are the French
panel's own month-end labels (the panel is monthly; there is no
daily resampling and no calendar-month-end conversion to perform).

## 6. Accounting

Result object: `QLambdaResults` dataclass — `B` (decision-month
weights, index = held months), `X` (`1 + R` total-return relatives
on the held months), `equity` (net), `turnover`, `gross_ret`,
`net_ret`. This is **not** an `AlgoResult` (the
`strategy_volatilityedge.py` return signature); the runner reads
`res.B` / `res.X`.

- Gross monthly return of held month `h`: `gross[h] = Σᵢ B1[h]ᵢ ·
  R[h]ᵢ` (previous month-end's weights × this month's returns).
- Net: `net[h] = gross[h] − 0.0025 · to[h−1]`, where `to[h−1]` is
  the turnover of the rebalance that set the held weights.
- Standalone equity: `cumprod(1 + net)`, starting from the first
  held month (1931-07-31; its own value is `1 + net`, not 1.0).
- **Runner accounting:** the returned `B` is `B_full` sliced to the
  held months (decision-date weights on the held-month index), so
  the runner's `(B.shift(1) · (X − 1)).sum(axis=1)` reproduces
  `gross_ret` **exactly from the second held month on** (asserted in
  the CI test). Disclosed consequences: (a) runner equity is
  **gross** of the 25 bp costs — the standalone net equity is the
  validated series (≈0.21%/yr gap at 7.0%/mo turnover); (b) the
  runner's shift drops the first held month. No cost encoding was
  folded into B/X.
- **Paper-style stats** (`_paper_style_stats`, used by
  `run_validation()`): geometric annualized gross/net returns from
  monthly compounding; vol = std(gross) × √12; Sharpe = mean/std of
  monthly **excess** (net − RF) returns × √12; MaxDD on the net
  equity; turnover = mean monthly turnover. The repo-standard
  `compute_stats` on the same net equity gives a different Sharpe
  (total-return, runner annualization): paper window l1 10.65% CAGR
  / 0.70 Sharpe vs paper-style 10.43% net / 0.61 — both are printed
  by `run_validation()` and the distinction is disclosed in the
  docstring.

## 7. Warmup and validity

- `min_history_days = 60 × 31 = 1860` on the Algo base (advisory;
  the binding warmup is the 60-month estimation window in `run()`).
- No weights exist before the first rebalance (the 60th panel
  month); the returned frames start at the first **held** month,
  one month later. Nothing is zero-filled through the warmup: the
  pre-1931 panel history exists only as estimation input.
- RF before 1963-07 is 0.0 in excess-return estimation (FF5 RF
  history starts 1963-07; labeled in `_load_panel`). This touches
  only pre-1963 rebalances; every validation window is 2000+.

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Data load:** sandbox already loaded both parquets via
   `ensure_cache` from `data/` (the builder and both registrations
   predate the promotion — they were created with the sandbox
   build). Root keeps the identical loader; adds the `DATA_SOURCES`
   declaration and `SELF_LOADING = True`. **No coordinator action
   is needed for `data/ensure_cache.py`**: both
   `"french_6port_2x3_monthly.parquet": "pull_french_2x3_monthly.py"`
   and `"french_ff5_monthly.parquet": "pull_french_panels.py"` are
   already registered, and the builder script is already committed.
   The parquet cache file itself stays uncommitted (regenerable).
2. **Registry hygiene:** `from_registry` copies the mode dict and
   the nested `tickers` dict (`.copy()`); the instance keeps the
   copy as `self.config` / `self.tickers`, and `run()` reads
   `self.config` instead of the shared registry. The sandbox
   aliased the registry entry.
3. **`REPO_ROOT`** is one level up from the sandbox's (the file
   lives at the repo root, not three directories deep).
4. Nothing else: the solvers (`_slsqp`, `_qlambda_weights`,
   `_maxsharpe_weights`, `_markowitz_weights`,
   `_riskparity_weights`), the estimation, the Convention-A
   holding/cost accounting, `_paper_style_stats`, and
   `run_validation()` are byte-identical to the sandbox build
   (verified by diffing the post-docstring code: only items 1–3
   differ).

## 9. Validation

Standalone `run_validation()` (also the file's `__main__`),
re-confirmed 2026-10-22 on the sandbox build before promotion and
reproduced by the root build's CI test. Paper window
2000-01 → 2025-08 (308 held months), paper-style stats, 25 bp:

| Mode | Gross | Vol | Sharpe | MaxDD | Turnover/mo | Net | Published (same order) |
|---|---|---|---|---|---|---|---|
| `qlambda_l1` | 10.63% | 15.13% | 0.61 | −47.74% | 7.0% | 10.43% | 9.50 / 15.20 / 0.56 / −50.70 / 33.3 / 8.50 |
| `qlambda_l05` | 10.64% | 15.13% | 0.61 | −47.74% | 7.0% | 10.44% | 9.40 / 15.20 / 0.56 / −50.70 / 33.2 / 8.50 |
| `qlambda_l2` | 10.63% | 15.13% | 0.61 | −47.74% | 7.0% | 10.43% | 9.50 / 15.20 / 0.56 / −50.70 / 33.3 / 8.50 |
| `qlambda_maxsharpe` | 12.17% | 17.46% | 0.62 | −57.29% | 10.9% | 11.85% | 11.10 / 17.30 / 0.59 / −58.20 / 30.7 / 10.20 |
| `qlambda_markowitz` | 10.85% | 15.28% | 0.60 | −49.36% | 14.7% | 10.41% | 9.50 / 15.50 / 0.55 / −53.20 / 33.5 / 8.50 |
| `qlambda_ew` | 9.31% | 17.98% | 0.49 | −53.93% | 0.0% | 9.35% | 9.30 / 18.10 / 0.51 / −55.80 / 0.0 / 9.30 |
| `qlambda_riskparity` | 9.51% | 17.43% | 0.50 | −53.46% | 0.8% | 9.52% | 9.40 / 17.70 / 0.53 / −55.40 / 0.8 / 9.40 |

Extension window 2000-01 → 2026-08, `qlambda_l1`: 11.25% gross /
14.97% vol / 0.65 / −47.74% / 6.9%/mo / 11.05% net — the structure
holds out of the paper's window.

**Verdict — VALIDATED-STRUCTURAL, one disclosed mechanism.** The
harness is proven by the controls: 1/N is near-exact on all six
stats and Risk Parity is near-exact including turnover (0.8%/mo
exact). Q_lambda matches on vol (15.13 vs 15.20), MaxDD (−47.74 vs
−50.70), Sharpe ordering, and reproduces the paper's signature
λ-insensitivity (λ ∈ {0.5, 1, 2} near-identical: paper-window stats
within 0.01 pp; full-history max single-weight difference 1.1 pp in
3 of 1,142 months for λ=0.5, 0.6 pp for λ=2 — measured 2026-10-22). The systematic gaps —
turnover 7.0% vs 33.3%/mo and therefore net 10.43% vs 8.50% — are
the D1 solver mechanism, explained not chased: a seeded replication
of the paper's 6,000-draw simplex sampler prints 31.1%/mo turnover,
recovering the paper's 33.3% almost exactly. The sampler's random
argmax over a nearly flat objective churns ~4.5× more and
under-converges (Dirichlet(1) rarely draws sparse corners like
(0, 0, 0.13, 0.20, 0, 0.67)); deterministic SLSQP is the better
implementation of the paper's own objective. **Do not tune toward
the paper's lower net — it is optimizer noise.**

## 10. Drawdown anatomy

- **Paper-reported:** worst full-sample MaxDD −50.7% (Table 1;
  exact dates not published), spanning the GFC; GFC window
  (2008–2009) −45.4% MaxDD with a 34-month recovery; COVID
  Feb–May 2020 +19.9% window return, 0.0% window MaxDD; 2022 rates
  shock −21.0% window MaxDD, 17-month recovery.
- **Observed (our replication, paper window):** Oct 2007 →
  Feb 2009, −47.74% peak-to-trough — six equity portfolios, no
  defensive asset; the low-vol big-cap names still fell ~48%.
  Shallower than our Max Sharpe control's −57.29%, matching the
  paper's ordering (−50.7% vs −58.2%).

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, solver, or data sources MUST update, in the same change:
this spec (§§2–9), the file's 7-section docstring, the CI test if
any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs
are worse than no docs — mark "needs review" rather than leaving
wrong numbers.
