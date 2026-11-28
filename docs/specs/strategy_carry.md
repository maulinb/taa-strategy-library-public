# Implementation Spec — Carry (Koijen et al. 2018), long-only ETF adaptation

**File:** `strategy_carry.py` (class `CarryTAA`)
**Source:** Koijen, Moskowitz, Pedersen & Vrugt (2018), "Carry," Journal of
Financial Economics 127(2), 197–225 (https://doi.org/10.1016/j.jfineco.2017.11.002);
Asness, Moskowitz & Pedersen (2013), "Value and Momentum Everywhere."
**Replication status:** labeled reconstruction — long-only ETF adaptation of
the paper's long-short factor (expect roughly half the published Sharpe at
best). Not yet validated vs paper figures.
**Spec scope:** the `CarryTAA` class and `CARRY_MODE_REGISTRY` (4 modes).
NOTE: the active `MODE_REGISTRY` exposes ONLY `carry_composite` — the three
standalone legs are implemented but deliberately omitted from the active
registry per the house rule "only run the ones that work" (see §11 flag).

## 1. Modes

| Mode | Variant | Leg | In active registry? |
|---|---|---|---|
| `carry_composite` | composite | 1/3 equity + 1/3 bond + 1/3 FX (renormalized over legs with signal) | Yes |
| `carry_equity` | equity | Top-3 country ETFs by trailing-12m dividend yield, EW | No (in `CARRY_MODE_REGISTRY` only) |
| `carry_bond` | bond | Highest term-spread Treasury bucket (TLT/IEF/SHY) | No (in `CARRY_MODE_REGISTRY` only) |
| `carry_fx` | fx | Top-2 currency ETFs by trailing-3m return, EW | No (in `CARRY_MODE_REGISTRY` only) |

`from_registry` accepts any key in `CARRY_MODE_REGISTRY` (lowercased) and
raises `ValueError` on unknown modes. `top_n_equity = 3`, `top_n_fx = 2`.
`min_history_months=13`.

## 2. Universe (exact tickers and roles)

| Leg | Tickers |
|---|---|
| Equity | EWA, EWG, EWJ, EEM, EWC, EWU, EWP, SPY (8) |
| Bond | TLT, IEF, SHY (3) |
| FX | FXE, FXY, FXA, FXC, FXB (5) |

`investable` = sorted union for the variant (composite: all 16). The paper's
commodity carry leg is omitted — not honestly implementable with ETFs (DBC
contango drag hides the futures-curve roll yield). `PRICE_TYPE = "absolute"`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the variant's tickers;
  `prices_m` = last trading-day close per calendar month.
- **Dividend yields (equity leg):** trailing-12m cash dividends / month-end
  close per ticker, fetched once from yfinance and cached in
  `data/carry_divyields.csv` (downloaded only for tickers missing from the
  cache; cache rewritten on every load). **Calendar-label alignment fix
  (Oct 13, 2026):** the yield panel carries calendar month-end labels while
  `prices_m` uses trading-day month-ends — the old exact-label `reindex()`
  silently produced NaN for every month whose calendar month-end fell on a
  weekend (~30% of months), dropping the equity-leg signal and parking in
  SHY. Now aligned by calendar-month period: each trading-day month-end
  gets its own calendar month's trailing-12m yield (knowable at that close).
- **FRED yield-curve slope (bond leg):** GS10 − TB3MS from
  `data/fred_cache.csv` (`ensure_cache`), month-end last values, aligned to
  month-ends and forward-filled.
- All signal inputs use data ≤ the signal month-end (the slope is read with
  a 1-month reporting lag — see §4).

## 4. Signal computation (per signal date T = month-end)

`self._cur = T` is set per iteration; each leg is computed independently:

- **Equity leg:** `yld` = trailing-12m dividend yield row at T (period-aligned),
  restricted to the 8 equity tickers, NaN dropped. If empty → zero leg.
  Picks = 3 highest yields; `w = 1/3` each.
- **Bond leg:** primary = FRED slope with 1-month reporting lag
  (`slope.iloc[-2]` at T): slope > 1.0% → 100% TLT; slope > 0.25% → 100%
  IEF; otherwise 100% SHY. Breakpoints are OUR spec (flagged A2). If the
  slope is NaN or fewer than 2 observations → fallback: 12m return
  differential vs SHY (`ret12[i] − ret12[SHY]`, SHY ≡ 0), hold the max
  (SHY wins ties at 0). Fewer than 13 month-ends → zero leg.
- **FX leg:** trailing-3m total returns of the 5 currency ETFs at T
  (rate-differential proxy — the weakest leg, flagged A3: 3m returns embed
  spot moves, not just the rate differential). Picks = 2 highest; `w = 1/2`
  each. Fewer than 4 month-ends → zero leg.
- **Composite assembly:** legs weighted 1/3 each, **renormalized over legs
  that have signal**: `active = [(lw, leg) for legs with leg.sum() > 1e-12]`;
  each active leg contributes `(lw / tot) × leg_weights`. If no leg has
  signal, the row is parked in SHY (or `investable[0]`); `run()` strips
  pre-signal months anyway.
- **Invariant:** every non-zero monthly row sums to 1.0 within `1e-10`,
  else `RuntimeError` (same check on the daily frame).

## 5. Portfolio construction (per signal date T)

- Composite: 1/3 per leg (renormalized), each leg equal-weighted within its
  picks. Bond leg is winner-take-all (one bucket, 100% of its third).
- Long-only, fully invested once live; no leverage, no shorting.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Yield/return rank ties | `sort_values(ascending=False)` — pandas default; exact-tie order not contractual; `[:3]`/`[:2]` positional |
| Bond slope breakpoints | Strict `>`; equality falls to the lower bucket |
| Bond fallback ties | `max()` — first max wins; SHY ≡ 0.0, so a zero/negative field falls back to SHY |
| Missing leg signal | Leg excluded; composite renormalizes over active legs |
| Missing FRED | Silent fallback to the 12m-differential rule (no error) |

## 7. Gates/filters

None. There is no credit-stress or spread-widening filter — carry is "short
volatility in disguise" (file docstring): 2008 and Mar-2020 style spread
blowouts are the left tail the premium compensates for.

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 monthly price observations, PLUS 12 extra months of
  dividend history for the equity/composite variants
  (`compute_valid_start_date`: `13 + extra`, `extra = 12` for
  composite/equity) — i.e. 25 months before the first composite signal.
  Per-asset; the max across the variant's tickers binds.
- **Track record:** `run_daily_direct` starts the daily panel at the valid
  start date; pre-signal months are parked in SHY by the monthly builder
  but `run()` strips via `strip_until_all_tickers_valid` first, so the
  reported history starts at the first real signal.
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: `run()` self-strips and `compute_valid_start_date`
  enforces the 13/25-month per-asset requirement — the runner's pre-trim
  converges to the same start, and the 12m/3m lookbacks are measured
  panel-relative after the strip either way. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end. All three legs re-ranked
  every month.
- **Signal → execution:** Convention A — monthly weights are decision-date
  weights; the runner's `B.shift(1)` makes them effective the next trading
  day. No lookahead (slope read with 1-month lag; yields aligned to their
  own calendar month).
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example (illustrative)

Month-end T, composite mode. Equity yields (TTM div/price): EWA 3.1%,
EWG 2.2%, EWJ 2.8%, EEM 2.5%, EWC 3.4%, EWU 4.1%, EWP 5.2%, SPY 1.4% →
top-3: EWP, EWU, EWC at 1/3 each (× 1/3 leg = 1/9 each). Bond: FRED slope
(GS10−TB3MS, lagged 1m) = 1.35% > 1.0% → 100% TLT (× 1/3). FX 3m returns:
FXE +2%, FXY −1%, FXA +4%, FXC +1%, FXB −3% → top-2: FXA, FXE at 1/2 each
(× 1/3). All three legs active → no renormalization needed: EWP/EWU/EWC
11.11% each, TLT 33.33%, FXA/FXE 16.67% each. Effective next trading day.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_carry.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `carry_composite` | 2009-02-27 | 2026-10-16 | 4.28% | 0.50 | −24.18% |
| `carry_equity` | 2009-02-27 | 2026-10-16 | 9.82% | 0.46 | −43.07% |
| `carry_bond` | 2008-02-29 | 2026-10-16 | 2.64% | 0.22 | −34.66% |
| `carry_fx` | 2008-02-29 | 2026-10-16 | −1.68% | −0.21 | −53.52% |

**Flag:** all four legs appear in the reference report although the active
`MODE_REGISTRY` exposes only `carry_composite` (the legs were omitted per
the "only run the ones that work" house rule — standalone long-only legs
show Sharpe ≤ 0.46 with 34–54% drawdowns; dividend-yield ranking picks
value traps without the paper's short leg to hedge). Confirm which
registry the runner iterated before relying on the leg rows.

## 12. Known deviations from the paper

1. **Long-only** (paper is long-short across asset classes).
2. **A1:** equity carry = trailing-12m dividend yield (this leg is faithful
   to the paper).
3. **A2 (our spec):** bond carry = FRED curve-slope buckets (1.0% / 0.25%
   breakpoints); 12m-differential fallback.
4. **A3 (weakest leg):** FX carry = trailing 3m total return as the
   rate-differential proxy.
5. **A4:** commodity carry leg omitted (not honestly implementable with ETFs).
6. **Execution:** T+1 (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily close panel P; variant V in {composite, equity, bond, fx}
Pm = last trading day close of each calendar month in P
divy = trailing-12m div-yield panel (cache), index → calendar-month periods,
       reindexed to Pm.index.to_period("M"), index restored to Pm.index
slope = month_end(GS10 − TB3MS) ffill'd to Pm.index      # FRED
B = zeros(index=Pm.index, columns=investable[V])
for each month-end T (self._cur = T):
    row = zeros(investable)
    legs = []
    if V in (composite, equity):
        y = divy.loc[T] ∩ EQUITY, dropna
        legs += (1/3, top-3 y → 1/3 each) if y non-empty
    if V in (composite, bond):
        if slope[:T] has ≥2 obs and slope[-2] not NaN:
            leg = 100% TLT if slope>1.0% else 100% IEF if slope>0.25% else 100% SHY
        else: leg = 100% argmax(ret12[i] − ret12[SHY])   # needs ≥13 month-ends
        legs += (1/3, leg) if leg non-zero
    if V in (composite, fx):
        r3 = Pm.pct_change(3).loc[T] ∩ FX, dropna      # needs ≥4 month-ends
        legs += (1/3, top-2 r3 → 1/2 each) if r3 non-empty
    if V == composite:
        active = legs with sum > 1e-12; tot = Σ lw
        row += Σ (lw/tot) × leg for active legs
    else: row = the single leg
    if row.sum() < 1e-12: row[SHY or investable[0]] = 1.0   # parked; stripped later
    B.loc[T] = row
assert non-zero rows sum to 1.0 (tol 1e-10)
start = valid start (13m, +12m div history for equity/composite)
B_d = B ffill'd to daily from start onward; X_d = P.pct_change()+1
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (X_d[i](d) − 1)  # runner shift(1)
```
