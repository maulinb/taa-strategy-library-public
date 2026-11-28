# Algorithm Strat — End-of-Month Treasury Returns (eomtreas)

**Source:** Hartley, J. & Schwarz, K. (2019), "Predictable End-of-Month
Treasury Returns", SSRN 3440417. PDF:
`docs/literature/hartley_schwarz_eom_treasury_2019.pdf`.
**Implementation:** `strategy_eomtreas.py` (repo root; promoted from
`research/sandbox/sandbox_strategy_eomtreas.py` 2026-10-31; paper-map
row proposed to the coordinator, not yet added by this promotion).
**Verdict:** VERIFIED (labelled reconstruction, prose-figure validation).

## 1. The bet

Long Treasury securities for just the last few days of each calendar
month; flat the rest of the month. The paper shows the entire term
premium is earned at month-end — average excess returns over all
other days are ~zero — because insurers and index funds buy
Treasuries into month-end (benchmark-index rebalancing on the final
trading day; balance-sheet window dressing). The premium is earned
on the final day itself for every calendar month.

## 2. Paper findings (1990–2018)

| Fact | Value |
|---|---|
| 10y note, last 3 trading days | +0.25% avg excess return / month (~3pp annualised) |
| 30y, last 2 trading days (on-the-run) | 4.5% annualised excess return |
| Longest-maturity futures, last few days | annualised excess > 3pp |
| Sharpe ratio, EOM strategies | ~1 across maturities (Table 3) |
| Best risk–reward | 2- and 5-year maturities (low duration risk per unit of premium) |
| Optimal window (Sharpe) | final 2–3 trading days; 3–5 days for excess-return magnitude |
| Win rate | excess returns positive 55–70% of months |
| Stability | positive in every 5-year subperiod; no structural break (Bai–Perron p > 0.25) |
| Costs | off-the-run bid–ask 2–3bp vs ~25bp/month at the 10y — negligible at long maturities |
| Quarter-ends | do NOT drive it (quarter-end spec weakens significance for 5y/10y) |
| 3-month bills | avg excess < 1bp — the effect is a long-maturity phenomenon |

## 3. Implementation (this build)

- **Universe:** IEF (7–10Y, ~10y note), TLT (20+Y, ~30y), SHY (1–3Y, ~2y).
- **Signal:** calendar only. Held days = the last *k* trading days of
  each calendar month. Entry at the close of the (k+1)-th-to-last
  trading day; exit at the close of the last trading day.
- **Financing:** BIL (T-bill ETF) as the GC-repo proxy. Daily strategy
  return = `r_ETF − r_BIL` on held days, 0 on flat days (self-financed
  excess return, as in the paper).
- **Sample:** starts at the first date both legs have closes
  (BIL binds: 2007-05-30). Paper window for validation:
  2007-05-30 → 2018-12-31; full window to 2026-10-26.
- **Costs:** none modelled (ETF spreads ~1bp for IEF/TLT).

### Panel contract

`SELF_LOADING = True`: `run()` ignores the runner's panel entirely
and loads its own daily closes from `data/taa_prices.csv` via
`data/ensure_cache.ensure_cache` (registered builder
`data/pull_taa_prices.py`). The strategy needs the full, untrimmed
daily panel: month-end masks are computed on the panel's trading
days and returns are day-over-day percentage changes, so the sample
must start at the first date both legs have closes (BIL binds:
2007-05-30) rather than at a runner-imposed common start. There is
no `prepare_panel` and no indicator warmup, so there is no
compute-then-trim ordering subtlety: the code computes returns on
the full panel and the track record starts at the first joint close.
A trimmed substitute panel must not be used — the strategy does not
read it, but any reimplementation must reproduce the first-joint-
close start, not a common-valid-period trim.

### Modes

Each mode is its own row (modes are never collapsed):

| Mode | ETF | k | Meaning |
|---|---|---|---|
| `eom_ief3` | IEF | 3 | Headline — 10y proxy, last 3 days |
| `eom_ief2` | IEF | 2 | 10y proxy, last 2 days |
| `eom_ief5` | IEF | 5 | 10y proxy, last 5 days (max excess-return window) |
| `eom_tlt2` | TLT | 2 | 30y proxy, last 2 days |
| `eom_tlt3` | TLT | 3 | 30y proxy, last 3 days |
| `eom_shy3` | SHY | 3 | 2y proxy, last 3 days (best Sharpe) |

## 4. Validation (paper window 2007-05-30 → 2018-12-31; ours vs published)

| Mode | Avg monthly excess (ours / paper) | Ann. mean (ours / paper) | Monthly Sharpe (ours / paper) | Win rate (ours / paper) |
|---|---|---|---|---|
| `eom_ief3` | +0.238% / +0.25% | +2.86% / ~3pp | 1.20 / ~1 | 66.4% / 55–70% |
| `eom_tlt2` | +0.354% / — | +4.25% / 4.5% | 1.01 / ~1 | 61.4% / 55–70% |
| `eom_tlt3` | +0.458% / — | +5.50% / — | 1.11 / ~1 | 66.4% / 55–70% |
| `eom_ief5` | +0.288% / — | +3.45% / — | 1.32 / ~1 | 69.3% / 55–70% |
| `eom_shy3` | +0.065% / small-positive | +0.78% / — | 1.65 / ~1 | 74.3% / 55–70% |

Daily-series stats (paper window): `eom_ief3` CAGR 2.89%, vol 2.44%,
Sharpe 1.18, MaxDD −6.00%; `eom_tlt3` CAGR 5.54%, vol 5.27%, Sharpe
1.05, MaxDD −12.01%; `eom_shy3` CAGR 0.79%, vol 0.51%, Sharpe 1.55,
MaxDD −0.44%.

Full window (to 2026-10-26): `eom_ief3` monthly Sharpe 1.13, win
64.1% — the edge persists out of sample. Gross (non-excess)
sensitivity for `eom_ief3` on the paper window: mean/mo +0.245%,
monthly Sharpe 1.25 (BIL deduction costs ~0.007pp/month).

**Validation caveats:** the paper's Tables 1/3/7/8 are image-only in
the PDF, so validation is against the paper's PROSE figures, not
table cells. The ETF sample starts 2007, not 1990. Labelled
reconstruction: ETF total returns (incl. coupons/fees) vs the paper's
fitted zero-coupon curve / on-the-run prices; BIL vs GC repo financing.

## 5. Drawdowns (observed, full window)

- `eom_ief3`: MaxDD −6.00%, peak 2008-12-29 → trough 2009-05-27,
  recovered 2010-06-29. Grinding duration bear after the 2008
  flight-to-quality peak; worst month Jan 2009 (−2.03%).
- `eom_tlt3`: MaxDD −12.01%, peak 2008-12-30 → trough 2009-05-27,
  recovered 2010-02-25. Same episode, twice the depth; worst month
  Jan 2009 (−5.16%).
- `eom_shy3`: MaxDD −0.67%, peak 2022-09-28 → trough 2023-07-27,
  recovered 2023-11-29 (2022–23 hiking cycle).

## 6. Risks and limits

- The edge is a flow premium ON TOP of duration, not a hedge against
  duration: in a hiking cycle the premium survives (win rate >50%)
  but the gross leg loses.
- Month-end flows may attenuate as regulators scrutinise month-end
  balance-sheet snapshots (paper notes 2015–2018 estimates smaller,
  though still significant).
- Treasury auctions clustered at month-end depress pre-auction
  returns (a distinct effect the paper controls for).
- SHY mode earns so little per month that costs and ETF noise can
  dominate in live trading.

## 7. How to run

```bash
python3 strategy_eomtreas.py
```

Prints per-mode daily-series stats (CAGR / ann. mean / vol / Sharpe /
MaxDD / Calmar) and monthly excess stats (mean/mo, ann. mean, monthly
Sharpe, win rate, worst month) for the paper window and the full
window, plus the gross sensitivity for `eom_ief3`. Data:
`data/taa_prices.csv` (registered builder `data/pull_taa_prices.py`,
loaded via `data/ensure_cache.ensure_cache`).
