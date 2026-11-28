# Implementation Spec — Crisis Sector Rotation (Sharma et al. 2022, reconstruction)

**File:** `strategy_crisisrot.py` (class `CrisisRot`)
**Source:** Sharma, S. et al. (2022), "Sector Rotation in Times of
Crises", *Journal of Portfolio Management*. **PAYWALLED** — reconstructed
from the published concept (volatility-regime rotation). Exact paper
thresholds are NOT public; every parameter below is a labeled
reconstruction choice (A1–A6), not the paper's number.
**Replication status:** LABELED RECONSTRUCTION.
**Spec scope:** both registry modes, `crisisrot` and
`crisisrot_notbill`.

## 1. Modes

| Mode | Calm leg | Crisis leg |
|---|---|---|
| `crisisrot` | top-5 sectors by 126d momentum, equal weight | 50% synthetic 3m T-bill + 50% defensive sectors (XLU/XLP/XLV equal weight) |
| `crisisrot_notbill` | top-5 sectors by 126d momentum, equal weight | 100% defensive sectors (XLU/XLP/XLV equal weight) — ablation, no T-bill leg |

Parameters (module constants): `VOL_WIN=21`, `VOL_REF=252`,
`CRISIS_ENTER=0.80`, `CRISIS_EXIT=0.60`, `MOM_WIN=126`, `TOP_N=5`,
`CRISIS_BILL_SHARE=0.50`.

## 2. Universe (exact tickers and roles)

**Sectors (9, fixed order):** `SECTORS_9 = [XLU, XLP, XLV, XLK, XLY,
XLI, XLB, XLE, XLF]` (the 9 original Select Sector SPDRs — XLC/XLRE
post-date the paper window and are excluded per the repo's 9-ETF
convention, A4).

**Defensives (3):** `DEFENSIVES = [XLU, XLP, XLV]` (crisis equity leg).

**Synthetic T-bill:** `TBILL = "TBILL"` — a synthetic 3-month T-bill
total-return index built from FRED DTB3 (see §3). It is in the
runner's `_NON_TICKERS` list and is never downloaded; it exists only
inside this strategy's self-loaded panel.

`self.tickers = self.investable = SECTORS_9 + [TBILL]` (10 columns).

## 3. Data inputs and point-in-time timing

- **Prices:** the strategy **self-loads** its panel —
  `_load_sector_panel()` reads `data/sector_etf_prices_11.parquet`
  (via `ensure_cache`), takes the 9 sectors, drops weekends,
  truncates to the first date on which all 9 are valid
  (~1998-12-22), and appends the synthetic T-bill column. **The
  runner's price panel `S` is ignored entirely** (`run()` takes no
  `S` columns).
- **Synthetic T-bill index (A5):**
  `dtb3 = load_fred_with_fallback("DTB3")` (monthly %, e.g. 4.5);
  `dtb3_m` = month-end lasts; `rate_m = dtb3_m.shift(1)` — the rate
  applied in month m is the DTB3 value published for month m−1
  (known at m−1 end);
  `rate_d = rate_m.reindex(px.index).ffill() / 100 / 252`
  (daily accrual), then `.shift(1).fillna(0.0)` — lagged one trading
  day; `bill = (1 + rate_d).cumprod()` starting at 1.0.
  No lookahead: the accrual on day d uses the prior month's published
  rate, lagged a further trading day.
- **Signal calendar:** actual last trading day of each calendar month
  of the self-loaded panel.

## 4. Signal computation (per signal month-end me)

**Step 1 — crisis state (hysteresis state machine, A1).**
On daily simple returns `rets` of the 9 sectors:
- `mkt` = equal-weight sector-basket daily return (`rets.mean(axis=1)`)
- `rv` = `mkt.rolling(21).std() × √252` (21-day realized vol, annualized)
- `pct` = `rv.rolling(252).rank(pct=True)` — the current 21d vol's
  percentile rank within its trailing 252 trading days
- State machine over month-ends (starting from the first month-end ≥
  `px.index[273]`):
  ```
  if crisis and p < 0.60:  crisis = False      # exit (strict)
  elif not crisis and p >= 0.80: crisis = True # enter
  # NaN p → comparisons False → state unchanged
  ```

**Step 2 — calm-leg ranking (A2).**
`mom = px[SECTORS_9].pct_change(126)` (126-trading-day total return);
at me: `m = mom.loc[me].dropna()`; `top = m.nlargest(min(5, len(m)))`.

**Step 3 — allocation:**
```
if crisis[me]:
    crisisrot:          TBILL 0.50; XLU/XLP/XLV 1/6 ≈ 16.67% each
    crisisrot_notbill:  XLU/XLP/XLV 1/3 ≈ 33.33% each
else:
    top-5 momentum sectors at 1/5 = 20% each
    (if no sector has valid 126d momentum: row left NaN → inherits
    the previous month's weights via the forward-fill in §9)
```

## 5. Portfolio construction (per signal date me)

- Crisis months: the fixed crisis mix above (50/50 bills/defensives,
  or 100% defensives for the ablation).
- Calm months: top-5 by 126d momentum, equal-weighted at 20% each.
- Monthly weights forward-filled to daily. Rows with ~zero weight
  sums are masked to NaN and forward-filled (so a skipped month
  inherits the prior signal); leading pre-signal rows stay zero.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Crisis enter/exit | Enter at `p ≥ 0.80`, exit at `p < 0.60` (hysteresis band; `0.60 ≤ p < 0.80` holds state) |
| Momentum rank ties | `nlargest` — ties broken by column order = `SECTORS_9` order (XLU first) |
| Fewer than 5 valid momenta | `min(5, len(m))` names share equally |
| No valid momenta | Row skipped → previous month's weights carried |
| NaN percentile | State unchanged (comparisons are False) |

## 7. Gates/filters

The vol-percentile state machine (§4 Step 1) is the gate — the
strategy's only timing mechanism. There is no secondary confirmation,
no cash filter beyond the crisis leg itself, and no turnover control.
Costs: none modeled (gross).

## 8. Warmup, validity, and start of track record

- **Warmup:** `VOL_WIN + VOL_REF = 273` trading days of sector history
  before the first signal (`month_ends ≥ px.index[273]`). The 21d vol
  needs 21 days; its 252d percentile rank needs 252 more.
- With the self-loaded panel starting 1998-12-22, the first signal
  month-end is ~Jan 2000 (**2000-01-31** in the reference data).
- No weights are emitted before the warmup (the signal grid starts at
  the first post-warmup month-end).
- **Panel contract (Oct 18, 2026): SELF-LOADING — the runner panel is
  not consumed.** `run()` ignores its `S` argument and builds the
  full daily panel from `data/sector_etf_prices_11.parquet` plus the
  synthetic DTB3 T-bill; the runner's pre-trim cannot reach this
  strategy. Warmup (273 trading days) is enforced internally in
  `_crisis_states`. **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the month-end close. The
  crisis state is re-evaluated every month (hysteresis prevents
  flip-flopping on borderline months).
- **Signal → execution:** Convention A — month-end-me weights are
  decision-aligned and take effect on the next trading day (me+1);
  the reference computations apply `B.shift(1)`. No lookahead (the
  T-bill accrual is lagged a trading day; vol/momentum trailing-only).
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

At month-end me, suppose the 21d realized vol of the EW sector
basket is at the 85th percentile of its trailing year (`p = 0.85`):

- Not in crisis, `0.85 ≥ 0.80` → **enter crisis**.
- `crisisrot`: TBILL 50%, XLU/XLP/XLV 16.67% each, effective the next
  trading day.
- `crisisrot_notbill`: XLU/XLP/XLV 33.33% each.

At a later month-end with `p = 0.70` (still in crisis): `0.70 ≮
0.60` → stays in crisis (hysteresis holds). At `p = 0.55`: `0.55 <
0.60` → **exit to calm** → top-5 sectors by 126d momentum at 20%
each.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `crisisrot`: **9.49% CAGR / 0.711 Sharpe / −34.15% MaxDD**
  (2000-01-31 → 2026-10-16)
- `crisisrot_notbill`: **9.88% CAGR / 0.607 Sharpe / −43.05% MaxDD**
  (2000-01-31 → 2026-10-16)

**History / validation context** (docstring, 2000-01-31 → 2026-10-09,
Convention A, gross of costs): `crisisrot` 9.49%/0.71/−34.15% vs SPY
buy-and-hold 8.55%/0.49/−55.19% on the same window — +0.94pp/yr
excess with a far shallower drawdown. Regime decomposition (state at
month-end t applied to month t+1): crisis months (n=91) strat +4.69%
ann vs SPY +3.61%; calm months (n=230) strat +11.42% vs SPY +10.19%.
The ablation has higher CAGR but a 9pp deeper MaxDD — the T-bill leg
buys drawdown protection, not return. NOT a verification of the
paper's +6.6pp/yr (different parameters, longer window); the
reconstruction captures the shape (crisis resilience + positive
excess) at a smaller magnitude.

## 12. Known deviations from the paper

1. **Vol signal (A1):** the paper's exact signal is not public; ours
   is 21d realized vol of the EW 9-sector basket, percentile-ranked
   vs trailing 252d, enter ≥80th / exit <60th (hysteresis — our
   choice).
2. **Calm leg (A2):** top-5 by 126d momentum, equal weight (the
   paper's calm-leg spec is qualitative).
3. **Crisis split (A3):** 50/50 defensives/T-bills is our choice
   (the concept says "defensive sectors and/or T-bills").
4. **T-bill leg (A5):** synthetic DTB3 total-return index (BIL starts
   2007; the window starts Dec 1998); prior-month rate, lagged one
   trading day — no lookahead.
5. **Universe (A4):** the 9 original SPDRs; no proxy splices.
6. **Execution:** month-end signal, T+1 execution (Convention A);
   no costs modeled.

## 13. Pseudocode

```
INPUT: (self-loaded) px = 9 sector SPDR daily closes from data/sector_etf_prices_11.parquet
       (weekends dropped, truncated to first all-9-valid date) + synthetic TBILL column
# synthetic T-bill:
dtb3_m = monthly last values of FRED DTB3; rate_m = dtb3_m.shift(1)   # prior month's rate
rate_d = (rate_m reindexed to px.index, ffill) / 100 / 252, lagged 1 trading day
TBILL = cumprod(1 + rate_d)                                            # starts at 1.0
# crisis states:
rets = px[SECTORS_9].pct_change(); mkt = rets.mean(axis=1)
rv  = mkt.rolling(21).std() * sqrt(252)
pct = rv.rolling(252).rank(pct=True)
M = month-ends of px with M >= px.index[273]                           # 273d warmup
crisis = False
for me in M:
    p = pct[me]
    if crisis and p < 0.60: crisis = False
    elif not crisis and p >= 0.80: crisis = True
    state[me] = crisis
# allocation:
mom = px[SECTORS_9].pct_change(126)
for me in M:
    if state[me]:
        crisisrot:          w = {TBILL: 0.50, XLU/XLP/XLV: 1/6 each}
        crisisrot_notbill:  w = {XLU/XLP/XLV: 1/3 each}
    else:
        m = mom[me].dropna(); top = m.nlargest(min(5, len(m)))
        w = 1/len(top) each in top   (skip → row NaN → inherits prior month via ffill)
    emit w as target weights for signal date me
forward-fill monthly weights to daily (zero rows masked → ffill; leading zeros stay 0)
weights effective next trading day (B.shift(1), Convention A)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
