# strategy_glidemom — Winners Glide, Losers Stumble (Wen & Feng, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_glidemom.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_glidemom.py`.

## 1. Source

- **Paper / authors:** Juncheng Wen (HKUST) & Taiyang Feng (HK
  PolyU), "Winners Glide, Losers Stumble: A Behavioral Reversal
  Tilt to Momentum." Working paper, this version June 2026 (dated
  June 29, 2026); SSRN 7019599, posted 10 Jul 2026, rev. 18 Jul 2026.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7019599
- **Paper on file:** `docs/literature/wen_feng_winners_glide_2026.pdf`
  (29 pp., author-hosted PDF; full text read — this is an
  implementation of the paper's stated construction, Sec. 2–3, not
  an abstract-only reconstruction).
- **Replication status:** LABELED RECONSTRUCTION — **VALIDATED
  (structural / relative claim)** on 2026-10-22. The paper's claim is
  relative (tilted B vs plain M on the identical universe); that
  claim replicates on our panel with 6/6 checks passing (§9). The
  factor's absolute LEVELS are **negative** on our universe — both
  the control (−2.02%/yr) and the tilted book (−0.51%/yr) — because
  base decile momentum itself lost money in S&P 500 names over
  1996–2026. That is stated plainly here and in the file docstring;
  it is not hidden behind the relative result.
- **Paper claims (U.S., CRSP EW decile L/S, 1927–2025, Table 2):**
  classic momentum M: ann. return 11.1%, vol 29.2%, Sharpe 0.38;
  reversal-tilted B: ann. return 18.8%, vol 24.1%, Sharpe 0.78;
  B − M: Sharpe 0.81, FF5+UMD+STR alpha 8.51%/yr (t = 5.96; short
  leg alone 8.44%, t = 6.52). Legs (Table 4): long-leg Sharpe
  M 0.82 vs B 0.79 (a wash); short-leg Sharpe M −0.25 vs B −0.05 —
  the entire improvement is on the short leg. Tails (Table 7):
  skewness −3.68 (M) → −2.73 (B); B loses less in all 10 of M's
  worst months. Size (Sec. 8): the premium concentrates in small
  caps; value-weighted it collapses (alpha 1.5%, t = 1.2, n.s.);
  size-floored Sharpe ≥ NYSE 40th: M 0.52 → B 0.62; ≥ NYSE 60th:
  M 0.48 → B 0.58. **Authors' honest bound: the tradable premium is
  ~1–2%/yr in the shortable small-to-mid-cap range, less in recent
  decades.**
- **Promotion:** 2026-10-22 at Maulin's direction, from the sandbox
  build, after the sandbox validation was re-run the same day and
  reproduced its numbers exactly. Promotion changes were plumbing
  only (§8). No rule, threshold, universe, cadence, or
  execution-lag changes.

## 2. Modes

| Mode | Signal | Book | Meaning |
|---|---|---|---|
| `glidemom_ls` | B = (1 + r)·M | Decile L/S, +0.5 long / −0.5 short | The paper portfolio (headline mode). |
| `glidemom_mom_ls` | M (plain 12-1) | Decile L/S, +0.5 long / −0.5 short | Control on the identical universe/eligible set — the paper's relative claim cannot be tested without it. |
| `glidemom_longonly` | B = (1 + r)·M | Top decile long-only, gross 1.0 | Diagnostic of the paper's long leg (paper: long legs are a wash, 0.82 vs 0.79). **Not a paper portfolio.** |

Registry: `GLIDEMOM_MODE_REGISTRY` in `strategy_glidemom.py`,
aliased as `MODE_REGISTRY`. The three modes share every parameter
except `signal` and `long_only` (per-mode tables below).

### Per-mode parameters — `glidemom_ls`

| Parameter | Value |
|---|---|
| signal | `"B"` — sort on B = (1 + r) · M (§5) |
| long_only | False |
| tickers.cash | `BIL` (role label only; no cash position is ever held — see §3) |
| long leg | Top decile of B among eligible names, equal weight, total +0.5 |
| short leg | Bottom decile of B among eligible names, equal weight, total −0.5 |
| gross / net | Gross 1.0 / net 0.0 on every rebalance row |
| rebalance | Monthly, at last-trading-day month-end signal dates (§5) |
| hold | One month (until the next signal date's weights take effect) |

### Per-mode parameters — `glidemom_mom_ls`

| Parameter | Value |
|---|---|
| signal | `"M"` — sort on M = P_{t−1}/P_{t−12} − 1 (§5) |
| long_only | False |
| tickers.cash | `BIL` (role label only; never held) |
| long leg | Top decile of M among eligible names, equal weight, total +0.5 |
| short leg | Bottom decile of M among eligible names, equal weight, total −0.5 |
| gross / net | Gross 1.0 / net 0.0 on every rebalance row |
| rebalance | Monthly, at last-trading-day month-end signal dates (§5) |
| hold | One month |

### Per-mode parameters — `glidemom_longonly`

| Parameter | Value |
|---|---|
| signal | `"B"` — sort on B = (1 + r) · M (§5) |
| long_only | True |
| tickers.cash | `BIL` (role label only; never held) |
| long leg | Top decile of B among eligible names, equal weight, total +1.0 |
| short leg | None |
| gross / net | Gross 1.0 / net +1.0 on every rebalance row |
| rebalance | Monthly, at last-trading-day month-end signal dates (§5) |
| hold | One month |

Shared constants (all modes): `MIN_ELIGIBLE = 100` (paper: drop
months with < 100 eligible stocks); decile size
`d = max(1, n // 10)` where `n` = eligible names at the signal date;
formation lookbacks 12 and 1 months (§5). There are **no other
parameters** — the paper's construction is parameter-free beyond
the canonical 12-1 formation itself (no thresholds, no vol target,
no estimated coefficients).

## 3. Universe and ticker roles

- **Paper universe:** CRSP U.S. common stocks (sharetype NS / EQTY /
  COM, domestic), Jan 1926–Dec 2025; total-return index incl.
  dividends and delisting returns; no price screen; drop the
  smallest 0.1% by month-end capitalization each month; drop months
  with < 100 eligible stocks; a stock needs the 12 months of
  history the signals require.
- **Our universe (deviation A1, labeled):** S&P 500 point-in-time
  members (`data/investable_universe.members_on("sp500", date)`,
  backed by `data/membership/sp500.csv`) intersected with the names
  carrying a valid signal on the repo panel
  `data/sp500_prices.parquet`. The S&P 500 is approximately the
  paper's ≥ NYSE 60th-percentile slice — the segment where the
  paper itself says the premium is thinnest (large-cap
  within-tercile alpha 0.35%/yr). The paper's +0.40 Sharpe uplift
  is therefore NOT the expectation here; its size-floored uplift
  (+0.10) and its 1–2%/yr tradable bound are.
- **Panel coverage / survivorship (deviation A2, labeled):** the
  price panel has a fixed later-vintage column set (503 columns on
  the current cache), so early PIT cross-sections are thin and
  survivor-tilted — eligible names (PIT members with a valid 12m
  signal) number ~143 of 471 members in Jul 1996, ~253/487 in
  Jul 2008, ~491/506 in Jul 2026 (mean ~299/month over the factor
  sample). Delisted/bankrupt members are largely missing, which
  dodges some of the worst losers and flatters BOTH legs; the
  B-vs-M comparison on the identical eligible set is the honest
  test, not either leg's level.
- **Deviation A3:** no capitalization data in the price panel, so
  the paper's "drop smallest 0.1% by cap" screen is not applied
  (it removes ~0–1 names/month in an index universe; immaterial
  here). The paper's < 100-eligible-months drop IS applied and
  never binds (minimum eligible month is ~140 names).
- **Deviation A4:** returns are from the panel's adjusted daily
  closes (dividends reinvested via the adjustment; delisting
  returns absent — see A2). The paper uses CRSP total returns
  incl. delisting.
- **Ticker roles:** the only role declared per mode is
  `tickers = {"cash": "BIL"}`. It is a role label for registry
  compliance; the strategy never holds a cash position — L/S rows
  sum to 0.0 with gross 1.0, long-only rows sum to 1.0 in stocks,
  and between the first signal and the panel end the book is
  always fully invested per its monthly weights. All traded
  tickers come from the panel columns; strategy logic contains no
  ticker literals (panel column names have `.` replaced by `-` at
  load, matching the membership file's naming).

## 4. Data

| Input | File | Builder | ensure_cache status |
|---|---|---|---|
| Daily adjusted closes, S&P 500 ever-member panel | `data/sp500_prices.parquet` | `data/pull_sp500_prices.py` | **Already registered** — no new registration needed |
| PIT membership | `data/membership/sp500.csv` (via `data.investable_universe.members_on`) | `data/pull_membership.py` | **Already registered** — no new registration needed |
| FF5 monthly (validation diagnostic only) | `data/french_ff5_monthly.parquet` | `data/pull_french_panels.py` | Already registered |
| Momentum (UMD) monthly (validation diagnostic only) | `data/french_mom_monthly.parquet` | `data/pull_french_mom.py` | Already registered |

- `DATA_SOURCES` (module level):
  `{"yahoo": [], "fmp": [], "fred": [], "parquet": ["sp500_prices.parquet"], "csv": []}`.
  The French caches are used only inside `run_validation()`'s
  spanning diagnostic, never by the strategy's run path.
- Current cache (2026-10-22): panel is 7,996 rows × 503 columns,
  1995-01-03 → 2026-10-09, DatetimeIndex `datetime64[ns]`,
  tz-naive after load normalization.
- The panel is loaded once per process (`_panel_cache`) by
  `_load_panel()`: `pd.read_parquet(ensure_cache("sp500_prices.parquet"))`,
  index sorted, index coerced to tz-naive datetimes, column `.`
  characters replaced with `-`.
- `members_on(index, date_iso)` may raise `FileNotFoundError` if
  the membership file is absent; `_compute_monthly_weights`
  re-raises it as `RuntimeError` (fail loudly, never degrade).

## 5. Signal pipeline (monthly, closes only)

All steps use month-end closes only. "Month-end" always means the
**last trading day** of the calendar month (AGENT_PROCEDURES §2.2):
`_month_end_prices(px)` takes, from the rows of the daily panel
that have at least one non-NaN price, the last row of each
calendar-month group; its index labels ARE trading days present in
the panel. Let `me` be the month-end close panel on those dates,
with rows indexed by signal date `t` in signal-date order.

1. **Recent-month return:** `r = me / me.shift(1) − 1`
   (i.e. `r_t = P_t / P_{t−1} − 1` per name).
2. **Classic 12-1 momentum:** `M = me.shift(1) / me.shift(12) − 1`
   (i.e. `M_t = P_{t−1} / P_{t−12} − 1` — formation months
   t−12…t−1, skipping the most recent month).
3. **Tilted signal:** `B = (1 + r) · M`. This is an exact algebraic
   identity in simple returns (paper Sec. 3.1):
   `B = (P_t/P_{t−12} − 1) − (P_t/P_{t−1} − 1) = (1 + r) · M`.
   It is **NOT** 11-month momentum: under simple returns the
   subtraction does not cancel the recent month, it scales M by
   it (under log returns B collapses to plain M). B keeps
   momentum's skip: the recent month enters ONLY multiplicatively
   through `r · M`; the standalone `r` term is discarded (paper
   Sec. 3.2). Do not "fix" this to an 11- or 12-month-lookback
   variant — the identity is the strategy. `run_validation()`
   re-checks the identity on the panel (observed max error
   3.6e-15; paper: 1.4e-14).
4. **Mode signal selection:** `glidemom_ls` and
   `glidemom_longonly` sort on B; `glidemom_mom_ls` sorts on M.
   Both signals are computed for every mode (the control and the
   tilted book differ ONLY in the sort key).
5. **Eligibility at signal date t:** names whose signal value at
   `t` is non-NaN (which requires month-end closes at t, t−1 and
   t−12, i.e. 12 months of month-end history) AND that are PIT
   members on `t` (`members_on("sp500", t.date().isoformat())`).
   If the non-NaN signal count is < `MIN_ELIGIBLE` (100), or the
   PIT-intersected count is < 100, the month is **skipped** — no
   weights row is emitted for it (it does not become a cash month).
6. **Decile sort:** rank the eligible signal values ascending
   (losers first). `d = max(1, n // 10)`; the **long decile** is
   the top `d` names (largest signal values), the **short decile**
   is the bottom `d` names (smallest signal values). Ties are
   resolved by pandas `sort_values()` default ordering on the
   panel's column order — there is no secondary sort key.
7. **Weights (monthly frame W, indexed by signal date):**
   - L/S modes: each long name `+0.5 / d`, each short name
     `−0.5 / d`. Row sum 0.0, gross 1.0.
   - Long-only mode: each long name `+1.0 / d`, no shorts.
     Row sum 1.0, gross 1.0.
   - All other names 0.0. Skipped months (step 5) are dropped from
     W entirely (`W.abs().sum(axis=1) > 1e-12` filter) — the daily
     expansion below forward-fills across them, so a skipped month
     would simply extend the prior month's book; in the observed
     run no month is skipped after the first signal.
8. **Daily expansion:** `W_d = W.reindex(daily_panel_index).ffill()`,
   sliced to start at the first signal date, columns reindexed to
   the full panel column set (503 names). Weights decided at the
   month-end close `t` are the decision-date weights for `t`
   (Convention A — **no inner shift in the strategy**).

Observed run (2026-10-22): 370 signal months, first signal
1996-01-31; average 59 names per signal across both deciles
(~30 long + ~29 short for L/S modes).

## 6. Accounting

- `run_daily_direct(prices_daily, initial_wealth=1.0)` ignores the
  passed frame's contents for signal computation (the panel is
  self-loaded; see §7) and returns
  `AlgoResult(X_d, W_d, initial_wealth=initial_wealth)` with
  `res.mode = self.mode` set.
- `X_d` = daily price relatives of the self-loaded panel from the
  first signal date onward: `px.pct_change(fill_method=None) + 1`,
  NaN filled with 1.0 (flat) — a name with a missing daily close
  contributes a zero return that day rather than poisoning the row.
- `AlgoResult._recalculate` applies the single execution lag
  internally (`B.shift(1)`): weights decided at close `t` earn
  returns over (t, t+1]. The strategy itself applies **no** shift
  to B — adding one would be the double-execution-lag bug
  (AGENT_PROCEDURES §2.1). Gross of costs and borrow fees (the
  paper is also gross; its Sec. 8.3 notes B's incremental turnover
  vs M is small and the B − M increment is nearly borrow-neutral
  because both books short the same loser decile).
- Runner accounting identity (verified in the CI test):
  `(B.shift(1) * (X − 1)).sum(axis=1)` cumulated reproduces
  `res.equity` exactly (max relative difference 0.0 on the
  2026-10-22 run).
- Turnover (monthly frame, one-way, from `run_validation()`):
  B 29.7%/mo vs M 29.2%/mo — the tilt is nearly turnover-neutral,
  as the paper claims (their small-cap increment is ~64%/yr; ours
  is lower because large-cap deciles are stickier). Algo-mode
  annualized one-way turnover ≈ 3.6x (ls), 3.5x (control),
  3.3x (long-only).
- **Monthly-factor accounting (validation only, paper Table-2
  style):** `_monthly_factor()` computes, for each signal date,
  the NEXT month's equal-weighted decile returns on the identical
  eligible set: LS = mean(top-decile next-month return) −
  mean(bottom-decile next-month return), plus the two legs
  (short leg reported as −bottom-decile return). A trailing stub
  month-end (panel ends mid-month, day < 28) is dropped, as is the
  final signal (no holding month). Stats: ann. return = 12 × mean,
  ann. vol = √12 × std, Sharpe = ratio, raw-moment skewness,
  compounded-equity MaxDD. This is a factor diagnostic, distinct
  from the Algo modes' daily equity (§9 lists both).

## 7. Panel contract / warmup

- **Panel contract: FULL UNTRIMMED panel.** The class declares
  `PIT_MANAGED_UNIVERSE = True` and `SELF_LOADING = True`;
  `Algo.prepare_panel` returns the runner's panel untrimmed for
  such strategies, and `run(S=None, ...)` ignores the runner's
  panel entirely (the runner supplies an SPY placeholder) and
  loads `data/sp500_prices.parquet` itself via `ensure_cache`.
  This is required, not optional: the strategy trades the panel's
  own 503-name cross-section with PIT membership, which no
  runner-supplied common-period panel can represent (the
  common-period `dropna` filter would wipe out the universe).
- **Compute-then-trim ordering:** signals are computed on the
  FULL month-end history of the loaded panel (first month-end
  Jan 1995 on the current cache); only the RESULT is trimmed —
  `run_daily_direct` slices prices/weights from
  `compute_valid_start_date()`, which returns the first emitted
  signal date (1996-01-31 on the current cache). Warmup is
  structural: a name needs month-end closes at t−12, t−1 and t,
  and the first cross-section reaching `MIN_ELIGIBLE` = 100
  eligible PIT names sets the start. **No zero-filling through
  the warmup:** no weight rows exist before the first signal, and
  `res.equity` starts exactly at the first signal date
  (n = 7,723 daily rows, 1996-01-31 → 2026-10-09, current cache).
- `run_daily_direct` raises `ValueError` if no valid signals
  exist in sample (empty monthly frame) — fail loudly, never emit
  an empty/cash book.

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

Promotion (2026-10-22) changed plumbing and documentation only.
Signal formulas, decile construction, `MIN_ELIGIBLE`, weighting,
cadence, and execution lag are byte-identical to the sandbox
build (verified by diff at promotion; the root build reproduces
the sandbox's Algo-mode numbers exactly — §9).

1. `SELF_LOADING = True` added alongside the sandbox's
   `PIT_MANAGED_UNIVERSE = True` — the declaration pair used by
   `strategy_smad.py`, the root file this strategy's structure
   follows. The runner's declare-then-use handling treats the
   pair as exempt and supplies an SPY placeholder panel, which
   `run()` ignores.
2. `from_registry` now copies the nested `tickers` dict as well
   as the top-level registry dict (AGENT_PROCEDURES §2.6; the
   sandbox copied only the top level).
3. `run()` signature default `S=None` (root-file pattern; the
   runner's `algo.run(sub)` call is unaffected).
4. Repo-root path resolution: the sandbox resolved `REPO_ROOT`
   two directories up from `research/sandbox/`; the root file
   resolves it as its own directory. An `__all__` export list
   (`GlideMom`, `GLIDEMOM_MODE_REGISTRY`, `MODE_REGISTRY`) was
   added, and the import block was sorted to the root files'
   order (ruff I001 — the sandbox is not linted, the root is).
5. Documentation: the MAINTENANCE NOTE carries the standard
   root-file wording (copied from `strategy_finlabmombreadth.py`)
   in place of the sandbox's custom note; WHERE TO FIND RESULTS
   rewritten for the root locations. The sandbox note's
   load-bearing warnings (the exact B = (1 + r) · M identity is
   the strategy; verdicts are B-vs-M relative, never levels) are
   preserved in the docstring's SOURCE / PAPER-UNIQUE ITEMS.
6. The `DATA_SOURCES` comment now records that both data inputs
   were already registered in `data/ensure_cache.py` (no new
   registrations were needed or made).

NOT changed: `_load_panel`, `_month_end_prices`, `_signals`,
`_compute_monthly_weights`, `run_daily_direct`, `_monthly_factor`,
`_fstats`, `run_validation`, the registry contents, and every
numeric choice.

## 9. Validation

Sandbox validation re-run on 2026-10-22 (promotion day) reproduced
the sandbox docstring's numbers **exactly**; the root build then
reproduced the Algo-mode numbers exactly. Full output is printed
by `python3 strategy_glidemom.py` (`run_validation()`).

**Monthly factor (paper Table-2 style; holding months
Feb 1996–Sep 2026, 368 months, avg 299 eligible names):**

| Series | Ann. ret | Vol | Sharpe | t | Skew | MaxDD | Worst month |
|---|---|---|---|---|---|---|---|
| M (control) | −2.02% | 27.19% | −0.07 | −0.41 | −1.05 | −96.04% | −53.46% |
| B (tilted) | −0.51% | 26.44% | −0.02 | −0.11 | −0.62 | −92.67% | −46.45% |
| B − M | **+1.52%** | 4.17% | +0.36 | **+2.01** | — | — | — |

Spanning (OLS, no STR in repo caches — labeled): B − M alpha vs
FF3+UMD = +1.25%/yr (t = +1.67, n = 367). Paper: FF5+UMD+STR alpha
8.51%/yr (t = 5.96) on the full CRSP universe.

Identity check: max |B − [(P_t/P_{t−12} − 1) − (P_t/P_{t−1} − 1)]|
= 3.6e-15 (paper: 1.4e-14) — construction verified.

**Algo modes (daily equity, repo `compute_stats` convention —
CAGR by calendar years, Sharpe = CAGR/vol; gross;
1996-01-31 → 2026-10-09, n = 7,723):**

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `glidemom_ls` | −0.92% | −0.07 | −67.48% |
| `glidemom_mom_ls` | −1.84% | −0.14 | −75.96% |
| `glidemom_longonly` | +17.14% | +0.72 | −54.98% |

(Long-only is flattered by the A2 survivor panel and is a
long-leg diagnostic only — the L/S numbers are the headline.)

**Relative-claim checks vs the paper: 6/6 PASS —**

1. Increment +1.52%/yr (t = 2.01), inside the authors' own
   1–2%/yr tradable bound and their investable-range alphas
   (1.25–2.14%/yr at NYSE 20th–60th floors).
2. Sharpe uplift +0.06 (paper +0.40 full universe, +0.10 at
   ≥ NYSE 60th — same sign, somewhat smaller).
3. Legs: long Sharpe 0.86 vs 0.86 (paper 0.82 vs 0.79 — a wash,
   as claimed); B − M gain split 87% short leg (paper ~100%).
4. Tails: skew −1.05 → −0.62 (paper −3.68 → −2.73); B loses less
   in 8/10 of M's worst months (paper 10/10); B beats M
   cumulatively in the 2009 rebound, COVID, 2022 and 2000–02
   windows (§10).

Subperiod B − M: +0.11%/yr (1996–2007), +2.28%/yr (2009–2018),
+3.03%/yr (2020–2026) — the increment GROWS in recent decades
here, against the paper's large-cap fade; treat as a small-sample
feature of this panel, not a refutation.

**What does NOT replicate: the LEVELS.** Both M (−0.07) and B
(−0.02) have negative Sharpe on this universe/window vs the
paper's 0.38/0.78 (1927–2025 CRSP) and 0.48/0.58 (≥ NYSE 60th).
Base decile momentum itself lost money in S&P 500 names over
1996–2026 (French UMD over the same span is only +0.23 Sharpe
and −0.18 over 2009–2018) — the tilt improves a weak base, it
does not create a premium.

**Verdict (2026-10-22): VALIDATED (structural / relative claim)**
as a labeled reconstruction. Promotion-worthy as a tilt
specification; NOT evidence for a standalone S&P 500 momentum
book.

## 10. Drawdown anatomy (observed, 1996–2026 run, 2026-10-22)

Monthly-factor = paper Table-2 style; Algo = daily equity of the
0.5/−0.5 modes. All episodes [observed] unless marked.

- **Episode 1 — the two-decade bleed (structural).** Both L/S
  books peak in Mar 2000 and never recover: Algo `glidemom_ls`
  peak 2000-03-07 → trough 2024-01-02, −67.48%, unrecovered at
  2026-10-09; the control is worse on every dimension (peak
  2000-03-10 → trough 2024-01-02, −75.96%). Monthly-factor MaxDD:
  M −96.04% vs B −92.67%. Mechanism: decile momentum on this
  large-cap survivor-tilted panel is a negative-carry factor
  after 2000 (subperiod Sharpe 2009–2018: M −0.40), so the
  "drawdown" is mostly the base factor's lost decades, not a
  single crash — and the tilt shaves ~8.5pp off it without
  changing its shape. Lesson: B is a re-ranking of M's book, not
  a rescue of it.
- **Episode 2 — GFC rebound crash, holding months Mar–Jun 2009.**
  Monthly LS cum: M −68.51% vs B −57.61%. Worst single holding
  month for both is Apr 2009 (distressed financials rebounding):
  M −53.46% vs B −46.45%. Mechanism: exactly the paper's — B came
  in short LESS of the not-yet-rebounded losers (their r < 0
  shrank their B) and short MORE of the already-rebounding ones,
  so the crash still hits (the tilt cannot dodge a rebound it is
  designed to fade once the rebound is market-wide) but ~11pp
  less hard over the window. B loses less in 8 of M's 10 worst
  months overall (paper: 10/10).
- **Episode 3 — dot-com unwind, holding months 2000–2002.** Cum
  LS: M −26.73% vs B −16.18% — the tilt's largest window-level
  gain in our sample, the same rebound-fading mechanism over a
  slower, choppier decline (the regime the paper's story fits
  best). By contrast, fast V-shaped episodes help less
  dramatically but still positively: COVID Feb–May 2020 cum
  M +1.55% vs B +8.65%; 2022 bear cum M +12.37% vs B +16.66% (in
  2022 the short leg PAID — falling losers kept falling — and
  B's underweight of still-falling losers cost it nothing
  because its overweight of rebounders, which kept failing,
  paid).
- **Long-leg note:** `glidemom_longonly`'s worst episode is the
  plain equity crash — peak 2007-12-10 → trough 2009-03-09,
  −54.98%, recovered 2013-01-25. The long leg is beta with a
  momentum tilt; the paper never claims otherwise.
- The paper's 1932/1939 episodes (M −85% months) are outside our
  window ([inferred] context only, not observed here).

## 11. Maintenance

Per the file's MAINTENANCE NOTE: modifying logic, thresholds,
universe, rebalance rules, or data sources MUST update the
matching docstring sections and this spec. Load-bearing choices:

- The exact signal identity B = (1 + r) · M with
  M = P_{t−1}/P_{t−12} − 1 (do NOT "fix" it to an 11- or
  12-month-lookback variant — the identity in Sec. 3.1 of the
  paper is the strategy).
- The A1/A2 universe caveats (S&P 500 PIT on a survivor-tilted
  panel is the paper's hardest segment; verdicts must be read as
  B-vs-M relative, never as levels).
- `MIN_ELIGIBLE = 100` and the decile rule `d = max(1, n // 10)`
  are paper construction, not tuning knobs.
- When in doubt, mark a section "needs review" rather than
  leaving it wrong.
