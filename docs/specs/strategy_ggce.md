# Implementation Spec — Global Growth Cycle Enhanced (GGCE)

**File:** `strategy_ggce.py` (class `GlobalGrowthCycleEnhanced`)
**Source:** Grzegorz Link, "Momentum Enhanced"
(grzegorz.link/momentum-enhanced); OECD Composite Leading Indicators
(amplitude-adjusted, monthly), dataflow DSD_STES@DF_CLI v4.1 via
sdmx.oecd.org.
**Replication status:** verified spec from Link's public page — the Monthly
rules are implemented as stated. ⚠️ **Validation: none on file [needs
review].** Real-time-data caveat: Link's published curve used REVISED (not
real-time vintage) OECD data; our diffusion index is likewise built from
latest-vintage data.
**Spec scope:** the single mode `ggce_standard` in `GGCE_MODE_REGISTRY`.
⚠️ Registry has **no top-level `MODE_REGISTRY` alias** in this file.
⚠️ The registry entry carries **no `"tickers"` dict** — it uses
`"risk_on"`/`"risk_off"` ticker lists (flagged in §2; deviates from the
per-algorithm ticker-role convention).

## 1. Modes

| Mode | Risk-on leg | Risk-off leg |
|---|---|---|
| `ggce_standard` | higher 12m momentum of SPY / VXUS | higher 12m momentum of IEF / BIL |

100% to the picked ticker each month. The risk-off branch is the
"enhancement" vs the base GGC (which buys bonds blindly).

## 2. Universe (exact tickers and roles)

⚠️ CONVENTION FLAG: the registry has no `"tickers"` dict. The equivalent
declaration is:

- `"risk_on": ["SPY", "VXUS"]`
- `"risk_off": ["IEF", "BIL"]`

The class builds `all_assets = risk_on + risk_off` and
`investable = sorted(set(all_assets))` = {BIL, IEF, SPY, VXUS}.

DATA_SOURCES declares yahoo: BIL, IEF, SPY, VXUS; csv:
oecd_cli_diffusion_monthly.csv (built via `ensure_cache`; regenerable from
the raw `data/oecd_cli_monthly.csv` download, which is NOT in the repo).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (`auto_adjust=True`), ffill'd in
  `main()`.
- **Signal calendar:** month-end closes derived from the daily panel
  (`groupby(period).tail(1)` on rows with any valid data).
- **OECD CLI diffusion index** (`_load_diffusion`): precomputed monthly
  series, `diffusion_m = (# areas with CLI_m > CLI_{m-1}) / (# areas with
  data in both months)` over 17 G20+Spain areas (ARG/RUS/SAU have no CLI).
  Loaded via `ensure_cache("oecd_cli_diffusion_monthly.csv")`, ffill'd.
  Missing/empty diffusion data → `ValueError` (fail loudly).
- **Anti-lookahead device:** for a month-end signal in month M, the rule
  uses the **prior month's** diffusion value — the latest diffusion
  observation ≤ (month-end − 1 month), because the data is released
  mid-month (Link's own convention).
- **Momentum:** 12-month total return on month-end closes:
  `mom12 = prices_m.pct_change(12)`.
- Real-data window starts at VXUS inception (2011); IEF from 2002.

## 4. Signal computation (per month-end t)

1. `dkey = t (as month-end) − 1 month`; take the latest diffusion value ≤
   dkey. If none or NaN → skip the month (no weights).
2. `risk_on = (diffusion >= 0.5)`.
3. If any of the four 12m momenta is NaN → skip the month (no weights).
4. Pick (100%):
   - risk-on: `SPY` if `mom12[SPY] >= mom12[VXUS]` else `VXUS`
     (ties → SPY, via `>=`).
   - risk-off: `IEF` if `mom12[IEF] >= mom12[BIL]` else `BIL`
     (ties → IEF, via `>=`).
5. Non-zero monthly rows asserted to sum to 1.0 (atol 1e-6); violation
   raises `RuntimeError`.

## 5. Portfolio construction

Single-ticker, all-or-nothing each month: 100% of one of {SPY, VXUS, IEF,
BIL}. The defensive leg is momentum-timed (IEF vs BIL), never a blend.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Regime | `diffusion >= 0.5` → risk-on (the >0.5 vs ≥0.5 distinction is moot at exactly 0.5 with an odd 17-area count, per the source) |
| Equity pick ties | `>=` → SPY wins ties |
| Defensive pick ties | `>=` → IEF wins ties |
| Missing diffusion or NaN momentum | month skipped (zero weights) |
| Weight invariant | non-zero rows must sum to 1.0 within 1e-6, else hard error |

## 7. Gates/filters

The OECD CLI diffusion regime (prior-month value, ≥ 0.5 threshold) is the
only gate. No Sahm gate, trend filter, or vol cap in this file.

## 8. Warmup, validity, and start of track record

- Constructor: `min_history_months=13`.
- `compute_valid_start_date`: each asset needs ≥ 13 monthly observations;
  the start is the max across assets of the 13th month-end. In practice the
  binding asset is VXUS (inception Jan 2011) → first signal ≈ 2012-01-31.
  Raises `ValueError` for missing assets, short histories, or missing
  diffusion data.
- **Panel contract (Oct 18, 2026):** GGCE does **not** override
  `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")`). `run()` additionally calls
  `strip_until_all_tickers_valid(S)` before `run_daily_direct`. No rolling
  indicator reaches behind the trim date (12m momentum needs 13 month-ends
  from the panel as given), so the default contract is safe.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; "hold until the final trading day of
  M+1".
- **Execution:** monthly weights are forward-filled onto the daily index,
  decision-date aligned (Convention A) — the inner `.shift(1)` in
  `run_daily_direct` was removed 2026-11-14 (Pattern-B double-lag fix,
  cf. #81/PR #83); the runner's single `B.shift(1)` supplies the
  one-day execution lag. Previously the file pre-shifted AND the runner
  shifted again (decision first held t+2). Leading rows before the
  first defined signal carry zero weight.
- Active daily rows must sum to 1.0 within 1e-6, else hard error.

## 10. Worked example (month-end t)

Prior-month diffusion = 0.62 ≥ 0.5 → risk-on. 12m momenta: SPY +18%, VXUS
+11% → 100% SPY. If diffusion = 0.35 < 0.5 → risk-off: 12m IEF +2%, BIL
+4.5% → 100% BIL (the "enhancement" — momentum-times even the defensive
leg).

## 11. Reference results (for validation, not for fitting)

⚠️ **Validation: none on file [needs review]** (per the file's own SOURCE
block). The rule set is verified against Link's public page, but no
backtest figures have been recorded. The file's `main()` prints window /
CAGR / Sharpe / MaxDD / vol and the fraction of time risk-on when run.
Post-fix runner trial 2026-11-14 (data asof 2026-11-13):
ggce_standard 12.68% / 1.29 / −18.76% (was 12.69% / 1.29 / −18.76%) —
timing fixed, headline essentially unchanged (decisions are sticky).

## 12. Known deviations from the paper

1. **Country set (A1):** 17 G20+Spain areas — Link's exact country list is
   not stated on his page (our assumption, flagged).
2. **Latest-vintage OECD data, not real-time vintages** — the source's own
   caveat: the published curve is flattered vs what was knowable in real
   time.
3. Threshold `>= 0.5` (A2); 12m momentum = prior-12-month-end total return
   (A3). All flagged assumptions in the file docstring.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel for SPY, VXUS, IEF, BIL;
       monthly diffusion series D (ffill'd)
S = strip_until_all_tickers_valid(S)
prices_m = month-end closes of S
mom12 = prices_m.pct_change(12)
start = max over assets of 13th month-end
for each month-end t >= start:
    hist = D.loc[: (t as month-end) - 1 month]
    if hist empty or last is NaN:  continue
    risk_on = (hist.iloc[-1] >= 0.5)
    if any mom12 leg is NaN at t:  continue
    pick = (SPY if mom12[SPY] >= mom12[VXUS] else VXUS) if risk_on
           else (IEF if mom12[IEF] >= mom12[BIL] else BIL)
    B_m[t] = 1.0 on pick
B_d = B_m ffwd onto daily index, decision-date aligned (Convention A —
the inner .shift(1) was removed 2026-11-14; the runner's B.shift(1)
supplies the one-day lag — see §9)
portfolio return = (B_d.shift(1) * (X_d - 1)).sum(axis=1)   # evaluation convention
```
