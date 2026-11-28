# Implementation Spec — Gold/Silver Ratio Timing (goldsilver)

**File:** `strategy_goldsilver.py` (class `GoldSilver`)
**Source:** none — **PRACTITIONER SYNTHESIS** (no academic source). The
gold/silver ratio as a stress gauge is widespread desk commentary (ratio
blowouts in 2008, 2020, 2025); no paper is replicated here. Do NOT present
as academic.
**Replication status:** n/a — practitioner synthesis; parameters are
judgment calls chosen for roundness, not optimized (per the file's
PAPER-UNIQUE ITEMS).
**Spec scope:** all 3 modes in `GOLDSILVER_MODE_REGISTRY`.
⚠️ Registry has **no top-level `MODE_REGISTRY` alias** in this file.

## 1. Modes

| Mode | Rule | Allocation |
|---|---|---|
| `goldsilver_ratio_timing` | month-end GLD/SLV ratio vs trailing-252d median | ratio > median → 100% GLD, else 100% SLV |
| `goldsilver_ratio_defensive` | ratio vs trailing-252d 90th percentile | ratio > 90th pct → 100% BIL, else 60% GLD / 40% SLV |
| `goldsilver_momentum` | 12m total-return momentum GLD vs SLV | 100% in the stronger |

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict (shared `_TICKERS`, identical for all modes):

| Role | Ticker | Use |
|---|---|---|
| `gold` | GLD | fear leg |
| `silver` | SLV | risk-on / high-beta leg |
| `cash` | BIL | extreme-stress hideout — used ONLY by `goldsilver_ratio_defensive` |

`self.universe = [GLD, SLV, BIL]` for all modes; the ratio_timing and
momentum modes never assign weight to BIL (it stays at 0).

Ratio proxy: GLD/SLV **ETF closes**, not spot (the ETFs track spot closely;
their 0.40%/0.50% expense ratios barely move the ratio). The file's
`main()` notes the ETF-share ratio is ~1/10 of the quoted spot ratio.

DATA_SOURCES declares yahoo: BIL, GLD, SLV, SPY; csv:
goldsilver_validation.csv, taa_prices.csv.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes of GLD, SLV, BIL. `run(S)` uses the runner's
  panel S when given, else loads `data/taa_prices.csv` itself (`_load_data`).
- **Signal calendar:** the **last valid trading day of each month on the
  intersection of both metals' trading calendars** — a signal needs both
  closes, so month-ends are taken from the dropna'd ratio series (NaN
  holiday rows skipped; a month is never silently dropped).
- **Trailing statistics** are computed on valid-trading-day series (the
  price panel carries NaN weekend/holiday rows, which would poison rolling
  windows and fixed-lag pct_change — a 252-row lag on raw panel rows lands
  on the same weekday, i.e. ~36 weeks, not ~12 months):
  - `ratio = (GLD.dropna() / SLV.dropna()).dropna()`
  - `med = ratio.rolling(252, min_periods=252).median()`
  - `q90 = ratio.rolling(252, min_periods=252).quantile(0.90)`
  - `mom_g = GLD.pct_change(252)`, `mom_s = SLV.pct_change(252)`
  (`RATIO_WINDOW = MOM_WINDOW = 252`, `EXTREME_Q = 0.90`;
  `min_periods=252` — the full window is required).
- All inputs use closes through the signal date only (no lookahead).

## 4. Signal computation (per month-end signal date t)

- **ratio_timing:** if `med[t]` or `ratio[t]` is NaN → skip. Else
  `ratio[t] > med[t]` → 100% GLD, else 100% SLV (strict `>`; equality →
  SLV).
- **ratio_defensive:** if `q90[t]`, `ratio[t]`, or BIL's close at t is NaN
  → skip (BIL must be tradable too). Else `ratio[t] > q90[t]` → 100% BIL;
  otherwise `NEUTRAL_GLD = 0.60` GLD + `NEUTRAL_SLV = 0.40` SLV.
- **momentum:** if either 252d momentum is NaN → skip. Else
  `mom_g[t] >= mom_s[t]` → 100% GLD, else 100% SLV (ties → GLD, via `>=`).

Rows before the first valid signal stay at 0 (no weights emitted).

## 5. Portfolio construction

- `ratio_timing` / `momentum`: all-or-nothing 100% GLD or 100% SLV.
- `ratio_defensive`: binary — 100% BIL on extreme prints, otherwise the
  fixed 60/40 GLD/SLV neutral mix. The trailing window adapts: in a
  multi-year high-ratio regime the window fills with high prints and the
  90th-percentile trigger desensitizes (documented limitation, §12).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| ratio_timing split | strict `ratio > median` → GLD; equality → SLV |
| ratio_defensive trigger | strict `ratio > 90th pct` → BIL; equality → neutral mix |
| momentum | `mom_g >= mom_s` → GLD wins ties |
| Missing data | any required input NaN (ratio, median/q90, BIL close, momenta) → month skipped |
| Pre-signal rows | zero weight (excluded from the track record) |

## 7. Gates/filters

The ratio-vs-trailing-window comparison IS the regime gauge; there is no
separate Sahm, trend, or vol filter in this file.

## 8. Warmup, validity, and start of track record

- Constructor: `min_history_months=13`.
- The operative warmup is the 252-trading-day trailing window
  (`min_periods=252`): `run_daily_direct` trims the price frame to start at
  the first valid monthly signal (`first_sig`), raising `ValueError` if no
  valid signal exists. Backtest bound by the later of GLD (Nov 2004) /
  SLV (Apr 2006) / BIL (May 2007) inceptions plus the 252d window → ratio
  modes start ~mid-2007. No pre-inception synthetic data — rows before the
  first valid signal carry zero weight.
- **Panel contract (Oct 18, 2026):** GoldSilver does **not** override
  `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")`). `run_daily_direct` additionally trims to the first
  valid signal date. The trailing statistics are computed on
  valid-trading-day (dropna'd) series precisely so the panel's NaN
  weekend/holiday rows do not poison the 252-row windows; no indicator
  reaches behind the trim date, so the default contract is safe.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — "month-end signal on the last valid
  trading day, weights apply from the next trading day (no lookahead)".
- **Execution:** monthly weights forward-filled onto the daily index with
  **decision-date convention**; the runner's standard `B.shift(1)`
  evaluation applies the one-day execution lag. Between decisions the
  target is held constant.

## 10. Worked example (month-end t)

Trailing-252d median of GLD/SLV = 62; current ratio = 78 > 62 →
`goldsilver_ratio_timing` holds 100% GLD. If the trailing 90th percentile
= 85 and ratio = 92 > 85 → `goldsilver_ratio_defensive` holds 100% BIL;
with ratio = 78 ≤ 85 → 60% GLD / 40% SLV. `goldsilver_momentum` with 252d
GLD +30% vs SLV +45% → 100% SLV.

## 11. Reference results (for validation, not for fitting)

Observed drawdown anatomy (2007-04-30 → 2026-10-09), from the file
docstring:

- `goldsilver_ratio_timing`: MaxDD **−64.96%** (peak 2011-04-28, trough
  2015-12-02) — the median-split kept buying silver into a structural −70%
  decline; the "low ratio = risk-on" read fails when the decline is secular.
- `goldsilver_momentum`: MaxDD **−62.51%** (same silver collapse; 12m
  momentum hugged the less-bad metal too late, then flipped too late).
- `goldsilver_ratio_defensive`: MaxDD **−73.72%** (peak 2011-08-22, trough
  2022-10-19, an 11-year drawdown) — the 90th-percentile BIL trigger fired
  into spikes that preceded metals rallies, while the 60/40 neutral mix
  rode silver's secular decline.
- Counter-episode 2008: momentum **+5.52%** (held GLD through the crash);
  ratio_timing −16.40%; ratio_defensive −14.68%.

Strategy-specific output: `data/goldsilver_validation.csv` (written by
`__main__`, which also records allocation-change counts and the 2008
return). Paper map row pending (label PRACTITIONER SYNTHESIS).

## 12. Known deviations from the paper

N/A — no source paper. Honest limitations from the file docstring:

1. **No academic validation** — desk lore, not a published effect.
2. **The ratio is trendy, not mean-reverting**, over long stretches: the
   trailing-window percentile adapts and the defensive trigger goes quiet
   exactly when stress becomes the new normal.
3. **Silver's higher beta cuts both ways** — the "buy silver" leg can buy
   straight into a liquidity event that keeps pushing the ratio up.
4. **Monthly cadence + slow 252d window reacts late** to fast spikes
   (Mar 2020: the month-end read caught the blowout a month late).

## 13. Pseudocode

```
INPUT: daily closes for GLD, SLV, BIL
gv = GLD.dropna(); sv = SLV.dropna()
ratio = (gv/sv).dropna()
med = ratio.rolling(252, min_periods=252).median()
q90 = ratio.rolling(252, min_periods=252).quantile(0.90)
mom_g = gv.pct_change(252); mom_s = sv.pct_change(252)
m_dates = last valid trading day of each month on ratio's index
for each t in m_dates:
    ratio_timing:    skip if med[t]/ratio[t] NaN
                     else 1.0 on (GLD if ratio[t] > med[t] else SLV)
    ratio_defensive: skip if q90[t]/ratio[t]/BIL[t] NaN
                     else 1.0 on BIL if ratio[t] > q90[t]
                     else 0.6 GLD + 0.4 SLV
    momentum:        skip if mom_g[t]/mom_s[t] NaN
                     else 1.0 on (GLD if mom_g[t] >= mom_s[t] else SLV)
trim price frame to first valid signal date (error if none)
B_d = monthly weights ffwd onto daily index (decision-date; runner shifts 1)
X_d = daily gross returns
```
