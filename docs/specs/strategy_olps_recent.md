# Implementation Spec — Recent OLPS: MAMR (2020), WMMR (thesis), MRvol (2024)

**File:** `strategy_olps_recent.py` (class `OLPSRecent`)
**Source:** three papers, all labeled RECONSTRUCTION FROM PAPER DESCRIPTION:
- Peng, "A Novel Online Portfolio Selection Strategy with Multiperiodical Asymmetric Mean Reversion" (MAMR), *Discrete Dynamics in Nature and Society*, vol. 2020, Article ID 5956146. Local PDF in `docs/literature/priority/`. (The paper's exact asymmetric transform was not recoverable; the two-slope rescaling is the file's labeled reconstruction of "asymmetric".)
- "Weighted Multivariate Mean Reversion" (WMMR), from the HKU Scholars Hub thesis "Online portfolio selection problems in portfolio management" (https://hub.hku.hk/handle/10722/332204). Implemented as OLMAR with a recency-weighted (linear) MA plus a robust median-anchor blend.
- Lin et al. (2024), "Online portfolio selection of integrating expert strategies based on mean reversion and trading volume" (MRvol). Implemented as a pool of OLMAR experts over window sizes, volume-z-score tilted, trailing-wealth combined.

**Replication status:** reconstruction (labeled, not verified against paper numbers).
**Spec scope:** all seven modes in `MODE_PARAMS`.

## 1. Modes

| Mode | Algorithm | w | eps | a_up / a_down (asym slopes) | robust_w | v_k (volume tilt) |
|---|---|---|---|---|---|---|
| `mamr` | MAMR asymmetric | 5 | 10.0 | 1.0 / 1.5 | — | — |
| `mamr_w10` | MAMR asymmetric | 10 | 10.0 | 1.0 / 1.5 | — | — |
| `mamr_symm` | MAMR symmetric (= OLMAR sanity check) | 5 | 10.0 | 1.0 / 1.0 | — | — |
| `wmmr` | WMMR weighted+robust | 5 | 10.0 | — | 0.3 | — |
| `wmmr_w10` | WMMR weighted+robust | 10 | 10.0 | — | 0.3 | — |
| `mrvol` | MRvol expert pool | (3,5,7,10) | 10.0 | — | — | 0.5 |
| `mrvol_novol` | MRvol experts, no volume tilt | (3,5,7,10) | 10.0 | — | — | 0.0 |

`mamr_symm` (a_up == a_down) collapses to plain OLMAR and is included as a
sanity check. `mrvol_novol` is the volume-tilt ablation.

## 2. Universe (exact tickers and roles)

⚠️ **No ticker roles are declared in the registry.** `MODE_REGISTRY` in this
file maps each mode name **directly to the `OLPSRecent` class**
(`MODE_REGISTRY = {k: OLPSRecent for k in MODE_PARAMS}`) — there are no
`{"universe": ...}` role dicts and no per-mode config dicts.
`from_registry(mode)` ignores the registry contents and calls
`OLPSRecent(mode=mode, **kwargs)` with the constructor default `index="sp500"`.
At run time: PIT S&P 500 members as of the panel's first date, intersected with
complete Open/Close history tickers in `data/sp500_ohlcv.parquet` (fallback
members at 1996-01-01 if `members_on` returns empty). Requires ≥2 tickers.

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from the self-loaded `data/<index>_ohlcv.parquet`.
- **Volume:** `df["Volume"]` from the same parquet, used **only** by MRvol modes
  (see §12 flag: when the runner supplies `(S, opens)` instead of the self-load
  path, `volumes=None` → unit volume → the tilt is neutralized).
- Signal uses close-to-close relatives; the state machines observe only data
  through close `t` when deciding `b_{t+1}`. No lookahead.

## 4. Signal computation (per day t)

**MAMR (`_MAMRState`):** predicted relative `x~ = mean(last w closes) / close_t`
(OLMAR-style), clipped to [0.2, 5.0], then the asymmetric rescale:
`x~' = 1 + a_up·(x~ − 1)` if `x~ > 1`, else `1 + a_down·(x~ − 1)`.
Then `_pa_update(b, x~', eps)`: `x_bar = b·x~'`; if `x_bar >= eps` → hold;
else `tau = (eps − x_bar)/||x~' − x_bar||²` (0 if denom < 1e-12);
`b ← simplex_proj(b + tau·(x~' − x_bar))`.

**WMMR (`_WMMRState`):** anchor = `(1 − robust_w)·(linearly-weighted MA(w))`
`+ robust_w·(median of last w closes)`, linear weights `1..w` normalized.
`x_pred = anchor / close_t` clipped to [0.2, 5.0]; same `_pa_update`.

**MRvol (`_MRvolState`):** experts = OLMAR(w) for `windows = (3, 5, 7, 10)`
(**hard-coded**, not mode-parameterized — §12 flag). Each expert's PA target is
volume-tilted: `z = clip((vol_t − mean(last 20 vols))/std, −3, 3)`,
`tilt = max(1 + v_k·z, 0.1)`, `b_e ← normalize(b_e·tilt)`. Meta-weights:
each expert's trailing-wealth ratio `w[-1]/max(w[0], 1e-12)` over a
`meta_win=60`-day window (wealth updated from *today's* realized relatives
for *tomorrow's* blend — no lookahead). Blend = Σ wt·b_e, then
`simplex_proj`. Requires `len(hist) >= max(windows)+20` (30 days) before
trading; otherwise holds uniform. Note: the MRvol state keeps its own
`expert_b` and does **not** consume the engine's `b_tgt` except as ignored input.

## 5. Portfolio construction

All states return simplex vectors — **long-only, fully invested**.
MRvol experts start uniform; `_pa_update` passive when `b·x_pred ≥ eps`.

## 6. Tie-breaking and comparison-edge summary

- MAMR asymmetric branch: predicted relatives exactly 1.0 take the down-slope
  branch (`x_pred > 1.0` is strict).
- MRvol meta-weights: experts with zero/negative wealth are guarded by
  `max(..., 1e-12)`; `wts` renormalized — no ordering effect.
- No cross-asset ranking; universe order has no effect.

## 7. Costs

`gamma = 0.0002` (2 bps): `r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`,
`turnover = Σ|b_next − b_open| / 2`.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 30` trading days held uniform `1/n` (MAMR/WMMR
  states do **not** observe during warmup in this file — unlike most OLPS
  files, there is no state-stepping in the warmup loop; MRvol additionally
  needs 30 history days before its first blend).
- **Rebalance:** daily, **next-open**: `b_{t+1}` decided at close `t`;
  overnight on old weights; trade at `open_{t+1}` paying gamma; intraday on
  new weights.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; the strategy
  **self-loads** `data/<index>_ohlcv.parquet`. No `prepare_panel` override;
  the runner's default panel contract is effectively moot. `run(S, opens)`
  with `opens` supplied routes to `_run_open(S, opens)` **without volume**.
- Result: `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

Own numbers recorded in the docstring (observed, 2015–2026, sp500, 2bps,
open execution):
- `mamr_w10`: **38.01% CAGR / 0.819 Sharpe / −74.82% MaxDD**
- `mrvol_novol`: **36.29% / 0.805 / −75.97%**
- `wmmr_w10`: **32.18% / 0.768 / −74.26%**
No figures recorded for `mamr`, `mamr_symm`, `wmmr`, `mrvol` —
**not recorded in docstring — re-run before quoting**. Per-mode validation:

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
verified to reproduce the honest next-open equity_net to machine
precision; MaxDD identical to the Oct 12 standalone validation, CAGR
within 0.07pp):

- `mamr`: **14.88% CAGR / −81.67% MaxDD** (before: 12.50% / −75.59%).
- `mamr_symm`: **13.99% CAGR / −81.63% MaxDD** (before: 11.92% / −74.27%).
- `mamr_w10`: **37.94% CAGR / −74.82% MaxDD** (before: 34.39% / −78.28%).
- `mrvol`: **18.97% CAGR / −82.31% MaxDD** (before: 20.92% / −85.58%).
- `mrvol_novol`: **36.23% CAGR / −75.97% MaxDD** (before: 30.92% / −80.28%).
- `wmmr_w10`: **32.12% CAGR / −74.26% MaxDD** (before: 29.54% / −80.37%).
`research/olps_recent_20261012.csv`.

## 10. Known deviations from the papers

1. **Execution:** next-open vs papers' close-to-close.
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not the papers' small
   benchmark datasets.
3. **MAMR:** the exact asymmetric transform was not recoverable; the two-slope
   rescaling is a labeled reconstruction.
4. **WMMR:** reconstruction of "multivariate robust estimates" as a
   linearly-weighted MA + median-anchor blend.
5. **MRvol:** volume data from our OHLCV panel; expert pool over window sizes
   with trailing-wealth weighting is the reconstruction of "expert opinion
   pool by adjusting the window size."
6. **Warmup:** 30 days uniform; papers specify none.

## 11. Pseudocode

```
INPUT: self-loaded Open/Close/(Volume) panel (data/<index>_ohlcv.parquet)
U = PIT sp500 members at panel start ∩ complete open+close history tickers
state = MAMR(w,eps,a_up,a_down) | WMMR(w,eps,robust_w) | MRvol(eps,v_k)
hold uniform for first 30 days
for each day t from 30 to T-2:
    if mrvol: b_next = state.step(X[t-1], P[t], V[t], b_tgt)      # own expert pool
    else:     b_next = state.step(X[t-1], P[t], b_tgt)            # b_tgt threaded through
    overnight = open_{t+1}/close_t; trade at open, gamma cost
    intraday  = close_{t+1}/open_{t+1}; hold b_next
    b_tgt = b_next
r_net(d) = (overnight*intraday - 1) with (1 - gamma*turnover) drag
```

## 12. Notes / ambiguity flags

- ⚠️ **Registry shape (follow the code):** `MODE_REGISTRY` maps mode names to
  the class object, not config dicts. Builders and the runner must not expect
  `MODE_REGISTRY[mode]["tickers"]` here — it does not exist. `from_registry`
  takes only `mode` (+ kwargs forwarded to the constructor).
- ⚠️ **MRvol volume path:** `run(S, opens)` (runner-supplied panel) passes
  `volumes=None` → `V = np.ones_like(P)` → volume z-scores are exactly 0 →
  **the volume tilt is silently neutralized** (`tilt = 1`) on the runner path.
  Only the self-load path (`opens=None`) carries real volume. Mark "needs review."
- ⚠️ **MRvol expert windows `(3, 5, 7, 10)` and `meta_win=60` are hard-coded**
  in `_MRvolState.__init__`; `MODE_PARAMS` varies only `eps` and `v_k`.
- ⚠️ **MRvol ignores its `b_prev`/`b_tgt` input** — the state maintains its own
  expert portfolios; the engine's threaded `b_tgt` is accepted but unused.
- Module `__main__` block: flat-price unit test (all modes hold uniform on
  constant prices).

## Quarantined modes (Oct 31, 2026)

wmmr moved to `research/sandbox/sandbox_strategy_olps_recent.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
