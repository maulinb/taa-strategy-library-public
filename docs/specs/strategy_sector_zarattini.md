# Implementation Spec — Zarattini & Antonacci (2024) Dual-Momentum Industry Trends

**File:** `strategy_sector_zarattini.py` (class `ZarattiniDualMomentum`)
**Source:** Zarattini & Antonacci (Jun 2024), "A Century of Profitable Industry
Trends", SSRN 4857230 — 2025 Dow Award.
URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4857230
**Replication status:** labeled reconstruction — MONTHLY DUAL-MOMENTUM
APPROXIMATION ONLY. The paper's actual system (per the SSRN abstract and the
methodology summary in Massaad et al. 2024, arXiv 2412.14361 sec. 3) is a DAILY
per-industry CTA trend system: Keltner/Donchian channel-breakout entries per
industry, trailing-stop exits, volatility-scaled position sizing
(weight = TargetVol / 14-day industry vol), 200% gross exposure cap, idle cash
in 1-month T-bills. That daily system is NOT implemented here (exact channel
parameters n/k and TargetVol were not recoverable; no daily French-48 panel
locally; no public code exists).
**Spec scope:** the monthly dual-momentum approximation and its 2 registry modes.

## 1. Modes

| Mode | Universe | Cash leg | Parameters |
|---|---|---|---|
| `zarattini_dualmom` | French 48 value-weighted industries (`data/french_48_industry_vw.parquet`) | T-bill (FF monthly RF from 1963-07; 0% before) | FORM_MONTHS=12, N_SELECT=5, MIN_VALID=6 |
| `zarattini_etf` | 11 SPDR sector ETFs (paper used 31 SSGA ETFs — documented substitution) | 0% cash leg (no BIL series in shared data) | FORM_MONTHS=12, N_SELECT=5, MIN_VALID=6 |

Both modes share identical signal logic; they differ only in the return panel
and the cash leg. Registry `tickers` entries are descriptive labels
(`universe`, `cash`), not ticker lists — the actual columns come from the
self-loaded parquets.

## 2. Universe (exact tickers and roles)

**`zarattini_dualmom`:** 48 French industry value-weighted monthly return
series, columns of `data/french_48_industry_vw.parquet`. The file stores
percent values with −99.99 as missing → replaced with NaN, divided by 100.
Cash role: monthly FF risk-free rate from `data/french_ff5_monthly.parquet`
(`RF`/100; series starts 1963-07; pre-1963 the absolute gate uses 0%).

**`zarattini_etf`:** 11 SPDR sector ETFs, in this fixed order:
`XLU, XLP, XLV, XLK, XLY, XLI, XLB, XLC, XLE, XLF, XLRE`
(from `data/sector_etf_prices_11.parquet`, daily closes converted to
month-end returns via `trading_calendar.month_end`). Cash role: earns 0%
(no BIL series used). XLRE starts 2015; XLC starts 2018 — they are ranked
among whatever ETFs have valid history each month (MIN_VALID=6 rule, §4).

If a registry mode is not in MODE_REGISTRY, `from_registry` raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Returns panels (self-loaded, not from the runner):**
  - French mode: `load_french48_vw()` — monthly percent returns → decimal.
  - ETF mode: `load_etf_monthly()` — daily closes → month-end closes
    (last trading day of month) → `pct_change()`.
- **T-bill (French mode only):** `load_ff_rf()` — monthly RF percent → decimal.
- All series sorted ascending by date; strictly causal: the formation window
  for decision month `f` uses only monthly returns through `f`.

## 4. Signal computation (per month m)

`_monthly_weights(rets, rf)` builds the decision matrix `Bm` (decision-month
weights), indexed by month:

Let the month index run m = 0..n−1 and FORM_MONTHS = 12, N_SELECT = 5,
MIN_VALID = 6.

For each m in [12, n):
1. **Formation month:** f = m − 1. Formation window = the 12 monthly returns
   `arr[f−12+1 : f+1, :]` (i.e., the 12 months ending with and including f).
2. **Validity:** `valid` = columns with no NaN anywhere in the window.
   If fewer than 6 are valid → emit zero weights this month (continue).
3. **Cumulative formation return:** `cum_i = Π(1 + r) − 1` over the window,
   per valid column.
4. **Absolute-momentum gate:** `gate` = FF RF at `rets.index[f]` if that date
   is in the RF index, else 0.0. (French mode: 0% pre-1963; ETF mode: rf is
   None so gate = 0.0 always.)
5. **Rank:** `order = np.argsort(-cum)` among the valid columns.
6. **Selection:** `passing` = first N_SELECT=5 in that order with
   `cum > gate` (STRICTLY greater; cum exactly equal to the gate does NOT pass).
   If none pass → zero equity weights this month (100% cash).
7. **Weights:** the passing names each get `1.0 / len(passing)` in `Bm.iloc[f]`
   (decision recorded at the formation month-end f).
8. **Post-pass:** drop leading all-zero rows: return `Bm.iloc[first:]` where
   `first` is the first month with `|Bm|` sum > 1e-12. (If none, returns the
   empty frame.)

Tie-breaking: ranking uses `np.argsort(-cum)` — exact ties resolve by numpy's
default sort order, which is NOT documented as stable in the code. Treat
exact-tie ordering as implementation-dependent (flagged in §11).

## 5. Portfolio construction

- `run_monthly_direct()`: `Bexec = Bm.shift(1)` — the decision at month-end f
  earns the return of month f+1 (library Convention A; fixed Oct 13 2026 —
  before that, weights were recorded hold-during-m and the runner's shift
  held them a month stale).
- `gross = (Bexec × r.fillna(0)).sum(axis=1)` on monthly returns.
- **Cash leg (French mode):** `w_cash = 1 − Bexec.fillna(0).sum(axis=1)`;
  `gross += w_cash × rf_m` where `rf_m` = RF reindexed to Bm's index, NaN→0
  (so pre-1963 cash earns 0%). ETF mode: no cash return (0%).
- **Costs:** `traded = Bexec.diff().abs().sum(axis=1).fillna(Bexec.abs().sum(axis=1))`
  (first live month charges the initial build); `net = gross − 0.0002 × traded`.
  Note: this is 2 bps on the FULL absolute weight change (no ÷2 — unlike
  sectordef/sgtrend which charge 2 bps on half-turnover). Follow the code.
- `equity = initial_wealth × (1 + net).cumprod()`.
- Result is an `AlgoResult(X, Bm, ...)` with `res._port_net = net`,
  `res._equity = equity`. `run()` / `run_daily_direct()` both delegate to
  `run_monthly_direct()`; `run_daily_direct(prices_daily=...)` may inject an
  alternate return panel through `_load` (used for tests).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| Ranking ties | `np.argsort(-cum)` — not documented stable; implementation-dependent |
| Gate | Strict `cum > gate`; equal does NOT pass |
| Min industries | `< MIN_VALID (6)` valid → no signal that month |
| Cash leg (French) | FF RF at formation month; 0% if date missing / pre-1963 |
| Cash leg (ETF) | 0% always |

## 7. Warmup, validity, and start of track record

- **Warmup:** 12 months of monthly returns are required before the first
  decision (first decision month needs months 0..11; recorded at f=11,
  effective from month 12). No class-level `min_history_months` is set on
  the Algo (the Algo default applies).
- A month is live iff ≥6 industries/ETFs have a complete 12-month window
  AND ≥1 passes the T-bill gate (else 100% cash that month — still "live").
- French-48 mode: data starts 1927-07 → first decision ~1928-06, first
  returns ~1928-07. ETF mode: limited by ETF inception; the MIN_VALID=6
  rule lets the strategy start before all 11 ETFs exist (XLRE 2015, XLC 2018).
- Leading all-zero decision rows are trimmed (`Bm.iloc[first:]`); the
  runner additionally trims leading all-zero rows of the reported record.

## 8. Rebalance schedule and execution timing

- **Monthly rebalance:** fully rebalanced every month on the decision schedule.
- **Execution:** decision at formation month-end f takes effect from the next
  month (Bm.shift(1)) — no lookahead. Positions held constant through the
  month.
- **Turnover accounting:** 2 bps on traded value as defined in §5; cash leg
  turnover is implicit (w_cash is derived, not a traded column).

## 9. Panel contract

- `PIT_MANAGED_UNIVERSE = True` — the strategy loads its own panel; the
  runner supplies only a minimal frame.
- The strategy does NOT override `Algo.prepare_panel`. `run()` ignores any
  runner-supplied panel entirely (`run_monthly_direct()` self-loads from the
  three parquets). The runner's default trim-to-common-valid-period contract
  is therefore **moot** — the strategy never consumes the runner's panel.

## 10. Reference results (for validation, not for fitting)

From the file's own (correct) backtest, French-48 mode, 1927-07 → 2026-08:

- `zarattini_dualmom`: **17.18% CAGR / 0.83 Sharpe / −76.54% MaxDD**
  (vol 22.4%). Paper headline (1926–2024): 18.2% / 1.39 / ~−33%
  (vol 12.6%).
- `zarattini_etf`: **not recorded in docstring — re-run before quoting.**

The pre-fix (pre-Oct-13-2026) runner library numbers were a month stale;
do not use them. Vol gap vs the paper is structural (monthly dual-momentum
approximation vs the paper's daily CTA system: their system sits in cash
~47% of days, ours ~2% of months; forensic analysis in the docstring).

## 11. Known deviations and ambiguity flags

1. **Approximation, not replication:** 12-month formation and top-5 count
   are OUR documented assumptions — the paper does not use them.
2. **ETF substitution:** paper used 31 SSGA sector ETFs; we use the 11 SPDR
   panel (`data/sector_etf_prices_11.parquet`).
3. **T-bill series:** FF monthly RF from 1963-07; 0% gate before that.
4. **Cost convention:** 2 bps on FULL absolute weight change (no ÷2) —
   differs from the 2-bps-on-half-turnover convention in sectordef/sgtrend.
   Follow the code.
5. **Tie-break unspecified:** exact `cum` ties resolve via numpy's default
   `argsort` order (not documented stable). A reimplementation should pick
   an explicit deterministic tie-break and note the difference.
6. **Cash accounting:** the French mode's cash leg earns RF on
   `w_cash` — but `w_cash` on the FIRST live month is computed from
   NaN-filled Bexec (`fillna(0)`) while `gross` itself is NaN there; the
   runner trims leading rows, so this does not affect the reported record.

## 12. Pseudocode

```
INPUT: monthly return panel R (French-48 or 11 SPDR month-end returns),
       monthly RF series (French mode only; ETF mode gate = 0)
for m in 12..n-1:
    f = m - 1
    window = R[f-11 : f+1]                      # 12 monthly returns
    valid = columns with no NaN in window
    if count(valid) < 6: Bm[f] = 0; continue
    cum[i] = prod(1 + window[:, i]) - 1  for i in valid
    gate = RF[f] if f in RF.index else 0.0      # 0% pre-1963; 0% ETF mode
    ranked = valid sorted by cum descending     # argsort(-cum)
    passing = first 5 of ranked with cum > gate
    if passing: Bm[f, passing] = 1/len(passing)
    else:       Bm[f] = 0                       # 100% cash
trim leading all-zero rows of Bm
Bexec = Bm.shift(1)
gross = sum(Bexec * R) + (1 - sum(Bexec)) * RF_reindexed   # French mode only
net = gross - 0.0002 * |d(Bexec)|   (first month: |Bexec|)
equity = cumprod(1 + net)
```
