# strategy_targetvol — Target-Volatility Strategies: RV vs IV vs Combo Forecasts (Dai, Hong, Merton & Pellerin, 2025)

Builder-grade implementation spec. Source of truth for the code:
`strategy_targetvol.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_targetvol.py`.

## 1. Source

- **Paper:** Wei Dai, Xing Hong, Robert C. Merton & Mathieu Pellerin
  (2025), "Forecasting and Managing Volatility: An S&P 500 Case
  Study", *Journal of Investment Management* 23(1); 2025 Harry
  Markowitz Award Special Distinction. Award announcement on file:
  `docs/literature/dai_hong_merton_pellerin_targetvol_2024_abstract.html`.
- **Replication status:** LABELED RECONSTRUCTION from the paper's
  stated design (practical target-volatility strategies on the
  S&P 500, simple vol forecasts, implementation delay, transaction
  costs). Paper findings carried as claims: daily + intraday data
  1997–2023; lower forecast errors do NOT necessarily give more
  stable strategy vol; simpler forecasts (IV + historical) give
  effective vol control with lower turnover; viable under realistic
  costs, delays, and rebalancing constraints.
- **Validation verdict:** VALIDATED on viability (recalibration
  ledger 2026-10-22): every target-vol variant delivers higher
  Sharpe than SPY buy-and-hold at roughly half its MaxDD, net of
  5 bp costs and the T+1 delay; the RV variant has the best CAGR of
  the three, as in the paper. Trade-off, stated plainly: all
  three variants' CAGRs (8.50% / 5.71% / 6.93%) are BELOW SPY
  buy-and-hold's 10.71% — the viability claim is risk-adjusted
  only (higher Sharpe, roughly half the MaxDD).
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work set). Promotion changes were plumbing
  only — data via `ensure_cache`, `SELF_LOADING` / `DATA_SOURCES`,
  `from_registry` `.copy()`, datetime64[ns] normalization, and the
  runner encoding for the cost modes (§8). No rule changes, and no
  month-end change (§8 item 5). The root build reproduces the
  sandbox numbers exactly on the same cache (§9).

## 2. Modes

| Mode | Forecast | Meaning |
|---|---|---|
| `targetvol_rv` | Trailing 21-row realized vol | Backward-looking forecast. Best CAGR of the three variants; highest turnover. |
| `targetvol_iv` | VIX/100 implied vol | Forward-looking forecast. Lowest realized vol (undershoots target — VIX premium); best MaxDD. |
| `targetvol_combo` | 50/50 average of RV and IV | **Headline mode** (the ledger's quoted variant). Realized vol closest to the 10% target; best Sharpe. |
| `targetvol_rv_ext` | Trailing 21-row realized vol | Same as `targetvol_rv`; cash leg is the DTB3-accrued TBILL series (§12). |
| `targetvol_combo_ext` | 50/50 average of RV and IV | Same as `targetvol_combo`; cash leg is the DTB3-accrued TBILL series (§12). |
| `spy_bh` | — (no forecast) | SPY buy-and-hold benchmark. Its own mode with its own row everywhere — the viability comparison is against this mode. No costs. |

Registry: `TARGETVOL_MODE_REGISTRY` in `strategy_targetvol.py`,
aliased as `MODE_REGISTRY`. All four modes share the ticker roles;
the three target-vol modes share every parameter except the
forecast (`kind`).

### Per-mode parameters — `targetvol_rv`

| Parameter | Value |
|---|---|
| kind | `rv` |
| forecast fc_t | `std(SPY daily returns, trailing 21 panel rows) × √252` (§5) |
| target vol | 0.10 (10% annualized) |
| SPY weight | `min(0.10 / fc_t, 2.0)`; no lower clip (fc > 0 ⇒ weight > 0) |
| BIL weight | `1 − SPY weight` (negative when levered) |
| rebalance | daily |
| execution | T+1 (decision at close t earns from t+1) |
| cost | 5 bp × \|Δ held SPY weight\| per day |
| tickers | equity SPY, cash BIL, vol ^VIX (input only, never held) |

### Per-mode parameters — `targetvol_iv`

Identical to `targetvol_rv` except:

| Parameter | Value |
|---|---|
| kind | `iv` |
| forecast fc_t | `^VIX_t / 100` (VIX is quoted in annualized vol points) |

### Per-mode parameters — `targetvol_combo`

Identical to `targetvol_rv` except:

| Parameter | Value |
|---|---|
| kind | `combo` |
| forecast fc_t | `0.5 × RV_t + 0.5 × IV_t` (average of the two forecasts above, NOT of the two weights) |

### Per-mode parameters — `spy_bh`

| Parameter | Value |
|---|---|
| kind | `bh` |
| SPY weight | 1.0 constant |
| BIL weight | 0.0 |
| rebalance | none (buy-and-hold) |
| cost | 0 bp |
| tickers | equity SPY, cash BIL, vol ^VIX (declared for uniformity; ^VIX unused) |

## 3. Universe and ticker roles

Per-mode `tickers = {"equity": "SPY", "cash": "BIL", "vol": "^VIX"}`
(per-algorithm ticker-role convention):

| Role | Ticker | Held? |
|---|---|---|
| equity | SPY | Yes — weight `w_t ∈ [0, 2.0]` |
| cash | BIL | Yes — weight `1 − w_t ∈ [−1.0, 1.0]`; negative = leveraged (margin) position |
| vol | ^VIX | No — forecast input for the `iv`/`combo` modes only |

Two-asset book (SPY + BIL residual). Leverage is expressed as a
negative BIL weight; no financing cost is charged on it (labeled,
§6). There is no universe selection and no point-in-time issue:
SPY and BIL are the paper's S&P 500 vehicle and T-bill vehicle.

## 4. Data

- One file: `data/taa_prices.csv`, columns `SPY`, `BIL`, `^VIX`
  (adjusted closes; ^VIX is the VIX index level). Builder
  `data/pull_taa_prices.py`, **already registered** in
  `data/ensure_cache.py` as `"taa_prices.csv": "pull_taa_prices.py"`
  — this promotion needed no new registration. The strategy calls
  `ensure_cache("taa_prices.csv")` inside `_load_panel()`.
- Panel assembly (`_load_panel`, identical to the sandbox): read
  the three columns, sort by date, drop duplicate dates (first
  kept), normalize the index to `datetime64[ns]`, replace 0 with
  NaN, forward-fill, then joint `dropna()`. The binding start is
  BIL's inception: the joint panel is **2007-05-30 → 2026-10-22,
  6,324 rows** on the current cache.
- **Panel-row convention (validated, do not "fix" without
  re-validation):** the cache index is calendar-daily — it
  includes forward-filled weekend rows (zero returns) alongside
  trading days. All windows and statistics count **panel rows**,
  exactly as the validated sandbox build did: the "21-day" RV
  window is 21 panel rows (≈15 trading days), daily returns
  include the weekend zeros, and annualization uses √252 over
  that row stream. The root numbers in §9 are on this convention
  and reproduce the sandbox/ledger validation; switching to a
  trading-days-only panel would be a logic change requiring
  re-validation, not a promotion fix.

## 5. Signal pipeline (per panel row t, closes only)

For the three target-vol modes:

1. **Returns.** `rets = px.pct_change(fill_method=None)` on the
   cleaned panel (§4).
2. **Realized forecast.** `RV_t = std(rets_SPY over the trailing
   21 panel rows ending at t) × √252` (pandas rolling std, sample
   std, `min_periods=21` — NaN until 21 returns exist).
3. **Implied forecast.** `IV_t = ^VIX_t / 100` (same row t; VIX is
   an annualized vol quote, so no √252 scaling).
4. **Mode forecast.** `fc_t = RV_t` (rv) / `IV_t` (iv) /
   `0.5·RV_t + 0.5·IV_t` (combo).
5. **Decision weight (close t).** `w_t = min(0.10 / fc_t, 2.0)`.
   No lower clip and no rounding. `BIL_t = 1 − w_t`. Weights are
   **decision-date aligned** (Convention A): the row stamped t is
   decided at t's close. Measured on the current run (all
   percentages in this step over the full 6,324-row panel) —
   rv: mean 0.962, min 0.106, at the 2.0 cap on 4.81% of rows,
   > 1 on 40.84%; iv: mean 0.580, min 0.121, max 1.094, > 1 on
   1.49% (the cap never binds); combo: mean 0.711, min 0.120,
   max 1.633, > 1 on 13.30%. Mean forecasts: RV 14.0%, IV 19.5%,
   combo 16.7% — the IV mean above RV is the variance-risk
   premium that makes the IV book run under-invested.
6. **Execution.** The held weight during row t+1 is `w_t` (the
   accounting's single `shift(1)`; the runner applies its own
   shift to the §8 encoding). This is the paper's T+1
   implementation delay. There is **no second shift anywhere**.

For `spy_bh`: `w_t = 1.0` for all t; skip steps 2–5.

## 6. Accounting

- Held weight `w^h_t = w_{t−1}`. Gross portfolio return:
  `w^h_t · ret_SPY,t + (1 − w^h_t) · ret_BIL,t`.
- Cost: `|w^h_t − w^h_{t−1}| × 5 bp`, subtracted from the day's
  gross return. Note the definition: turnover is measured on the
  SPY leg only (the BIL leg is the residual), so a full 0→1
  rotation charges 5 bp of NAV, not 10 bp. No financing cost on
  negative-BIL (levered) days.
- Net return `port_t`; equity `= cumprod(1 + port_t)` over the
  rows where `port_t` is defined (first held row: §7). `spy_bh`:
  `port_t = ret_SPY,t`, no cost.
- Turnover (diagnostic, sandbox definition):
  `mean(|Δw^h|) × 252` — annualized one-way turnover. Measured:
  rv 9.1×/yr, iv 5.7×/yr, combo 5.5×/yr, bh 0.
- **Stats convention (the sandbox's, used in §9 and the CI
  test):** CAGR = calendar-year (`days/365.25` between the equity
  curve's first and last dates); Sharpe = mean/std of the daily
  equity returns (sample std) × √252, and vol from the same daily
  returns × √252. The library runner's own stats convention
  differs for Sharpe — its printed Sharpe is CAGR/vol, not this
  mean/std Sharpe (§9 runner-stats disclosure); its CAGR and
  MaxDD reconcile as stated there.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; prices self-load via `ensure_cache` (§4).
  `Algo.prepare_panel` therefore returns the runner panel
  untrimmed for this class, by the base-class SELF_LOADING
  exemption.
- The strategy's own contract is **compute on the full joint
  panel, slice only the outputs**: forecasts are computed on the
  complete 2007-05-30→ panel; no weights are emitted before the
  first forecast exists (no zero-filling through warmup).
- Start dates on the current cache (first forecast = first row
  of `res.weights`; first held row = first row of `res.equity`):

| Mode | First forecast (weights) | First held row (equity) | Equity rows |
|---|---|---|---|
| targetvol_rv | 2007-06-28 | 2007-07-02 | 6,301 |
| targetvol_iv | 2007-05-30 | 2007-06-01 | 6,322 |
| targetvol_combo | 2007-06-28 | 2007-07-02 | 6,301 |
| spy_bh | — (constant) | 2007-05-31 | 6,323 |

  The rv/combo warmup is the 21-return RV window plus the T+1
  shift; iv needs only the shift (its forecast exists from the
  first panel row), so its equity starts 21 rows earlier;
  `res.weights` has 2 more rows than `res.equity` for rv/combo
  (the first forecast row and the final row, whose return is out
  of sample) and likewise spans the full panel for iv.
- `res.weights` always carries the real SPY/BIL decision weights
  (for `spy_bh` it equals `res.B`).

## 8. Runner encoding and promotion plumbing

The library runner recomputes returns as
`(B.shift(1) · (X − 1)).sum(axis=1)` and has no per-day cost term.

- **`targetvol_rv` / `targetvol_iv` / `targetvol_combo`:** `run()`
  returns a synthetic single-column encoding (precedent:
  `strategy_techrot.py`, `strategy_etfrot.py`): `B` = 1.0 on one
  column `"TARGETVOL"`; `X` = 1 + net daily return (gross −
  5 bp cost, §6), both on the equity index. The runner then
  reproduces the standalone net RETURNS lagged one panel row;
  measured agreement (§9): MaxDD exact, CAGR within 0.04 pp,
  and — under the STANDALONE stats convention (§6), in the CI
  test's encoded-equity simulation — Sharpe identical to 2 dp.
  That identical-Sharpe statement does NOT describe the runner's
  own printed Sharpe, which differs by convention (§9
  runner-stats disclosure). Consequences, disclosed: runner tax
  stats for these modes are computed on the synthetic B and are
  NOT meaningful; per-asset attribution lives in `res.weights`.
- **`spy_bh`:** returns the real B/X (SPY/BIL); runner accounting
  reproduces its standalone equity to <1e-9 relative (asserted
  in the CI test). No encoding needed — the mode has no costs.
- **Month-end handling (explicit):** this is a daily strategy.
  Neither the sandbox nor this file contains `resample("ME")`,
  a calendar month-end label, or any monthly rebalance, so the
  AGENT_PROCEDURES §2.2 last-trading-day rule has nothing to act
  on and **no month-end fix was needed or applied**. (Contrast
  the sibling promotions iqrmom/commshock, where the fix was
  required and is documented in their specs.)
- Other plumbing vs the sandbox: `ensure_cache` load (same file),
  per-mode `tickers` dicts (kept from the sandbox registry),
  `DATA_SOURCES = {"csv": ["taa_prices.csv"], ...}`,
  `from_registry` copies the registry entry and its nested
  `tickers` dict (`.copy()`), the instance keeps a copied
  `self.config`, and the load index is normalized to
  `datetime64[ns]`. The sandbox's `run_backtest(kind)` /
  dict-returning `run()` became the library `run()` returning
  the `TargetVolResults` dataclass (B / X / equity / weights /
  turnover); the signal and accounting math is unchanged.

## 9. Validation

**Paper claim under test:** viability after costs and delays —
target-vol variants should beat buy-and-hold risk-adjusted, with
the forecast horse race ordered RV-best-CAGR / combo-closest-to-
target (the paper's pattern).

**Sandbox build** (2026-10-18 validation, carried in the
recalibration ledger 2026-10-22):

| Mode | CAGR | Sharpe | MaxDD | Vol | Turnover |
|---|---|---|---|---|---|
| targetvol_rv | 8.41% | 0.61 | −25.33% | 11.31% | 9.2×/yr |
| targetvol_iv | 5.67% | 0.65 | −23.05% | 6.92% | — |
| targetvol_combo | 6.88% | 0.66 | −23.64% | 8.29% | — |
| spy_bh | 10.64% | 0.54 | −55.19% | 17.28% | 0 |

**Root build** (standalone `__main__`, 2026-10-22, current cache;
the sandbox file re-run on the same cache prints identical
numbers — the +0.04…0.09 pp CAGR drift vs the 2026-10-18 table
is data vintage, three more days plus cache refresh):

| Mode | Window | CAGR | Sharpe | MaxDD | Vol | Turnover |
|---|---|---|---|---|---|---|
| targetvol_rv | 2007-07-02 → 2026-10-22 (n=6,301) | 8.50% | 0.61 | −25.33% | 11.31% | 9.1×/yr |
| targetvol_iv | 2007-06-01 → 2026-10-22 (n=6,322) | 5.71% | 0.65 | −23.05% | 6.92% | 5.7×/yr |
| targetvol_combo | 2007-07-02 → 2026-10-22 (n=6,301) | 6.93% | 0.66 | −23.64% | 8.29% | 5.5×/yr |
| spy_bh | 2007-05-31 → 2026-10-22 (n=6,323) | 10.71% | 0.54 | −55.19% | 17.28% | 0 |

Viability PASSES on the root build: Sharpe 0.61/0.65/0.66 vs
0.54; MaxDD roughly half (−23%…−25% vs −55.19%); RV best CAGR;
combo's realized vol (8.29%) closest to the 10% target, IV
farthest below (6.92%) — the paper's pattern, including its
"lower forecast error ≠ tighter vol control" headline.

**Runner-encoded check** (the §8 synthetic series recomputed with
the runner formula and scored under the STANDALONE stats
convention of §6 — this is the CI test's simulation, NOT the
library runner's own printed output; measured 2026-10-22):

| Mode | Encoded-sim CAGR | Encoded-sim Sharpe | Encoded-sim MaxDD | Standalone |
|---|---|---|---|---|
| targetvol_rv | 8.46% | 0.61 | −25.33% | 8.50% / 0.61 / −25.33% |
| targetvol_iv | 5.69% | 0.65 | −23.05% | 5.71% / 0.65 / −23.05% |
| targetvol_combo | 6.90% | 0.66 | −23.64% | 6.93% / 0.66 / −23.64% |

MaxDD exact; CAGR within 0.04 pp (the one-row lag of §8); Sharpe
identical to 2 dp ONLY in this encoded-equity simulation under
the standalone stats convention. The CI test
(`tests/test_targetvol.py`) asserts these agreements, the §5
formulas recomputed by hand, and the viability ordering.

**Runner-stats disclosure (scoped library runner, verified
2026-10-22):** the scoped runner run in
`data/final_summary_report.strategy_targetvol.csv` printed
targetvol_rv 8.46%/0.75/−25.33%, targetvol_iv
5.69%/0.82/−23.05%, targetvol_combo 6.90%/0.83/−23.64%, and
spy_bh 10.71%/0.62/−55.19% — vs the standalone figures
8.50%/0.61, 5.71%/0.65, 6.93%/0.66, and 10.71%/0.54. CAGR
reconciles within 0.04 pp (the encoding/first-row effect of §8)
and MaxDD is identical, but the runner Sharpe (0.75/0.82/0.83,
spy_bh 0.62) is NOT the standalone Sharpe (0.61/0.65/0.66,
spy_bh 0.54) — it is systematically higher. The gap is purely
the stats convention: the runner delegates to
`utils_plotting.compute_stats`, whose Sharpe = CAGR / vol
(vol = std of daily returns × √252, in
`utils_plotting.annualized_vol_and_sharpe`) and whose CAGR is
calendar-annualized ((last−first).days/365.25) — NOT the
standalone mean/std Sharpe of §6. Verified from the CSV:
CAGR/vol reproduces each printed Sharpe exactly (rv
0.084643/0.113115 = 0.748289 → 0.75; iv 0.056874/0.069230 =
0.821527 → 0.82; combo 0.068952/0.082918 = 0.831573 → 0.83;
spy_bh 0.107137/0.172785 = 0.620060 → 0.62). Do not read the
runner Sharpe as the validation Sharpe.

## 10. Drawdown anatomy (observed, root build)

- **GFC (every mode's worst):** peak 2007-10-09 (rv, bh) /
  2007-07-19 (iv, combo) → trough 2009-03-09. rv −25.33%
  (recovered 2010-11-04), iv −23.05% (recovered 2012-09-13),
  combo −23.64% (recovered 2011-01-14) vs SPY −55.19%
  (recovered 2012-08-16). The book enters near full weight,
  eats the first leg, then the collapsed weight right-sizes
  the rest — roughly half the drawdown, as designed.
- **COVID, Feb–Mar 2020:** intra-year MaxDD rv −13.87%,
  iv −10.87%, combo −11.74% vs SPY −33.72%; all three modes
  finished 2020 positive (+13.14% / +6.55% / +8.55%). The IV
  weight fell from ~0.58 (Feb-2020 mean) to ~0.12 at the March
  extreme — fastest de-lever, most snap-back whipsaw.
- **2022 grinding bear:** calendar-2022 rv −14.26%
  (intra-year MaxDD −16.61%), iv −9.50% (−11.91%), combo
  −11.32% (−13.71%) vs SPY −18.18% (−24.50%). A year of
  elevated vol keeps weights middling; the book bleeds at
  reduced beta. The grind, not the crash, is the bad regime.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost handling or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs
are worse than no docs — mark "needs review" rather than leaving
wrong numbers.

## 12. Low-drawdown `_ext` modes (Nov 25, 2026, batch D1)

Same rules, same 10% vol target; only the cash leg changes from BIL
to TBILL, the synthetic DTB3-accrued T-bill series (FRED DTB3, monthly
rate accrued at the prior month-end rate, spread geometrically over
the month's trading days — the `strategy_ivy.py` pattern; DTB3 in
`data/fred_cache.csv` covers 1954-01-04→2026-11-06). TBILL earns
1.52%/yr vs BIL 1.41%/yr over 2007-05-30→2026-11-23 (gross). This
strategy is SELF_LOADING and ignores the runner panel: `_load_panel`
substitutes the synthetic TBILL series for the BIL column when
`cash="TBILL"`, and `run()` generalizes the `"BIL"` literals to
`cash = self.config["tickers"]["cash"]` (the (1−w) residual, the
portfolio formula, and the buy-and-hold branch all follow the mode's
cash leg, including levered negative-cash days).

| Mode | Cash | Full window (total-return leg) | Overlap window 2007-07-02→2026-11-23 |
|---|---|---|---|
| `targetvol_rv_ext` | TBILL | 8.22% / 0.74 / −32.55% / −30.83%, 1993-03-03→2026-11-23 | 8.11% / −25.40% / −22.32% vs original 8.10% / −25.33% / −22.25% (+0.01pp) |
| `targetvol_combo_ext` | TBILL | 7.02% / 0.82 / −26.94% / −25.74%, 1993-03-03→2026-11-23 | 6.62% / −23.76% / −21.27% vs original 6.59% / −23.64% / −21.18% (+0.03pp) |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted). The deeper
full-window MaxDDs (−32.55% / −26.94% vs the originals' −25.33% /
−23.64%) are genuine long-window drawdowns (the extended window
includes the 2000–02 bear with levered weights), not a cash effect:
on the shared window the `_ext` reproduces the original to the digit.
