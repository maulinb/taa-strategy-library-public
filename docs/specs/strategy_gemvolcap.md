# Implementation Spec — GEM Dual Momentum + Vol Cap + Put Hedge (gemvolcap)

**File:** `strategy_gemvolcap.py` (class `GemVolCap`)
**Source:** https://github.com/donjuanbonbon/dual-momentum-bot (README +
STRATEGY_MOMENTUM.md; repo has since moved to
TheEvidenceDesk/Dual-Momentum-Bot). Core = Antonacci-style dual momentum;
the vol cap and put hedge are the repo author's own additions. Academic
basis of the core: Antonacci, "Risk Premia Harvesting Through Dual
Momentum" (2012/2014).
**Replication status:** FAITHFUL PORT of the repo's three rules; the put
hedge is a **LABELED RECONSTRUCTION-WITH-PROXY** (Black-Scholes-modeled,
no options data in the library — see §4).
**Spec scope:** both modes in `GEMVOLCAP_MODE_REGISTRY` (with top-level
`MODE_REGISTRY` alias).

## 1. Modes

| Mode | Put hedge | Label |
|---|---|---|
| `gemvolcap_base` | No | GEM dual momentum + 10%/yr vol cap (no put hedge) |
| `gemvolcap_putproxy` | Yes | Base rules + monthly-rolled, BS-modeled 10%-OTM protective put |

Identical signal, vol cap, and universe; they differ only in the put-hedge
overlay (§4).

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict (shared `_TICKERS`, identical for both modes):

| Role | Ticker | Use |
|---|---|---|
| `us` | SPY | US stocks — relative-momentum leg |
| `intl` | EFA | international stocks — relative-momentum leg |
| `bills` | BIL | vol-cap remainder parking (and pre-inception fallback) |
| `shield` | AGG | crash shield when no equity beats T-bills |
| `cash_signal` | SHY | T-bill hurdle for the absolute-momentum test |

⚠️ DOCUMENTED DEVIATION: the absolute-momentum hurdle uses SHY (1–3Y
Treasury, history from Jul 2002) because BIL only starts May 2007 and a
252-day T-bill window would otherwise delay the start past the GFC. The
vol-cap remainder still parks in BIL.

DATA_SOURCES declares yahoo: AGG, BIL, EFA, SHY, SPY; csv:
gemvolcap_validation.csv, taa_prices.csv (the latter is the strategy's
own price source in `__main__`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes. In `__main__`/standalone use (`run(None)`), the
  strategy loads **its own panel** from `data/taa_prices.csv` (weekday rows
  only). Via the runner, `run(S)` uses the runner's panel S.
- **Signal calendar:** last daily observation on or before each month-end
  (`px_daily.index[px_daily.index <= rdate].max()` — strictly no lookahead).
- **Momentum window:** 252 trading days on daily closes:
  `mom = s / s.shift(252) - 1`.
- **Vol windows:** realized annualized vol on each ticker's own dropna'd
  series (the panel carries market-holiday NaN rows, which would otherwise
  poison a rolling window): 63-day window for the vol cap, 21-day window
  for put pricing.
- **Inception guard:** `first_valid[role]` = first valid close per role.
  The crash shield (AGG, Sep 2003) can be signaled by the longer SHY-based
  momentum history before AGG exists — in that case the shield falls back
  to BIL ("never hold an asset before its inception").

## 4. Signal computation (per month-end decision date d)

**Dual momentum (Antonacci rules 1):**
- `r_us` = SPY 252d return, `r_it` = EFA 252d return, `r_cs` = SHY 252d
  return (all must be finite, else skip the month).
- If `r_us > r_cs` and `r_us >= r_it` → chosen = SPY (ties vs EFA go home
  to SPY).
- Elif `r_it > r_cs` and `r_it > r_us` → chosen = EFA.
- Else → chosen = AGG (the crash shield — still earns bond carry).
- If `d < first_valid[chosen role]` → chosen = BIL instead.

**Vol cap (rule 2):** scale = min(1, 0.10 / v), where v = trailing-63d
annualized realized vol of the chosen asset; v invalid or ≤ 0 → scale 1.0.
`VOL_TARGET = 0.10` (10%/yr), hard no-leverage cap (scale ≤ 1.0). The chosen
asset gets `scale`; BIL gets `1 − scale`. Monthly weights asserted to sum to
1.0 (atol 1e-10) on active months.

**Put hedge (rule 3, `gemvolcap_putproxy` only — LABELED PROXY):**
while the chosen role is `us` or `intl` (never while the crash shield is on):
- Each month-end, "buy" a 1-month 10%-OTM protective put: strike = 0.90 ×
  decision close, expiry at the next decision date, held to expiry, rolled
  monthly.
- Repriced **daily** with Black-Scholes (European put, r = 0) at
  σ = 1.15 × trailing-21d realized vol (the 1.15× is a skew markup mirroring
  the source repo's own markup on option prices).
- When the equity leg is EFA, the put is written on **SPY** (the repo's beta
  proxy — "not perfectly matched").
- The put's daily mark-to-market P&L is added to the **held leg's** return
  column (not the hedge ticker's — otherwise, for EFA legs, the weight sits
  on EFA and the P&L added to SPY's column would be multiplied by zero
  weight and lost). Entering the portfolio return scaled by the vol-capped
  equity weight `w_eq`.
- All inputs are causal: strike, premium vol, and weight fixed at the
  decision date; daily repricing uses only past prices plus the day's own
  close.

## 5. Portfolio construction (per month-end)

- Monthly target: `scale` on the chosen asset + `(1 − scale)` on BIL.
- `gemvolcap_putproxy` additionally accrues the modeled put P&L onto the
  equity leg's daily return (crash months gain from the mark-to-market
  explosion; calm months bleed the premium).
- No leverage ever (scale ≤ 1.0); no borrowing.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| SPY vs EFA relative leg | SPY wins ties (`r_us >= r_it`); EFA needs strict `r_it > r_us` |
| Absolute filter | strict `r_x > r_cs`; equality → crash shield (AGG) |
| Missing/non-finite momentum | month skipped (no target emitted) |
| Vol scale | `min(1, 0.10/v)`; v ≤ 0 or NaN → 1.0 |
| Pre-inception shield | AGG replaced by BIL before AGG's first valid close |

## 7. Gates/filters

The absolute-momentum filter (winner must beat SHY's 252d return) is the
regime gate; the vol cap is the position-size gate; the put proxy is the
crash overlay. No Sahm gate or trend filter in this file.

## 8. Warmup, validity, and start of track record

- Constructor: `min_history_months=12`.
- The first emitted month-end is the first date with all three finite 252d
  momenta; pre-history rows carry zero weight and are trimmed
  (`B.loc[first_active:]` reindexed, then `px = px.loc[start:]` in
  `run_daily_direct`).
- The inception guard lets signals start before AGG's Sep-2003 inception
  (shield leg = BIL there).
- **Panel contract (Oct 18, 2026):** GemVolCap does **not** override
  `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")`). No rolling indicator reaches behind the trim date
  (252d momentum and 63d/21d vols are computed on the panel as given), so
  the default contract is safe. Note: standalone use (`run(None)`) bypasses
  the runner panel entirely and loads `data/taa_prices.csv` itself.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (last daily observation on/before
  month-end).
- **Execution:** monthly weights are forward-filled onto the daily index
  with **decision-date convention** (no internal shift — "Convention A: the
  runner's B.shift(1) applies the one-day execution lag"). Put P&L accrues
  daily between decision dates.
- Between decisions the target weights are held constant (no intra-month
  drift engine — unlike strategy_gem4).

## 10. Worked example (month-end d)

252d returns: SPY +20%, EFA +12%, SHY +4%. `r_us > r_cs` and `r_us >= r_it`
→ chosen = SPY. Trailing 63d SPY vol = 15% → scale = min(1, 0.10/0.15) =
0.667 → 66.7% SPY + 33.3% BIL.
In `gemvolcap_putproxy`, a 10%-OTM 1-month SPY put struck at 0.90 × SPY(d)
is "bought" at BS(σ = 1.15 × 21d vol), marked to market daily, its P&L
added to the SPY column (× 0.667 weight in the portfolio return).
If instead SPY +2%, EFA +1%, SHY +4% → neither beats T-bills → 100%×scale
AGG + remainder BIL; no put is bought.

## 11. Reference results (for validation, not for fitting)

Source-repo figures (real ETF data 2008–2026, ~17.9y): **6.1%/yr CAGR,
−13.4% worst drawdown, 0.78 Sharpe** vs SPY B&H 12.3% / −47.2% / ~0.5
(Calmar 0.46 vs 0.26 — trades raw return for a smoother ride).

Our observed episodes (2026-10-14):
- **2020 COVID crash** (trough 2020-03-23): base −29.18%, putproxy −21.86%.
  The 12m signal held SPY into the crash; the vol cap had only shrunk to
  0.62× by Feb-29; the modeled put cut ~7.3pp off the trough. The repo's
  real-VIX-priced hedged −13.44% is richer — the realized-vol proxy
  understates option economics ~25–30% (repo's own warning).
- **2008 GFC** (calendar): −1.7% both modes — the absolute filter exited to
  AGG in Jan 2008 through Sep 2009.
- **2022 bear** (calendar): −10.8% base — the shield leaked (AGG itself fell
  ~13% in the rate shock); the vol cap shrank the AGG position as its vol
  rose.

Strategy-specific output: `data/gemvolcap_validation.csv` (written by
`__main__`).

## 12. Known deviations from the paper

1. **T-bill hurdle uses SHY, not BIL** (§2) — data-availability choice; the
   vol-cap remainder still parks in BIL.
2. **Put hedge is a labeled proxy**, not a replication: Black-Scholes at
   1.15× trailing-21d realized vol, r=0, SPY puts for EFA sleeves. No
   options data exists in the library; real crash insurance is likely more
   expensive than BS at 1.15× realized vol.
3. **No transaction costs modeled** (the repo models real costs; library
   convention is frictionless).

## 13. Pseudocode

```
INPUT: daily close panel for SPY, EFA, BIL, AGG, SHY
for each month-end decision date d (last daily bar <= month-end):
    r_us, r_it, r_cs = 252d returns of SPY, EFA, SHY through d
    if any non-finite:  skip month
    chosen = SPY if (r_us > r_cs and r_us >= r_it)
          elif EFA if (r_it > r_cs and r_it > r_us)
          else AGG
    if d < first_valid(chosen): chosen = BIL
    v = trailing-63d annualized vol of chosen at d
    scale = 1.0 if v invalid/<=0 else min(1, 0.10/v)
    B_m[d] = {chosen: scale, BIL: 1 - scale}
    if putproxy and chosen in {SPY, EFA}:
        record put trade (strike = 0.90*close_d, hedge ticker = SPY,
                          sigma = 1.15*21d vol, weight = scale)
assert active monthly rows sum to 1.0
# Put mark-to-market (putproxy only):
for each put trade: for each day d_dec < day <= next decision:
    v_buy = BS_put(s_dec, 0.9*s_dec, T=n/252, sig=1.15*vol21[d_dec]) / s_dec
    v_t   = BS_put(s_t,  0.9*s_dec, T=t_left, sig=1.15*vol21[t]) / s_dec
    add diff([v_buy, v_t]) to X_d[day, held leg]     # scaled by w_eq via weights
B_d = B_m ffwd onto daily index (decision-date; runner shifts 1)
X_d = daily gross returns (+ put P&L for putproxy)
```
