# strategy_valueboom — Value Booms: Dynamic Value/Momentum Switch (Chibane, Dobrynskaya & Ouzan, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_valueboom.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_valueboom.py`.

## 1. Source

- **Paper:** Chibane, Messaoud, Victoria Dobrynskaya & Samuel Ouzan,
  "Value booms", *Journal of Banking & Finance* 190(C), 2026.
  DOI: 10.1016/j.jbankfin.2026.107745 (PII S0378426626001196).
- **Replication status:** LABELED RECONSTRUCTION. The full text is
  paywalled; the build rests on the published abstract + the retrieved
  ScienceDirect introduction / Section-4 text (fetched 2026-10-21) +
  the precursor 2019 NEOMA working paper "Value Bubbles" (empirics
  only). The dynamic switch rule below is stated verbatim in the
  retrieved Section-4 text. Captured source in the repo:
  `docs/literature/value_booms_2026/source.md` (claims ledger; full
  PDF unavailable — see `docs/literature/DOWNLOAD_LOG.md`).
- **The rule (paper Section 4, verbatim in substance):** invest in WML
  (winner-minus-loser momentum) when the cumulative market return over
  the past two years is positive, and in VMG (value-minus-growth,
  BE/ME) when this return is negative.
- **Promotion:** 2026-10-22 at Maulin's direction, from the
  recalibration ledger's "genuinely work" set (VALIDATED structural,
  4/4 checks, no fix needed). Promotion changes were plumbing only —
  DATA_SOURCES + SELF_LOADING, `from_registry` `.copy()`, root
  REPO_ROOT fix, and the runner encoding in §8. No rule changes; the
  root file reproduced the sandbox numbers exactly on promotion day.

## 2. Modes

Five modes — each mode is its own row everywhere (mode-row rule).
Registry: `VALUEBOOM_MODE_REGISTRY` in `strategy_valueboom.py`,
aliased as `MODE_REGISTRY`.

| Mode | Kind | Meaning |
|---|---|---|
| `vb_switch24` | switch, 24m window | **Paper spec (headline).** Hold HML when the trailing 24-month cumulative market return < 0, else UMD; monthly. |
| `vb_switch12` | switch, 12m window | Ablation (not in the paper): faster switch. |
| `vb_switch36` | switch, 36m window | Ablation (not in the paper): slower switch. |
| `vb_valueonly` | static control | Hold HML every month (the paper's "standard value" leg). |
| `vb_momonly` | static control | Hold UMD every month (the paper's "standard momentum" leg). |

### Per-mode parameters — `vb_switch24`

| Parameter | Value |
|---|---|
| switch_window | 24 months |
| static_leg | None |
| tickers.value_leg | HML |
| tickers.mom_leg | UMD |
| tickers.market | MKT (total market return, Mkt-RF + RF) |
| tickers.cash | RF |
| sign rule | trailing 24m cumulative market return strictly < 0 → HML; otherwise (≥ 0) → UMD |
| rebalance | monthly |
| costs | 0 (gross) |
| first holding month | 1965-07 |
| months (current caches) | 734 |

### Per-mode parameters — `vb_switch12`

Identical to `vb_switch24` except:

| Parameter | Value |
|---|---|
| switch_window | 12 months |
| first holding month | 1964-07 |
| months (current caches) | 746 |

### Per-mode parameters — `vb_switch36`

Identical to `vb_switch24` except:

| Parameter | Value |
|---|---|
| switch_window | 36 months |
| first holding month | 1966-07 |
| months (current caches) | 722 |

### Per-mode parameters — `vb_valueonly`

| Parameter | Value |
|---|---|
| switch_window | None (no signal computed) |
| static_leg | HML |
| tickers.value_leg | HML |
| tickers.mom_leg | UMD |
| tickers.market | MKT |
| tickers.cash | RF |
| rebalance | monthly (static — the same leg every month) |
| costs | 0 (gross) |
| first month | 1963-07 |
| months (current caches) | 758 |

### Per-mode parameters — `vb_momonly`

Identical to `vb_valueonly` except:

| Parameter | Value |
|---|---|
| static_leg | UMD |

## 3. Universe and ticker roles

There is no tradable ticker universe. Both legs are long-short French
factor return series, and the roles are per-algorithm factor roles
declared in each mode's `tickers` dict:

| Role | Series | Source column |
|---|---|---|
| value_leg | French HML (value-minus-growth proxy for the paper's VMG) | `HML` in `french_ff5_monthly.parquet` |
| mom_leg | French UMD (winner-minus-loser proxy for the paper's WML) | `Mom` in `french_mom_monthly.parquet` |
| market | Total market return = Mkt-RF + RF | derived from `french_ff5_monthly.parquet` |
| cash | French risk-free rate (used only as the Sharpe excess-return baseline) | `RF` in `french_ff5_monthly.parquet` |

Labeled deviations from the paper (carried from the build; see the
file docstring's SOURCE section for the full D1–D5 list):

- **D1** — HML/UMD are the standard public analogs of the paper's own
  BE/ME-tercile VMG and price-momentum WML built on CRSP stocks.
- **D2** — Sample window 1965-07 → 2026-08 vs the paper's 1928–2022.
  The 1928–1963 stretch (several of the paper's value-boom episodes)
  is missing; see §4 for why the window starts when it does.
- **D3** — The conditioning return is the cumulative **total** market
  return (Mkt-RF + RF). An excess-return variant exists only as a
  diagnostic inside `run_validation()` (signal agreement 86.8%,
  averaged over all 758 panel months, warmup NaN months counted as
  disagreements; agreement over the 735 valid-window months is
  89.5%; it is NOT a mode).
- **D4** — Strict inequality: trailing return < 0 → value; exact zero
  (measure-zero in practice) falls to momentum.
- **D5** — Gross of transaction costs and taxes; monthly rebalance.

## 4. Data

- `data/french_ff5_monthly.parquet` — Fama/French 5-factor monthly
  panel in **percent** (columns include `Mkt-RF`, `HML`, `RF`;
  1963-07 → 2026-08, 758 rows on current caches). Builder:
  `data/pull_french_panels.py`.
- `data/french_mom_monthly.parquet` — French momentum factor in
  **percent** (column `Mom`; 1927-01 → 2026-08). Builder:
  `data/pull_french_mom.py`.
- Both caches were already registered in `data/ensure_cache.py`
  (`french_ff5_monthly.parquet → pull_french_panels.py`,
  `french_mom_monthly.parquet → pull_french_mom.py`) before this
  promotion — no new registration or builder was needed. The strategy
  calls `ensure_cache(...)` for both at import (fail-loud).
- Panel assembly (`_get_panel`, cached in-process): read both
  parquets, convert both indexes to datetime and normalize **both
  sides to `datetime64[ns]`** (repo datetime-resolution rule; no
  `merge_asof` is used — the frames are combined column-wise on the
  ff5 index), divide all values by 100 (percent → decimal), derive
  `MKT = Mkt-RF + RF` and `MKT_XS = Mkt-RF` (diagnostic only), set
  `UMD = Mom`, drop rows where HML or UMD is NaN, sort by index.
- Cache index convention: rows are timestamped the **first of the
  month** (e.g. `1965-07-01`) and the row's values are that calendar
  month's factor returns. All "month t" language below refers to
  these panel rows.
- Month-end rule: there is no daily→monthly resampling anywhere in
  this strategy — the inputs are already-monthly French factors — so
  the last-trading-day month-end convention has no aggregation step
  to bind to. The one-month signal→holding lag (§5) is applied inside
  the monthly panel.

## 5. Signal pipeline (switch modes; per panel month t)

1. **Trailing market return** (window `w` = the mode's
   `switch_window`):
   `trail_w(t) = Π_{k=0..w-1} (1 + MKT_{t-k}) − 1`
   (implemented as `(1 + mkt).rolling(w).apply(prod, raw=True) − 1`).
   Incomplete windows are NaN — no partial-window signal is ever
   emitted.
2. **State at t:** `value_state(t) = (trail_w(t) < 0)`, NaN where the
   trail is NaN. This state uses only returns from months ≤ t.
3. **Holding month t+1:** the leg held over month t+1 is
   `HML` if `value_state(t)` is true, else `UMD`
   (implemented as `hold_value = value_state.shift(1)`, then
   `hv = hold_value.astype("boolean").fillna(False)`, then
   `port = hml.where(hv, 0.0) + umd.where(~hv, 0.0)`, then masked
   with `port = port.where(hold_value.notna())` — never defaulted
   to a leg. The NA-safe `hv` construction is required because
   `value_state` is object-dtype with NaN in the warmup; the
   literal `port = HML.where(hold_value, 0) + UMD.where(~hold_value, 0)`
   raises `TypeError` on `~hold_value`).
4. **Static modes:** `port` is the static leg's return every month;
   no signal is computed.

Attribution note (exact code behavior, kept from the validated
sandbox build): the returned `monthly` frame's `leg` / `value_state`
columns carry the **signal at month t** (unshifted), while `port` at
month t is the return of the leg chosen by the signal at t−1. Any
per-month attribution must shift the leg column by one month to match
`port`. Accordingly, §9 check 3 labels the `run_validation()`
figures (+5.85% ann value-leg months vs +9.03% ann momentum-leg
months) explicitly as the code's unshifted-leg attribution (leg at
month t vs `port` at month t), and also gives the shifted
(true-holding) attribution: +2.62% ann vs +9.49% ann.

## 6. Accounting

- Monthly portfolio return `port` as in §5. Equity =
  `cumprod(1 + port)` over holding months only (warmup months are
  dropped, never zero-filled — §7).
- Validation statistics (`_stats` in the code; used by
  `run_validation()` and the `__main__` block):
  - annualized return = geometric, `(Π(1+r))^(12/n) − 1`;
  - annualized vol = `std(port) × √12` (sample std);
  - Sharpe = `mean(port − RF) / std(port − RF) × √12`, RF aligned by
    month (missing RF treated as 0);
  - MaxDD = min of `equity / cummax(equity) − 1`.
- The published paper numbers (§9) are **average annual returns**
  (arithmetic), ours are geometric — one more reason validation is
  structural (ordering / ratios / drawdown), not level-matching.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True` (and keeps the sandbox's
  `PIT_MANAGED_UNIVERSE = True`): the runner's price panel is ignored
  and `Algo.prepare_panel` therefore returns it untrimmed; all data
  comes from `_get_panel()`.
- `DATA_SOURCES` (module level): `parquet =
  ["french_ff5_monthly.parquet", "french_mom_monthly.parquet"]`, all
  other buckets empty.
- Warmup is determined entirely by the trailing window plus the
  one-month holding lag: a switch mode with window `w` first holds in
  the month after the first complete `w`-month trail. On the current
  panel (starts 1963-07): `vb_switch12` → 1964-07, `vb_switch24` →
  1965-07, `vb_switch36` → 1966-07. Static modes hold from 1963-07.
  No weights/returns are emitted before the first holding month.

## 8. Runner encoding

The legs are long-short factor return series, not tradable tickers,
so there is no real per-ticker B/X. `run()` therefore additionally
returns, on the results object, a synthetic single-column encoding
(precedent: `strategy_schwarzvol.py`):

- `B` = 1.0 on the single column `"VALUEBOOM"`, indexed by holding
  month; `X` = `1 + port` on the same column/index.
- Because B is constant, the runner's
  `(B.shift(1) * (X − 1)).sum(axis=1)` reproduces the standalone
  monthly returns — the shifted first row contributes a 0 return, so
  the runner equity equals the standalone equity re-based at the
  first holding month, and its CAGR differs only by that first month
  (headline mode, current caches: runner 8.53–8.54% vs standalone
  8.60%, first-month effect). The CI test asserts this equity
  identity to 1e-12. **CAGR reconciles; Sharpe does not** — this
  equity/CAGR identity is NOT full runner equivalence (see the
  runner-Sharpe disclosure below).
- **Runner-Sharpe disclosure:** the runner-reported Sharpe uses the
  runner's own convention on the synthetic monthly B/X encoding and
  is **NOT comparable** to the standalone monthly excess-return
  Sharpe (§6 / §9). Pairs from
  `data/final_summary_report.strategy_valueboom.csv` (runner) vs
  standalone: `vb_switch24` runner 0.66 vs standalone 0.37;
  `vb_switch12` 0.66 vs 0.33; `vb_switch36` 0.55 vs 0.27;
  `vb_valueonly` +0.30 vs −0.08 (**SIGN FLIP** — the runner figure
  is positive where the standalone excess-return Sharpe is
  negative); `vb_momonly` 0.43 vs 0.19. Do not compare, rank, or
  substitute the runner Sharpe for the standalone Sharpe.
- The signal→holding lag in §5 step 3 is computed **before** this
  encoding, inside the monthly return construction; it is the
  paper's holding lag, not an inner shift on B (Convention A: no real
  decision-weight frame exists here to shift, and the encoding adds
  no second lag beyond the first-row effect above).
- Disclosed consequences: runner tax stats are computed on the
  synthetic constant B and are NOT meaningful; per-leg attribution
  lives in the results object's `signal` / `monthly` frames.
- `run()` also returns the standalone diagnostics unchanged from the
  sandbox build: `signal` (per-month signal leg/state), `monthly`
  (port/hml/umd/mkt/rf/leg/value_state), `equity`, `mode`.

## 9. Validation

Standalone (`python3 strategy_valueboom.py`), run 2026-10-22 on
current caches — identical to the sandbox numbers of 2026-10-21 and
to the recalibration ledger. Window for switch modes as in §7;
static legs 1963-07 → 2026-08.

| Mode | Ann. return | Vol | Sharpe | MaxDD | n (months) |
|---|---|---|---|---|---|
| `vb_switch24` | +8.60% | 12.91% | +0.37 | −30.09% | 734 |
| `vb_switch12` | +7.85% | 11.94% | +0.33 | −25.38% | 746 |
| `vb_switch36` | +7.37% | 13.38% | +0.27 | −27.79% | 722 |
| `vb_valueonly` | +3.04% | 10.29% | −0.08 | −57.78% | 758 |
| `vb_momonly` | +6.22% | 14.57% | +0.19 | −57.78% | 758 |
| combo (EW HML+UMD, diagnostic only — not a mode) | +5.13% | 8.08% | +0.12 | −40.69% | 758 |

**Runner-Sharpe disclosure (mirrors §8):** the runner-reported
Sharpe uses the runner's own convention on the synthetic monthly
B/X encoding and is **NOT comparable** to the standalone monthly
excess-return Sharpe in the table above. Pairs from
`data/final_summary_report.strategy_valueboom.csv` (runner) vs
standalone: `vb_switch24` runner 0.66 vs standalone 0.37;
`vb_switch12` 0.66 vs 0.33; `vb_switch36` 0.55 vs 0.27;
`vb_valueonly` +0.30 vs −0.08 (**SIGN FLIP**); `vb_momonly`
0.43 vs 0.19. CAGR reconciles (runner 8.53–8.54% vs standalone
8.60%, first-month effect); Sharpe does not.

Published (1928–2022, average annual returns): switch **18.52%** vs
value 5.51% / momentum 13.92% / combo 9.59%; switch Sharpe >3× value
and +60% vs momentum; value premium ≈3× unconditional after two down
years, ≈0 after two up years.

Structural checks (`run_validation()`, all on our window):

1. **Switch beats both legs:** Sharpe +0.37 vs −0.08 (value) / +0.19
   (momentum). Ratio vs momentum **1.91** (paper 1.6×). The ">3×
   value" claim holds only in the degenerate sense — value's Sharpe
   is negative on this window, so the switch turns a negative-Sharpe
   factor positive.
2. **Conditional HML asymmetry:** HML in month t is conditioned
   on the down state at t−1 (`down.shift(1)`, with
   `valid = trail24.shift(1).notna()`), and subperiods are split
   by calendar year [1965,1990) / [1990,2027). On that lagged
   timing: 1965–1990 mean(HML | down-24m) =
   +0.976%/mo = **2.0×** unconditional (+0.477%/mo) — the paper's
   direction (3×). 1990–2026 it is **absent/reversed**:
   −0.127%/mo = −0.8× unconditional. Full-window ratio 1.0×. The
   paper itself documents the recent BE/ME decay (Fama & French
   2021); on HML the mechanism is an early-sample phenomenon.
3. **Attribution:** the code's unshifted-leg attribution
   (`run_validation()`, leg at month t vs `port` at month t) is
   value-leg months +5.85% ann vs momentum-leg months +9.03% ann.
   The shifted (true-holding) attribution is value-leg months
   +2.62% ann vs momentum-leg months +9.49% ann. The switch is in
   value 13.4% of months (98 months) — identical both ways. In
   recent decades the edge is **momentum-crash avoidance** (holding
   value through 2009), not value-boom harvesting.
4. **Drawdown halved:** switch MaxDD −30.09% vs −57.78% for both
   static legs; the ablations' own-episode MaxDDs are −25.38%
   (12m) and −27.79% (36m) and the headline is −30.09%.

Verdict: **VALIDATED (structural)** — 4/4 strategy-level checks pass,
with the mechanism caveat in check 2 disclosed, not hidden.

## 10. Drawdown anatomy (observed, our 1965–2026 window)

- **2008–2009 momentum crash:** static UMD −57.78% (peak Nov 2008 →
  trough Sep 2009). The switch's trailing-24m market was deeply
  negative, so it held value: switch MaxDD −30.09% (peak Jun 2008 →
  trough Feb 2009). This episode is the single biggest contributor
  to the switch's Sharpe edge.
- **The value winter:** static HML −57.78% (peak Dec 2006 → trough
  Sep 2020). The switch was in momentum for almost all of it, so it
  sidestepped the bleed. (Both legs printing −57.78% is a
  coincidence — different episodes.)
- **2020 COVID:** trailing 24m was positive into Feb 2020, so the
  rule held momentum into the crash and rotated only after the
  window turned negative — the 24-month sign is slow; this is a
  regime rule, not a crash hedge.
- The paper's 1932 episode (momentum −90%, value +142%) is
  paper-reported and outside our sample [inferred].

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, or data sources MUST update, in the same change: this spec
(§§2–8), the file's 7-section docstring, the CI test if any asserted
number moves, and the paper-map rows if the validation story
changes. Stale docs are worse than no docs — mark "needs review"
rather than leaving wrong numbers.
