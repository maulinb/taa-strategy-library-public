# Implementation Spec — Breadth Momentum + HMM Regime Detection (Chua 2026)

**File:** `strategy_breadth_hmm.py` (class `BreadthHMMTactical`)
**Source:** Vivien Pei Wen Chua (Meadowfield Capital), "Breadth Momentum
and Hidden Markov Regime Detection: A Composite Signal for Tactical
Equity Allocation", SSRN 6965179 (25 March 2026).
https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6965179
**Replication status:** faithful re-implementation of the paper's
composite strategy and its two single-signal decompositions; labeled
deviations D1–D6 (see §12).
**Validation:** paper Table 2 (2004–2025, monthly): composite 12.15% /
0.72 / −23.14% / 12.88% defensive; breadth-only 11.40% / 0.72 / −22.03%;
HMM-only 11.22% / 0.70 / −23.14%. Ours (daily, 2003-02→2026-10):
composite 12.16% CAGR (matches); breadth_only 10.33%; hmm_only 7.57%
(GAP — see §12/DRAWDOWN). MaxDD ~−40% (monthly recompute), not the
paper's −23% — NOT a daily/monthly artifact; likely sample start
(2003 vs 2004), data vintage, or defensive-leg timing.
**Spec scope:** the three registry modes below.

## 1. Modes

| Mode | Gate | Rule when bearish | Rule when bullish |
|---|---|---|---|
| `composite` | AND: breadth bear **and** HMM bear | TLT if TLT 3m return > 0, else cash | Top-3 by 6m momentum, equal-weight |
| `breadth_only` | breadth bear only | same defensive leg | same equity sleeve |
| `hmm_only` | HMM bear only | same defensive leg | same equity sleeve |

`hmm_only` is a documented weak mode (see §12) — keep for the ablation,
do not use standalone.

## 2. Universe (exact tickers and roles)

- **Equity universe (19 country ETFs):** `SPY, EWC, EWU, EWG, EWQ, EWI,
  EWP, EWN, EWD, EWL, EWJ, EWA, EWH, EWS, EWZ, EWW, EWY, EWT, EZA`
  (fixed `UNIVERSE_19` order; excludes regional aggregates EFA/EEM/VGK
  and US sectors).
- **Defensive bond role:** TLT. **Cash ETF role:** BIL — but the strategy
  books cash to a synthetic `_CASH` column (leading underscore so the
  runner's ticker regex never mistakes it for a downloadable ticker).
- Ticker roles come from each mode's `tickers` dict
  (`universe` / `defensive_bond` / `cash_etf`).

## 3. Data inputs and point-in-time timing

- **Country panel** (self-loaded): `data/country_etf_panel.parquet` —
  dividend/split-adjusted `Adj Close` (signals/returns), raw `Close`,
  and `Open` adjusted by the factor `Adj Close / Close` (for next-open
  execution). Built by `data/pull_country_etf_panel.py`.
- **Yields** (self-loaded): `data/country_etf_yields.parquet` —
  `TNX_10Y`, `IRX_3M` — reindexed to trading days and forward-filled.
- **Cash:** daily BIL gross where available; pre-BIL (before May 2007) a
  synthetic series from FRED monthly DTB3:
  `(1 + DTB3_ffill/100)^(1/252)`, read from `data/fred_cache.csv`
  (labeled deviation D1).
- **Common valid period:** the 19-ETF intersection (EZA binds from Feb
  2003); `raise` if < 500 days.
- All features/signals use data ≤ the signal date (causal); the HMM
  walk-forward never sees future data.

## 4. Signal computation (per month-end T)

Month-end = last trading day of each calendar month (computed by
comparing consecutive `to_period("M")` values positionally).

**Breadth gate (6-month = 126 trading days):**
- `r6m_i(T) = P_i(T)/P_i(T−126) − 1` per ETF (adjusted closes).
- `breadth_bear(T) = (fraction of the 19 with r6m > 0) < 0.5` — strictly
  less than one half ("median state of the universe").

**Equity sleeve:** `top3(T)` = ETFs with
`r6m.rank(axis=1, ascending=False) <= 3` (rank method = pandas default
`average`; exact ties share an average rank, so a tie at the boundary
can admit more than 3 names — they split equally regardless).

**Defensive leg:** `use_tlt(T) = (TLT 63d return > 0)` at T
(`TLT(T)/TLT(T−63) − 1`, strictly; NaN → False).

**HMM gate (time-series regime on the equal-weighted 19-ETF basket):**
- Daily features (basket-level): 1d return; 21d realized vol (annualized,
  ×√252); 63d return; 126d drawdown vs 126d rolling max; 21d change in
  TNX_10Y; slope = TNX_10Y − IRX_3M.
- Walk-forward: refit every 252 trading days (12 months). Training
  window = trailing 1260 days (5y); **expanding from a 252d minimum**
  until 5 years exist (D2 — the paper is silent on the pre-2008 warmup).
  Fit: 3-state Gaussian HMM via `fit_gaussian_hmm(Xs, 3, n_restarts=3,
  max_iter=100, seed=signal-position)`, on z-scores using the training
  window's own mean/std (causal, fixed at each refit — D3).
- **Risk-off identification (D4):** evaluated on UNstandardized training
  means; primary key = argmax of the 21d-vol mean; tie-break = argmin of
  the 1d-return mean. (Paper: "highest mean realized volatility and
  lowest mean return".)
- Filtered posterior: `forward_filter` over the trailing 252 days ending
  at T with the CURRENT (possibly stale ≤ 12 months) parameters;
  `hmm_bear(T) = (P(risk-off at T) >= 0.5)`; NaN (warmup/insufficient
  data) → False. The 0.5 threshold is the paper's "natural decision
  boundary".
- Refits are warm-started in code only by a commented-out stub — in
  practice every refit is a cold restart (seeded by signal position).

**Composite gate:** `bear(T)` = breadth_bear ∧ hmm_bear
(`composite`); breadth_bear (`breadth_only`); hmm_bear (`hmm_only`).

## 5. Portfolio construction (per month-end T)

- If `bear(T)`: 100% TLT if `use_tlt(T)`, else 100% `_CASH`.
- Else (bullish): 1/3 each to the top-3 momentum ETFs; if no qualifier
  (all NaN ranks) → 100% `_CASH`.
- Weights always sum to 1.0 by construction; daily weights are the
  month-end targets forward-filled.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Breadth 50% boundary | Strict `< 0.5` → bear; exactly 0.5 = bullish |
| HMM posterior | `>= 0.5` → bear (inclusive); NaN → bullish |
| Risk-off state ties | Max vol first; ties → lowest mean return |
| Top-3 ties | `rank(average) <= 3` — boundary ties admit extra names, split equally |
| TLT 3m gate | Strict `> 0`; NaN → cash |
| HMM warmup (insufficient training data) | Posterior NaN → bearish vote = False |

## 7. Gates/filters

The two regime gates (§4) are the strategy; there is no third filter.
The paper's documented OR-combination over-defends and is not used.

## 8. Warmup, validity, and start of track record

- **Common-history warmup:** Feb 2003 (EZA inception) + HMM training
  (min 252d expanding → 1260d rolling) + 126d momentum + 126d drawdown
  features. First signal dates only once HMM posteriors are available.
- Pre-first-signal rows are 100% `_CASH` (honest starting position) and
  then **trimmed** — B/X start at the first signal date, so no warmup
  allocation ever appears in the output.
- **Panel contract (Oct 18, 2026) — CODE FOLLOW-UP PENDING:** functionally
  **self-loading** — `run(S)` ignores the runner's panel entirely and
  builds everything from the parquet/yield/FRED caches. The runner's
  default trim is a no-op on this strategy (it trims a panel the strategy
  never reads). Recommended: declare `SELF_LOADING = True` explicitly so
  `prepare_panel` returns the panel untouched by contract rather than by
  accident; the attribute is currently absent. Runner/strategy change →
  branch + PR + Maulin's merge per §7.1. DO NOT modify code in this task.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Positions change only on the trading day after
  a month-end signal.
- **Execution — next-OPEN (not next-close):** the execution day *e* is
  the trading day right after signal date *s*. Returns on *e* are
  decomposed into overnight and intraday legs:
  `K = w_old · o_vec` (old portfolio's overnight return, o = open[e] /
  close[s]); `X'[e,a] = 1 + K·(c_e[a] − 1) + (K − 1)` where
  c_e[a] = close[e,a] / open[e,a]. The cash leg splits its daily gross
  √-across overnight/intraday. Zero transaction costs (paper's baseline;
  the 3/5/10bps robustness variants are not replicated — D5).
- 6-month momentum = 126 trading days; 3-month = 63 trading days (D6).
- Between signals, weights are held constant (forward-filled).

## 10. Worked example (`composite`)

Month-end T = 2008-09-30. 17 of 19 ETFs have negative 126d returns →
breadth fraction positive = 2/19 = 10.5% < 50% → breadth_bear = True.
HMM: filtered P(risk-off) = 0.83 ≥ 0.5 → hmm_bear = True. AND → bear.
TLT 63d return = +4.2% > 0 → 100% TLT from the next trading day's open.
In a counterfactual where the HMM posterior were 0.2, the AND gate stays
bullish and the portfolio holds the top-3 6m-momentum countries at 1/3
each — this is the paper's core claim: composite defensive time 14.4%
vs 31.2% / 28.4% for the single gates.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_breadth_hmm.py`):

- `composite`: **12.16% CAGR / 0.58 Sharpe / −45.13% MaxDD**
  (2003-02-28 → 2026-10-14).
- `breadth_only`: **10.33% CAGR / 0.51 Sharpe / −47.54% MaxDD**
  (2003-02-28 → 2026-10-14).
- `hmm_only`: **7.58% CAGR / 0.40 Sharpe / −45.09% MaxDD**
  (2003-02-28 → 2026-10-14).

The composite CAGR matches the paper's 12.15%; the MaxDD gap
(−45% vs paper −23%) is under investigation (sample start, vintage, or
defensive-leg timing — not a daily/monthly artifact). The hmm_only CAGR
gap (7.58% vs paper 11.22%) is a RED FLAG — do not use standalone.

## 12. Known deviations from the paper

1. **D1 — pre-2007 cash:** paper uses FRED 3m T-bill before BIL's May
   2007 inception; we synthesize daily cash from monthly DTB3 (ffill),
   not the paper's exact series. Post-2007 uses BIL.
2. **D2 — HMM warmup:** expanding window (min 1y) until 5y of data exist,
   then rolling 5y; the paper never explains the pre-2008 warmup.
3. **D3 — feature standardization:** z-scores with training-window
   mean/std (causal, fixed per refit); the paper does not mention
   scaling (needed: without it the yield features dominate k-means++
   init).
4. **D4 — risk-off identification:** argmax vol, tie-break argmin return,
   on unstandardized training means.
5. **D5 — costs:** zero (paper's baseline; its 3/5/10bps robustness not
   replicated).
6. **D6 — day counts:** 6m = 126 trading days, 3m = 63 trading days.
7. **hmm_only underperformance** (7.57–7.58% vs paper 11.22%): annual
   attribution — 2011 −32.0% (missed the US-downgrade/European-debt
   bear while bullish), false-positive bear years 2019 −6.5% and 2024
   −3.9% (defensive in strong bulls). Suspected: risk-off state
   identification (D4) vs the paper's. The composite is unaffected (AND
   rule masks it).

## 13. Pseudocode

```
INPUT: country panel (adj closes, opens), yields, DTB3
px = 19-ETF common-history closes (>= 500 days)
sig_dates = last trading day of each calendar month
r6m = px/px.shift(126) - 1
breadth_bear[T] = (mean(r6m(T) > 0) < 0.5)
top3[T] = (r6m.rank(axis=1, ascending=False) <= 3)
use_tlt[T] = (TLT(T)/TLT(T-63) - 1 > 0)
# HMM (if gate in {and, hmm}):
basket = px.mean(axis=1)
features = [ret1d, vol21_ann, ret63d, dd126, dtnx21, slope]
for each T in sig_dates (chronological):
    if first or >= 252 days since last refit:
        train = trailing up-to-1260 days (>= 252d), drop NaN rows
        standardize with train mean/std; fit 3-state Gaussian HMM
            (n_restarts=3, max_iter=100, seed=position)
        risk_off = argmax(train vol mean), tie-break argmin(train ret mean)
    Xf = trailing 252 days to T, standardized with CURRENT train mean/std
    post = forward_filter(Xf, params); hmm_bear[T] = (post[-1, risk_off] >= 0.5)
bear[T] = breadth_bear & hmm_bear   # composite; single gates for other modes
W[T] = 100% TLT if bear and use_tlt; 100% _CASH if bear and not use_tlt;
       1/3 top3 momentum ETFs if bullish
B = W ffill'd to daily from first signal date; pre-signal rows trimmed
X' on execution days: next-open decomposition (K overnight factor); else close-to-close
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
(1) `rank()` default method='average' means boundary ties can admit >3
names — spec'd as coded; (2) the warm-start `init` stub is dead code —
every refit is a cold restart, spec'd as such; (3) the hmm_only CAGR gap
vs the paper is a known red flag documented in §11/§12, not a spec
ambiguity.
