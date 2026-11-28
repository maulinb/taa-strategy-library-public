# Implementation Spec — HFEA (Hedgefundie's Excellent Adventure), real tickers

**File:** `strategy_hfea_real.py` (class `HFEAReal`)
**Source:** Bogleheads forum (2019), "Hedgefundie's Excellent Adventure"
thread (bogleheads.org/forum/viewtopic.php?t=272007); Optimized Portfolio
live tracking since Oct 2019. A 3×-leveraged static risk-parity-style
allocation.
**Replication status:** verified replication (docstring: "Status: verified
replication"; validation "Ours: 22.70% / 0.77 / -67.88% (2009-2026, real)").
**Spec scope:** the `HFEAReal` class and its 3 registry modes.

## 1. Modes

| Mode | Allocation | Tickers (roles) | Notes |
|---|---|---|---|
| `hfea_55_45` | 55% UPRO / 45% TMF | `{"equity": "UPRO", "bond": "TMF"}` | Classic HFEA |
| `hfea_40_60` | 40% UPRO / 60% TMF | `{"equity": "UPRO", "bond": "TMF"}` | Conservative variant |
| `sso_2x` | 100% SSO | `{"equity": "SSO"}` | 2× S&P buy-and-hold baseline; no bond leg |

Each `MODE_PARAMS` entry carries its own `tickers` dict and target
weights (`w_upro`, `w_tmf`); `MODE_REGISTRY = {k: HFEAReal for k in
MODE_PARAMS}`.

## 2. Universe (exact tickers and roles)

- `hfea_55_45`, `hfea_40_60`: `equity = "UPRO"` (3× daily S&P 500),
  `bond = "TMF"` (3× daily long Treasury).
- `sso_2x`: `equity = "SSO"` (2× daily S&P 500); `bond` is absent
  (`tickers.get("bond")` → None; `self.tickers = [SSO]`).
- `self.tickers`, `self.investable`, `self.all_assets` = the mode's
  declared tickers. Weights are exactly the static targets; the
  algorithm reads tickers from `self.config["tickers"]`, never literals.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (real tickers — the daily-reset
  leverage and volatility decay are in the price series themselves, not
  synthesized).
- **Signal calendar:** quarter-ends = actual last trading day of each
  calendar quarter: `px.groupby([year, quarter]).tail(1)`.
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `Algo.prepare_panel` — the runner applies the **default trim** (common
  valid period). `run()` additionally calls
  `self.strip_until_all_tickers_valid(S)`, so the track record starts at
  the first date on which all of the mode's tickers have valid data
  (UPRO inception Jun 2009 / TMF Apr 2009 / SSO Jun 2006 gate the
  window).

## 4. Signal computation (per quarter-end Q)

No signal is computed — the portfolio is **static**: on every
quarter-end date the target weights are the mode's constants
(0.55/0.45, 0.40/0.60, or 1.0 SSO). There is no conditioning, no
lookback, and no warmup beyond the inception-date trim.

## 5. Portfolio construction

- `Bm` is a monthly-indexed... no — a **quarter-end-indexed** weight
  frame: each quarter-end row = the static target weights.
- Between quarter-ends: weights held constant (forward-filled on the
  daily index).
- Weights sum to 1.0 by construction (constants); long-only.

## 6. Tie-breaking

Not applicable — no ranking or comparison decisions exist.

## 7. Warmup, validity, and start of track record

- No lookback warmup. The first allocation date is the first quarter-end
  on/after the strip date (all tickers valid). Between panel start and
  the first quarter-end, weights are zero (pre-first-quarter-end rows
  forward-fill from nothing → 0.0 after `fillna(0.0)`).
- Note the pre-trim `px.dropna(how="all")` in `run_daily_direct` also
  drops all-NaN rows.

## 8. Rebalance schedule and execution timing

- **Rebalance:** quarterly, fully rebalanced to target weights on every
  quarter-end, whether or not positions drifted.
- **Signal → execution:** B[Q] = weights decided at close Q; the runner
  applies the single execution shift (effective T+1). No lookahead.

## 9. Costs

- **None modeled.** Reported figures are gross of commissions/taxes;
  the quarterly rebalance of 3× ETFs is the only trading.

## 10. Reference results (for validation, not for fitting)

From the file docstring / paper map (real tickers, 2009 → 2026):

- `hfea_55_45`: **22.70% CAGR / 0.77 Sharpe / −67.88% MaxDD**
- `hfea_40_60`: **16.30% / 0.57 / −73.14%**
- `sso_2x`: **26.56% / 0.77 / −59.34%**

The 2022 episode broke the strategy's core assumption: stocks and bonds
fell together and the correlation the rebalance premium depends on
inverted (−67.88% MaxDD on the classic mode).

## 11. Known deviations from the source thread

1. **Execution timing:** next-day execution per library convention (the
   thread discusses trading "at the close").
2. **Real tickers vs synthetic leverage:** deliberate — real UPRO/TMF/SSO
   prices embed the daily-reset volatility decay the original simulated
   backtests approximated.
3. **Costs:** none modeled (gross).
4. The `sso_2x` mode is a library baseline, not part of the original
   thread recipe.

## 12. Pseudocode

```
INPUT: daily adjusted closes P for the mode's tickers (runner-trimmed to common valid period)
Q = actual last trading day of each calendar quarter
for each quarter-end q in Q:
    row = zeros
    if mode == sso_2x:  row[equity] = 1.0
    else:               row[equity] = w_upro; row[bond] = w_tmf
    emit row as decided-at-close-q weights (runner applies T+1)
forward-fill quarterly weights onto the daily index; hold constant between quarter-ends
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
