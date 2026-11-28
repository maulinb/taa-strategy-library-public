# Implementation Spec — Trend-Following Beta (Braun, Hoffstein & Jablecki 2025)

**File:** `strategy_tfbeta.py` (class `TFBeta`)
**Source:** Braun, Hoffstein & Jablecki, "In Pursuit of
Trend-Following Beta: The Promise and Pitfalls of Replication",
Journal of Alternative Investments 27(4), Spring 2025 (SSRN 4990063,
posted Dec 2024).
**Replication status:** labeled reconstruction of the paper's baseline
*concept*. The paper's exact ensemble specification (lookbacks,
weighting, vol target) is not recoverable from the abstract/open
metadata and the full text is paywalled — so the parameters below are
the file's own transparent spec of what the paper describes in words
("an ensemble of generic trend-following strategies" as the idealized
replication vehicle). The paper's live-fund test used the BarclayHedge
BTOP50 index with regularized regression; this replicates the idealized
ensemble leg, not the regression leg. **Do not attribute these numbers
to the paper.**
**Spec scope:** the single registry mode `tfbeta` (the paper's
recommended clean baseline).

## 1. Modes

| Mode | Description |
|---|---|
| `tfbeta` | Clean trend-following beta: 4-speed time-series-momentum ensemble, vol-scaled, lagged 10% vol target, with the paper's three replication pitfalls implemented as validated guards |

`MODE_REGISTRY` is built from `MODE_PARAMS` (one entry); the final
assignment is `{k: TFBeta for k in MODE_PARAMS}`.

## 2. Universe (exact tickers and roles)

- **Risk universe** (multi-asset ETF proxies):
  - Equities: `SPY, VEA, VWO`
  - Rates: `TLT, IEF`
  - Commodities: `DBC, GLD`
  - Currencies: `FXE, FXY`
- **Cash:** `BIL` (registry `tickers = {"cash": CASH, "universe":
  UNIVERSE}`).
- **Beta-check benchmarks** (validation only, not traded): `DBMF`,
  `KMLM` (live managed-futures ETFs in the repo panel).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/taa_prices.csv` (self-loaded in `run()`, columns
  restricted to universe + BIL; `.ffill()` only — no backfilling, G2
  guard).
- **G1 guard (lookahead in vol estimation):** every volatility
  estimate used for sizing is computed on data strictly ≤ the signal
  month-end T. A no-lookahead **self-test** runs in `main()`: weights
  recomputed on data truncated at a mid-sample cut must be identical
  (atol 1e-12) to full-sample weights for all dates ≤ cut.
- **G2 guard (survivorship in futures rolls):** only ETF total-return
  proxies with their ACTUAL listing dates — no synthetic pre-inception
  histories, no backfilled rolls. Assets have NaN before listing and
  phase in via the history-length checks (fast sleeves admit an asset
  earlier than slow ones).
- **G3 guard (fee drag):** the engine charges 2bps half-turnover on
  every trade (`GAMMA` from `stock_pit`), and validation reports an
  additional stylized 1%/yr fee-drag line (A3) — gross → net-of-trading
  → fee-adjusted. No short rebate anywhere (shared engine convention).

## 4. Signal computation (per month-end T; all inputs end ≤ T)

Constants: `SPEEDS = [21, 63, 126, 252]` trading days (the 252d sleeve
skips the last 21d → the standard 12−1 construction); `VOL_WIN = 63`
trailing window for position vol (ends at T); `VOL_FLOOR = 0.05`
annualized; `TARGET_VOL = 0.10`; `TARGET_WIN = 252`; `SCALE_CAP =
(0.5, 2.0)`; `FEE_DRAG = 0.01`.

1. For each speed `(s_m, lag_m)` in `[(1,0), (3,0), (6,0), (12,1)]`
   (whole-month equivalents of the trading-day speeds):
   - For each asset t: take monthly closes through T; need
     `s_m + lag_m + 1` observations. Excess return
     `xs_ret = (p_now/p_then − 1) − (c_now/c_then − 1)` vs BIL over
     the lookback window.
   - Vol: trailing-63d annualized daily vol of t, window ending at T
     (G1); if non-finite (<63 trading days of history) the asset is
     **excluded from that sleeve** — never admitted at the floor
     (admitting at the 5% floor would size it ~3–4x its proper weight
     for the first ~2 months). Otherwise `vol = max(vol, 0.05)`.
   - `raw_t = sign(xs_ret) / vol`; sleeve weights = `raw / Σ|raw|`
     (unit-gross per sleeve).
2. **Ensemble:** equal-weight average of the 4 speed sleeves.
3. **Engine-compatibility normalization** (documented): the shared
   `stock_pit.execute_next_open` engine normalizes non-neutral books to
   unit NET exposure, which would lever a small-net book ~1/|net|x.
   The file normalizes first so gross stays bounded and explicit:
   - two-sided book → dollar-neutral legs, +0.5 / −0.5;
   - one-sided book → unit net in the signal direction (gross 1.0).
4. Pre-signal months (all-zero sleeve weights): the month stays
   all-zero — deliberately NOT parked in BIL before BIL itself is
   listed (the engine trims the leading pre-signal period). Once BIL
   has history, all-zero months go 100% BIL.

## 5. Portfolio construction and execution

- **Monthly weights** `B_m` per §4 at each month-end.
- **Execution:** `stock_pit.execute_next_open(px, px, B_m, gamma)`
  with opens := closes (the ETF panel has no opens) → **next-close**
  (T+1 close) execution under Convention A (signals are NOT
  pre-shifted inside). Returns `eq_raw` and turnover.
- **Lagged 10% vol target** (G1 applies): the raw ensemble's daily
  returns are scaled to a 10% annualized target using a lagged
  trailing-252d vol estimate — `scale = (0.10/pred_vol)` clipped to
  [0.5, 2.0], computed from returns strictly before day d
  (`shift(1)`), NaN → 1.0. `eq = cumprod(1 + r·scale)`,
  rebased to 1.0.
- **Fee-adjusted line:** `eq_feeadj = eq × (1 − 0.01)^(day/365.25)`,
  rebased to 1.0 (stylized 1%/yr management-fee assumption, A3).
- `res.equity_net = eq` (the quoted series); `res.equity_feeadj` and
  `res.equity_raw` also attached; `res.daily_turnover`, `res.execution
  = "next-close (opens:=closes; ETF panel has no opens)"`.
- **Fill-aware X (fixed 2026-11-14, #177):** `X_d` encodes the EXACT
  honest (vol-target-scaled, costed) daily return so the runner's
  `B.shift(1) * (X−1)` reproduces `eq` to machine precision. Uniform
  encoding `X_d[d] = 1 + R[d]/sum(B)` on one-sided months (net +/-1)
  and cash months; on two-sided dollar-neutral months (net 0, ~85% of
  days) a uniform X contributes exactly 0 to the runner's weighted
  sum, so the minimum-norm B-proportional encoding
  `X_i = 1 + R*b_i/sum(b_j^2)` is used instead.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Signal | `sign(excess return vs BIL)` per speed sleeve |
| Position vol | Trailing-63d annualized vol ending at T, floored at 5% ann |
| Short-history assets | Excluded from the sleeve (never admitted at the floor) |
| Book normalization | Two-sided → ±0.5 legs dollar-neutral; one-sided → unit net, gross 1.0 |
| Vol target | Lagged trailing-252d estimate, 10% target, scaler ∈ [0.5, 2.0] |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 16` (runner planning).
- Sleeve history gates: an asset needs `s_m + lag_m + 1` monthly
  observations for a speed's signal and 63 trading days for its vol;
  the vol-target overlay needs 252 daily returns. The reference run
  starts 2007-06-01.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on month-end closes.
- **Signal → execution:** next-close (T+1 close) execution via the
  shared engine (opens := closes). No pre-shift inside the strategy.

## 9. Reference results (for validation, not for fitting)

Measured 2026-10-13 (next-close, 2bps, lagged 10% vol target;
2007-06-01 → 2026-10-13):

- `tfbeta`: **4.83% CAGR / 0.42 Sharpe / −34.08% MaxDD**; fee-adjusted
  (1%/yr drag): **3.90% CAGR**.
- G1 no-lookahead self-test: **PASS**.
- Beta check (sanity vs live managed-futures ETFs, not a replication
  claim): corr 0.36 vs DBMF (tfbeta 10.76% vs DBMF 9.97%,
  2019-05-10 → 2026-10-13); corr 0.30 vs KMLM (tfbeta 12.51% vs KMLM
  7.30%, 2020-12-04 → 2026-10-13).
- Written to `data/tfbeta_validation.csv` by `main()`.

## 10. Known deviations from the paper

1. **A1:** ETF total-return proxies stand in for futures; no
   term-structure or roll modeling (deliberately avoids the G2 pitfall
   at the cost of missing genuine roll effects).
2. **A2:** speeds {21, 63, 126, 252−21} and the 10% vol target are the
   file's spec of "generic trend-following strategies", not the
   paper's parameters (not recoverable from the open text).
3. **A3:** the 1%/yr fee-drag line is a stylized CTA-fee assumption
   (quantifies the paper's fee-savings point; does not measure any
   real manager's fee).
4. **A4:** the DBMF/KMLM comparison is a beta sanity check (short
   history: DBMF from 2019), not a BTOP50 replication.

## 11. Notes and ambiguity flags

1. **12−1 construction:** the 252-trading-day sleeve is implemented in
   whole months as (12, 1) — the signal uses the 12-month window
   ending one month before T. The trading-day comment "252 skips the
   last 21d" and the monthly implementation agree; rebuild monthly.
2. The engine normalization step (§4.3) is load-bearing: without it,
   the shared engine's unit-net normalization would lever small-net
   months. Do not remove it.
3. All-zero pre-signal months are deliberately NOT parked in BIL
   until BIL has history (the G2 guard); the track record simply
   starts later.

## 12. Panel contract

**No `prepare_panel` override — and effectively moot.** `run(S)`
ignores its argument and self-loads `data/taa_prices.csv`. The
runner's default trim therefore has no effect on this strategy.

## 13. Pseudocode

```
INPUT: taa_prices.csv (universe + BIL), ffill only (no backfill)
px_m = month-end closes; vol_d = trailing-63d annualized daily vol
for each month-end T (inputs <= T):
    w = 0 vector; n_speeds = 0
    for (s_m, lag_m) in [(1,0),(3,0),(6,0),(12,1)]:
        raw = {}
        for t in universe:
            need s_m+lag_m+1 monthly closes through T (else skip)
            xs = excess return of t vs BIL over the window
            vol = vol_d[t] trailing-63d ending at T
            if not finite: skip t                    # <63d history: excluded
            raw[t] = sign(xs)/max(vol, 0.05)
        if raw: w += raw/sum|raw|; n_speeds += 1
    if n_speeds: w /= n_speeds                       # equal-weight sleeves
    if w has both signs: normalize legs to +0.5/-0.5
    elif one-sided: w /= |sum(w)|                    # unit net, gross 1.0
    emit w
eq_raw, turnover = execute_next_open(px, px, B_m, gamma=2bps)   # next-close
scale_d = clip(0.10 / trailing252d_vol(returns before d), 0.5, 2.0)
eq = cumprod(1 + r_d * scale_d); eq /= eq[0]         # quoted series
eq_feeadj = eq * (1-0.01)^(day/365.25); rebase to 1
```
