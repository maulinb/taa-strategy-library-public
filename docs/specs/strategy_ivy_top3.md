# Implementation Spec — Ivy Portfolio GTAA, faithful top-3 (Faber & Richardson 2009)

**File:** `strategy_ivy_top3.py` (class `IvyTop3`)
**Source:** Mebane T. Faber & Eric W. Richardson, *The Ivy Portfolio*
(Wiley, 2009) — the published GTAA (Global Tactical Asset Allocation)
rule from the book.
**Replication status:** verified (rule set as published in the book).
**Spec scope:** the two registry modes `ivy_top3_base` and
`ivy_top3_base_ext`. This file is
the faithful published top-3 spec and must not be confused with
`strategy_ivy.py` (top-1 rotation + 10M-SMA gate — a documented
deviation) or `strategy_ivytiming.py` (5×20% sleeves).

## 1. Modes

| Mode | Rule |
|---|---|
| `ivy_top3_base` | Rank 5 assets by 3/6/12m composite momentum; hold top 3 equal-weight; any top-3 pick with non-positive composite goes to T-bills instead |
| `ivy_top3_base_ext` | Same rule with proxies: commodities DBC→PCRIX, bills BIL→VFISX (see §2, §8, §11a) |

Single base mode plus one labeled extension mode; `MODE_REGISTRY = {k: IvyTop3 for k in MODE_PARAMS}`.

## 2. Universe (exact tickers and roles)

Per-mode ticker roles (from `MODE_PARAMS["ivy_top3_base"]["tickers"]` —
the single place tickers are declared; algo logic reads from config):

| Role | Ticker | Book equivalent |
|---|---|---|
| `us_stocks` | SPY | VTI |
| `foreign` | EFA | VEU |
| `bonds` | AGG | BND |
| `reits` | VNQ | VNQ |
| `commodities` | DBC | DBC |
| `bills` | BIL | T-bills (failed-gate destination) |

Ranked assets = the five book assets only. **BIL is never ranked** (the
code explicitly excludes it from the composite so it cannot displace a
3rd-place asset).

**Extension mode `ivy_top3_base_ext` (Nov 24, 2026; audit §2, pushed to
the honest pre-GFC limit per Maulin's Nov 24 12:54 amendment):**
`commodities` = PCRIX, `bills` = VFISX; the other four roles unchanged.
Proxy fidelity (measured Nov 24, 2026): PCRIX vs DBC monthly-ret corr
0.907, mean |diff| 1.77pp/mo, overlap cost dCAGR −0.65pp (different
commodity index + TIPS collateral — disclosed); VFISX vs BIL is the
held-bills caveat in §8/§12 (2022: VFISX −4.7% vs BIL +1.4%).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted). Weekend rows dropped
  (`px[px.index.dayofweek < 5]`).
- **Signal calendar:** `trading_calendar.month_end(px, "last")` — the last
  trading close of each calendar month, forward-filled.
- **Signal computation uses the trimmed panel** (§8): the composite's
  12-month leg is computed after the common-valid trim.
- **Costs:** none modeled.

## 4. Signal computation (per month-end T)

For each of the five ranked assets:

R3(T)   = P(T)/P(T−3)  − 1
R6(T)   = P(T)/P(T−6)  − 1
R12(T)  = P(T)/P(T−12) − 1
COMP(T) = (R3 + R6 + R12) / 3

(pandas `pct_change(3/6/12)` on the monthly-close frame.)

**Selection:** rank the five by COMP(T) descending, take the top 3
(`nlargest(3)`). Each top-3 slot gets weight 1/3:

- if COMP(T) > 0 (strict): hold the asset for the next month;
- if COMP(T) ≤ 0: that slot goes to BIL instead.

**Documented fallback:** if fewer than 3 slots get filled (NaN/tie
months), the remainder `1.0 − filled` is parked in BIL, so weights still
sum to 1.0.

**Validity gate:** the first signal month is the first month where all
five assets have a full 12-month composite (13 valid closes) AND BIL is
valid. BIL's own history is irrelevant to the gate (the gate is
`COMP ≤ 0`, not a comparison vs bills), but BIL must exist as a price
series for a clean common frame. Before that month: `ValueError`
("Insufficient history"), not silent zeros.

## 5. Portfolio construction

- Exactly three 1/3 slots; each slot is either its ranked asset or BIL.
- Portfolio is therefore always between 0% and 100% in the five risk
  assets, remainder in BIL. Weights sum to exactly 1.0 on every active
  day (asserted to 1e-10; violation is a hard `RuntimeError`).
- Monthly weights are forward-filled across the daily index
  (Convention A: B[t] = weights decided at close t).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 ranking | `nlargest(3)` on COMP (keep='first': ties break in asset-role order) |
| Bill gate | Strict `COMP > 0` holds the asset; `COMP == 0` → BIL |
| Unfilled slots | Remainder to BIL (never left uninvested) |
| BIL in ranking | Excluded — never displaces a ranked asset |

Note: there is NO 10-month SMA gate in this file (that gate belongs to
the book's QTAA variant and to `strategy_ivy.py`).

## 7. Warmup, validity, and start of track record

- 13 valid month-end closes per ranked asset before the first signal
  (`min_history_months=13`); warmup restarts at the trim date because
  the composite is computed on the trimmed panel.
- The daily frame starts at the first signal month (`start_month`);
  earlier rows are not part of the track record.
- **Extension mode:** `ivy_top3_base_ext` starts 2005-09-30 (binder VNQ
  2004-09-29 + 13 month-end closes on the proxy universe
  SPY/EFA/AGG/VNQ/PCRIX/VFISX).

## 8. Panel contract

**DEFAULT trim.** `IvyTop3` does NOT override `Algo.prepare_panel`. The
runner trims the per-mode panel `[SPY, EFA, AGG, VNQ, DBC, BIL]` to the
common valid period (`dropna(how="any")`), and the class's own `run()`
additionally calls `strip_until_all_tickers_valid`. Per the file
docstring, **BIL (live since 2007-05-30) binds the backtest start** —
the 13-close warmup then puts the first live signal around mid-2008 on
the shared panel. The composite's 12-month leg therefore never reaches
into pre-trim history by construction.

**Per-mode panel scoping (Nov 24, 2026):** the class sets
`self.PANEL_UNIVERSE = set(self.investable)`, so the runner restricts
its panel to the active mode's tickers. Without this, the module's
`DATA_SOURCES` (which still lists BIL for the original mode) binds the
`_ext` mode's panel to BIL's 2007 inception — the first runner trial
showed `ivy_top3_base_ext` starting 2008-05-30 instead of 2005-09-30
before this was set. Same opt-in as `GEMExact`. The `_ext` panel is
`[SPY, EFA, AGG, VNQ, PCRIX, VFISX]` (binder VNQ 2004-09-29).

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Fully rebalanced every month-end on the signal
  schedule.
- **Signal → execution:** Repo Convention A — B[t] holds the weights
  decided at close t; the runner's single `B.shift(1)` applies the
  one-day execution lag (positions effective next trading day).
  No lookahead.
- **Between signals:** target weights held constant (forward-filled).

## 10. Worked example

Month-end T. COMP: SPY +5.2%, EFA +3.1%, VNQ −1.4%, DBC +7.9%,
AGG +0.8%. Top-3: DBC, SPY, EFA — all COMP > 0 → 1/3 each.
Next month: COMP: DBC −2.0%, SPY +1.1%, EFA +0.5%, VNQ −3.0%,
AGG −0.5%. Top-3: SPY, EFA, AGG. Slots: SPY 1/3, EFA 1/3, AGG's slot
(COMP −0.5% ≤ 0) → BIL 1/3.

## 11. Reference results (for validation, not for fitting)

**Base mode (runner-trial verified Nov 24, 2026; unthrottled — no
`ivy_top3` label is in `data/stress_throttle_map.csv`):**
`ivy_top3_base`: **7.15% CAGR / 0.63 Sharpe / −19.56% MaxDD daily
(−17.50% monthly)** (2008-05-30 → 2026-11-23). Attempt-37: 7.02% /
−19.56% monthly-basis (same window, panel through 2026-11-20).

### 11a. Extension mode (runner-trial verified Nov 24, 2026; unthrottled)

- `ivy_top3_base_ext`: **7.54% CAGR / 0.67 Sharpe / −19.56% MaxDD daily
  (−17.71% monthly)** (2005-09-30 → 2026-11-23). Proxy chain
  PCRIX/VFISX (overlap costs in §2). The VFISX-held caveat applies:
  failed-gate slots park in VFISX (1–5y Treasuries, ~2y duration), not
  1–3mo bills — 2022: VFISX −4.7% vs BIL +1.4%.

## 12. Known deviations from the paper / write-up

1. **ETF proxies per library convention:** Faber (2009) used
   VTI/VEU/BND/VNQ/DBC index series; the code uses the tradable
   equivalents SPY/EFA/AGG/VNQ/DBC.
2. **T-bills = BIL** (live since 2007), which binds the backtest start;
   Faber's original series ran further back.
3. **No per-asset 10M SMA gate** — correct per the book's GTAA (the gate
   belongs to the QTAA variant).
4. **Defensive-extension `ivy_top3_base_ext` (Nov 24, 2026):** labeled
   proxy reconstruction (PCRIX for DBC, VFISX for BIL — §1, §11a). It is
   NOT the book's rule on the book's universe; it extends the backtest
   window with real mutual-fund proxies at measured overlap cost
   (PCRIX −0.65pp CAGR vs DBC, disclosed). Original mode unchanged.
   The VFISX-held caveat: failed-gate slots park in VFISX, so the
   defensive leg carries ~2y duration — in 2022 VFISX fell −4.7% while
   BIL gained +1.4%.

## 13. Pseudocode

```
INPUT: daily adjusted closes for [SPY, EFA, AGG, VNQ, DBC, BIL], trimmed to common valid
M = last trading close of each calendar month                # trading_calendar.month_end "last"
for each month-end T in M:
    for each of the 5 ranked assets a:
        COMP[a] = (pct_change(3) + pct_change(6) + pct_change(12))/3 on monthly closes
    if any COMP is NaN (fewer than 13 closes) or BIL invalid: no signal yet; continue
    top3 = 3 assets with largest COMP
    w = zeros; slot = 1/3
    for a in top3:
        w[a]   += slot  if COMP[a] > 0
        w[BIL] += slot  otherwise
    w[BIL] += 1.0 - sum(w)        # documented shortfall fallback
    assert sum(w) == 1.0
    emit w as decision weights for T   # Convention A; runner shifts +1
```
