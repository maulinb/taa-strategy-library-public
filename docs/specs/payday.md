# Algorithm Strat — Payday Anomaly (payday)

**Source:** Ma, Aixin & Pratt, William Robert, "Payday Anomaly"
(SSRN), via Quantpedia strategy page
(https://quantpedia.com/strategies/payday-anomaly).
**Implementation:** `research/sandbox/sandbox_strategy_payday.py`
(sandbox-only; NOT promoted, NOT in the paper map).
**Verdict:** PARTIAL — per-event edge replicates almost exactly;
tradable annualised return below the paper's ×12 figure; effect
reversed since 2020.

## 1. The bet

Hold the S&P 500 on the 16th calendar day of each month only.
Semi-monthly paychecks land on the 15th; the retirement-contribution
slice is invested the next day, the 16th — the 3rd-best calendar day
of the month (behind only the 1st and 2nd). Twelve one-day rentals a
year, flat the rest of the time.

## 2. Paper findings (1980–2010, Table 4 Panel B)

| Fact | Value |
|---|---|
| Mean 16th-day return | +0.214% per month |
| Indicative performance | 2.57% p.a. (0.214% × 12) |
| Estimated volatility | 4.31% |
| Maximum drawdown | −12.06% (basis "not stated") |
| Sharpe ratio | 0.6 |
| Significance | t = 3.07, p = 0.00 (1980s–2010s); t = 2.62, p = 0.01 (1950s–2010s) |
| Decay warning | 16th-day rank fell in the 2010s; anomaly fades as pay goes bi-weekly |

## 3. Implementation (this build)

- **Universe:** S&P 500 index (^GSPC daily closes, cached at
  `data/GSPC_daily.csv`, 1950-01-03 → 2026-10-26). Tradable proxy:
  SPY (from 1993).
- **Signal:** calendar only. Held day = the trading day whose
  calendar date is the 16th of the month (buy close of the 15th,
  sell close of the 16th). If the 16th is not a trading day, no
  trade that month.
- **Modes:**

| Mode | Rule |
|---|---|
| `payday_16` | Headline — hold on the 16th |
| `payday_16_trend` | Hold on the 16th only if prior close > 200-day SMA (Quantpedia case-study recommendation) |

- **Costs:** none modelled (one round trip a month).

## 4. Validation (paper window 1980–2010; ours vs published)

| Mode | Per-event mean (ours / paper) | Ann. mean (ours / paper) | Vol (ours / paper) | Sharpe (ours / paper) | MaxDD (ours / paper) |
|---|---|---|---|---|---|
| `payday_16` | +0.206% / +0.214% | 1.73% / 2.57% | 3.24% / 4.31% | 0.53 / 0.6 | −7.66% / −12.06% |
| `payday_16_trend` | +0.215% / +0.214% | 1.28% / — | 2.24% / — | 0.57 / — | −5.07% / — |

**Why the annualised gap:** the paper annualises 0.214% × 12, but
only 261 of 372 months in 1980–2010 had a tradable 16th (8.4
trades/year — ~30% of 16ths fall on weekends/holidays). Tradable
annualised mean = 0.206% × 8.4 = 1.73%. This is a paper-side
annualisation quirk, not a replication failure — the per-event
mean matches to 0.008pp.

**Decade means (per event, headline mode):** 1980s +0.116%,
1990s +0.227%, 2000s +0.334%, 2010s +0.228%, 2020–2026 **−0.281%**
(win 43.9%). Full window: ann. mean 0.86%, Sharpe 0.29,
MaxDD −16.33%. The anomaly has reversed since 2020 — exactly the
decay the paper warned about.

## 5. Drawdowns (observed, full window)

- `payday_16`: MaxDD −16.33%, peak 2020-01-16 → trough 2026-10-16,
  not yet recovered. Worst single 16th 2020-03-16, −11.98% (COVID
  crash Monday); best 2008-12-16, +5.14%.
- `payday_16_trend`: MaxDD −5.65%, peak 1978-05-16 → trough
  1983-05-16, recovered 1986-04-16. Worst held 16th 1993-02-16,
  −2.40%. The filter caps single-day damage but cannot
  manufacture edge when the anomaly is absent.

## 6. Risks and limits

- The edge is ~0.2% a month; one catastrophic day (−12% on
  2020-03-16) erases years of it.
- Structural decay: bi-weekly pay spreads, the effect has reversed
  post-2020. Do NOT promote on the headline alone.
- Weekend 16ths (~30% of months) mean the realised trade count is
  ~8.4/year, not 12.

## 7. How to run

```bash
python3 research/sandbox/sandbox_strategy_payday.py
```

Prints per-mode daily-series stats and per-event stats for the paper
window and the full window, plus a decade split. Data:
`data/GSPC_daily.csv` (yfinance ^GSPC).
