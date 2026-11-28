# Implementation Spec — Blitz & Van Vliet (2008) GTAA

**File:** `strategy_blitzvv.py` (class `BlitzVanVlietGTAA`)
**Source:** David Blitz & Pim van Vliet (2008), "Global Tactical
Cross-Asset Allocation: Applying Value and Momentum Across Asset Classes",
ERIM Report Series ERS-2008-033-F&A. Author PDF:
https://repub.eur.nl/pub/12598/ERS-2008-033-F&A.pdf
**Replication status:** VERIFIED (paper read directly; Exhibit 3/4/10
construction extracted from the author PDF).
**Spec scope:** all 6 registry modes.

## 1. Modes

| Mode | Signal | Long/short | Vol-weighted | Label |
|---|---|---|---|---|
| `blitzvv_longonly` | combined | No (long top quartile) | No | GTAA long-only top quartile |
| `blitzvv_hedge` | combined | Yes (long Q1 / short Q4) | No | Main Exhibit-4 object |
| `blitzvv_hedge_volw` | combined | Yes | Yes (10% target) | Paper sensitivity (Exhibit 10) |
| `blitzvv_hedge_value` | value only | Yes | No | Value leg |
| `blitzvv_hedge_mom1m` | 1m momentum only | Yes | No | 1-month momentum leg |
| `blitzvv_hedge_mom121` | 12-1m momentum only | Yes | No | 12-1m momentum leg |

Shared: `W_VALUE=0.50, W_MOM1=0.25, W_MOM121=0.2501` (paper footnote ix —
the extra 0.01pp avoids ties and tilts to the slower factor to limit
turnover); `VOL_TARGET=0.10`, `VOL_WINDOW=60` months; `cost_bps=0.0`
(paper's Exhibit 4 is before costs; turnover reported).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Proxy note |
|---|---|---|
| us_large | SPY | US large-cap equity |
| us_mid | MDY | US mid-cap equity |
| reit | VNQ | US REITs |
| uk | EWU | UK equities |
| japan | EWJ | Japan equities |
| em | EEM | EM equities |
| ust | TLT | US Treasuries |
| ig | LQD | US IG corporate |
| hy | HYG | US HY corporate |
| de_govt | BWX | German govt (intl Treasury ETF proxy, heavy Bund weight) |
| jp_govt | IGOV | Japanese govt (intl Treasury ETF proxy, heavy JGB weight) |
| cash | BIL | Cash (risk-free) |

`BLITZVV_TICKERS` maps role → ETF (per-algorithm ticker-role convention).
`ASSETS` order = the 12 roles above (us_large … cash). The class is
self-loading: prices from `data/taa_prices.csv` (ffill single-ticker gaps,
drop all-NaN rows — the CSV carries a union calendar with crypto weekend
rows; pct_change must never span a NaN weekend row), value scores from
`data/blitzvv_valuation.csv` (builder: `data/pull_blitzvv_valuation.py`).

## 3. Data inputs & point-in-time timing

- Daily adjusted closes (monthly closes = last tradable day per month).
- Monthly **value scores** from `blitzvv_valuation.csv` (columns
  `{role}_score`, calendar month-end indexed; aligned to signal months by
  Period("M")): value = yield − local risk-free − structural hurdle
  (equities: trailing E/P; bonds: YTM as term premium; REITs: D/P; cash:
  0.0 identically). Hurdles: govt bonds −1pp, IG −2pp, HY −6pp, EM −1pp,
  REITs −2pp (paper Exhibit 3). Public-source panel: US large-cap trailing
  E/P = Shiller splice (exact concept); US mid/UK/Japan/EM E/P unavailable
  monthly → trailing-12m DIVIDEND yield (labeled substitution B1; the paper
  used D/P only for REITs); bond YTMs from FRED (DGS10; IG=(AAA+BAA)/2;
  HY=OAS+DGS10; German/JP 10y); local risk-free = 3m T-bill/interbank
  (paper: 1M LIBOR).
- Momentum: 1-month return = month-m return; 12-1m = cumulative return
  over the 12 months ending the month BEFORE the signal month
  (`C.pct_change(12).shift(1)`; paper: "12 months excluding the most
  recent month"). Simple (not log) returns.

## 4. Signal computation (per month-end m)

1. Rank each input cross-sectionally per row, **higher score → rank 1**
   (`rank(axis=1, ascending=False, method="average")`): `rV` (value),
   `r1` (1m momentum), `r12` (12-1m momentum).
2. `combined = 0.50×rV + 0.25×r1 + 0.2501×r12`.
3. Mode's signal: `combined` / `rV` / `r1` / `r12`.
4. A month is signaled only if **every input exists for all 12 assets**
   that month (value + both momentums; plus trailing-60m vol for the
   vol-weighted mode). Months failing this are dropped from the signal
   index — no weights before the panel is complete.

**Quartile sort:** sort the 12 assets by the signal score ascending
(`sorted(ASSETS, key=lambda a: (row[a], a))` — lower rank number = better;
ties broken by role name alphabetically, deterministic). Q1 = first 3
(best), Q4 = last 3 (worst). Quartiles of 3.

**Weights:**
- long-only: Q1 assets get +1/3 each.
- hedge (not vol-weighted): Q1 +1/3, Q4 −1/3 (zero-net).
- hedge vol-weighted: per leg, each asset gets
  `±(1/3) × (0.10 / trailing-60m annualized monthly vol)`; **cash excepted**
  (zero vol → ±1/3 flat, paper footnote xiv). Lever/de-lever each quartile
  leg to the 10% target vol.

## 5. Portfolio construction

- 12 assets ranked monthly on value+momentum; 4 quartiles of 3 by the
  combined rank-average. Long-only top quartile OR long-Q1/short-Q4
  zero-net hedge (paper's main object).
- Monthly rebalance. Costs default 0 (turnover reported; paper Exhibit 8
  after-cost math can be applied externally).

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| Combined-score ties in quartile sort | Deterministic: role name alphabetical (`(row[a], a)` key) |
| Value/momentum input ranks | `method="average"` (ties share rank) — the 0.2501 weight additionally avoids exact combined ties |
| Month with any missing input for any asset | Month dropped (no weights) |
| Cash in vol-weighted mode | Excepted: ±1/3 flat (zero vol, no scaling) |
| `cost_bps` | 0.0 — costs not deducted; one-way turnover reported (initial establishment excluded) |

## 7. Gates/filters

None — no defensive gate; the hedge is the construction. (Cash is a
rankable 12th asset with value score identically 0, not a gate.)

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- Warmup is input-driven: signals start only when value + 12m momentum +
  (60m vol for volw) all exist for all 12 assets. Reference starts:
  longonly/hedge/mom121 **2010-03-01**; hedge_volw **2014-02-03** (60m vol
  needs 5 more years); hedge_value **2005-10-03** (value panel starts
  earlier); hedge_mom1m **2009-03-02**.
- `required_tickers()` returns the 12 role-mapped tickers (Gate 4
  ticker-declaration consistency).
- **Panel contract:** SELF-LOADING — `run()` ignores the runner panel;
  `_load()` reads `data/taa_prices.csv` + `data/blitzvv_valuation.csv`
  itself (raises `FileNotFoundError` if missing). The runner's pre-trim has
  no effect.

## 9. Rebalance schedule & execution timing

- Monthly signals on the last tradable day; next-trading-day execution via
  Convention A. `run_monthly_direct`: decision weights are written onto
  the daily index from each signal day to the next (`B_d.iloc[p:nxt]`),
  and the display equity applies one explicit `B_d.shift(1)`; the
  AlgoResult carries the **unshifted** decision weights `B_d`
  (`B_out = B_d.loc[first_eff:]`) and the shared runner's `B.shift(1)`
  applies the one-day lag (fixed 2026-10-13 — the AlgoResult previously
  carried pre-shifted weights, double-lagging the runner's returns).
- One-way turnover on rebalance days (excludes initial establishment):
  `traded = B_d.diff().abs().sum(axis=1)/2`, annualized as
  `res._turnover_ann`.

## 10. Worked example

Mode `blitzvv_hedge`, month-end m. Combined rank-averages (lower = better):
ust 2.1, ig 3.4, cash 4.0, us_large 5.2, …, hy 10.8, em 11.1, japan 11.9.
Q1 = {ust, ig, cash} → +1/3 each. Q4 = {hy, em, japan} → −1/3 each.
In `blitzvv_hedge_volw`, if ust's trailing-60m vol is 8%: ust gets
+(1/3)×(0.10/0.08) = +0.4167; cash still +1/3 (excepted). Weights take
effect the next trading day.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), monthly,
costs = 0:

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `blitzvv_longonly` | 2010-03-01 → 2026-10-17 | 9.14% | 0.78 | −34.29% |
| `blitzvv_hedge` | 2010-03-01 → 2026-10-17 | 6.06% | 0.60 | −31.67% |
| `blitzvv_hedge_volw` | 2014-02-03 → 2026-10-17 | 5.44% | 0.71 | −23.41% |
| `blitzvv_hedge_value` | 2005-10-03 → 2026-10-17 | 4.02% | 0.31 | −43.79% |
| `blitzvv_hedge_mom1m` | 2009-03-02 → 2026-10-17 | −3.28% | −0.21 | −57.56% |
| `blitzvv_hedge_mom121` | 2010-03-01 → 2026-10-17 | 0.81% | 0.06 | −44.37% |

Consistent with the file's 2026-10-14 validation: hedge combined +6.1% at
8.9% vol (IR 0.68); vol-weighted +5.5% at 7.1% vol (IR 0.78); long-only
+9.2%/0.82/−34.3%. Turnover matches the paper's profile (combined 644% vs
728%; 1m 1743% vs 1675%; value 144% vs 234%; 12-1m 524% vs 491% one-way
annual) — the machinery replicates; the 1986–2007 return levels do not
(different window, different data; fully out-of-sample vs the paper).
Paper (1986–2007, log excess): hedge 6.9% (1m) / 7.9% (12-1m) / 7.9%
(value) / 11.9% combined, vol ~10%, IR 1.19. The 1m-momentum leg decayed
OOS (−3.3%); value held up best.

## 12. Known deviations

- D1 WINDOW: paper 1986–2007 on proprietary Datastream/MSCI/Lehman/Citigroup
  index data — not replicable; ETF proxies start 1993–2007 (HYG/BIL/BWX).
  Our window is fully OUT-OF-SAMPLE vs the paper (no overlap).
- D2 ETF proxies (table in §2); BWX/IGOV are not pure single-country funds.
- D3 Value panel from public sources; dividend-yield substitution B1 for
  US mid/UK/Japan/EM E/P; local risk-free = 3m T-bill/interbank (paper: 1M
  LIBOR).
- D4 Simple (not log) returns for the hedge spread.
- D5 Costs default 0 (paper's Exhibit 4 is before costs); turnover reported.

## 13. Pseudocode

```
INPUT: daily closes (12 role-mapped ETFs), monthly value scores v[role]
C = last tradable close per month
mom1m = C.pct_change()                                  # month-m return
mom121 = C.pct_change(12).shift(1)                     # months m-12..m-1
rV, r1, r12 = cross-sectional ranks (higher score -> rank 1)
combined = 0.50*rV + 0.25*r1 + 0.2501*r12
s = combined | rV | r1 | r12  (per mode)
keep only months where every input exists for all 12 assets
vol60 = trailing-60m ann vol of monthly returns         # volw mode only
for each signal month m:
    order = 12 assets sorted by (s[m], role-name)       # deterministic
    Q1, Q4 = first 3, last 3
    longonly:  W[m, Q1] = +1/3
    hedge:     W[m, Q1] = +1/3; W[m, Q4] = -1/3
    hedge_volw: W[m,a] = +(1/3)*(0.10/vol60[m,a]) for a in Q1 (cash: +1/3)
                W[m,a] = -(1/3)*(0.10/vol60[m,a]) for a in Q4 (cash: -1/3)
# execution: decision weights on daily index, runner B.shift(1)
```
