# Implementation Spec — RAMP: Dual Momentum for Smarter Investing (Mirchandani 2026)

**File:** `strategy_ramp.py` (class `RAMPDualMomentum`)
**Source:** Siddharth Mirchandani, "RAMP: Dual Momentum for Smarter
Investing: A Volatility-Scaled, Drawdown-Controlled Equity Strategy",
SSRN abstract=6980898 (15 Mar 2026; posted 10 Jul 2026).
URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6980898
**Replication status:** faithful re-implementation of the specified rules;
PARTIAL-WINDOW validation only (our data starts 2015; the paper's
1994–2025 figures and dot-com/GFC episodes CANNOT be validated). The
RELATIONSHIPS validate on 2016+.
**Spec scope:** both registry modes of the 8-sleeve ensemble.

## 1. Modes

| Mode | ATR overlay | Else identical |
|---|---|---|
| `ramp_base` | No | 8 sleeves, RS + ROR factors, SPX/NDX regime filters, monthly/intramonth exits |
| `ramp_atr` | Yes — per-position multiplier `min(1, ATR252/ATR21)`, one-sided (de-risks only, never levers) | same |

Per-algorithm ticker roles (identical in both modes):
**`spx_proxy` → SPY, `ndx_proxy` → QQQ.**

## 2. Universe

- **Stock universe:** Nasdaq-100 with POINT-IN-TIME membership
  (`data/membership/nasdaq100.csv`: `date_added ≤ date < date_removed`).
  `PIT_MANAGED_UNIVERSE = True` — the class manages PIT itself.
- **Regime proxies:** SPY/QQQ daily closes from `data/regime_proxies.parquet`
  (approximation for the SPX/NDX indices — dividends create a small upward
  bias in the 200-DMA comparison; regime filter is a slow binary so the
  effect is minor).
- **Prices:** `data/nasdaq100_ohlcv.parquet` — FMP EOD Open/High/Low/Close.
  **LABELED LIMITATION:** FMP EOD Close is split-adjusted but NOT
  dividend-adjusted (no adjClose in the panel); Nasdaq-100 is
  tech-heavy/low-dividend so the momentum-ranking impact is minor.

## 3. Signal computation (per month-end signal date s)

Signal dates are positional month-ends of the OHLC panel
(`per[:-1] != per[1:]` plus the last row).

**Eligibility** (per stock, at s): PIT member AND `close > $10`
(split-adjusted close) AND `close > own 200-DMA` (200-trading-day rolling
mean of closes).

**Relative-momentum factors** (vectorized over the full panel):

- RS blend: `0.4*R63d + 0.2*R126d + 0.2*R189d + 0.2*R252d`
  (R_n = close/close.shift(n) − 1).
- ROR: pure 63-trading-day return (`R63d`).

Each factor receives half of capital. Per factor: among eligible names keep
**positive** factor values only (`f > 0`), take the **top 5**
(`nlargest(5)`). If no qualifiers, the sleeve sits in cash.

**Regime filters:** SPX bull = `SPY > SPY 200-DMA`; NDX bull = `QQQ > QQQ
200-DMA` (both evaluated at s; NaN → False).

**ATR overlay** (`ramp_atr` only): per position, multiplier
`min(1, ATR252/ATR21)` with Wilder ATR
(`tr.ewm(alpha=1/n, min_periods=n, adjust=False)` on the true-range panel);
applied PER POSITION (each stock scaled by its own ATRs — [D1] documents
the paper's ambiguity between per-stock and sleeve-level scope).

## 4. The 8-sleeve ensemble

Sleeves = factor {RS, ROR} × regime lens {SPX, NDX} × exit discipline
{monthly, intramonth}; each sleeve = **12.5% of capital** (`SLEEVE_BUDGET =
1/8`).

At each signal s, per sleeve:

1. If its regime filter is bearish → sleeve = 100% cash (12.5%).
2. Else take the factor's top-5 qualifiers; each name gets a 2.5% base
   slot (`SLEEVE_BUDGET / 5`) × the ATR multiplier (1.0 in base mode).
   **Fewer than 5 qualifiers:** the sleeve holds what qualifies (each at
   the 2.5% base slot); the remainder of the 12.5% stays in cash. (Paper is
   silent — documented [D6].)
3. Entry price = the NEXT trading day's OPEN (positions sized on opens).

**Exit disciplines:**

- `monthly`: hold until the next month-end signal; rotate then.
- `intramonth`: same, PLUS **+10% profit take / −20% stop-loss** checked
  daily at the CLOSE against the MONTH-ENTRY price (the next-open fill).
  Exits are modeled AT THE CLOSE on the trigger day (trigger checked at
  close; real stops fill intraday — net effect ambiguous, documented
  [D2/D3]). Post-exit the capital sits in cash until the next month-end
  signal.

## 5. Execution and return accounting (honest next-open)

- `Wt[d]` = weights HELD DURING day d (post-open trades). Monthly signals
  rotate sleeves at the next open; intra-month exits at the close on
  trigger days. Pre-first-execution rows are 100% cash (the honest starting
  position).
- `B[t]` = weights decided at close t = holdings during t+1 (Convention A).
- `X` is close-to-close, EXCEPT on monthly execution days where a K-factor
  corrects the return for the open gap:
  `K = w_old · (open[e]/close[s])` with `w_old` defaulting to 100% cash;
  for each leg, `X[e] = 1 + K·(close[e]/open[e] − 1) + (K − 1)`.
  Last bar has no next open → 1.0.
- **Cash leg** (`_CASH` column): earns 2%/yr → daily gross
  `(1.02)^(1/252)`; on execution days split as `√g` per half-leg.
- B rows are renormalized to sum 1.0; the frame is trimmed to start at the
  first signal date.

## 6. Warmup and start of track record

- The 200-DMA, 252-day momentum, and ATR252 panels need ~252 trading days
  of history; signals before panels are valid produce empty picks (sleeves
  in cash).
- No explicit `min_history_*` in the constructor.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`
  — the contract is effectively MOOT. `run(S)` **ignores the runner's panel
  entirely** (`PIT_MANAGED_UNIVERSE = True`; `_load_data` reads the parquet
  caches and membership CSV itself). Data starts 2015.
- Reference track record: **2015-01 → 2026-10**.

## 7. Reference results (for validation, not for fitting)

Measured by this file's `main()` (2015-01 → 2026-10; zero costs baseline;
cash at 2%/yr; signals at month-end close, orders next session):

| Mode | CAGR | Sharpe | Sortino | MaxDD | Exposure |
|---|---|---|---|---|---|
| `ramp_base` | 14.03% | 0.58 | 0.68 | −31.89% | 67.7% |
| `ramp_atr` | 11.68% | 0.75 | 0.94 | −20.32% | 51.2% |

Relationships validate vs paper: MaxDD cut 36% (paper ~44%), exposure
−16.5pp (paper ~17pp), Sharpe/Sortino up, CAGR cost −2.35pp (paper ~6pp).
2022: atr −8.77% / −10.53% vs paper −7.89% / −10.99% (striking match).
COVID: base +37.7% / −18.5%, atr +21.9% / −12.3% — underperformed the
B&H rebound as the paper honestly documents.

Paper's figures (1994–2025, Norgate SBF data, RealTest — NOT replicable on
our window): base 24.9% CAGR / −33.4% MaxDD / 1.00 Sharpe / 1.61 Sortino /
71.78% exposure; +ATR 18.65% / −18.8% / 1.06 / 1.73 / 54.54% exposure;
B&H NDX 13.85% / −82.89% / 0.61. 2020: paper +12.51% vs B&H +45.13% (the
honest failure case); 2022: paper −7.89% vs B&H −33.05%.

## 8. Known deviations from the source (all labeled in the docstring)

- [D1] ATR scope: applied per position (paper ambiguous).
- [D2]/[D3] Intra-month exit reference = month-entry price; fills at close
  on trigger day; post-exit sits in cash until next month-end (paper silent).
- [D4] Costs: paper specifies none; zero-cost baseline.
- [D5] SPX/NDX proxied by SPY/QQQ (dividend bias in 200-DMA comparison).
- [D6] Fewer than 5 qualifiers: hold what qualifies at 2.5% slots,
  remainder cash (paper silent).
- [D7] Price > $10 on split-adjusted (not dividend-adjusted) close.

## 9. Ambiguity flags

1. **Top-5 tie-break:** `nlargest(5)` default ordering on exact ties —
   unspecified; follow pandas.
2. **Factor positivity:** names must have strictly positive factor value
   (`f > 0`); exactly 0.0 is excluded.
3. **B's `_CASH` column:** the weights frame has a `_CASH` column (not a
   traded ticker) — consumers must treat it as the cash leg.

## 10. Pseudocode

```
INPUT: Nasdaq-100 OHLC panel (2015+), PIT membership spells, SPY/QQQ regime proxies
compute R63,R126,R189,R252; RS = 0.4R63+0.2R126+0.2R189+0.2R252; ROR = R63
sma200 per stock; SPX/NDX 200-DMA bull flags; ATR21/ATR252 (Wilder)
for each month-end signal s:
    for each of 8 sleeves (factor × regime × exit):
        if regime bearish at s:  sleeve = 12.5% cash; continue
        tops = top-5 eligible (member, close>10, close>sma200, factor>0)
        for t in tops:
            mult = min(1, ATR252/ATR21) if atr mode else 1.0
            size = 2.5% * mult, entered at open of next trading day
        uninvested sleeve budget -> cash
    daily d in (exec_day .. next_exec_day):
        intramonth sleeves: if close/entry - 1 >= +10% or <= -20%: exit at close, to cash
        record Wt[d] (weights held during d; starts 100% cash)
B = Wt shifted: B[t] = decision at close t (holdings during t+1)
X: close-to-close, K-factor corrected on execution days (§5); cash leg = 1.02^(1/252)
```
