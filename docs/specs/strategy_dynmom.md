# Implementation Spec — Dynamic Momentum / Momentum Crashes (Daniel & Moskowitz 2016)

**File:** `strategy_dynmom.py` (class `DynMom`)
**Source:** Kent Daniel & Tobias Moskowitz (2016), "Momentum Crashes",
*Journal of Financial Economics* 122(2), pp. 221–247
(https://doi.org/10.1016/j.jfineco.2016.03.003). Baseline: Pedro Barroso
& Pedro Santa-Clara (2015), "Momentum Has Its Moments", *JFE* 116(1),
pp. 111–120.
**Replication status:** labeled reconstruction. The file itself labels
the simplifications: this is NOT the paper's exact forecasting
regression (mean forecast from a regression on realized variance, past
momentum return, and the bear indicator with interactions). It
implements the paper's observable mechanics — scale exposure to
forecasted Sharpe with crash-risk reduction concentrated in bear-market
high-vol months — via an implementable constant-vol rule plus a bear
override.
**Spec scope:** the `DynMom` implementation and its 6 registry modes.

## 1. Modes

| Mode | `book` | `scale` | Construction |
|---|---|---|---|
| `dyn_longshort` | `longshort` | `dynamic` | Paper-style: dynamic scale on the L/S WML book |
| `dyn_longonly` | `longonly` | `dynamic` | Dynamic scale on the long-only top-decile book; scale<1 → remainder to BIL; scale>1 → leverage |
| `constantvol` | `longshort` | `volonly` | Barroso & Santa-Clara (2015) baseline: vol-target scale only, NO bear adjustment |
| `static_longshort` | `longshort` | `none` | Plain unscaled 12-1 WML — the comparison leg for the paper's "doubles Sharpe" claim |
| `static_longonly` | `longonly` | `none` | Plain unscaled long-only top-decile book (isolates whether the short leg drags static_longshort) |
| `static_reframed` | `reframed` | `none` | Identical to `static_longshort` except the short leg is zeroed on months where SPY's trailing 24m return ≤ 0 at month-end (PIT) — the paper's own bear indicator I_B; long leg untouched, gated-off short notional sits in implicit cash |

Registry: `MODE_PARAMS` (mode → {book, scale, tickers}); `MODE_REGISTRY =
{k: DynMom}`. Every mode carries `tickers = {"cash": "BIL", "market":
"SPY"}`.

## 2. Universe (exact tickers and roles)

**Stock universe:** point-in-time S&P 500 membership via
`members_on("sp500", date)` from `data/investable_universe.py`
(`stock_pit` engine). The price panel covers ~672 of 1177 ever-members
— CAGRs are UPPER BOUNDS (see §11).
**Market (bear indicator):** `SPY`. **Cash (long-only residual):** `BIL`.
The strategy ignores the runner's panel (`run(S=None)`); it loads its
own data via the `stock_pit` engine.

## 3. Data inputs and point-in-time timing

- **Stock panel:** `stock_pit.load_ohlcv()` → daily `closes`, `opens`
  (PIT panel). `months = trading_calendar.last_trading_days(closes.index)`; month-end
  closes `closes_m = trading_calendar.month_end(closes, "last")`. (FIX 2026-11-14, #17:
  both were calendar month-ends.)
- **BIL:** appended to the stock panel from `data/taa_prices.csv`
  (reindexed to the stock calendar, ffilled); BIL opens := closes
  (T-bills have no intraday move). `closes_m` is recomputed after the
  append, so the base weight frames include a (zero) BIL column.
- **SPY:** daily closes from `data/taa_prices.csv` (price return —
  dividends ignored, ~1.5pp/yr conservative bias at the <0 threshold,
  labeled).
- **Signal calendar:** monthly, on `months` (month-end dates). The first
  12 month-ends are skipped for the momentum formation window.
- **Execution:** next-open via `sp.execute_next_open(closes, opens,
  B, GAMMA)` with **2bps half-turnover cost** (`GAMMA`). The
  dollar-neutral book earns zero on uninvested cash, no short rebate
  (engine-documented assumptions).

## 4. Signal computation (per month-end T)

**Step 1 — 12-1 momentum:** `mom = closes_m.shift(1) / closes_m.shift(12)
− 1.0` (formation uses closes through T−1; the most recent month is
skipped — the standard 12-1).

**Step 2 — cross-sectional sort:** for T in `months[12:]`: PIT members on
T's date present in `closes_m`; `m = mom.loc[T, members].dropna()`; if
fewer than 20 stocks, skip the month. `dec = max(1, int(0.10 × len(m)))`;
longs = top decile (`sort_values(ascending=False).head(dec)`), shorts =
bottom decile (`sort_values().head(dec)`).

**Step 3 — base (unscaled) weights:**
- `B_ls`: longs `+0.5/n_longs`, shorts `−0.5/n_shorts` (dollar-neutral).
- `B_lo`: longs `+1.0/n_longs` (fully invested long-only).
- `reframed` book: start from `B_ls`; on months where SPY's trailing
  24-month month-end return ≤ 0 (PIT), zero the short leg
  (`row.clip(lower=0.0)`); the long leg is untouched.

**Step 4 — variance forecast (scaled modes):** forecast vol =
annualized std of the trailing **126 trading days** of the UNSCALED
momentum book's daily net returns (`rolling(126, min_periods=100).std()
× √252`), evaluated at the last available date ≤ T.

**Step 5 — dynamic scale:**

scale(T) = clip(0.12 / forecast_vol_T, 0.0, 1.5)

- If the forecast vol is non-finite or ≤ 1e-8 → scale = 1.0.
- **Bear override** (`dynamic` only, not `volonly`): if SPY's trailing
  **504-trading-day** (≈24m) price return at T is **< 0**, scale =
  min(scale, 0.5). (Labeled proxy for the paper's bear-mean interaction;
  the paper would typically set the weight near 0.)
- `TARGET_VOL = 0.12`, `VOL_WINDOW = 126`, `BEAR_WINDOW = 504`,
  `SCALE_CAP = 1.5`, `BEAR_SCALE_CAP = 0.5`.

**Step 6 — apply the scale:**
- Long/short books: `B_final[T] = B_base[T] × scale(T)`.
- Long-only book: `w = B_base[T] × scale(T)`; `resid = 1.0 − min(scale,
  1.0)`; `w[BIL] += resid` (scale<1 → remainder to BIL; scale>1 →
  leverage up to 1.5×).
- `static` modes (`scale = "none"`): `B_final = B_base` (the unscaled
  equity doubles as the `static_longshort` / `static_longonly` /
  `static_reframed` track records).

**Step 7 — final equity:** `execute_next_open(closes, opens, B_final,
GAMMA)` → net equity and daily turnover. `X_d`/`B_d` are reindexed to the
equity index for the runner frame. Diagnostics recorded: avg longs /
avg shorts, bear months, scaled months, avg/min scale, fraction of
months with scale < 0.5.

## 5. Portfolio construction (per month-end T)

- The scaled (or static) monthly weights are the full portfolio for the
  following month; execution is next-open with 2bps half-turnover cost.
- Long-only: stock weights + BIL residual (or leverage ≤ 1.5×).
  Long/short: scaled dollar-neutral book; uninvested cash earns zero.
- Reframed: the gated-off short notional sits in implicit cash (the
  frame's row sums fall below the long leg's 0.5).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Decile cutoff ties | pandas `sort_values` order (stable — first in column order wins); ties at the 10% boundary unspecified further |
| `dec` size | `max(1, int(0.10 × n))` — truncation, not rounding |
| Bear indicator (dynamic scale) | Strict `ret24 < 0` (equality = not bear) |
| Reframed short gate | Non-strict `ret24 ≤ 0` (equality = gated) |
| Fewer than 20 momentum stocks | Month skipped (row stays 0) |
| Scale bounds | Floored at 0, capped at 1.5; bear override caps at 0.5 |
| Invalid forecast vol | scale = 1.0 (no scaling that month) |

## 7. The two simplifications (labeled, not the paper's regression)

1. **Mean forecast replaced by a constant-vol rule:** `scale =
   target_vol / forecast_vol` — the Barroso & Santa-Clara (2015)
   constant-volatility baseline, which Daniel–Moskowitz use as their own
   starting point.
2. **Bear interaction proxied by the 0.5× cap:** the paper's
   bear-market mean term (forecast mean ~0/negative in bear markets)
   becomes `scale = min(scale, 0.5)` when the 504-day SPY return is
   negative.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12 month-ends for the 12-1 formation (`months[12:]`),
  126 trading days for the variance forecast (min_periods=100), 504
  trading days for the bear indicator. The reference track record starts
  2016-02-01 (panel start + formation + forecast warmup).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The strategy **ignores the runner's panel entirely**
  (self-loads via the `stock_pit` PIT engine and `data/taa_prices.csv`)
  and computes everything on its own full data, so the runner's pre-trim
  cannot touch its signals. Not a pre-trim candidate
  (pretrim_analysis.md bucket (a): self-loading).
- `min_history_months = 20` (base-class metadata).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Decile membership and the dynamic
  scale are recomputed at each month-end.
- **Signal → execution:** next-open execution — the month-end signal is
  traded at the next trading day's open (via the `stock_pit` engine).
  2bps half-turnover cost (`GAMMA`) is charged on turnover. No
  lookahead: momentum uses closes through T−1; the variance forecast
  and bear indicator use data through T.
- **Costs:** 2bps half-turnover, modeled in the net equity.

## 10. Worked example

At month-end T: the unscaled L/S book's trailing-126d annualized vol is
18% → scale = 0.12/0.18 = 0.667. SPY's trailing 504-trading-day price
return is −5% (< 0) → bear override → scale = min(0.667, 0.5) = 0.50.

- `dyn_longshort`: every L/S weight × 0.50 (half the dollar-neutral
  book).
- `dyn_longonly`: longs × 0.50, BIL += 0.50.
- `constantvol`: scale stays 0.667 (no bear override).
- `static_reframed`: SPY 24m ≤ 0 → short leg zeroed; long leg untouched.

## 11. Reference results (for validation, not for fitting)

From the Nov 14, 2026 runner trial (frozen Nov 10 snapshot, post-fix #17;
`data/final_summary_report.strategy_dynmom.csv`; next-open, 2bps costs):

- `dyn_longshort`: **1.54% CAGR / 0.12 Sharpe / −23.57% MaxDD**
  (2016-02-01 → 2026-10-09).
- `dyn_longonly`: **8.58% CAGR / 0.58 Sharpe / −30.48% MaxDD**.
- `constantvol`: **1.58% CAGR / 0.12 Sharpe / −23.57% MaxDD** (bear fired
  once → ~identical to dynamic).
- `static_longshort`: **−0.09% CAGR / −0.01 Sharpe / −32.58% MaxDD**.
- `static_longonly`: **15.33% CAGR / 0.67 Sharpe / −36.74% MaxDD**.
- `static_reframed`: **0.44% CAGR / 0.03 Sharpe / −32.58% MaxDD**.

Pre-fix (Oct 17, 2026 full-library run): dyn_longshort 1.59% / 0.13 / −24.50%,
dyn_longonly 8.50% / 0.58 / −30.61%, constantvol 1.63% / 0.13 / −24.50%,
static_longshort −0.02% / −0.00 / −32.70%, static_longonly 15.23% / 0.67 / −37.05%,
static_reframed 0.51% / 0.04 / −32.70%.

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage; min-norm
encoding X_i - 1 = R*b_i/sum(b_j^2), exact for the signed L/S book; verified
to reproduce the honest next-open equity_net to machine precision on all six
modes):

- `dyn_longshort`: **1.88% CAGR / 0.15 Sharpe / −23.34% MaxDD**.
- `dyn_longonly`: **8.00% CAGR / 0.55 Sharpe / −30.71% MaxDD**.
- `constantvol`: **1.87% CAGR / 0.15 Sharpe / −23.34% MaxDD**.
- `static_longshort`: **0.15% CAGR / 0.01 Sharpe / −31.90% MaxDD**.
- `static_longonly`: **15.09% CAGR / 0.66 Sharpe / −36.69% MaxDD**.
- `static_reframed`: **1.28% CAGR / 0.09 Sharpe / −31.90% MaxDD**.

The #17 trial figures above are superseded. The old close-to-close X
understated the L/S modes and overstated the long-only modes slightly; the
new figures match the Oct-11 standalone validation numbers (docstring) to
0.02pp on CAGR and exactly on MaxDD.

The file's docstring reports close but slightly different validation
figures (2026-10-11, e.g. dyn_longshort 1.88%/0.21/−23.34%,
static_longshort 0.15%/0.08/−31.90%) — path/window artifacts, not a
defect; the CSV is the library reference. Dynamic/static Sharpe ≈ 2.6× —
directionally the paper's "doubling", but absolute levels are far below
the paper's 0.68→1.2+ because (a) the 2016–2026 large-cap momentum
premium was near zero, (b) the window has no true momentum crash, and
(c) PIT S&P 500 ≠ CRSP all-stocks. The doubling claim is NOT validated
here; only the mechanism (scale cuts exposure in high-vol/bear months)
is confirmed to operate. **CAGRs are UPPER BOUNDS** (price panel covers
~672 of 1177 ever-members). Observed episodes: Jan 2022–Feb 2023
momentum whipsaw (dynamic −23.3% vs static −31.9% — vol targeting levered
into the drawdown after calm 2021, the classic trailing-vol failure);
Mar 2020 COVID crash (scale stayed ~1.0× through the crash month — both
indicators too slow for a 4-week crash).

## 12. Known deviations from the paper

1. **Forecasting regression replaced** by the constant-vol rule + bear
   cap (§7) — labeled simplification.
2. **Scale capped at 1.5×, floored at 0** (paper unbounded in theory) —
   implementability choice.
3. **Universe:** PIT S&P 500 large-cap only (paper: CRSP all stocks).
4. **Target vol 12%:** our specification, following the paper/BSC
   choice.
5. **Bear indicator on SPY price return** (dividends ignored, ~1.5pp/yr
   conservative bias at the <0 threshold) — labeled.
6. **Costs/execution:** 2bps half-turnover, next-open; the paper's
   figures are gross of implementability details.

## 13. Pseudocode

```
INPUT: stock_pit OHLCV panel (closes, opens); BIL + SPY from taa_prices.csv
closes_m = month-end closes (last trading day); months = trading_calendar.last_trading_days(closes.index)
mom = closes_m.shift(1)/closes_m.shift(12) - 1          # 12-1
for T in months[12:]:
    members = PIT SP500 on T ∩ closes_m.columns
    m = mom.loc[T, members].dropna(); if len(m) < 20: continue
    dec = max(1, int(0.10*len(m)))
    longs = top decile; shorts = bottom decile
    B_ls[T, longs] = +0.5/n; B_ls[T, shorts] = -0.5/n
    B_lo[T, longs] = +1.0/n
if book == reframed:
    for T: if SPY month-end 24m return ≤ 0: B[T] = B_ls[T].clip(lower=0)
B_base = per mode
eq_base = execute_next_open(closes, opens, B_base, GAMMA=2bps)
if scale in (dynamic, volonly):
    fvol = std(trailing 126d of eq_base daily rets, min 100) × √252
    bear = (SPY / SPY.shift(504) - 1) < 0                # price return
    for T in months:
        s = clip(0.12 / fvol(T), 0, 1.5)  (1.0 if invalid)
        if bear(T) and scale == dynamic: s = min(s, 0.5)
        B_final[T] = B_base[T] × s                        # L/S books
        # long-only: w = B_base[T]×s; w[BIL] += 1 - min(s,1)
eq = execute_next_open(closes, opens, B_final, GAMMA)    # net equity
# month-end signals traded at the next open; 2bps half-turnover on trades
```
