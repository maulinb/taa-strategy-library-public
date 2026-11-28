# Implementation Spec — Wisdom of Crowds Diversification (CrowdDiv)

**File:** `strategy_crowddiv.py` (class `CrowdDiv`)
**Source:** Zlotnikov, Stukalo, Halperin, Huang & Pena, "Questioning
the Wisdom of Crowds to Design Portfolio Diversification Strategies",
*Journal of Alternative Investments* (DOI 10.3905/jai.2022.1.178).
**Replication status:** LABELED RECONSTRUCTION of the paper's
diversification *design concept*. The full text is paywalled; the
exact construction rules are not recoverable from open metadata. The
four sleeve definitions, the 0.60 gate, the 36m window, and the
inverse-vol allocation are the author's transparent spec (A1–A4).
Do not attribute the numbers to the paper.
**Spec scope:** the single registry mode `crowddiv`.

## 1. Modes

| Mode | Construction |
|---|---|
| `crowddiv` | 4 style sleeves (trend / carry / value / defensive) → monthly correlation independence gate → inverse-vol allocation across admitted sleeves |

`MODE_PARAMS = {"crowddiv": {...}}` — one mode. Constants:
`CORR_WIN_YEARS=3`, `CORR_GATE=0.60`, `MIN_SLEEVE_YEARS=2`,
`TOP_CARRY=4`, `TOP_VALUE=3`, `gamma=0.0002` (2bps half-turnover,
charged at BOTH sleeve and master level — A4).

## 2. Universe (exact tickers and roles)

**Sleeve universes (fixed in code):**
- trend: `SPY, VEA, VWO, TLT, DBC, GLD`
- carry commodities: `DBC, GSG, USO, DBA, DBB, GLD, SLV`
- carry FX: `FXE, FXY, FXA, FXC, FXB`
- carry bonds: `TLT, IEF, AGG, SHY`
- value: `EWA, EWG, EWJ, EEM, EWC, EWU, EWP, SPY`
- defensive: `GLD, TLT` (static 50/50)

**Cash:** `BIL` — sleeve-level parking (a sleeve with no signal holds
BIL) and the master's declared cash role.

`self.all_assets` = union of all sleeve universes + BIL (27 tickers).
The strategy **self-loads** `data/taa_prices.csv` (via
`ensure_cache`), takes `[self.all_assets]`, forward-fills, and
**ignores the runner's price panel `S` entirely** (`run(S=None, …)`
never touches `S`).

**Dividend yields (value sleeve):** `data/carry_divyields.csv`
(trailing-12m yields, monthly) via `ensure_cache`. Missing file →
warning + labeled 12m-reversal fallback; *unreadable* file →
`RuntimeError` (fail loudly, QF-06).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/taa_prices.csv` daily closes (self-loaded).
- **Month-end grid:** `month_end(px, "last")` — actual last trading
  days.
- **Sleeve signals** use month-end closes ≤ T only (strictly PIT;
  §4). The value sleeve's yield row is looked up by calendar
  `Period("M")` of T.
- **Costs:** `gamma = 0.0002` applied by `execute_next_open` at the
  sleeve level (each sleeve's equity) AND at the master level.

## 4. Sleeve signal computation (per month-end T, PIT)

All use `px_m` = month-end closes; `s = px_m[t].loc[:T].dropna()`.

**trend** (12-1 time-series momentum, excess vs BIL):
for each `t` in trend universe, needs ≥ 14 month-ends of `t` and of
BIL:
`xs = (s[-2]/s[-14] − 1) − (cash[-2]/cash[-14] − 1)` —
the 12-month excess return ending one month before T (skips the most
recent month). `xs > 0` (strict) → positive. Equal-weight all
positives; none positive → 100% BIL.

**carry** (pooled long-only carry rank):
- commodities: `carry = (s[-1]/s[-4]−1) − (s[-1]/s[-13]−1)/4`
  (3m return minus 12m/4 — basis proxy), needs ≥ 14;
- FX: `carry = s[-1]/s[-4]−1` (3m return proxy), needs ≥ 5;
- bonds: `carry = (s[-1]/s[-13]−1) − (shy[-1]/shy[-13]−1)`
  (12m excess vs SHY), needs ≥ 14 (and SHY ≥ 14).
Top-4 by carry **descending**, equal weight (1/4 each). Fewer than 4
valid → 100% BIL.

**value** (high dividend yield; fallback: 12m reversal):
- primary: yield row at `Period(T)` from the div-yield cache,
  restricted to value-universe names, dropna; ≥ 3 valid → top-3 by
  yield **descending**, equal weight;
- labeled fallback (cache missing, or < 3 valid): `rev[t] =
  s[-1]/s[-13]−1` (needs ≥ 14); ≥ 3 valid → 3 **lowest** (ascending —
  cheapest), equal weight; else 100% BIL.

**defensive** (static): 50% GLD / 50% TLT if both have > 2 valid
month-ends through T; else 100% BIL.

## 5. Sleeve equities and the master allocator

**Sleeve equities:** for each sleeve, its monthly weight frame (all
months) is run through `stock_pit.execute_next_open(px[cols],
px[cols], B, gamma)` — **opens := closes** (next-close execution,
§9), 2bps. The four daily sleeve-equity series form the master panel
(`ffill().fillna(1.0)`).

**Master allocator (monthly, at month-end T):**
1. `rets` = daily simple returns of the sleeve panel;
   `d` = last sleeve date ≤ T; `r` = last **756** trading days
   (`CORR_WIN_YEARS × 252`) of `rets` through d.
2. **Measurability:** sleeve ok iff ≥ **504** trading days
   (`MIN_SLEEVE_YEARS × 252`) of non-NaN returns **and** std > 1e-12.
3. **Independence gate (the paper's core, greedy):** on
   `sub = r[cands].dropna()` (needs ≥ 504 rows): `corr = sub.corr()`;
   order candidates by mean pairwise correlation (lowest first —
   "most independent first"); admit the first; admit each further
   sleeve iff its max correlation with **already-admitted** sleeves
   is **strictly < 0.60** (`CORR_GATE`).
4. **Allocation:** admitted sleeves get inverse-trailing-vol weights
   (`1/vol`, normalized — risk parity across drivers). **No sleeve
   admitted → the row stays all-zero = deliberate cash** (the engine
   trades to flat; see §9). **Code observation:** the RULES text says
   "excluded sleeves' weight goes to BIL", but the code leaves the
   row all-zero, which the engine treats as 0%-return cash — NOT
   BIL yield (§12.2).
5. Admission fractions are recorded in `self._diag["admit_frac"]`
   (validation: trend 16%, carry 43%, value 63%, defensive 40%).

**Naive benchmark** (computed alongside): equal-weight 4 sleeves,
no gate, no risk parity, through the same engine
(`res.equity_naive`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend/carry/value picks | Strict `> 0` / rank-descending; no tie-break needed (equal weight among picks) |
| Value fallback | Ascending (cheapest 12m return first) |
| Gate admission order | Lowest mean pairwise correlation first; ties → dict/corr column order |
| Gate threshold | Strict `< 0.60`; exactly 0.60 → rejected |
| Sleeve with < 504d history or zero vol | Not admittable that month |
| No admittable sleeve | All-zero row = deliberate 0% cash (not BIL) |

## 7. Gates/filters

- **The independence gate** (§5.3) is the strategy's gate: sleeves
  failing the 0.60 max-correlation test are excluded for the month.
- **Measurability filter:** ≥ 24 months of sleeve history + nonzero
  vol before a sleeve can be admitted (no NaN-correlation
  admissions).
- No macro/confirmation gate; no leverage.

## 8. Warmup, validity, and start of track record

- **Warmup is two-level:** sleeves need 14 month-ends (trend/carry/
  value legs); the master needs 504 trading days of sleeve history
  for measurability and a 756-trading-day correlation window.
- The execution engine trims the leading pre-signal period: the
  reported track record starts at the first traded day —
  **1997-06-02** in the reference data.
- **Panel contract (Oct 18, 2026): SELF-LOADING — the runner panel
  is not consumed.** `run()` ignores its `S` argument and reads the
  full history from `data/taa_prices.csv`; the runner's pre-trim
  cannot reach this strategy. All warmup (sleeve 14m, master
  504d/756d) is enforced internally on the self-loaded panel.
  **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly at month-end — sleeve signals
  recomputed every month-end; the master gate re-evaluated every
  month-end.
- **Execution:** `stock_pit.execute_next_open` with **opens :=
  closes** at both levels ("next-close", ETF panel convention):
  the signal at month-end T's close is booked at the **next trading
  day's close** (T+1), and the new weights earn returns starting the
  **following** trading day — **T+2 effective** (the old portfolio
  earns the full T+1 day, since `o_rel = P[T+1]/P[T]` when opens =
  closes). Turnover cost `gamma × half-turnover` on each trade, with
  the engine's per-leg drift renormalization; **deliberate-cash
  (all-zero) rows trade to flat at zero turnover cost and earn 0%**
  (not T-bill yield).
- **Code observation (§12.3):** the docstring's "Convention A (no
  pre-shifting inside)" notwithstanding, the opens:=closes engine
  produces T+2-effective execution, not T+1. A builder must
  replicate the engine call as written.
- The authoritative track record is `res.equity_net` (net of both
  cost layers); `res.daily_turnover` is the master-level turnover.

## 10. Worked example

At month-end T, suppose the 756d sleeve-return correlations are:

| pair | corr |
|---|---|
| trend–carry | 0.35 |
| trend–value | 0.42 |
| trend–defensive | 0.10 |
| carry–value | 0.68 |
| carry–defensive | 0.22 |
| value–defensive | 0.31 |

Mean correlations: defensive 0.21, trend 0.29, carry 0.42, value 0.47.
Greedy order: defensive (admitted), trend (max corr with admitted =
0.10 < 0.60 → admitted), carry (max(0.22, 0.35) = 0.35 < 0.60 →
admitted), value (max(0.31, 0.42, 0.68) = 0.68 ≮ 0.60 → **rejected**).
If trailing vols are defensive 0.08, trend 0.12, carry 0.15:
weights = (12.5, 8.33, 6.67)/27.5 = **45.5% / 30.3% / 24.2%**;
value's weight goes to deliberate cash (0%).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `crowddiv`: **4.55% CAGR / 0.374 Sharpe / −46.28% MaxDD**
  (1997-06-02 → 2026-10-17)

**History:** standalone validation 2026-10-13 (next-close, 2bps at
both levels): 4.63% / 0.37 / −44.45% (1997-06-02 → 2026-10-13) vs
naive equal-weight 3.23% / 0.44 / −24.82% — the gate buys +1.4pp CAGR
at the cost of a far worse drawdown (see `data/crowddiv_validation.csv`;
docstring DRAWDOWN ANATOMY). The Oct 17 library figure above is the
reference; the deeper MaxDD reflects the longer window.

## 12. Known deviations / code observations

1. **Labeled reconstruction, not a replication.** Sleeves are
   simplified proxies (A1); the 0.60 gate, 36m window, 24m minimum,
   and inverse-vol allocation are the author's spec (A2). No
   published figures exist to validate against.
2. **"Excluded weight → BIL" is not what the code does.** The RULES
   text says excluded sleeves' weight goes to BIL; the code leaves
   unadmitted months as all-zero rows, which `execute_next_open`
   treats as deliberate cash earning **0%** (not BIL yield). The code
   is authoritative.
3. **T+2 effective execution.** The docstring says "Convention A (no
   pre-shifting inside)", but with opens:=closes the new weights
   earn returns starting the second trading day after the signal
   month-end. Replicate the engine call as written.
4. **Double turnover layer** (A4): 2bps half-turnover is charged at
   the sleeve level and again at the master level — conservative by
   construction.
5. **Dividend-yield staleness (A3):** the value sleeve's
   `carry_divyields.csv` may lag the price panel; the 12m-reversal
   fallback is labeled when used.

## 13. Pseudocode

```
INPUT: (self-loaded) px = data/taa_prices.csv[all 27 assets], ffill; divy = data/carry_divyields.csv
px_m = month-end closes of px
# --- sleeve signals, per month-end T (PIT) ---
trend:    for t in 6: xs = (s[-2]/s[-14]-1) - (BIL[-2]/BIL[-14]-1); positives → EW; none → BIL
carry:    com: (s[-1]/s[-4]-1) - (s[-1]/s[-13]-1)/4; fx: s[-1]/s[-4]-1; bd: 12m xs vs SHY
          top-4 by carry desc → 1/4 each; <4 valid → BIL
value:    divy row at Period(T): top-3 yield desc → 1/3 each
          (fallback: 3 lowest 12m returns → 1/3 each; <3 valid → BIL)
defensive: 0.5 GLD / 0.5 TLT if both have >2 month-ends; else BIL
# --- sleeve equities (opens := closes → T+2 effective, 2bps) ---
for s in [trend, carry, value, defensive]:
    B_s = monthly sleeve weights (all months)
    eq_s, _ = execute_next_open(px[cols_s], px[cols_s], B_s, gamma=0.0002)
sleeve_px = DataFrame({s: eq_s}).ffill().fillna(1.0)
# --- master gate, per month-end T ---
rets = sleeve_px.pct_change(); d = last sleeve date ≤ T; r = last 756d of rets through d
ok[s] = (≥504d non-NaN returns) and (std > 1e-12)
cands = ok sleeves; sub = r[cands].dropna()   (needs ≥504 rows)
corr = sub.corr(); order cands by mean pairwise corr ascending
admitted = []; for s in order:
    if not admitted: admitted = [s]
    elif max(corr[s,a] for a in admitted) < 0.60: admitted.append(s)
if admitted: w = (1/vol_s)/Σ(1/vol) over admitted       # risk parity
else:        w = all-zero row                            # deliberate 0% cash (NOT BIL)
# --- master execution (opens := closes → T+2 effective, 2bps) ---
eq, to = execute_next_open(sleeve_px, sleeve_px, B_m, gamma=0.0002)
res.equity_net = eq        # authoritative net-of-cost track record (starts 1997-06-02)
```
