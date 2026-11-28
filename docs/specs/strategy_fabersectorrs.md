# Implementation Spec — Meb Faber Sector Relative Strength (top-3, 3m ROC, 10m SMA gate)

**File:** `strategy_fabersectorrs.py` (class `FaberSectorRS`)
**Source:** Mebane Faber, "Relative Strength Strategies for Investing" (2010),
SSRN abstract_id=1585517 (summary: https://therobusttrader.com/meb-fabers-sector-rotation-strategy-what-is-it/).
**Replication status:** verified spec — rules summarized from the public paper;
no numeric validation on file vs the paper's figures [needs review].
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Rule |
|---|---|
| `fabersectorrs_standard` | 9 sector SPDRs ranked by 3-month ROC at month-end; hold top 3 equal-weighted; invest only when SPY closes above its 10-month SMA, else 100% BIL |

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `market` | SPY (10m SMA gate reference) |
| `cash` | BIL (gate-off parking) |

**Sectors (9):** `XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY` — the nine
sector SPDRs. **XLC is excluded** (did not exist until 2018; excluded for a
clean real-ticker universe — deviation A2). The paper backtested 10
Fama-French industry sectors on 1920s data; this implementation uses the 9
tradable SPDRs.

`investable = sorted(set(sectors) | {market, cash})`. If any of the 11 tickers
is missing from the input panel, construction fails loudly (KeyError on
column selection).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end closes as the last observed daily row within
  each calendar month (`groupby(index.to_period("M")).tail(1)`, sorted).
- **3-month ROC:** `prices_m[sectors].pct_change(roc_months)` with
  `roc_months = 3` — close_t / close_{t−3} − 1 on month-end closes.
- **10-month SMA gate:** `prices_m[market].rolling(sma_months).mean()` with
  `sma_months = 10` (default `min_periods=10` — needs 10 valid month-ends);
  gate ON iff `close_M(SPY) > SMA10(SPY)` — strict greater-than.
- **Tie-breaking (A3):** ties in the 3m ROC ranking are broken by pandas
  `sort_values` order — deterministic given identical input (documented as
  "ticker order" in the code; in practice `sort_values(ascending=False)` on
  the ROC series, i.e. index order for exact ties). Ties are rare with real
  data.

## 4. Signal computation (per signal date T)

1. `rrow` = 3m ROC values at T with NaNs dropped; `gate_on(T)` = SPY close >
   SPY 10m SMA at T (NaN → False).
2. If `gate_on(T)` AND at least `top_n = 3` sectors have a valid ROC:
   `top` = 3 sectors with the largest 3m ROC; each gets 1/3.
3. Else (gate off, or insufficient valid ROCs): 100% BIL — the paper's "sell
   all positions" implemented as the T-bill ETF (deviation A1; the paper's
   backtest used cash).
4. Monthly weights must sum to exactly 1.0 on every month-end (verified to
   1e-10; violation is a hard `RuntimeError`).

## 5. Portfolio construction (per signal date T)

- **Risk sleeve:** top-3 sectors by 3m ROC, 1/3 each — full rotation monthly
  (sectors falling out of the top 3 are sold, newcomers bought).
- **Gate-off:** 100% exit to BIL — binary, no partial defensive sleeve.
- Weights sum to exactly 1.0 on every signal date.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| ROC ranking ties | Deterministic `sort_values` order (A3) |
| Gate | Strict `SPY close > 10m SMA`; exactly-on-the-average = gate OFF |
| Gate-off or < 3 valid ROCs | 100% BIL |

## 7. Warmup, validity, and start of track record

- **Warmup is panel-relative:** `compute_valid_start_date` = first month-end
  at which the 3m ROC is valid for ALL 9 sectors AND the 10m SMA is valid for
  SPY (needs 10 valid month-ends for the SMA, 4 for the ROC). The daily
  execution frame is sliced to `start_date:`.
- Class-level `min_history_months = sma_months + 1 = 11`.
- **Panel contract:** DEFAULT — `prepare_panel` is NOT overridden; the runner
  hands this strategy the standard trimmed panel (common valid period across
  the 11 tickers). This is correct: `run()` calls
  `strip_until_all_tickers_valid` first and both signals (3m ROC, 10m SMA)
  are trailing windows defined relative to the panel received; the internal
  `compute_valid_start_date` then locates the first valid signal on that
  panel. No pre-trim history is needed.
- Note: the file's `main()` additionally applies a weekday filter
  (`dayofweek < 5`); the library path does not.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; fully rebalanced every month-end
  (rotation among the top 3 plus the binary gate).
- **Signal → execution:** the month-end-T signal is decision-aligned
  (recorded at T) and effective from the **next trading day** (T+1).
  Convention A — the code comments state this explicitly ("B[d] holds the
  weights DECIDED at the close of day d… the runner applies it starting day
  t+1"); no pre-shift inside the file. No lookahead.
- **Between signals:** weights held constant (forward-filled: the month-end
  signal rows are unioned with the daily index and carried forward to the
  trading days of the month they govern). No intra-month trading.
- **Costs:** none modeled.

## 9. Worked example

At month-end T: SPY close = 410, SPY 10m SMA = 395 → gate ON. 3m ROCs:

| Sector | 3m ROC | Sector | 3m ROC |
|---|---|---|---|
| XLE | +14.2% | XLI | +3.1% |
| XLK | +9.8% | XLB | +1.2% |
| XLY | +6.4% | XLP | −0.8% |
| XLV | +4.0% | XLU | −2.5% |
| XLF | +3.9% | | |

Top-3: XLE, XLK, XLY → 1/3 each. If instead SPY close = 390 < 395 → gate OFF
→ 100% BIL regardless of the ranking.

## 10. Reference results (for validation, not for fitting)

- **No figures on file.** The docstring states "Validation: none on file vs
  paper figures [needs review]" — the paper's own numbers were not
  replicated against [flagged for reviewer: run the mode and record
  CAGR/Sharpe/MaxDD].
- The file's `main()` prints a gate sanity check (gate-OFF month counts,
  including 2008/2009/2020/2022 breakdowns) rather than a validation table.

## 11. Known deviations from the source

1. **Cash proxy:** gate-off "sell all positions" → 100% BIL (the paper's
   backtest used cash; BIL is the library's standard cash proxy).
2. **Universe:** 9 tradable sector SPDRs vs the paper's 10 Fama-French
   industry sectors; XLC excluded (incepted 2018).
3. **Tie-breaking:** deterministic sort order (the paper does not specify).
4. **Execution:** month-end signal applied from the next trading day (library
   no-lookahead convention).

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P for the 9 sectors + SPY + BIL
P = strip_until_all_tickers_valid(P)          # run() strips first
M = actual last trading day of each calendar month in P (sorted)
ROC = month-end closes pct_change(3)          # 3-month rate of change
SMA = SPY month-end closes rolling(10).mean() # 10-month SMA, min_periods=10
gate(T) = (SPY close(T) > SMA(T))              # strict; NaN -> False
for each signal date T in M (chronological):
    r = ROC row at T, NaNs dropped
    if gate(T) and len(r) >= 3:
        top = 3 sectors with largest ROC       # ties: sort_values order
        w[s] = 1/3 for s in top
    else:
        w[BIL] = 1.0
    assert sum(w) == 1.0  (tolerance 1e-10)
    emit w for signal date T
# Warmup (panel-relative):
S = first month-end with valid 3m ROC on all 9 sectors AND valid 10m SMA
daily track record = dates >= S; monthly weights forward-filled (Convention A:
runner applies the one-day execution lag); held constant intra-month
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
