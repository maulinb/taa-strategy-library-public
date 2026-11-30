# Implementation Spec — BestFolio HAA Simple Upgrade (Baltassar)

**File:** `strategy_haasimpleupgrade.py` (class `HaaSimpleUpgrade`)
**Source:** BestFolio member strategy by Baltassar, "HAA Simple Upgrade",
https://bestfolio.app/strategies/haa-simple-upgrade (strategy page
published 2026-11-09 per page metadata; data through 2026-11-23);
announced in "4 New Strategies for December, Plus a New Version of Buy
the Dip", https://bestfolio.app/blog/new-strategies-december-2026
(Nov 24, 2026). Literature:
`docs/literature/web/bestfolio-haa-simple-upgrade/` (source.md + page
copies of both pages; no paper-page.pdf — the strategy page is Pro).
**Replication status:** practitioner rule replication, labeled
assumption A1 (canary score). The 1974–2026 headline is NOT replicated
— only the ETF-era window was validated (see §12).

## 1. Modes

| Mode | Gate | Offensive pick (canary-gated) | Defensive | Canary set |
|---|---|---|---|---|
| `haasimpleupgrade` | TIP + SPY 13612U > 0 | best of SPY / QQQ / EEM by avg 3/6/12m momentum | better of IEF / BIL by 13612U | SPY, IEFA, IEMG, AGG (13612W > 0) |

One mode. The mode's label and citation are in
`HAASIMPLEUPGRADE_MODE_REGISTRY` in the file.

## 2. Universe (exact tickers and roles)

Role dict in the registry (`"tickers"`):

- `gate` → `TIP` — HAA canary; scored, not held.
- `equity` → `SPY` — HAA offensive leg; held when risk-on and the
  canary gate fails.
- `cash` → `BIL` — cash proxy; held only via the defensive pick.

Registry lists (the single place to update tickers):

- `offensive_assets` = `[SPY, QQQ, EEM]` — the best-of-three pool.
- `defensive_assets` = `[IEF, BIL]` — the defensive pick pool.
- `canary_assets` = `[SPY, IEFA, IEMG, AGG]` — BAA's canary set;
  scored, not held (except SPY, which is also an offensive asset).

`self.investable` = held universe = `[BIL, EEM, IEF, QQQ, SPY]`
(sorted union of offensive + defensive). `self.PANEL_UNIVERSE` = all
nine tickers `[TIP, SPY, IEF, BIL, IEFA, IEMG, AGG, QQQ, EEM]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the repo panel
  (`data/taa_prices.csv`); month-ends = last trading day of each
  calendar month (`groupby(to_period("M")).tail(1)`).
- **Momentum scores** (all on monthly closes; each needs 13 month-end
  closes for the 12-month leg):
  - 13612U (HAA gate + defensive ranking):
    `(pct_change(1) + pct_change(3) + pct_change(6) + pct_change(12)) / 4`
  - 13612W (BAA canary score, labeled assumption A1):
    `12*R1 + 4*R3 + 2*R6 + 1*R12`
  - avg3612 (offensive pick ranking):
    `(pct_change(3) + pct_change(6) + pct_change(12)) / 3`
- **No lookahead / missing data:** every signal at month-end T uses
  month-end closes ≤ T only. All momentum pct_change calls use
  fill_method=None; missing month-end closes are not silently filled.

## 4. Signal computation (per signal month-end T)

Let U_i(T) = 13612U of asset i at T, W_i(T) = 13612W of asset i at T,
A_i(T) = avg3612 of asset i at T.

**Step 1 — HAA gate:** if `U_TIP(T) ≤ 0` or `U_SPY(T) ≤ 0` (or either
is NaN — no decision is emitted for that month), go defensive.

**Step 2 — defensive pick:** D\*(T) = argmax over `[IEF, BIL]` of U
(first in list order wins ties — Python `max` with key). Hold 100%
D\*(T).

**Step 3 — canary gate (risk-on only):** `canary_ok(T)` = all four
`W_i(T) > 0` for i in `[SPY, IEFA, IEMG, AGG]` (strict positivity;
NaN counts as not-positive because the comparison is False).

**Step 4 — offensive pick (risk-on only):**

- If `canary_ok(T)` → hold 100% argmax over `[SPY, QQQ, EEM]` of A
  (first in list order wins ties).
- Else → hold 100% SPY.

Weights are 100% in exactly one asset every decision month. No
leverage; no split; no cash sleeve beyond BIL via the defensive pick.

## 5. Portfolio construction / position sizing

- 100% in the single picked asset; the pick changes only at
  month-ends.
- No transaction costs, slippage, or fees modeled (gross returns;
  library convention). NOTE: the published BestFolio figures are net
  of a modeled 10 bps one-way transaction cost (scaled up to 3x under
  stress) — see §12, discrepancy D3.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Defensive pick ties | `max` — first in `[IEF, BIL]` order wins |
| Offensive pick ties | `max` — first in `[SPY, QQQ, EEM]` order wins |
| HAA gate | strict `U > 0` on both TIP and SPY; at exactly 0 → defensive; NaN → no decision |
| Canary gate | strict `W > 0` on all four canaries; at exactly 0 or NaN → SPY |
| Offensive pick | argmax of avg3612; NaN scores cannot win (comparison) — in practice all scores are complete after the first decision date |

## 7. First decision date and warmup

- `min_history_days=1` in `super().__init__` (the warmup is handled
  by the monthly-score completeness check, not by the base class).
- `_first_decision_date` = the later of (a) the first month-end where
  the TIP and SPY 13612U scores are both non-NaN, and (b) the last
  trading day of Nov 2013 — the validated window's first decision
  (discrepancy D7). On panels starting after Nov 2013 (e.g. test
  fixtures) the Nov-2013 anchor is absent and (a) wins.
- The track record therefore starts Nov 2013 (first decision
  2013-11-29, last trading day of Nov 2013). Months before the first
  decision emit no weights (no zero-fill): the panel is trimmed to
  the first decision date in `run_daily_direct`, and
  `_compute_monthly_decisions` raises `RuntimeError` if any month
  after the start has no decision.
- D7 note: the Oct 2013 month-end also has complete 12m scores (it
  would have been defensive BIL, −0.02% in Nov 2013) but is excluded
  to preserve the validated window. Including it would lower CAGR by
  ~0.10pp. Do not "fix" this without re-validating and updating
  every figure in the file, this spec, and the paper-map row.

## 8. Rebalance schedule and execution timing

- **Monthly** rebalance on the month-end signal calendar.
- **Convention A:** `B_d[t]` holds the weights **decided at close t**;
  no internal shift. The runner applies the single execution lag
  (T+1 effective). Forward-filled constant between signals.
- Standalone validation (`main()`) uses monthly accounting instead:
  weights decided at month-end t earn month t+1's return
  (`B_dec.shift(1)` at monthly frequency). The two accountings agree
  at month-ends to 1.2e-14 (verified 2026-11-24).

## 9. Costs

No transaction costs, slippage, or fees modeled (gross returns;
library convention). Published figures are net of 10 bps one-way —
see §12 D3.

## 10. Panel contract

`HaaSimpleUpgrade` does **not** override `Algo.prepare_panel` —
**default contract**: the runner trims the panel to the common valid
period (drop rows where ANY of the nine tickers is NaN), restricted
per mode to `self.PANEL_UNIVERSE`. The strategy's signals need only
concurrently-valid data (13 trailing month-ends), so pre-trim is
harmless. The default trim is also what makes the panel safe against
the all-NaN holiday-row trap (AGENTS.md): no all-NaN row survives
the dropna before month-ends are taken.

## 11. Reference results (for validation, not for fitting)

- Standalone monthly validation, ETF-era window Nov 2013 → Nov 2026
  (data through 2026-11-23; Nov 2026 month-end is the Nov 23 close,
  a partial month), month-end, next-month execution:
  **Upgrade 15.81%/yr, Sharpe 1.33, MaxDD −10.02%, total +582.6%**
  vs HAA Simple reference on the SAME window **13.24%/1.36/−8.70%,
  total +408.8%**. Overlay adds +2.57pp CAGR. Trailing 12m +16.5%
  (page +19.7%); trailing 36m +73.0% (page +64.8%). Holdings: SPY
  33%, QQQ 24%, BIL 24%, IEF 10%, EEM 9%.
- Runner trial (canonical daily stats, FILE_FILTER trial 2026-11-24,
  panel through 2026-11-23, 9 runs, 0 omitted):
  **15.94%/yr, Sharpe 1.19, MaxDD −15.11%** (2013-11-29 → 2026-11-23;
  Vol 13.40%; MaxMonthlyDD −10.02% = the standalone monthly MaxDD;
  WorstMonth −9.25%; 1YR +19.23% vs page +19.7%; YTD +14.06%;
  current composition BIL 100% — defensive as of Nov 23, 2026).
  Deltas vs the monthly standalone figures are accounting only:
  calendar-day CAGR year count, daily-vol annualisation, daily-trough
  MaxDD. The runner's master panel carries 122 flat US-holiday rows
  in the window (ffill'd closes); a taa_prices.csv-only reconstruction
  gives Sharpe 1.17 at identical equity values — the trial 1.19 is
  the canonical figure.

## 12. Known deviations from the source

1. **D1 — IN-SAMPLE / UNREPLICATED HEADLINE (KNOWN DISCREPANCY):**
   published 18.1%/0.94/−31.6% (Jan 1974 → Nov 23, 2026) is NOT
   replicated. Rules designed Oct 2026 with full history visible, so
   the 1974–2026 backtest is in-sample by construction; the page's
   "results after [Oct 2026] are out-of-sample" covers only ~1 month.
2. **D2 — WINDOW (KNOWN DISCREPANCY):** published window starts Jan
   1974 with BestFolio synthetic pre-ETF history and stand-in funds
   (EEM: VEIEX before Apr 14, 2003; IEF: VFITX before Jul 26, 2002;
   SPY: VFINX before Jan 29, 1993). Ours validates the ETF era only
   (Nov 2013 → Nov 2026).
3. **D3 — COSTS (KNOWN DISCREPANCY):** published net of modeled 10
   bps one-way transaction cost (scaled to 3x under stress); ours
   gross (0 bps).
4. **D4 — SHARPE CONVENTION (KNOWN DISCREPANCY):** published Sharpe
   above cash (T-bills); ours canonical CAGR/vol, risk-free 0%.
5. **D5 — DRAWDOWN BASIS (KNOWN DISCREPANCY):** published drawdowns
   on daily closes; standalone validation on month-end closes (runner
   trial on daily closes is the comparable basis).
6. **D6 — CANARY SCORE A1 (LABELED ASSUMPTION):** the canary formula
   is the library's BAA 13612W, matching the visible "12 x 1-month +
   4..." fragment — not a page quote. If BestFolio publishes the full
   formula and it differs, re-validate and record the change.
7. **D7 — START MONTH:** validated window starts with the Nov 2013
   decision; the Oct 2013 month-end also has complete scores but is
   excluded (see §7).
8. **D8 — MAXDD GAP (window, disclosed):** our MaxDD −10.02%
   (monthly) vs published −31.6% — our window contains no 2008-scale
   event; the published worst fall is from an earlier era not
   observable in our panel.
9. **D9 — EXECUTION:** month-end signals, T+1 (library-wide
   no-lookahead convention).
10. **D10 — PANEL:** cleaned daily panel, dropna over nine tickers,
    last trading day of each month (holiday-row safe).
11. **D11 — CASH:** defensive leg holds the better of IEF/BIL; no
    separate zero-yield cash leg. BIL is the cash proxy.
12. Published MaxDD is −31.6% on the strategy page but −31.7% in the
    Dec-2026 blog table — a 0.1pp rounding difference between
    BestFolio's own renderings, not a code gap.

## 13. Pseudocode

```
INPUT: daily panel P restricted to the mode's PANEL_UNIVERSE (default-trimmed, §10)
M = last trading day of each calendar month in P
U[i](T) = (pct1+pct3+pct6+pct12)/4 on monthly closes of i   # needs 13 month-ends
W[i](T) = 12*pct1 + 4*pct3 + 2*pct6 + 1*pct12                # canary score (A1)
A[i](T) = (pct3+pct6+pct12)/3                               # offensive ranking
start = max(first month-end with U[TIP], U[SPY] non-NaN, last trading day of Nov 2013)
for each signal month-end T in M from start:
    if U[TIP](T) <= 0 or U[SPY](T) <= 0:   emit 100% argmax([IEF, BIL], U); continue
    if all W[i](T) > 0 for i in [SPY, IEFA, IEMG, AGG]:
        emit 100% argmax([SPY, QQQ, EEM], A)
    else:
        emit 100% SPY
# daily: forward-fill monthly weights; runner applies T+1 lag
```

## 14. Spec review

- Author: promotion agent (Nov 24, 2026). Independent review per
  AGENT_PROCEDURES §4.4 (a separate reviewer sees only this spec +
  the strategy code) is still owed before the spec is treated as
  passed — noted in the promotion PR. Self-check done at authoring:
  every formula above was verified against the code line by line,
  and the monthly decisions were verified against an independent
  recomputation in tests/test_haasimpleupgrade.py (exact match over
  157 months) and against the runner path (month-end equity agrees
  to 1.2e-14).
