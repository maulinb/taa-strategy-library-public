# Implementation Spec — GEM + Emerging Markets Dual Momentum (gem_em)

**File:** `strategy_gem_em.py` (class `GEMEmergingMarkets`)
**Source:** PortfolioDB practitioner variant (2014),
"Dual Momentum Investing; PortfolioDB variant splits EM out"
(URL: https://www.portfoliodb.com/portfolios/gem-emerging-markets-dual-momentum),
built on Gary Antonacci's GEM framework ("Dual Momentum Investing", 2014).
**Replication status:** verified replication of the PortfolioDB card rule
(per file docstring; note the window-mismatch caveat in §11).
**Spec scope:** the two modes `gem_em` and `gem_em_ext` in
`GEMEM_MODE_REGISTRY`.
⚠️ Registry has **no top-level `MODE_REGISTRY` alias** in this file.

## 1. Modes

| Mode | Absolute gate | Relative leg | Defensive leg |
|---|---|---|---|
| `gem_em` | SPY 12m > BIL 12m (strict) | 100% strongest of SPY / EFA / EEM by 12m return | 100% AGG |
| `gem_em_ext` | SPY 12m > VFISX 12m (strict) | 100% strongest of SPY / EFA / VEIEX by 12m return | 100% VBMFX |

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict: `{"us": "SPY", "tbill": "BIL", "defensive": "AGG"}`.
Separate `"equities"` list: `["SPY", "EFA", "EEM"]` — EFA/EEM are NOT in the
`"tickers"` dict (convention note: the competing equity tickers live outside
the role dict; the roles name only the absolute-gate reference and the
defensive parking).

Roles: `us` = SPY (absolute-momentum gate reference), `tbill` = BIL
(absolute-momentum benchmark), `defensive` = AGG (parking when the gate
fails). `us` doubles as one of the three equity candidates.

**Extension mode `gem_em_ext` (Nov 24, 2026; audit §2, pushed to the honest
pre-GFC limit per Maulin's Nov 24 12:54 amendment):** `tbill` = VFISX,
`defensive` = VBMFX, equities = [SPY, EFA, VEIEX]. Proxy fidelity
(measured Nov 24, 2026): VBMFX vs AGG dCAGR 0.00pp on the overlap window
(same Bloomberg Aggregate index); VEIEX vs EEM monthly-ret corr 0.978,
overlap cost dCAGR −0.64pp (FTSE vs MSCI EM index + expense-ratio gap —
disclosed). Earliest honest start 2002-10-10 (binder EFA 2001-08-27 + 294
warmup rows). NOTE: on the common window from 2002-10-10,
`gem_em_ext`'s equity curve is identical to `gem_3way_equity_ext`'s
(max |diff| 0.0000, daily-return corr 1.0000) — same gate (SPY vs VFISX),
same candidates (SPY/EFA/VEIEX), same defensive leg (VBMFX), both always
100% in one asset; the two engines differ only in the warmup gate
(294 vs 262 rows → 6-week later start for `gem_em_ext`).

Full traded universe = {SPY, EFA, EEM, BIL, AGG} (5 tickers). DATA_SOURCES
declares yahoo: AGG, BIL, EEM, EFA, SPY.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (`auto_adjust=True`), ffill'd in `main()`.
- **Signal calendar:** month-end closes derived from the daily panel
  (`groupby(index.to_period("M")).tail(1)` on rows with any valid data —
  the last observed daily row within each calendar month).
- **Momentum:** 12-month total return on month-end closes:
  `mom12 = prices_m.pct_change(12)`.
- **Absolute gate:** `us_mom > tbill_mom` strictly — equality fails the gate
  (falls to AGG).
- **Start-date computation:** `compute_valid_start_date` requires roughly
  `need*21` daily observations per asset (`need = lookback_months + 2` = 14
  → 294 daily rows); the start is the max across assets of the 294th daily
  observation. Raises `ValueError` for missing assets or short histories
  (fail loudly, never silently).

## 4. Signal computation (per month-end)

For each month-end date:
1. Read 12m returns for the three equities, `us_mom` (SPY 12m), and
   `tbill_mom` (BIL 12m).
2. If all three equity 12m returns are valid AND `us_mom`/`tbill_mom` are
   valid AND `us_mom > tbill_mom` → 100% to the single strongest equity by
   12m return (`sort_values(ascending=False).index[0]`).
3. Otherwise (gate fails or any required momentum is NaN) → 100% AGG.
4. Assert monthly weights sum to 1.0 (atol 1e-10); violation raises
   `RuntimeError`.

Note: the absolute check is SPY-vs-BIL only, per the card's philosophy —
it does NOT test the relative winner (consistent with the file's documented
intent, and a stated deviation from Antonacci's original GEM, §12).

## 5. Portfolio construction

Single-sleeve, all-or-nothing: each month-end emits either 100% of one
equity (SPY/EFA/EEM) or 100% AGG. No partial allocations, no blending.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Absolute gate | strict `us_mom > tbill_mom`; equality or NaN → AGG |
| Equity selection | highest 12m return wins; ties resolve by pandas `sort_values` order (implementation-defined — NOT a deterministic universe-order rule) |
| Missing momentum | any NaN among the required legs → 100% AGG |
| Weight invariant | monthly and daily weights must sum to 1.0 within 1e-10, else hard error |

## 7. Gates/filters

The absolute-momentum gate (SPY 12m vs BIL 12m) is the only regime filter;
there is no Sahm gate, trend filter, or vol cap in this file.

## 8. Warmup, validity, and start of track record

- Constructor: `min_history_months=14`.
- `compute_valid_start_date`: every asset needs ≥ 294 daily observations
  (14×21); the track record starts at the latest 294th-observation date
  across assets — 2008-07-28 in the reference data.
- **Extension mode:** `gem_em_ext` starts 2002-10-10 (binder EFA
  2001-08-27 + 294 rows on the proxy universe SPY/EFA/VEIEX/VFISX/VBMFX).
- **Panel contract (Oct 18, 2026):** GEM+EM does **not** override
  `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")` over the panel). `run()` additionally calls
  `strip_until_all_tickers_valid(S)` before `run_daily_direct`, and the
  monthly-weight loop needs 13 month-ends of history for the first 12m
  read, so early month-ends emit no weights. Momentum is computed on
  month-end closes (13 month-ends → first 12m read), i.e. a genuine
  12-month window — no pre-trim full-history SMA-style indicator reaches
  behind the trim date, so the default contract is safe here.
- **Per-mode panel scoping (Nov 24, 2026):** the class sets
  `self.PANEL_UNIVERSE = set(self.investable)`, so the runner restricts
  its panel to the active mode's tickers. Without this, the module's
  `DATA_SOURCES` (which still lists BIL for the original mode) binds the
  `_ext` mode's panel to BIL's 2007 inception — the first runner trial
  showed `gem_em_ext` starting 2008-07-14 instead of 2002-10-10 before
  this was set. Same opt-in as `GEMExact`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, fully rebalanced at each month-end.
- **Execution:** monthly weights are forward-filled onto the daily index
  and then **shifted by 1 trading day** inside `run_daily_direct`
  (`reindex(combined).ffill().shift(1)`) — positions take effect the next
  trading day (no lookahead). Leading rows before the first defined signal
  carry zero weight (`fillna(0.0)`).
- **Daily weights invariant:** active daily rows must sum to 1.0 within
  1e-10, else hard error.

## 10. Worked example (month-end t)

12m month-end returns: SPY +10%, EFA +14%, EEM +8%, BIL +4.5%.
`us_mom` (10%) > `tbill_mom` (4.5%) → gate passes; strongest equity = EFA
(14%) → 100% EFA for the next month (effective next trading day).
If SPY 12m = +3% ≤ BIL +4.5% → 100% AGG.

## 11. Reference results (for validation, not for fitting)

From the file docstring (window 2008-07-28 → 2026-10-08):

- `gem_em`: **8.02% CAGR / 0.46 Sharpe / −33.7% MaxDD (daily; −22.2% monthly)**
- PortfolioDB card (31y window): 13.00% / 0.60 / −22.1%. Near-term cross-check:
  1Y (Aug-2026): ours +36.1% vs published +39.9% (leaderboard #1);
  YTD: +22.7% vs +23.1% (near-exact).

⚠️ WINDOW CAVEAT: the card's figures cover ~31 years; our window is ~18
years (bounded by EFA/AGG-era ETF history and the 294-day start rule), so
the CAGR gap is not an apples-to-apples replication miss. Detailed
replication rows: `data/portfoliodb_replication.csv`.

### 11a. Extension mode (runner-trial verified Nov 24, 2026; unthrottled —
`gem_em_ext` is not in `data/stress_throttle_map.csv`, so the runner
applies no throttle to it, unlike the throttled original)

- `gem_em_ext`: **9.91% CAGR / 0.64 Sharpe / −38.52% MaxDD daily
  (−27.45% monthly)** (2002-10-10 → 2026-11-23). Proxy chain
  VEIEX/VFISX/VBMFX (overlap costs in §2). Original `gem_em` attempt-37:
  7.06%/−24.19% monthly-basis MaxDD (2008-07-14 →, throttled).

## 12. Known deviations from the paper

1. **None material** per the file docstring — the absolute check is
   SPY-vs-BIL only, per the card's own philosophy.
2. Distinct from `strategy_gem4.py`'s `gem_3way_equity` mode (which uses
   VEA/VWO, not EFA/EEM, and a different engine) — this file implements the
   PortfolioDB rule faithfully in the current Algo style.
3. Execution is next-trading-day (library no-lookahead convention); the card
   does not specify execution timing.
4. **Defensive-extension `gem_em_ext` (Nov 24, 2026):** labeled proxy
   reconstruction (VEIEX for EEM, VFISX for BIL, VBMFX for AGG — §1, §11a).
   It is NOT the card's rule on the card's universe; it extends the
   backtest window with real mutual-fund proxies at measured overlap cost
   (VEIEX −0.64pp CAGR vs EEM, disclosed). Original mode unchanged.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel for SPY, EFA, EEM, BIL, AGG
S = strip_until_all_tickers_valid(S)
prices_m = month-end closes of S                 # last trading day per month
mom12 = prices_m.pct_change(12)
start = max over assets of 294th daily observation   # compute_valid_start_date
for each month-end date in prices_m.index:
    if all equity moms valid and us_mom, tbill_mom valid and us_mom > tbill_mom:
        w = 1.0 on argmax 12m equity return
    else:
        w = 1.0 on AGG
    assert sum(w) == 1.0
B_d = monthly weights ffwd onto daily index, SHIFTED by 1 trading day
X_d = daily gross returns from start
portfolio return = (B_d.shift(1) * (X_d - 1)).sum(axis=1)   # evaluation convention
```
