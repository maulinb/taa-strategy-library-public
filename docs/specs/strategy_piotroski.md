# Implementation Spec — Piotroski F-Score × Momentum 3×2 Stock Sleeve

**File:** `strategy_piotroski.py` (class `PiotroskiMomentum`)
**Source:** Piotroski, J.D. (2000), "Value Investing: The Use of
Historical Financial Statement Information to Separate Winners from
Losers", Journal of Accounting Research 38 (Supplement): 1–41.
Momentum leg: Jegadeesh & Titman (1993, JF) 12-1 cross-sectional.
Interaction: Piotroski & So (2012, JAE).
**Replication status:** labeled reconstruction (original research
assembly of published components). The 3×2 grid, monthly cadence, and
TTM-quarterly F-score are OUR SPEC, not the papers'.
**Spec scope:** all 4 modes in `MODE_PARAMS` / `MODE_REGISTRY`.

## 1. Modes

| Mode | `sleeve` | Rule |
|---|---|---|
| `piotroski_mom_3x2` | `grid` | Full 3×2 grid: 1/6 capital per cell, each cell top-20 equal-weight |
| `piotroski_strong_mom` | `strong_hi` | Concentrated interaction bet: strong-F (7–9) + high-momentum cell only, full capital |
| `piotroski_only` | `f_only` | Control: F-score alone — top-20 by F (≥7), tie-break momentum |
| `mom_only` | `mom_only` | Control: 12-1 momentum alone — top-20 by momentum |

Per-mode parameter table:

| Mode | `sleeve` | `gamma` | `top_n` |
|---|---|---|---|
| all four | see above | 0.0002 (2 bps half-turnover) | 20 |

`GAMMA = 0.0002` is Maulin's standing realistic cost; `TOP_N = 20`
names per sleeve. (`MODE_REGISTRY` is first assigned a placeholder
`{k: None ...}` at module top and then **reassigned after the class
definition** to `{k: PiotroskiMomentum for k in MODE_PARAMS}` — follow
the final assignment.)

## 2. Universe (exact tickers and roles)

No fixed tickers: the candidate universe at each month-end T is the
**point-in-time S&P 500 membership**
(`data.investable_universe.members_on("sp500", T)`), intersected with
the price panel's columns. A module-level `_TICKERS = {"equity":
"SPY"}` exists only for the SPY buy-and-hold reference in `main()`;
it is not used by the strategy logic.

**Survivorship-bias warning (per docstring, Oct 10, 2026):**
membership is PIT, but `data/sp500_ohlcv.parquet` covers only 672 of
1177 ever-members; removed/delisted tickers are mostly missing from
FMP history. Measured impact on this file's family
(`strategy_stockpick_pit.py`): momentum-only 24.26% on current
constituents → 13.74% on ever-members (−10.5pp);
Piotroski+momentum 18.03% → 12.72% (−5.3pp). **Treat all CAGRs below
as UPPER BOUNDS.**

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_ohlcv.parquet` (daily Close + Open, date ×
  ticker), via `ensure_cache`. `run()` loads its own panel and ignores
  the runner's `S` (`PIT_MANAGED_UNIVERSE = True` — see §14).
- **Fundamentals:** `data/fundamentals_pit_q.csv` (quarterly
  income/balance/cash-flow statements with `acceptedDate`), built into
  the cached monthly F-score panel
  `data/piotroski_fscores_pit.parquet` by `compute_pit_fscore_panel()`
  (via `ensure_cache`; built once, reused).
- **F-score PIT discipline:** for each ticker and fiscal quarter q with
  all three statements present, the 9 signals are computed on TTM(q)
  vs TTM(q−4); the score for q becomes known at `avail[q] = max
  acceptedDate` over the 8 input quarters. Month-end T sees the latest
  quarter with `avail ≤ T` (`merge_asof`, backward). Median reporting
  lag is 34 days, so no blanket 3-month lag is needed; exact dates are
  used. **Caveat:** restated filings resolve to the latest acceptedDate
  globally (`keep='last'` per quarter), so a restatement published
  after T is visible at T. Restatements are rare (<1% of rows);
  directional only.
- **Signal calendar:** month-end.

## 4. Signal computation (per month-end T, T ≥ the 13th month)

1. **Momentum (12-1):** `mom = closes_m.shift(1) / closes_m.shift(12) −
   1.0` on month-end closes (Jegadeesh-Titman 1-month skip).
2. **F-score:** 9 binary signals on TTM-quarterly financials,
   TTM(q) vs TTM(q−4) (quarterly adaptations of Piotroski 2000 —
   labeled deviations):
   - F_ROA: TTM net income / total assets > 0
   - F_CFO: TTM operating cash flow > 0
   - F_DROA: ROA up vs 4 quarters ago
   - F_ACCRUAL: TTM CFO > TTM net income
   - F_DLEVER: totalDebt/totalAssets down vs 4Q ago (quarterly file
     has no longTermDebt field — labeled deviation)
   - F_DLIQUID: current ratio (CA/CL) up vs 4Q ago
   - F_EQOFFER: quarterly weighted-average diluted shares ≤ 1.01×
     shares 4Q ago (1% tolerance; annual-share-count spirit)
   - F_DMARGIN: TTM gross margin up vs 4Q ago
   - F_DTURN: TTM asset turnover (rev/assets) up vs 4Q ago
   Requires 8 quarters of statements; TTM needs 4 consecutive valid
   quarters; requires TTM revenue > 0 in both periods and finite
   inputs. Score ∈ {0..9}.
3. **Candidates:** PIT members at T with both a valid momentum and
   (for F-using sleeves) a valid F-score. If none → the month's row
   stays all-zero (cash).
4. **3×2 sort:** F tiers weak 0–3 / mid 4–6 / strong 7–9; momentum
   hi/lo split at the **median** of the candidate momentum
   distribution. Six cells: (weak|mid|strong) × (hi|lo).
5. **Within-cell selection (top-20, equal-weight):**
   - hi-momentum cells: rank by momentum descending, take top 20.
   - lo-momentum cells: rank by F-score descending, tie-break by
     momentum descending, take top 20.
   - `f_only`: pool = F ≥ 7, rank by F then momentum, top 20.
   - `mom_only`: rank all momentum candidates descending, top 20.
6. **Sleeve weighting:** `grid`: 1/6 capital per cell (cells are
   disjoint by construction); `strong_hi`: the (strong, hi) cell's
   top-20 at full capital; `f_only` / `mom_only`: top-20 at full
   capital. Empty pools contribute nothing.

## 5. Portfolio construction and execution

Own execution engine (`_run_open`) — **honest next-open execution**,
not Convention A:

1. Signal at month-end T close → trade at the **open of the next
   trading day** (`trade_map`: first index row strictly after T).
2. Overnight: the old book earns close_T → open_{T+1}
   (`W *= b_hat·o_rel + (1 − b_hat.sum())`); the residual
   `1 − Σw` is cash earning 0.
3. At the open: trade to the new target; pay `gamma × half-turnover`
   (`to = |w − b_open|₁ / 2`, `gamma = 0.0002`); targets are
   renormalized after zeroing names with non-finite open/close.
4. Intraday: the new book earns open → close; weights drift with
   prices (`b_hat = b_hat·c_rel / Σ`).
5. **Delisted holdings:** a removed holding is ineligible at the next
   rebalance (sold then, marked at last price); a delisted holding
   with no price is frozen at its last valid relative (1.0) until the
   next rebalance liquidates it.
6. The track record is trimmed to the first traded date (leading
   pre-signal period removed); deliberate mid-stream liquidations to
   cash still execute. `res.equity_net`, `res.daily_turnover`,
   `res.execution = "open"` are attached to the result.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| F tiers | weak ≤3, mid 4–6, strong ≥7 |
| Momentum hi/lo | ≥ median → hi; < median → lo |
| Within-cell ties (hi) | momentum descending (pandas sort order) |
| Within-cell ties (lo) | F-score desc, then momentum desc |
| F_EQOFFER | `sh[i] ≤ sh[j] × 1.01` (1% tolerance) |
| Empty candidate pool | Row stays all-zero (cash) |

## 7. Not applicable

No regime gate.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = 14`.
- F-score requires 8 quarters of statements per ticker; momentum
  requires 13 month-ends of prices. The backtest starts **Feb 2016**
  (price panel starts 2015-01-02). Average candidate coverage is
  reported in validation (`avg_members`, `avg_mom_cand`, `avg_F_cand`).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end closes; trades at the
  next open with 2 bps half-turnover cost.
- Monthly stock rotation — materially higher turnover than monthly
  TAA (the standing caveat); turnover is reported per mode per year.

## 10. Worked example

At month-end T, 480 PIT members have valid momentum, 390 also have
valid F-scores. Median momentum = +6.2%. The (strong, hi) cell has 61
names; top 20 by momentum get 1/20 each in `strong_hi` mode (or 1/6 ×
1/20 each in `grid` mode). The trade executes at the next trading
day's open, paying 2 bps on half-turnover.

## 11. Reference results (for validation, not for fitting)

From the file docstring — 2026-10-10 validation, PIT S&P 500, **Feb
2016 → Oct 2026 (10.69y)**, monthly rebalance, next-open execution,
2 bps half-turnover cost. **CAGRs are UPPER BOUNDS** (survivorship
caveat, §2):

| Mode | CAGR | Sharpe | MaxDD | Turnover/yr |
|---|---|---|---|---|
| `piotroski_mom_3x2` | 16.04% | 0.87 | −38.44% | 4.5x |
| `piotroski_strong_mom` | 17.23% | 0.78 | −37.76% | 4.1x |
| `piotroski_only` | 11.25% | 0.65 | −38.22% | 3.4x |
| `mom_only` (12-1) | 16.56% | 0.70 | −38.48% | 4.1x |
| `sp500_equalweight` (benchmark) | 10.88% | 0.66 | −39.69% | 0.4x |
| SPY buy-hold (ref) | 12.01% | 0.75 | −34.10% | — |

Per-cell sleeves (each run at **full capital**, i.e. `B_m × 6`, not
1/6 — not standalone sleeves): strong_hi 17.23%/0.78, strong_lo
9.34%/0.57, mid_hi 15.21%, mid_lo 14.97%/0.86, weak_hi 13.11%/0.60,
weak_lo 22.24%/0.86 on ~7 names with −45.03% MaxDD
(distressed-rebound concentration).

Headline: F-score adds ~+0.7pp CAGR / +0.08 Sharpe over momentum alone
at the top; F alone trails badly (large-cap, not Piotroski's high-BM
universe). Validation files: `data/piotroski_validation_20261010.csv`,
`data/piotroski_grid_cells_20261010.csv`.

**Re-measured 2026-11-15 (#41/#43, same window/panels, next-open,
2bps):** mom_3x2 16.95%/0.90/−38.71%, strong_mom 18.11%/0.80/−37.76%,
only 10.37%/0.61/−38.31%, mom_only 18.04%/0.73/−38.48%. Drift vs Oct 10
is a data-vintage/baseline anomaly (baseline panels irreproducible —
the Oct 16 snapshot is gone); no logic change.

## 12. Known deviations from the source papers

1. **Annual → TTM-quarterly** F-score (needs 8 quarters history, not
   2 years) — our spec.
2. **Leverage** uses totalDebt/totalAssets (quarterly file has no
   longTermDebt field).
3. **Share issuance** compares quarterly weighted-average diluted
   shares vs 4 quarters ago with 1% tolerance.
4. **Universe** is S&P 500 (large-cap), not Piotroski's high
   book-to-market quintile — expect a smaller value premium; here the
   F-score is a quality/profitability tilt, not deep value.
5. The 3×2 grid, monthly cadence, top-20, and next-open execution are
   our spec.

## 13. Pseudocode

```
INPUT: sp500_ohlcv.parquet (daily Close/Open), fundamentals_pit_q.csv
BUILD (once, cached to piotroski_fscores_pit.parquet):
    for each ticker, each fiscal quarter q with 3 statements:
        compute 9 TTM(q)-vs-TTM(q-4) signals (§4.2); score[q] = sum
        avail[q] = max acceptedDate over the 8 input quarters
    month-end T panel: latest score with avail <= T (merge_asof backward)
for each month-end T (>= 13th month):
    members = PIT sp500 members at T ∩ price columns
    mom = close(T-1m)/close(T-12m) - 1
    cand = members with valid mom (∩ valid F for F-sleeves)
    if empty: emit zero row (cash); continue
    tiers = {weak: F<=3, mid: 4-6, strong: F>=7}; med = median(mom)
    for (tier, hi|lo): pool = tier ∩ (mom>=med | mom<med)
        hi: top-20 by mom desc; lo: top-20 by F desc, mom tiebreak
    sleeve weights per §4.6
TRADE (next-open engine):
    signal at T close -> old book earns close->open; trade at open_{T+1}
    pay 0.0002 * half-turnover; new book earns open->close; cash earns 0
trim to first traded date
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel`, and it sets
`PIT_MANAGED_UNIVERSE = True`: `run(S=None)` **ignores the runner's
panel** and loads its own OHLCV panel (`load_ohlcv()`), building the
F-score panel itself. The panel contract is effectively moot. (The
docstring notes "#25 follow-up: loads own panel; runner supplies
minimal frame".)

## 15. Notes for builders

- `DATA_SOURCES`: parquet `[sp500_ohlcv.parquet,
  piotroski_fscores_pit.parquet, spy_daily.parquet]`; csv
  `[fundamentals_pit_q.csv]`; no yahoo/fmp.
- `PRICE_TYPE = "absolute"`.
- `compute_pit_fscore_panel(force=False)` is the expensive builder;
  the parquet cache makes reruns cheap.
- `main()` also runs the per-cell diagnostics and the EW + SPY
  benchmarks; per-cell runs multiply `B_m` by 6 (full capital per
  cell) for standalone reporting.
- Open item (per alignment notes): Piotroski demote-to-sandbox vs keep
  decision is open with Maulin — only the `strong_hi` mode is strong.
