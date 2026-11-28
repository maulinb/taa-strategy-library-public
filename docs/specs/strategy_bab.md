# Implementation Spec — Betting Against Beta (Frazzini & Pedersen 2014)

**File:** `strategy_bab.py` (class `BettingAgainstBeta`)
**Source:** Frazzini, A. & Pedersen, L.H. (2014), "Betting Against Beta",
*Journal of Financial Economics* 111(1): 1–25.
**Replication status:** labeled reconstruction (paper: 1968–2012 CRSP universe,
rank-weighting across ALL stocks, 1y betas with Dimson/3-day illiquidity
correction, beta-1 leverage both legs; ours: 2015+ PIT S&P 500, decile legs +
rank-weighting WITHIN each leg, plain 252d daily beta — same beta-1 leverage
rule). Numeric match not expected; the paper's US-stock BAB Sharpe ~0.72 is the
sign-of-bet target.
**Spec scope:** all 4 modes in `MODE_PARAMS` (`MODE_REGISTRY` maps mode name →
the `BettingAgainstBeta` class; `from_registry` reads parameters from
`MODE_PARAMS`).

## 1. Modes

| Mode | `hedge` | `signal` | Construction |
|---|---|---|---|
| `longshort` | `True` | `"beta"` | Paper-style: long low-beta decile / short high-beta decile, rank-weighted within legs, each leg levered to ex-ante \|beta\| = 1 |
| `longshort_reframed` | `"gated"` | `"beta"` | Regime-gated hedge (our Oct 2026 approach-B reframe): short high-beta leg only in defensive regimes (SPY month-end close < 200d MA, PIT); in bull regimes the levered low-beta long leg runs unhedged |
| `longonly_lowbeta` | `False` | `"beta"` | Long-only low-beta decile, equal weight |
| `longonly_lowvol` | `False` | `"vol"` | Long-only low absolute-volatility decile, equal weight (robustness) |

Constants: `BETA_WINDOW = 252`, `MIN_OBS = 200`, `MIN_ELIGIBLE = 100`,
`MIN_LEG_BETA = 0.10` (leverage guard), `GAMMA = 0.0002` (2bps half-turnover,
from `stock_pit`). Declared `min_history_months=13`. Registry tickers: `{}` for
every mode — the universe is dynamic PIT membership, not a ticker list.

## 2. Universe (exact tickers and roles)

The traded universe is **dynamic**: point-in-time S&P 500 membership from
`data.investable_universe.members_on("sp500", date)` at each month-end, filtered
to names with price coverage and ≥ 200/252 daily observations. Beta benchmark:
SPY (from `data/taa_prices.csv`). Prices: `sp.load_ohlcv()` (self-loaded —
`stock_pit` OHLC cache). No fixed traded tickers; per-algorithm roles are only
the empty `tickers` dict.

**Coverage caveat:** delisted ever-members missing from history cannot be
traded — CAGRs are upper bounds.

## 3. Data inputs and point-in-time timing

- **Prices:** `sp.load_ohlcv()` → `closes`, `opens` (self-loaded; the runner
  panel `S` is ignored — `run(S=None)` signature).
- **Benchmark:** SPY daily closes from `data/taa_prices.csv`, weekdays only.
- **Fundamentals:** none (price-based betas only).
- **Signal calendar:** monthly — `months = sp.monthly_index()` (month-ends).
- **No lookahead:** betas use trailing-252-trading-day windows ending at T;
  the reframed 200d MA gate is causal; execution is next-open (§9).

## 4. Signal computation (per month-end T)

For each month-end T:

1. `members` = PIT S&P 500 members at T present in the closes columns; skip if
   empty.
2. `win` = last 252 trading days of closes through T; skip if `< 200` rows.
3. Eligible = members with ≥ 200 non-NaN closes in the window; skip if
   `< 100` eligible (no thin-cross-section months).
4. `R` = daily pct returns of eligible; `m` = SPY daily pct returns aligned to
   R's index; skip if `< 200` valid market obs. Drop any stock with ANY NaN
   return in the aligned window; skip if `< 100` remain.
5. `beta` = OLS beta vs SPY: `((R − R̄)ᵀ(m − m̄)) / Σ(m − m̄)²` (plain
   covariance/variance — no Dimson correction; labeled choice: S&P 500 names
   are liquid).
6. `beta_s = 0.5·beta + 0.5` — Vasicek-style shrinkage toward 1.0 for
   LEVERAGE SCALING only (the paper shrinks 0.6/0.4; ours 0.5/0.5 — labeled).
   Ranking uses raw betas (shrinkage is monotonic, ranks identical). Without
   shrinkage the bottom-decile daily beta averages 0.29 and hits −0.41,
   implying 4–133× long-leg leverage.
7. `vol` = `R.std() × √252` (for the `longonly_lowvol` sort key).
8. Sort ascending by `beta` (signal="beta") or `vol` (signal="vol");
   `d = max(1, n // 10)` (decile size); `longs` = first d.
9. **Rank-distance weights within each leg:** `ranks = 1..n` over the sorted
   key; `z = |rank − (n+1)/2|`; `wl = z[longs]/z[longs].sum() / beta_L*` where
   `beta_L*` = mean shrunk beta of the longs (`beta_L_raw` = mean raw beta,
   recorded for diagnostics). For `longshort`: `shorts` = last d;
   `beta_S*` = mean shrunk beta of shorts; **leverage guard:** skip the month
   if `beta_L* ≤ 0.10` or `beta_S* ≤ 0.10` (backstop; never binds after
   shrinkage); `ws = −z[shorts]/z[shorts].sum() / beta_S*`.
   `B[T, longs] = wl`, `B[T, shorts] = ws`. Typical gross ≈ 2.0–2.5×
   (`1/beta_L* + 1/beta_S*`); beta-neutral by construction (ex-ante).
10. **Reframed gate:** `hedge_on = True` for `longshort`. For
    `longshort_reframed`: `hedge_on = (SPY[T] < MA200[T])` with MA200 on the
    clean weekday SPY series (`rolling(200, min_periods=200)`); if the MA is
    NaN → `hedge_on = False`. When the hedge is gated off, the book runs the
    paper's levered low-beta long leg `wl` unhedged (guard: skip if
    `beta_L* ≤ 0.10`); the gated-off short notional sits in implicit cash.
11. **Long-only modes:** `B[T, longs] = 1/len(longs)` (plain equal weight,
    fully invested).

Per-month diagnostics recorded in `_diag[T]`: `(n_elig, beta_L_raw, beta_L,
beta_S, gross)`.

## 5. Portfolio construction (per month-end T)

- **longshort:** dollar-weighted deciles with gross `1/beta_L* + 1/beta_S*`
  (≈2.0–2.5× typical); NO financing cost on leverage, NO short rebate (engine
  semantics — wealth evolves as `1 + Σ w_i·(rel_i − 1)` with cash at zero;
  labeled).
- **longshort_reframed:** same when hedged; levered long-only (`gross =
  1/beta_L*`) when the gate is off.
- **longonly_***: fully-invested equal-weight decile.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Decile cut | `d = max(1, n//10)`; first/last d of the ascending sort (boundary ties broken by sort stability) |
| Rank weights | `z = |rank − (n+1)/2|`, normalized within leg; a zero `z` sum is impossible for d ≥ 1 |
| Leverage guard | skip month if shrunk leg beta ≤ 0.10 |
| Reframed gate | strict `SPY < MA200`; equality or NaN MA → hedge OFF |
| Thin cross-section | `< 100` eligible → skip month |

## 7. Gates/filters

- Eligibility: PIT member + price coverage + ≥200/252 obs; ≥100 eligible stocks.
- Leverage guard (`MIN_LEG_BETA = 0.10`).
- Reframed regime gate (SPY < 200d MA → hedge on).
- Costs: 2bps half-turnover at each rebalance; no leverage financing / no short
  rebate (labeled engine limitation).

## 8. Warmup, validity, and start of track record

- **Warmup:** 252 trading days for beta estimation (declared
  `min_history_months=13`); months failing any eligibility guard emit zero
  weights (skipped). `run()` raises `ValueError` if NO month ever signals.
- **Track record start:** first traded month-end's next open; reference start
  **2015-11-02** (price panel from 2015).
- **Panel contract (Oct 18, 2026):** SELF-LOADING — `run()` ignores the runner
  panel entirely (`sp.load_ohlcv()` + `taa_prices.csv`); the runner's pre-trim
  is irrelevant. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (fresh beta sorts each month-end).
- **Execution:** honest **next-open** via the local `execute_next_open_hedged`
  — a fork of `stock_pit.execute_next_open` documented in the file: the shared
  engine forces every non-neutral book to net ±1, which would destroy the
  paper's gross-leverage structure, so the fork keeps the engine's wealth
  evolution and per-leg drift renormalization but preserves `B_m` weights as
  signaled. Signal at month-end T trades at the **open** of the next trading
  day (`searchsorted(T, side="right")`); the old book earns close→open;
  `gamma × half-turnover` charged at the trade; the new book earns open→close;
  per-leg drift renormalization between trades. Leading pre-signal period
  trimmed; `res.equity_net` / `res.daily_turnover` set on the result.

## 10. Worked example

Month-end T (illustrative): 420 eligible stocks. Sorted by beta ascending;
`d = 42`. Bottom-42 mean raw beta 0.35 → shrunk `beta_L* = 0.675`;
top-42 mean shrunk `beta_S* = 1.45`. Rank-distance weights: the most extreme
low-beta stock (rank 1, z = 209.5) gets the largest long weight;
`wl` sums to `1/0.675 ≈ 1.48×`; `ws` sums to `−1/1.45 ≈ −0.69×`; gross ≈ 2.17×.
`longshort` holds this from the next open for a month, paying 2bps on the
half-turnover. `longshort_reframed` in a bull month (SPY ≥ 200d MA) holds only
the 1.48× long leg.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File); 2015-11-02 → 2026-10-09, monthly rebalance, next-open, 2bps
half-turnover, no financing cost / no short rebate:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `longshort` | −11.72% | −0.38 | −82.05% (avg gross 2.35×, TO 3.2×/yr) |
| `longshort_reframed` | −0.87% | −0.04 | −48.50% |
| `longonly_lowbeta` | 6.13% | 0.41 | −32.95% (TO 1.3×/yr) |
| `longonly_lowvol` | 6.68% | 0.46 | −34.49% (TO 1.4×/yr) |

vs SPY 14.57% / 0.86 / −33.72% over the same window. CONTEXT (Oct 2026): an
independent replication of the paper's own BAB on AQR official factor data
1931–2025 finds BAB Sharpe 0.70 (vs the paper's 0.78) — the academic factor did
NOT die. Our longshort failure is specific to THIS construction (S&P 500
large-cap universe, decile concentration vs the paper's full-cross-section rank
weighting, 2015–2026 mega-cap-concentration window) — a documented negative;
do NOT promote the longshort mode. (Strategy-specific:
`data/bab_validation_20261011.csv`.)

## 12. Known deviations from the paper

1. Decile legs vs the paper's full-cross-section rank weighting (paper holds
   ALL stocks sign(z)-weighted; we hold only extreme deciles).
2. S&P 500 large-cap universe (2015+) vs CRSP all-stocks (1968–2012); no
   Dimson correction (large caps liquid — labeled).
3. Vasicek-style shrinkage 0.5/0.5 toward 1.0 for leverage scaling (paper:
   0.6/0.4) — paper-adjacent, labeled.
4. No leverage financing cost / no short rebate (engine limitation — labeled).
5. `longshort_reframed` and the long-only modes are our additions/robustness
   variants, not in the paper.

## 13. Pseudocode

```
INPUT: closes/opens = sp.load_ohlcv(); spy_d = taa_prices.csv SPY, weekdays
months = sp.monthly_index()
for each month-end T:
    members = PIT sp500 members at T ∩ closes.columns
    win = closes.loc[:T].tail(252); need >= 200 rows
    elig = members with >= 200 non-NaN closes in win; need >= 100
    R = pct_change of elig; m = spy pct_change aligned; need >= 200 valid m obs
    drop stocks with any NaN return in aligned window; need >= 100
    beta = ((R-R̄)ᵀ(m-m̄)) / Σ(m-m̄)²            # OLS, no Dimson
    beta_s = 0.5*beta + 0.5                      # shrinkage, leverage only
    vol = R.std()*sqrt(252)
    key = beta or vol, ascending; n = len; d = max(1, n//10)
    longs = first d; z = |rank - (n+1)/2|
    wl = z[longs]/z[longs].sum() / mean(beta_s[longs])
    hedge_on = True; if reframed: hedge_on = (spy[T] < MA200[T]) (strict; NaN->False)
    if hedge_on and hedge mode:
        shorts = last d; beta_S = mean(beta_s[shorts])
        if beta_L <= 0.10 or beta_S <= 0.10: continue
        ws = -z[shorts]/z[shorts].sum() / beta_S
        B[T] = wl on longs, ws on shorts
    elif reframed and not hedge_on:
        if beta_L <= 0.10: continue
        B[T, longs] = wl                          # levered long, unhedged
    else:  # long-only
        B[T, longs] = 1/len(longs)
# Execution: execute_next_open_hedged — trade each signal at next open,
# 2bps half-turnover, per-leg drift renormalization, no net ±1 renormalization
```
