# Implementation Spec — Markov-Switching Volatility Timing (Bulla et al. 2010)

**File:** `strategy_bulla_ms.py` (class `BullaMS`)
**Source:** Bulla, J., Mergner, S., Bulla, I., Sesboue, A. & Chesneau, C.
(2010), "Markov-switching Asset Allocation: Do Profitable Strategies Exist?",
MPRA Paper No. 21154 (https://mpra.ub.uni-muenchen.de/21154/); plus Grobys, K.
(2011), "The less likely the better," Journal of Applied Finance & Banking,
1(4), 125–136, for the low-threshold variant modes.
**Replication status:** faithful reconstruction of the paper's trading rule
(labeled reconstruction of the econometrics: Gaussian HMM via EM stands in
for the paper's 2-state Markov-switching MLE).
**Spec scope:** the `BullaMS` class and all 4 registry modes. The file's
`__main__` validation writer (`data/bulla_ms_validation.csv`) is out of scope.

## 1. Modes

| Mode | Risk leg | Cash leg | Fit window | P(high-vol) → cash threshold |
|---|---|---|---|---|
| `bulla_spy` | SPY | SHY | 1260 trading days | > 0.50 |
| `bulla_qqq` | QQQ | SHY | 1260 trading days | > 0.50 |
| `grobys_spy_0075` | SPY | SHY | 1260 trading days | > 0.925 |
| `grobys_spy_0050` | SPY | SHY | 1260 trading days | > 0.95 |
| `bulla_spy_ext` | SPY | VFISX | 1260 trading days | > 0.50 |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):**
`bulla_spy_ext` is the `bulla_spy` rule with the cash leg SHY→VFISX
(1–5y vs 1–3y Treasuries — same short-Treasury family, slightly longer
duration band, so a labeled PROXY, not a same-index splice). The cash
leg IS held (100% in high-vol months); the audit's method for this mode
is the VFISX swap (not the DTB3 synthetic series — that rule covers
BIL-held legs). Seam: VFISX first valid 1991-10-28; window starts
1997-11-28 (SPY 1993-01-29 + 1260d HMM fit window). Measured overlap
cost (total-return legs, 2002-07-30→2026-11-23): VFISX exceeds SHY by
+0.18pp/yr CAGR, monthly-return corr 0.963. The high-vol probability
cache (`data/bulla_ms_phigh_SPY_1260.parquet`, gitignored) is shared
with `bulla_spy` by design — probabilities depend only on SPY.
Runner-verified (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79
runs, 0 omitted): 1997-11-28→2026-11-23, 7.28%/0.61/MaxDD-d −42.53%
(MaxDD-m −34.57%), daily leg. Overlap vs `bulla_spy`
(2002-07-31→2026-11-23) +0.13pp CAGR — PASS (bar 0.30pp); overlap
MaxDDs IDENTICAL to the original (−18.76% daily, −16.22% monthly).
The full-window MaxDD −42.53% is the 2000-01-19→2002-07-23 dot-com
drawdown inside the pre-2002 extension window — NOT the VFISX swap.
SHARED-CACHE NOTE (Nov 25, 2026): this trial's `_ext` run filled 16
gaps in the shared HMM probability cache (gitignored), months present
only under a calendar month-end date (e.g. 2002-08-31) that the code
looks up by last trading day (2002-08-30). The original `bulla_spy`
could not fit those months itself (panel starts 2002-07-30, <1260d
history) and sat FLAT (0% invested) in them, so its attempt-39 8.64%
rested on 16 flat months; with the filled cache it prints 9.31% in this
trial (SPY in 15 of the 16 months, SHY in 2002-08). The overlap verdict
above is against the trial-run original (9.31%); against attempt-39's
8.64% the gap would be +0.80pp. The filled cache does NOT travel with
the PR (gitignored) — attempt-40 reproduces 9.31% only with the filled
cache, or if `bulla_spy_ext` runs before `bulla_spy` in the same run.

All modes share identical universe structure, HMM machinery, and weighting
logic; they differ only in the risk ticker and the probability threshold.
The Grobys modes encode Grobys (2011)'s "P(bull) < 0.075 → cash" as
P(high-vol) > 0.925 (and 0.050 → 0.95), since P(bull) = 1 − P(high-vol).
`MODE_REGISTRY = BULLA_MS_MODE_REGISTRY`; `from_registry` lowercases the key
and raises `ValueError` on unknown modes.

## 2. Universe (exact tickers and roles)

Per mode, `tickers = {"risk": <SPY|QQQ>, "cash": "SHY"}`. The class reads
tickers from the mode config (per-algorithm ticker roles); the HMM is fit on
the **risk** leg's daily log returns only. The cash leg (SHY) appears only in
the weights frame. If either ticker is missing from the input panel,
`run()` raises `ValueError` (fail loudly). `PRICE_TYPE = "absolute"`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (total-return) for the risk and cash
  tickers. Only the risk leg's closes feed the econometrics.
- **Log returns:** `logret = ln(P_risk(t) / P_risk(t−1))`, daily, computed on
  the full passed panel.
- **Signal calendar:** month-ends = actual last trading day of each calendar
  month (`trading_calendar.month_end(..., "last")`), computed over panel rows
  with any valid data.
- **Probability cache (stateful side channel):**
  `data/bulla_ms_phigh_{RISK}_{WINDOW}.parquet` (column `p_high`, indexed by
  month-end). On each run: if the file exists it is read and cached months
  are reused verbatim (no refit); only month-ends missing from the cache are
  fit. After the loop, cached + newly computed probabilities are merged
  (dedupe keep-last, sorted) and written back — the cache never shrinks,
  even if the passed panel is shorter than cached history. A corrupt cache
  file is ignored with a logged warning and refit from scratch.
- **No lookahead:** each month-end's HMM is fit on daily log returns with
  dates ≤ that month-end only; the regime probability is the causal
  forward-filter (Hamilton) value at the last observation — never
  Viterbi/smoothed probabilities.

## 4. Signal computation (per signal date T = month-end)

For each month-end T in chronological order:

1. **Skip if cached:** if `p_high[T]` is already in the cache, reuse it.
2. **History window:** `hist = logret.loc[:T].dropna().iloc[-1260:]` — the
   trailing 1260 trading days (≈5 years) of daily log returns ending at T.
   If fewer than 1260 observations exist, emit no signal for T (weights stay
   zero); the strategy needs 5 years of risk-leg history before its first
   signal.
3. **Scale:** `X = hist.values.reshape(-1, 1) * 100.0` (numerical scaling).
4. **EM fit:** 2-state Gaussian HMM via `regime_models.fit_gaussian_hmm`.
   First fitted month: 3 random restarts, `seed=42` (deterministic).
   Every later month: warm-started from the previous month's fitted
   parameters (`pi`, `A`, `means`, `covs`) — a speed optimization; the
   5-year window shifts only ~21 trading days per month.
5. **State identification:** high-volatility state =
   `argmax` of the two fitted variances (`covs[k][0,0]`). Identification is
   by variance, never by mean return.
6. **Filtered probability:** `p_high[T] = forward_filter(X, ...)  [-1, hi_state]`
   — the causal filtered probability of being in the high-vol state at T.
7. **Threshold rule:** if `p_high[T] > prob_threshold` → 100% cash (SHY) at
   T; else → 100% risk leg at T. The comparison is strict `>`.

## 5. Portfolio construction (per signal date T)

Binary allocation, no partial positions (the paper's rule):

- `p_high(T) > threshold` → `w_cash = 1.0`, `w_risk = 0.0`.
- `p_high(T) ≤ threshold` → `w_risk = 1.0`, `w_cash = 0.0`.
- Months with no signal (insufficient history) → zero weights (both legs).

Weights are recorded in a monthly frame `Bm` (columns `[risk, cash]`), then
forward-filled to daily. The track record starts at the first month-end with
a non-zero weight row (`first_ok`); `X_d`/`B_d` are trimmed to dates ≥
`first_ok` — no flat pre-history (no-zero-filling rule).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| High-vol state identity | Larger fitted variance wins; deterministic given the fit |
| Cash trigger | Strict `p_high > threshold`; equality stays invested |
| EM local optima | First month: 3 restarts at `seed=42` (deterministic); later months warm-started |
| Missing/short history | No signal (zero weights), not a default position |

## 7. Gates/filters

None. The HMM probability threshold is the only switch; there is no
absolute-momentum gate, volatility target, or breadth filter.

## 8. Warmup, validity, and start of track record

- **Warmup:** 1260 trading days of valid risk-leg daily log returns before
  the first signal. (The class also passes `min_history_months=64` to
  `Algo`, but the binding constraint is the 1260-day window in `run()`.)
- **First signal:** the first month-end T with ≥1260 trailing daily log
  returns — e.g. ≈1997-12-31 for SPY on a panel starting 1993 (confirmed by
  the probability cache, whose index runs 1997-12-31 → 2026-10-31 for SPY
  and 2004-01-31 → 2026-10-31 for QQQ).
- **Track record:** starts at the first month-end with non-zero weights;
  monthly weights are forward-filled onto the daily index from there.
- **Panel contract:** FULL-PANEL (compute on untrimmed history) is the
  recommended contract — **code follow-up pending** (the class does not
  declare `prepare_panel`). Reasoning: the runner's `dropna(how="any")`
  pre-trim on the declared tickers (SPY/SHY/QQQ) trims the panel to SHY's
  first valid date (2002-07-30), discarding the already-computed
  1997-12-31 → 2002-07-30 HMM signals sitting in the probability cache and
  destroying the 5-year trailing window the signal needs — the textbook
  `pretrim_analysis.md` bucket-(b) case. Under the recommended contract the
  runner hands the strategy the full panel; the strategy computes HMM
  probabilities on full risk-leg history and the *track record* is still
  validity-trimmed (both legs needed for scoring). Pre-2002-07-30 cash
  months cannot be scored (no SHY prices) — the same compute-first-trim-
  after pattern as PAA.
- **Stateful-cache caveat:** because cached probabilities are reused
  verbatim, a cache written by an older code/panel version persists
  silently across runs. The cache files are regenerable (delete to force a
  cold refit); cold refits are deterministic (`seed=42` + deterministic
  warm-start chain).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full position is re-decided every
  month-end (binary flip or hold).
- **Signal → execution:** Convention A — `B_d[t]` carries the weights
  decided at close t; the runner's `B.shift(1)` makes them effective the
  next trading day (T+1). No lookahead: the month-end signal uses data
  through T only.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example (illustrative)

At month-end T, the trailing 1260 daily log returns of SPY (×100) are fit
to a 2-state Gaussian HMM. Fitted variances: state 0 = 0.81, state 1 = 4.96
→ high-vol state = 1. The forward filter's last value gives
P(high-vol at T) = 0.62. Mode `bulla_spy` (threshold 0.50): 0.62 > 0.50 →
`w_SHY = 1.0`, `w_SPY = 0.0` recorded at T, effective T+1, held until the
next month-end. Mode `grobys_spy_0075` (threshold 0.925): 0.62 ≤ 0.925 →
`w_SPY = 1.0`.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_bulla_ms.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `bulla_spy` | 2002-07-31 | 2026-10-16 | 8.93% | 0.79 | −18.76% |
| `bulla_qqq` | 2004-03-31 | 2026-10-16 | 11.09% | 0.80 | −19.50% |
| `grobys_spy_0075` | 2002-07-31 | 2026-10-16 | 10.01% | 0.66 | −38.10% |
| `grobys_spy_0050` | 2002-07-31 | 2026-10-16 | 11.74% | 0.74 | −38.10% |

Notes: the `bulla_spy`/`grobys_*` track records start at the runner's
pre-trim date (SHY first-valid 2002-07-30), not at the strategy's first
computable signal (1997-12-31 per the probability cache) — see §8. The
docstring's older standalone figures (e.g. bulla_spy 4.30% CAGR from
1998-03-31) predate the runner path and the probability-cache era; the
table above is the reference.

## 12. Known deviations from the paper

1. **Market scope:** the paper studies US/Japan/Germany indices over ~40
   years; this implementation applies the identical rule to SPY and QQQ
   (US only).
2. **Estimation:** the paper's full Markov-switching MLE is replaced by EM
   on a Gaussian HMM (the standard equivalent); the 5-year trailing window
   is our choice (the paper does not fix a window for the trading rule).
3. **Grobys thresholds** (0.925/0.95) are our translation of Grobys (2011)'s
   P(bull) < 0.075/0.050 into P(high-vol) terms.
4. **Execution timing:** signals take effect T+1 (library no-lookahead
   convention); the paper is silent on the exact execution lag.
5. **Honest negative:** this replication does NOT reproduce the paper's
   outperformance — the 2-state HMM is systematically late out and late
   back in (volatility-timing whipsaw). Documented in the file's DRAWDOWN
   ANATOMY; do not promote without resolving the replication gap.

## 13. Pseudocode

```
INPUT: daily close panel P with columns {risk, cash}; threshold th; window W=1260
logret = ln(P[risk] / P[risk].shift(1))            # daily log returns
M = last trading day of each calendar month in P
p_hi = load cache data/bulla_ms_phigh_{risk}_{W}.parquet  # may be empty
prev_init = None
for each month-end T in M (chronological):
    if T in cache: continue                        # reuse cached probability
    hist = logret.loc[:T].dropna().iloc[-W:]
    if len(hist) < W: continue                     # no signal yet
    X = hist.values.reshape(-1,1) * 100.0
    fit = fit_gaussian_hmm(X, 2, n_restarts=3, seed=42) if prev_init is None \
          else fit_gaussian_hmm(X, 2, init=prev_init)
    prev_init = {pi, A, means, covs} of fit
    hi = argmax(fit.covs[k][0,0])                  # high-vol = larger variance
    p_hi[T] = forward_filter(X, fit...)[-1, hi]    # causal filtered prob
merge cache + new p_hi (keep-last on dupes); write cache back
Bm = zeros(index=M, columns=[risk, cash])
for each T in M with p_hi[T] defined:
    if p_hi[T] > th: Bm[T, cash] = 1.0
    else:            Bm[T, risk] = 1.0
first = first T with row-sum > 0
B_d = Bm ffill'd to daily, from first onward; X_d = P.pct_change()+1 from first onward
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (X_d[i](d) − 1)   # runner shift(1)
```
