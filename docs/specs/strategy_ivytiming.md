# Implementation Spec — Ivy Portfolio Timing (Faber 10M SMA, 5×20% sleeves)

**File:** `strategy_ivytiming.py` (class `IvyTiming`)
**Source:** Mebane T. Faber (2006), "A Quantitative Approach to Tactical
Asset Allocation" (SSRN); *The Ivy Portfolio* (Wiley, 2009); via the
PortfolioDB strategy card
(https://www.portfoliodb.com/portfolios/ivy-portfolio-timing).
**Replication status:** verified.
**Spec scope:** the single registry mode `ivy_timing`.

## 1. Modes

| Mode | Rule |
|---|---|
| `ivy_timing` | Five 20% sleeves (VTI/VEU/VNQ/AGG/DBC); each sleeve held at 20% iff its month-end close is above its 10-month SMA, otherwise that sleeve's 20% goes to T-bills (BIL). Monthly. |

Single mode. The `"sleeves"` mapping (ticker → 20% weight) is kept as a
universe/weight map and is NOT merged into the `"tickers"` dict.

## 2. Universe (exact tickers and roles)

**Sleeves (5 × 20%):** `VTI` (US total stock market), `VEU`
(international equity), `VNQ` (US real estate), `AGG` (US aggregate
bond), `DBC` (broad commodities).

**Cash leg role:** `{"cash": "BIL"}` — T-bills per the PortfolioDB card
(the original paper's cash substitute).

All six tickers are required in the price panel; missing ones raise
`ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted).
- **Signal calendar:** `groupby(index.to_period("M")).tail(1)` — the
  actual last trading-day row of each calendar month.
- **SMA:** 10-month simple moving average on those month-end closes
  (Faber convention; `rolling(sma_months).mean()`, default 10).
- **Signal computation uses the trimmed panel** (§8).
- **Costs:** none modeled.

## 4. Signal computation (per month-end T)

For each sleeve asset a with sleeve weight 0.20:

- If `SMA10_a(T)` is non-NaN AND `P_a(T) > SMA10_a(T)` (strict):
  sleeve holds the asset at 0.20.
- Otherwise (below the average, or SMA not yet valid): that sleeve's
  0.20 goes to BIL.

Monthly weights therefore ALWAYS sum to exactly 1.0 on every month-end
row (asserted to 1e-10; violation is a hard `RuntimeError`) — including
during warmup, when all five sleeves sit in BIL.

## 5. Portfolio construction

- Five independent 20% sleeves; no cross-sleeve interaction.
- Portfolio equity exposure ∈ {0%, 20%, 40%, 60%, 80%, 100%}; the rest
  is always in BIL. No leverage, no shorting.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Sleeve held | Strict `P > SMA10`; exactly equal → BIL |
| SMA not yet valid | → BIL (sleeve sits in cash through warmup) |
| NaN price | → BIL |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date`: every one of the six assets must have at
  least `need × 21` daily observations (`need = sma_months + 2 = 12` →
  252 trading days); the track record starts at the latest of those
  dates. **BIL (live 2007-05-30) binds** → recorded start 2008-05-28.
- `min_history_months=12`.
- Monthly signals before the valid start date are computed (all-BIL
  during SMA warmup) but excluded from the track record by the
  `px.loc[start_date:]` slice.

## 8. Panel contract

**DEFAULT trim.** `IvyTiming` does NOT override `Algo.prepare_panel`.
The runner trims the per-mode panel `[VTI, VEU, VNQ, AGG, DBC, BIL]` to
the common valid period (`dropna(how="any")`), and the class's own
`run()` additionally calls `strip_until_all_tickers_valid`. The 10M
SMA is computed on post-trim history. Because the SMA only needs 10
month-ends and the valid-start rule independently requires ~252 trading
days per asset, the default trim does not change any live signal — the
binding constraint is BIL's inception, handled identically either way.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Sleeves are re-evaluated and the portfolio
  fully rebalanced every month-end (the Oct 2026 timing fix removed an
  old internal shift that had delayed each monthly signal by a day).
- **Signal → execution:** Repo Convention A — B[t] = weights decided at
  close t; the runner's single `B.shift(1)` applies the one-day lag
  (positions effective next trading day). No lookahead.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

Month-end T. Above 10M SMA: VTI, VNQ, DBC. Below: VEU, AGG.
→ VTI 20%, VNQ 20%, DBC 20%, BIL 40%. Held through the next month;
re-evaluated at the next month-end.

## 11. Reference results (for validation, not for fitting)

From the file docstring (measured vs PortfolioDB card):

- Ours: **4.32% CAGR / 0.52 Sharpe / −18.0% MaxDD**
  (2008-05-28 → 2026-10-08).
- PortfolioDB card (34y): 7.36% CAGR / 0.44 Sharpe / −13.11% MaxDD.
- Trailing 1Y (to Aug-2026): ours +17.1% vs published +17.9%;
  YTD: +11.2% vs +12.3%.

Strategy-specific validation history:
`data/portfoliodb_replication.csv`. Window differences explain most of
the CAGR gap (ours starts 2008 at BIL inception; the card covers 34y).

## 12. Known deviations from the paper / write-up

Per the file: **none material.** 10M SMA on month-end closes (Faber
convention); T-bills = BIL per the PortfolioDB card. ETF tickers
(VTI/VEU/VNQ/AGG/DBC) are the card's own sleeve definitions.

## 13. Pseudocode

```
INPUT: daily adjusted closes for [VTI, VEU, VNQ, AGG, DBC, BIL], trimmed to common valid
M = last trading-day row of each calendar month     # groupby period("M").tail(1)
SMA10[a] = rolling(10).mean() of monthly closes for each sleeve a
for each month-end T in M:
    w = zeros over [VTI, VEU, VNQ, AGG, DBC, BIL]
    for each sleeve a (weight 0.20):
        if SMA10[a](T) is valid and P[a](T) > SMA10[a](T): w[a] = 0.20
        else: w[BIL] += 0.20
    assert sum(w) == 1.0
    emit w as decision weights for T   # Convention A; runner shifts +1
start track record at compute_valid_start_date  # ~252 trading days per asset; BIL binds
```
