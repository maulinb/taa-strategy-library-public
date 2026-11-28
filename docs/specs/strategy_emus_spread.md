# Implementation Spec — EM-vs-US Spread Tactical Allocation (Quantpedia 2026)

**File:** `strategy_emus_spread.py` (class `EMUSSpread`)
**Source:** Quantpedia, "Systematic Tactical Allocation in Emerging Markets
vs. U.S.: A Momentum-Based Approach" (2026),
https://quantpedia.com/systematic-tactical-allocation-in-emerging-markets-vs-u-s-a-momentum-based-approach/
(data Feb 1997 → Feb 2026, MSCI EM index vs SPY).
**Replication status:** verified replication (rules fully specified in the
article; ETF proxy deviation documented).
**Spec scope:** the `EMUSSpread` implementation and all 5 modes in
`EMUS_SPREAD_MODE_REGISTRY`. There are no other classes or hidden modes in
the file.

## 1. Modes

| Mode | Signal variant | Config | Composite? | Lookback |
|---|---|---|---|---|
| `sma_ls_comp` | SMA (spread level vs n-month SMA) | long-short (dollar-neutral spread) | Yes (excl 24m) | — |
| `roc_ls_comp` | ROC (ROC_n(EM) − ROC_n(US)) | long-short | Yes (excl 24m) | — |
| `sma6_ls` | SMA | long-short | No | 6 months |
| `roc12_ls` | ROC | long-short | No | 12 months |
| `roc_comp_rotate` | ROC | **rotate** (long-only EEM/SPY rotation — LIBRARY ADAPTATION, not the paper) | Yes (excl 24m) | — |

All five modes share the same universe, signal calendar, and execution
convention; they differ only in the signal variant (ROC vs SMA), the
lookback set (single vs composite), and the config (dollar-neutral
long-short vs long-only rotation).

## 2. Universe (exact tickers and roles)

- `EEM` — EM leg (paper: MSCI EM index, Feb 1997 →; EEM ETF starts Apr 2003).
- `SPY` — US leg.

Per the Oct 10, 2026 ticker-role convention, registry entries carry roles
`em` / `us`; the class reads them only as `[EM_TICKER, US_TICKER]` =
`["EEM", "SPY"]`. If either ticker is missing from the input price panel
the strategy raises `ValueError` (fail loudly, never silently drops).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return (adjusted) closes for EEM and SPY.
- **Signal calendar:** signals are computed on the **actual last trading day
  of each calendar month** (group daily rows by calendar month, take the last
  row of each group — NOT `resample("ME")`).
- **Internal trim:** `_monthly()` applies `dropna(how="any")` to the
  two-ticker panel before taking month-ends, so signals are computed only
  where both legs have data. No zero-filling through warmup.
- **No external macro inputs.** All signals are price-only.

## 4. Signal computation (per signal date T)

Let C_EEM(T), C_SPY(T) be the month-end closes on signal date T.

**Step 1 — monthly return spread.** Monthly returns are the month-end
pct-changes; the per-month spread is
d(T) = pct_change(C_EEM)(T) − pct_change(C_SPY)(T).

**Step 2 — per-lookback position signs in {−1, 0, 1} (NaN where the leg's
own history does not exist yet):**

- **ROC variant** (lookback set n ∈ {1, 2, 3, 6, 9, 12, 24}):
  sign_n(T) = sign( [C_EEM(T)/C_EEM(T−n) − 1] − [C_SPY(T)/C_SPY(T−n) − 1] )
- **SMA variant** (lookback set n ∈ {2, 3, 4, 5, 6, 9, 12, 24}):
  spread_level(T) = cumsum of d(·) rebased to 0 at the panel start;
  sign_n(T) = sign( spread_level(T) − SMA_n(spread_level)(T) ),
  where SMA_n is the n-month simple moving average of the spread level.

**Step 3 — composite (composite modes only).** Average the per-lookback
signs **excluding the longest (24m) lookback** (paper's rule), over ACTIVE
legs only:

avg(T) = Σ_n sign_n(T) [NaN → 0] / (count of legs with non-NaN sign_n(T))

A leg contributes once its own lookback history exists, so the early
composite is not diluted by not-yet-started clocks. If no leg is active,
avg is NaN and no weights are emitted that month.

**Step 4 — single-lookback modes** (`sma6_ls`, `roc12_ls`): avg(T) is just
the single sign_n(T) for the configured lookback.

Note on the SMA variant's cumsum: because the signal is
`spread_level − SMA(spread_level)`, the arbitrary rebase offset of the
cumsum cancels exactly — the signal is invariant to where the panel
starts.

## 5. Portfolio construction (per signal date T)

- **longshort configs** (`sma_ls_comp`, `roc_ls_comp`, `sma6_ls`,
  `roc12_ls`): dollar-neutral spread —
  w_EEM(T) = avg(T),  w_SPY(T) = −avg(T).
  Weights sum to 0 (a zero-net-investment spread, not a funded portfolio).
  If avg(T) = 0 the strategy is flat (0/0).
- **rotate config** (`roc_comp_rotate`, library adaptation):
  avg(T) > 0 → 100% EEM; avg(T) ≤ 0 → 100% SPY. Weights sum to 1.0.

No weights are emitted for month-ends with no active legs
(`live = active > 0`); otherwise the runner trims leading all-zero rows.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Spread sign exactly 0.0 | `np.sign` → 0.0; longshort legs net flat; rotate treats avg ≤ 0 as SPY (ties go to the US leg) |
| Composite averaging | Sum of signs over active legs / active-leg count; inactive legs contribute 0 to the numerator and are excluded from the denominator |
| 24m lookback | Always excluded from composites (paper rule), even when active |
| NaN legs | Contribute 0 to the composite numerator; month is live only if ≥1 leg is active |

## 7. Execution convention (Convention A)

`run_daily_direct` returns B at the **decision date**: B[t] holds the
weights decided at the close of signal month t. The one-trading-day
execution lag is applied by the runner's `B.shift(1)` (Convention A,
fixed 2026-10-15, #142). The strategy must NOT pre-shift B itself. The
file's own `main()` smoke test replicates the runner: `B.shift(1) *
(X − 1)`.

## 8. Warmup, validity, and start of track record

- **Warmup is indicator warmup, not price-availability warmup.** Weights are
  emitted as soon as **at least one lookback leg is active** (`live =
  active > 0`): the composite averages signs over active legs only
  (inactive legs contribute 0 to the numerator and are excluded from the
  denominator), and the 24m leg is always excluded from composites (paper
  rule). No month-end waits for the longest leg — the first weights appear
  once the shortest active leg has history. EEM (inception Apr 2003) is the
  binding ticker.
- The strategy computes signals on the full two-ticker panel it receives,
  then reports the track record from the first month-end with non-zero
  weights (`live` mask); the runner trims leading all-zero rows.
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner may trim the
  input panel to the common valid period (first all-valid date of
  EEM/SPY). The trim is benign here: (a) there is no pre-trim history to
  consume — EEM does not exist before the trim date, so signal warmup is
  post-trim by construction; (b) the SMA variant's spread-level cumsum
  rebase cancels exactly, so trim timing cannot change its signals.
  No `prepare_panel` override; no code follow-up pending.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Target weights are recomputed every
  month-end and fully rebalanced (the spread is re-signed every month).
- **Signal → execution:** the signal from month-end T's close is
  decision-aligned (recorded at T) and takes effect on the **next trading
  day** (T+1) via the runner's one-day lag. It does not earn the return
  from T's close to T+1's close — no lookahead.
- **Between signals:** target weights are held constant (forward-filled)
  on each daily trading day until the next signal. No intra-month trading.
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)), with w from the previous trading day's
  effective weights. For longshort modes the "portfolio" is a
  zero-net spread (gross return factor = 1 + Σ w_i × r_i).

## 10. Worked example

SMA composite mode (`sma_ls_comp`) at month-end T. The 7 active legs
(2/3/4/5/6/9/12m, excl 24m) give signs:

| Lookback | 2m | 3m | 4m | 5m | 6m | 9m | 12m |
|---|---|---|---|---|---|---|---|
| sign | +1 | +1 | −1 | +1 | +1 | −1 | +1 |

avg(T) = (1+1−1+1+1−1+1)/7 = 4/7 ≈ +0.5714.
- `sma_ls_comp`: w_EEM = +57.14%, w_SPY = −57.14% (dollar-neutral).
- `roc_comp_rotate` with the same avg: avg > 0 → 100% EEM.
These weights take effect on the next trading day and are held all month.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `sma_ls_comp` | 2003-06-30 → 2026-10-16 | 4.68% | 0.336 | −28.30% |
| `roc_ls_comp` | 2003-05-30 → 2026-10-16 | 3.63% | 0.291 | −35.65% |
| `sma6_ls` | 2003-10-31 → 2026-10-16 | 4.36% | 0.273 | −33.42% |
| `roc12_ls` | 2004-04-30 → 2026-10-16 | 5.00% | 0.312 | −54.21% |
| `roc_comp_rotate` | 2003-05-30 → 2026-10-16 | 14.09% | 0.654 | −59.13% |

Paper (1997-02 → 2026-02, MSCI EM index, not EEM): SMA long-short
composite 7.13% CAR / 0.564 Sharpe / −20.31% MaxDD; ROC long-short
composite 5.69% / 0.497 / −19.73%; SMA(6) LS 7.84% / 0.523 / −23.86%;
ROC(12) LS 6.44% / 0.438 / −44.13%. Direction matches (all long-short
spreads positive; composites beat singles on MaxDD); levels are softer on
the shorter EEM window, as documented in the file's SOURCE block.

## 12. Known deviations from the paper / write-up

1. **EM proxy:** the paper uses the MSCI EM index (Feb 1997 →); this
   implementation uses the EEM ETF (inception Apr 2003), so the backtest
   starts shortly after EEM's inception (first weights as soon as at least
   one lookback leg is active — e.g. `sma_ls_comp` from 2003-06-30), not
   Feb 1997.
2. **Execution timing:** the article is silent on execution; this
   implementation applies month-end-close signals on the next trading day
   (library-wide no-lookahead convention).
3. **Composite warmup:** the paper says "averaging across multiple lookback
   windows" without pinning down warmup handling; this implementation
   averages over active legs only (divides by the active-leg count, not the
   full set).
4. **`roc_comp_rotate` is a library adaptation** (long-only EEM/SPY
   rotation), not a paper config — the paper's configs are long / short /
   long-short dollar-neutral spreads.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [EEM, SPY]
M = actual last trading day of each calendar month in P   # full 2-ticker panel
for each signal date T in M (chronological):
    legs = composite lookback set (excl 24m) or [single lookback]
    for each n in legs:
        if ROC variant:  s[n] = sign((EEM_T/EEM_{T-n} − 1) − (SPY_T/SPY_{T-n} − 1))
        if SMA variant:  L = cumsum(monthly EEM ret − monthly SPY ret)  # rebased 0
                         s[n] = sign(L_T − mean(L over last n months))
        s[n] = NaN if the leg's own lookback history does not exist yet
    active = count of non-NaN s[n]
    if active == 0:  emit zero weights; continue
    avg = sum(s[n] with NaN→0) / active
    if config == longshort:  w[EEM] = avg; w[SPY] = −avg        # dollar-neutral
    if config == rotate:     w = 100% EEM if avg > 0 else 100% SPY
    emit w as decision-date weights for T                      # Convention A
# track record: first month-end with non-zero weights; daily ffill;
# the runner applies the one-day execution lag (B.shift(1)) and trims
# leading all-zero rows
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
