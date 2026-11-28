# Implementation Spec — Heston-Sadka Same-Calendar-Month Seasonality

**File:** `strategy_hestonsadka.py` (class `HestonSadka`)
**Source:** Steven L. Heston & Ronnie Sadka (2008), "Seasonality in the
Cross Section of Stock Returns," Journal of Financial Economics 87(2),
418–445. Signal re-implemented from the paper's description (verified
against the abstract and two independent secondary summaries); the
follow-up "Return Seasonalities" reports ~13%/yr for a same-calendar-
month strategy 1963–2011.
**Replication status:** faithful reconstruction of the paper's portfolio
sort rule on a different universe (S&P 500 PIT 1995+, equal-weight
deciles) — the code's SOURCE block says exactly this.
**Spec scope:** the `HestonSadka` class and its 5 registry modes.

## 1. Modes

| Mode | Years K | Construction | Short leg |
|---|---|---|---|
| `hs_ls` | 5 | Long top decile / short bottom decile, 0.5/0.5 gross, dollar-neutral | Always |
| `hs_long` | 5 | Long top decile only | None |
| `hs_ls_10y` | 10 | As `hs_ls` with K=10 | Always |
| `hs_long_10y` | 10 | As `hs_long` with K=10 | None |
| `hs_reframed` | 5 | As `hs_ls`, but the short leg is **conviction-gated** (see §7) | Only when the seasonal signal gap ≥ its trailing-36m median |

All modes: `tickers = {"cash": "BIL"}`, `index = "sp500"`, monthly
rebalance, signal at month-end close, position earns from the next
trading day (no lookahead). The `hs_reframed` mode is our own addition
(Oct 2026), not from the paper.

## 2. Universe (exact tickers and roles)

- **Candidate universe:** point-in-time S&P 500 members via
  `data.investable_universe.members_on("sp500", t)` evaluated **at each
  signal date t** (true PIT membership, no survivorship bias).
- **Ticker roles:** each registry entry carries `tickers = {"cash":
  "BIL"}`. The candidate stocks come from the PIT index, not from a
  declared ticker list (BIL itself is declared but the engine never
  allocates to it — gated-off shorts in `hs_reframed` sit in *implicit*
  cash, not in BIL; see §5).
- Price source is the candidate set's columns in the input panel.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/sp500_prices.parquet` (1995+
  daily closes). `run()` **ignores the runner's price panel entirely**
  and loads this parquet itself (functional self-loading; the class does
  not set `SELF_LOADING = True`, but `run(S)` → `run_daily_direct(px)`
  where `px` is read from the parquet regardless of `S`).
- **Signal calendar:** month-end closes from `trading_calendar.last_trading_days`
  (actual last trading days, not calendar month-ends).
- **Monthly returns:** `R = closes.loc[me].pct_change()` on month-end closes.
- **Panel contract (Oct 18, 2026):** effectively **self-loaded panel** —
  the runner's `prepare_panel` trim is irrelevant because `run()` never
  touches the passed panel. (The base `prepare_panel` would apply the
  default trim, but it has no effect on this strategy's data path.)
  PIT membership is enforced per signal date inside the engine.

## 4. Signal computation (per month-end t, holding month t+1)

Let `R(t)` be the month-t return vector over all candidate stocks.

**Step 1 — same-calendar-month signal:** for upcoming month m = t+1,
the signal is the mean return earned in month m over the prior K years:

S(t) = mean of R at lags 12k − 1 for k = 1..K (relative to t),

i.e. `sum(R.shift(12k−1))/K`. **All K lags required:** if any of the K
lags is NaN for a stock, the stock gets no signal that month
(`S.where(nvalid == K)`). Stocks need the full K-year echo history.

**Step 2 — PIT candidate filter:** intersect signaled stocks with
`members_on("sp500", t)`. If fewer than **50** candidates remain (either
before or after the PIT intersection), no signal is emitted for t.

**Step 3 — decile sort:** rank candidates descending by S(t);
n = max(1, len // 10); top = first n (long), bottom = last n (short).

**Step 4 — conviction gate (`hs_reframed` only, §7):** compute
gap(t) = mean S(top) − mean S(bottom). `gate[t] = True` iff gap(t) ≥
trailing-36-month median of gap, computed strictly before t (PIT) with
**minimum 12 observations** — if fewer than 12 prior gaps exist, the
short leg defaults ON (`gate.get(t, True)`).

## 5. Portfolio construction (per signal date t)

Equal-weight within each leg; legs sum to a fixed gross:

- `hs_long`, `hs_long_10y`: top decile gets 1.0/n each (100% long).
- `hs_ls`, `hs_ls_10y`: top decile 0.5/n each; bottom decile −0.5/n each
  (0.5/0.5 gross, dollar-neutral).
- `hs_reframed`: long leg identical to `hs_ls` (0.5/n each) every month;
  the short leg is taken only when the gate is on. When the gate is
  OFF, the portfolio holds only the 0.5-gross long book — the gated-off
  short notional sits in **implicit cash** (the code never allocates
  to BIL; weights sum to 0.5, not 1.0).
- Months with no signal (fewer than 50 candidates) emit zero weights;
  zero-weight months are dropped from the monthly weight frame
  (`B.loc[B.abs().sum(axis=1) > 1e-12]`).
- Weights-sum invariant: for months with a signal, |long| + |short|
  sums to exactly the mode's gross (1.0 long-only; 1.0 gross L/S).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Decile membership ties | `sort_values(ascending=False)` — pandas order (stable); ties resolved by input column order, not specified |
| Signal availability | Strict: all K lags required; partial histories excluded |
| Reframed gate | `gap ≥ trailing-36m median` (≥, so ties → short ON); <12 prior obs → short ON |
| Decile size | n = max(1, len // 10) |
| Breadth count gate | Strict `MOM > 0` analogue n/a; here: ≥50 candidates else skip month |

## 7. Conviction gate (`hs_reframed` only)

Rationale: the seasonal spread's premium on large caps is ~zero gross
with ~21×/yr turnover — shorting a weak/negative signal gap just pays
turnover. The short leg is taken only when the month's seasonal signal
gap is at or above its trailing-36-month median (PIT, strictly before t,
min 12 observations). Short taken 163/322 months per the paper-map note.

## 8. Warmup, validity, and start of track record

- **Signal warmup:** K years of monthly returns (5 or 10) — the first
  live signal is ~K years after the panel start (1995+), plus PIT
  membership filtering. No zero-filling.
- **Daily path:** monthly weights forward-filled onto the daily price
  index; the track record starts at the first date with non-zero
  weights; `X_d`/`B_d` are trimmed to that date (`first =
  B_d.abs().sum(axis=1).gt(1e-12).idxmax()`), so X starts at the first
  signal date and the runner's T+1 shift earns from the next day.
- `min_history_months=3` is set in the constructor but the real gate is
  the K-year signal history + 50-candidate filter.

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly, full-book by construction (the whole book
  turns over every month — the paper's own §5.5 warning).
- **Signal → execution:** the signal computed from month-end t's close
  earns from the **next trading day** (no lookahead). `run_daily_direct`
  emits decision-at-close weights; the runner applies the single
  execution shift.
- **Costs:** **none modeled — figures are gross.** This is material:
  ~21× annual turnover on a ~zero gross spread (`hs_ls`) is negative
  net of any realistic cost. The paper itself suggests using seasonality
  as an *execution overlay*, not a standalone strategy.

## 10. Reference results (for validation, not for fitting)

Re-measured Oct 14, 2026 with the runner's B.shift(1) convention
(earlier figures measured `res.equity` unshifted — a 1-day lookahead —
and are superseded; do NOT quote them). Window 2000-01 → 2026-10, gross,
next-day execution:

- `hs_ls`: **−0.08% CAGR / −0.01 Sharpe / −43.77% MaxDD**, ~21×/yr turnover
- `hs_long`: **15.76% / 0.67 / −55.22%** vs PIT equal-weight 14.56%/0.77
- `hs_ls_10y`: **0.66% / 0.11 / −20.77%**
- `hs_reframed`: +3.96% / 0.44 / −31.40% (quick calc per paper-map row 894)

Honest verdict (code docstring): the seasonal spread is dead money gross
on S&P 500 large caps 2000+; the long leg adds ~1pp of stock-picking
kicker over PIT equal-weight at lower Sharpe.

## 11. Known deviations from the paper

1. **Universe:** S&P 500 PIT large caps 1995+ (paper: CRSP 1963–2002,
   all stocks).
2. **Weighting:** equal-weight within decile (paper: value-weighted).
3. **Holding:** monthly rebalance of the signal (paper uses overlapping
   holding windows); gross of costs in the headline engine.
4. **Reframed mode** is our own conviction-gated variant (approach B),
   not from the paper.

## 12. Pseudocode

```
INPUT: daily closes px for all S&P 500 members (self-loaded parquet), sorted
me = actual last trading days;  R = px.loc[me].pct_change()          # monthly returns
for each month-end t in me (holding month t+1):
    S = sum(R.shift(12k-1) for k in 1..K) / K;  keep only stocks w/ all K lags valid
    cand = S.loc[t].dropna() ∩ members_on("sp500", t)
    if len(cand) < 50:  emit zero weights; continue
    ranked = cand.sort_values(descending);  n = max(1, len//10)
    top = ranked[:n];  bot = ranked[-n:]
    if mode == reframed:
        gap = mean(S[top]) - mean(S[bot])
        gate = (gap >= trailing36m_median(gap, strictly before t)) or (prior gaps < 12)
    emit equal weights per §5 (long 0.5/n; short -0.5/n iff gate or long_only is False)
B_m = monthly weights; drop all-zero rows
B_d = B_m.reindex(daily index).ffill(); trim to first non-zero row
# runner applies the single T+1 execution shift
```
