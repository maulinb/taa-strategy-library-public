# Implementation Spec — Nordea Multi-Asset TAA Models: Duration and Credit (2016)

**File:** `strategy_nordea.py` (class `NordeaTAA`)
**Source:** Nordea Investment Management, "Nordea 1 - Flexible Fixed Income
Fund" deck (Oct 2016, slides 22–25/30).
https://www.slideshare.net/slideshow/presentacin-nordea-funds-experience-2016/67334287
**Replication status:** LABELED RECONSTRUCTION. The philosophy, model
inputs, and logistic-style probability mapping are public; the exact
probability calibration is proprietary. Every mapping choice (logistic
form, z-score windows, sign conventions, ETF proxies, cash backfill) is
the implementation's assumption, not Nordea's specification.
**Spec scope:** the three registry modes in `NORDEA_MODE_REGISTRY`.

## 1. Modes

| Mode | `which` | Sleeve construction |
|---|---|---|
| `nordea_duration_only` | `duration` | `w_TLT = p`, `w_cash = 1 − p` |
| `nordea_credit_only` | `credit` | `w_HYG = p`, `w_IEF = 1 − p` |
| `nordea_combined` | `combined` | 50% duration sleeve + 50% credit sleeve |

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles, declared in `NORDEA_MODE_REGISTRY` (note:
`cash_backfill`, `momentum`, `curve`, `spread` entries are descriptive
strings, not tradable tickers):

| Mode | Role | Ticker / series |
|---|---|---|
| duration / combined | `duration` | TLT |
| duration / combined | `cash` | BIL |
| duration / combined | `cash_backfill` | SHY (before BIL's 2007-05-30 inception) |
| duration / combined | `momentum` | SPY |
| duration / combined | `curve` | FRED DGS10 − DGS2 (monthly, from cache) |
| credit / combined | `credit` | HYG |
| credit / combined | `govt` | IEF |
| credit / combined | `spread` | FRED BAMLH0A0HYM2 (monthly, from cache) |

## 3. Data inputs and point-in-time timing

- **Prices:** month-end adjusted closes for SPY/TLT/IEF/BIL/SHY/HYG from
  the linked cache `data/nordea_cache.parquet` (built by
  `data/pull_nordea_prices.py`, registered in `data/ensure_cache.py`;
  the in-progress month is dropped). When the runner passes a daily
  panel, month-ends are taken from the panel but the FRED curve/OAS
  still come from the cache.
- **FRED inputs:** monthly DGS10, DGS2 (10Y−2Y curve steepness) and
  BAMLH0A0HYM2 (HY OAS) from the same cache.
- **PIT:** all signals computed at month-end M use only data available
  at M; positions are held during month M+1.

## 4. Signal computation (per signal date)

**Duration probability:**

```
z    = zscore_36m(10Y − 2Y curve)            # trailing 36-month z-score
mom  = sign(SPY 3-month return)             # +1 / −1; exactly-flat → neutral
p_dur = logistic(z + mom)                   # logistic(x) = 1/(1+e^−x)
```

Exactly-flat 3m momentum is treated as neutral (value-only) rather than
no-signal. Momentum NaN (insufficient history) yields NaN p (no signal).

**Credit probability:**

```
z    = zscore_36m(HY OAS)                   # raw OAS; expected defaults NOT netted out
mom  = −sign(OAS_M − OAS_{M−3})             # widening spreads = deteriorating
p_cred = logistic(z + mom)
```

Exactly-flat spread momentum → neutral (value-only).

**Position mapping:**

- Duration: `w_TLT = p_dur`, `w_cash = 1 − p_dur`; the cash leg uses
  BIL when it has a realized return for the holding month, else SHY
  (backfill before 2007-05-30).
- Credit: `w_HYG = p_cred`, `w_IEF = 1 − p_cred`.
- Combined: `0.5 × duration sleeve + 0.5 × credit sleeve` (TLT/cash/HYG/IEF).

Position size scales with conviction: a sleeve is held 50/50 when
p = 0.5; it never goes binary all-in on a weak signal.

**Costs:** 2 bps (`COST_BPS = 0.0002`) on traded value, charged against
the month after the trade.

## 5. Per-mode parameter table

| Parameter | `nordea_duration_only` | `nordea_credit_only` | `nordea_combined` |
|---|---|---|---|
| Value z-score window (`Z_MONTHS`) | 36 months | 36 months | 36 months |
| Momentum lookback (`MOM_MONTHS`) | 3 months (SPY return sign) | 3 months (−spread-change sign) | both |
| Probability map | logistic(z + sign) | logistic(z − sign(Δspread)) | both |
| Position legs | TLT vs BIL/SHY | HYG vs IEF | 50/50 blend |
| Cost | 2 bps traded value | 2 bps | 2 bps |

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the last tradable day of month M;
  the full sleeve is recomputed every month regardless of signal change.
- **Signal → execution:** signals computed at month-end M apply during
  month M+1. The weight matrix `W` is decision-aligned: the weights
  decided at month-end i are stored at row i (the Oct 13, 2026 fix;
  previously stored at row i+1, which double-lagged under the runner's
  `B.shift(1)`). Internally the strategy shifts W by one month to earn
  the holding month's return — no lookahead.
- **Execution modeling:** at the signal-day close (the adjusted-close
  panel has no opens; a one-day shift is immaterial at monthly cadence).

## 7. Warmup and start of track record

No weights are emitted before (a) the full 36-month z-score history,
(b) the 3-month momentum history, and (c) ETF inception — all three
must exist. A sleeve is "ready" only when its signal exists AND both
legs have a realized return for the holding month. The combined mode
requires BOTH sleeves ready, so it starts when HYG data begins
(2007-05-31). Leading and trailing all-zero rows are dropped
(the in-progress month has no signal yet).

## 8. Panel contract

The strategy does **not** override `Algo.prepare_panel` (the runner's
default trim-to-common-valid-period applies), but the contract is
effectively moot: `NordeaTAA._load` reads its own month-end panel and
FRED series from the linked `nordea_cache.parquet`, and when given a
runner panel it only uses the Yahoo tickers for month-end closes. The
cache is registered in `data/ensure_cache.py` and regenerates via
`data/pull_nordea_prices.py` if missing — never silently degraded.

## 9. Reference results (for validation, not for fitting)

Full-history numbers recorded in the docstring (PIT timing, signal at
month-end M−1 held during month M):

- `nordea_duration_only`, 2002-08-31 → 2026-09-30: **2.64% CAGR / 7.90%
  vol / 0.37 Sharpe / −21.71% MaxDD**
- `nordea_credit_only`, 2007-05-31 → 2026-09-30: **4.43% / 8.53% / 0.55 /
  −25.50%**
- `nordea_combined`, 2007-05-31 → 2026-09-30: **3.60% / 6.63% / 0.57 /
  −17.00%**

Deck-validation windows (docstring):

- Duration 2002-08 → 2011-12 (113 months): 12m-forward hit 68.9% vs deck
  67% (the key match); 1m hit 42.9%. Ann. return 4.79% vs deck 2.79%;
  vol 8.93% vs 2.36%; IR 0.54 vs 1.18.
- Credit 2007-05 → 2011-12 (56 months): 1m hit 50.0% / 3m hit 61.1% /
  12m hit 53.3% vs deck 68%; ann. return 9.05% vs deck 6.72%; vol
  13.73% vs 4.98%; IR 0.66 vs 1.35.

The vol/IR gap is the documented construction difference: the deck's
backtests are low-vol internal model portfolios (timing overlays with
bounded tracking error); this reconstruction implements the public spec
as a probability-weighted allocation, so vol is structurally higher.
Return and hit rate are the comparable diagnostics.

## 10. Known deviations from the source

1. Credit value uses the RAW HY OAS z-score; the deck nets expected
   defaults out of the spread. No PIT default-expectation series exists
   in the repo, so this is omitted — it overstates "cheapness" inside
   default spikes (2008, 2020) and buys HY aggressively into the wave.
2. Cash leg spliced BIL/SHY at BIL's 2007-05-30 inception (both T-bill
   ETFs; seam economically negligible).
3. Execution at signal-day close instead of next-day open.
4. HYG starts 2007-04-11, so the deck's full 2002–2011 credit window is
   not replicable with public ETFs.

## 11. Honest ambiguity flags

- **Calibration is ours, not Nordea's.** The logistic form, 36m
  z-score window, and the "add momentum sign directly inside the
  logistic" construction are labeled reconstruction choices; the
  deck's exact probability calibration is proprietary. Follow the
  code for the exact formulas.
- The `tickers` dict entries `cash_backfill`, `momentum`, `curve`,
  `spread` are descriptive labels (strings), not tradable tickers;
  Gate 4 / ticker-declaration logic must treat them as such.
- `required_tickers()` returns `[]` — the strategy self-loads; the
  runner's ticker discovery must not treat it as a 0-ticker strategy.

## 12. Pseudocode

```
INPUT: month-end closes (SPY/TLT/IEF/BIL/SHY/HYG), monthly curve, monthly OAS
for each month-end M (from the 37th month on):
    z_dur  = zscore(curve, 36);  mom_d = sign(SPY[M]/SPY[M-3]-1)   # 0 if flat
    z_cred = zscore(OAS, 36);    mom_c = -sign(OAS[M]-OAS[M-3])
    p_dur  = logistic(z_dur + mom_d);  p_cred = logistic(z_cred + mom_c)
    cash = BIL if BIL has a realized return in month M+1 else SHY
    duration sleeve:  w_TLT = p_dur, w_cash = 1-p_dur
    credit sleeve:    w_HYG = p_cred, w_IEF = 1-p_cred
    combined: 0.5*duration + 0.5*credit
    store weights AT month-end M (decision-aligned); hold during month M+1
    charge 2bps on traded value against month M+1
```
