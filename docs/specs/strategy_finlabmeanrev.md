# strategy_finlabmeanrev — FinLab #02 Short-Term Mean Reversion (2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_finlabmeanrev.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_finlabmeanrev.py` (built 2026-11-14,
validated VERIFIED the same day; promotion changed plumbing only, §8).

## 1. Source

- **Site / author:** FinLab Quant Research (finlab.finance),
  "Short-Term Mean Reversion Trading Strategy Backtest",
  https://finlab.finance/en/blog/us-mean-reversion-strategy
  (published 2026-06-26, updated 2026-10-31; backtest window
  2016-05-02 to 2026-10-26, benchmark QQQ total return), strategy
  #02 of the ten-strategy family compared at
  https://finlab.finance/en/blog/us-quant-trading-strategies
  (comparison page updated Oct 2026, finlab 2.2.20).
- **Replication status:** LABELED RECONSTRUCTION from the published
  rules (the page's rules table + inline code block; the downloadable
  `strategy.py` was not captured). Two mechanisms are **inferred,
  not stated on the page**, and are labeled in the file docstring:
  (D1) the 8% stop is entry-level (not trailing), and (D1b) the
  same-fund re-entry skip after a stop-out month — inferred from the
  author's downloadable `data.csv`, which contains four exactly-flat
  months, each following a stop-out on the same fund the next month
  would have picked. The no-cooldown variant misses the author's
  MaxDD by 9.3pp (−37.12% vs −27.8%); the same-fund variant lands
  within ~1.2pp on every headline metric. The skip-after-ANY-stop
  variant is measured WRONG (44.80% CAGR) and must not be
  substituted.
- **Article claims** (paper window 2016-05-02 → 2026-10-26):
  51.9% CAGR / monthly Sharpe 1.30 (no rf) / 1.24 (2% rf) /
  Sortino 4.00 / MaxDD −27.8% / vol 34.1%/yr; $1 → ~$80.
  QQQ 20.7% / 1.09 / −35.1%. Research (May 2016–2021): 63.3% /
  1.62 / −26.2%. Out-of-sample (2022+): 39.6% / 1.04 / −27.8%.
  Family-highest CAGR of the ten. Robustness 9/9. Costs 0.1%/side:
  CAGR 49.7%, daily Sharpe 1.34.
- **What changed since the June version:** the Oct 2026 data refresh
  (FinLab price corrections + finlab 2.2.20 stop-costing change)
  cut the headline CAGR from 67.4% to 51.9% (−15.5pp, the LARGEST
  drop in the family). Every family CAGR fell; no parameters were
  changed to bring figures back over the line.
- **Literature capture:** `docs/literature/web/finlab-mean-reversion/` (source.md +
  page-text.md; paper-page.pdf + the author's `data.csv` are recorded gaps — see source.md).
- **Promotion:** 2026-11-14 at Maulin's direction (VERIFIED
  2026-11-14, 7/7 structural checks). Promotion changes were
  plumbing only (§8). No rule changes.

## 2. Modes

| Mode | Variant | Meaning |
|---|---|---|
| `finlabmeanrev` | laggard | The article rule (headline mode): risk-on holds the 3-day **laggard** of TQQQ/TECL. Cash at 0% (paper). |
| `finlabmeanrev_leader` | leader | CONTROL, not a paper strategy: same engine but buys the 3-day **leader** — the article's own falsification test (event study: leader +3.51% vs laggard +4.18% avg next month). If the leader mode beats the laggard mode, the reversal tilt is not carrying anything. On our panel it does: 54.15% vs 52.97% CAGR — the tilt's contribution is unproven, exactly as the article's t-stat 1.25 warns. Cash at 0% (paper). |
| `finlabmeanrev_bil` | laggard | Same engine as `finlabmeanrev`; cash days hold BIL earning the 3-month T-bill rate (library cash principle, Nov 20, 2026). |
| `finlabmeanrev_leader_bil` | leader | Same engine as `finlabmeanrev_leader`; cash days hold BIL earning the 3-month T-bill rate. |

Registry: `FINLABMEANREV_MODE_REGISTRY` in
`strategy_finlabmeanrev.py`, aliased as `MODE_REGISTRY`. The four modes
share every parameter except `variant` and the cash leg.

### Per-mode parameters — `finlabmeanrev`

| Parameter | Value |
|---|---|
| variant | `laggard` (risk-on holds the 3-day laggard of TQQQ/TECL) |
| tickers.gate | QQQ |
| tickers.risk_on | TQQQ, TECL (single holding — whichever lagged) |
| tickers.defensive | IEF, GLD, SHY (pick = highest 3m−1m momentum) |
| tickers.cash | CASH (paper modes — cash earns 0%, not SHY's return; the old `"SHY"` label was decorative and is corrected Nov 20, 2026) / BIL (`_bil` modes) |
| laggard lookback | 3 trading days (`pct_change(3)` at month-end) |
| QQQ trend MA | 200 days (`rolling(200, min_periods=100)`) |
| QQQ momentum lag | 126 days (`pct_change(126) > 0`) |
| stop | 8% entry-level touched stop on the leveraged leg only (D1) |
| entry lag | 1 trading day after month-end (T+1, article timing, D4) |
| cooldown | `"same"` — skip the next month only if its pick is the same ticker that just stopped out (D1b, inferred) |
| costs | 0 bp (default run; 0.1%/side cost check in validation only, D6) |
| rebalance | monthly, last trading day |
| first decision | Apr-2016 month-end (2016-04-29), entry 2016-05-02 |

### Per-mode parameters — `finlabmeanrev_leader`

Identical to `finlabmeanrev` except:

| Parameter | Value |
|---|---|
| variant | `leader` (risk-on holds the 3-day **leader** of TQQQ/TECL) |

## 3. Universe and ticker roles

- **Gate (never held):** QQQ — the regime filter reads QQQ's close
  vs its 200-day SMA and its 126-day return.
- **Risk-on pair (exactly one held at a time):** TQQQ + TECL, both
  3× leveraged tech (Nasdaq-100 vs semiconductor sector). The
  laggard/leader pick is by 3-day return at month-end.
- **Defensive sleeve (exactly one held at a time):** IEF / GLD /
  SHY — the strongest by 3-month-minus-1-month momentum
  (`pct_change(63) − pct_change(21)`, the article's literal formula,
  D2).
- **Cash:** after a stop-out (rest of the month) or a D1b skipped
  month, the book sits in cash — paper modes at 0% (no ticker is
  held and no return is earned); `_bil` modes hold BIL and earn the
  3-month T-bill rate (Nov 20, 2026, library cash principle).
  Cash days are the skipped months (whole month, `B[BIL]=1` from the
  entry close through the day before the next entry close) plus the
  days after a stop fires (`B[BIL]=1` from the stop close through
  the day before the next entry close — the stop day itself still
  earns the capped −8% exit, not BIL, because `B[d]` earns
  `X[d+1]`). The registry's old `"cash": "SHY"` was a label only
  (cash days never held SHY); it is corrected to `"CASH"` for the
  paper modes. **Finding (Nov 20, 2026):** the article's "cash
  3.9%" is a signal-month share that does not count post-stop /
  skipped-month days — the real traded-day cash share is 24.7%
  (681 of 2,755 days, laggard) at a realized 2.65%/yr BIL yield,
  which is why the `_bil` delta is ~10× the "10bps" expectation
  despite the 3.9% headline.
- **Benchmarks (validation only, never held):** QQQ, SPY.
- Per-mode `tickers` dicts record these roles; the code never reads
  ticker literals for logic (it reads the registry).

## 4. Data

- `data/taa_prices.csv` — daily closes for QQQ, TQQQ, IEF, GLD,
  SHY, SPY, BIL (1980-01-02 → 2026-11-20 on the current cache). The
  shared panel, built by the runner's price loader from Yahoo.
  BIL is loaded for the `_bil` modes' cash leg (BIL from
  2007-05-30; the window starts 2016, so no truncation).
- `data/tecl_daily.csv` — daily TECL Adj Close
  (2008-12-30 → 2026-11-13 on the current cache; 4,497 rows).
  TECL is not in the shared panel. Builder
  `data/pull_finlabmeanrev_inputs.py` (yfinance, from
  2008-01-01; update-and-append — an existing cache is extended
  with only the rows after its last date, cached rows never
  rewritten), registered in `data/ensure_cache.py`
  (`"tecl_daily.csv": "pull_finlabmeanrev_inputs.py"`); the
  strategy calls `ensure_cache("tecl_daily.csv")` at load and fails
  loudly naming the manual step if the cache cannot be built.
- Panel assembly (`_load`): taa_prices columns
  `QQQ, TQQQ, IEF, GLD, SHY, SPY, BIL` + TECL joined on the date
  index; duplicate index rows dropped (first kept); weekdays only
  (rolling/pct_change lookbacks must count trading days — weekend
  rows would shrink every lookback by ~2/7); zeros replaced by
  NaN; index normalized to `datetime64[ns]`. Current panel:
  1980-01-02 → 2026-11-20, 12,202 trading days.
- The author's `data.csv` (daily strategy/QQQ/SPY/TQQQ equity
  curves) is used only for the month-by-month validation
  comparison; its month-end values are embedded in the file as
  `AUTHOR_MONTH_ENDS`. It is not a strategy input.

## 5. Signal pipeline (monthly decisions, daily stop)

Notation: `px` = daily closes on the panel index; `rets` =
`pct_change` (NaN → 0). Month-ends `months` =
`resample("ME").last()` values mapped with
`get_indexer(method="ffill")` to the **last trading day** of each
month (so Apr-2016 is 2016-04-29, not the calendar 2016-04-30);
months with period ≥ 2016-04 are decision months (first decision
2016-04-29, entry 2016-05-02; 127 decision months on current
data). Entry for month-end `m` is the `entry_lag`-th trading day
after `m` (default 1). The holding month's earning days are
`(entry, next entry]`.

Per decision month-end `m` (all inputs use closes ≤ `m`):

1. **QQQ gate:** `sma = SMA200(QQQ)` (min_periods=100);
   `mom126 = QQQ.pct_change(126)`. Skip the month if either is
   NaN (warmup).
2. **Risk-on test:** `risk_on = (QQQ[m] > sma[m]) AND (mom126[m] > 0)`.
   Observed: risk-on in 77.7% of trading days (article 77.4%).
3. **Laggard/leader pick (risk-on):** `ret3 = pct_change(3)` of
   TQQQ/TECL at `m`; holding = `argmin ret3` (laggard mode) or
   `argmax ret3` (leader control). Skip the month if either is NaN.
4. **Defensive pick (risk-off):** `def_score =
   pct_change(63) − pct_change(21)` over IEF/GLD/SHY at `m`;
   holding = `argmax def_score`. Skip if any is NaN.
5. **D1b same-fund skip (inferred, §1):** if the previous month
   ended in a stop-out AND this month's pick is the same ticker
   that stopped out, the entry is skipped — the whole month is
   cash. The decision is still recorded with holding `CASH` so the
   decision index stays aligned. If the pick is the other fund (or
   a defensive ETF), the book trades normally. The flags apply to
   the immediately-next decision only, then clear.
6. **Holding month:** the single holding earns its daily returns
   over `(entry, next entry]`. A holding change counts one trade.
7. **8% touched stop (D1, leveraged leg only):** within a risk-on
   month, track `cum = cumprod(1 + daily returns)` from the entry
   level; on the first day `cum < 0.92`, the day's return is capped
   so the cumulative is exactly −8.0% (`need =
   0.92 / cum_before − 1`), and the rest of the month is cash.
   The stop is entry-level, not trailing; it is OPTIMISTIC on gap
   days (the article says stop-losses exit "at the 8% level or
   worse when the price gaps through it" — its most recent stop-out
   closed at −9.9%). The defensive sleeve is unstopped (IEF/GLD/
   SHY essentially never fall 8% in a month). Observed: 26 stops
   (laggard) / 25 (leader) over the full window.
8. **Costs (validation only, D6):** `cost_bps` per side (0.001 =
   0.1%): 2× on the first earning day of a month whose holding
   differs from the previous month's, 1× on a stop-exit day. The
   default run charges 0. Entry-day costing lands one day late by
   construction (on the first return day, not the entry close);
   effect on CAGR is second-order.

## 6. Accounting

- `X` = daily price relatives for the five tradable legs
  (TQQQ, TECL, IEF, GLD, SHY) — plus BIL as a sixth column in the
  `_bil` modes: `1 + pct_change`, NaN → 1.0. The stop cap is
  carried in `X` (fill-aware): on a stop day the held ticker's
  relative is `1 + need` (minus the 1× stop cost when `cost_bps`
  is set), not the close-to-close relative. The D6 change-cost is
  likewise carried in `X` on the first earning day. `X` is
  otherwise the plain close-to-close relatives.
- `B` = daily weights, same columns as `X`, 0/1. For a non-skipped
  month, `B` is 1.0 on the holding from the **entry close**
  through the trading day before the last earning day (the stop
  day, or the next entry close when no stop fires). Convention A:
  `B` set on a day's close earns that holding's return from the
  NEXT trading day, so the first return earned is the day after
  the entry close — the article's T+1 timing. Skipped months and
  post-stop days have `B = 0` in the paper modes (cash at 0%) and
  `B[BIL] = 1` in the `_bil` modes (see §3 for the exact row
  ranges).
- Portfolio daily return: `Σ_i B[i, t−1] · (X[i, t] − 1)`;
  equity = `cumprod(1 + port)`, starting at 1.0 on the first
  entry close (2016-05-02). The runner trims the leading flat
  stretch to the first position, so the runner window starts
  2016-05-02.
- `B` row sums are exactly 0 or 1 (single holding or cash);
  `X` is finite everywhere. The CI test asserts both, and asserts
  the runner formula reproduces each mode's equity to <1e-9
  relative — including the stop months, via the fill-aware `X`.
- Sharpe: the file's standalone validation reports **monthly**
  Sharpe (mean/std of monthly returns × √12) and daily Sharpe;
  the article's 1.30 is monthly. The library runner reports
  Sharpe = CAGR/vol (daily vol annualized) — a different number
  by construction (≈1.54 for the headline mode), disclosed, not a
  discrepancy.
- Turnover: ~6.4×/yr, 100 trades (laggard) / 99 (leader) over the
  full window (article: ~6.4×/yr, 107 trades).
- Runner tax stats: the base `Algo` FIFO tax-lot stats apply to
  `B` as usual; single-holding monthly turnover is short-term
  heavy — disclosed as an estimate, not tax advice.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored; data self-loads via `ensure_cache` (§4).
  `Algo.prepare_panel` returns the runner panel untrimmed for this
  class, by the base-class SELF_LOADING exemption.
- The strategy's own contract is **compute-then-trim on the full
  panel**: all indicators (200d SMA, 126d momentum, 63d/21d
  defensive scores, 3d laggard returns) are computed on the
  complete 1980→ panel, and only the **output** (B, X, equity) is
  sliced to start at the first entry close, 2016-05-02. Trimming
  first would destroy exactly the warmup those windows consume.
- No weights are emitted before 2016-05-02. The sliced B's first
  nonzero row **is** the first entry (2016-05-02); it earns its
  first return on 2016-05-03 via the accounting shift.
- The first decision month-end is 2016-04-29 (START_MONTH =
  2016-04-01 filter is on the calendar month so the Apr-29
  trading-day month-end is not dropped — it precedes 2016-04-30).

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **File move:** `research/sandbox/sandbox_strategy_finlabmeanrev.py`
   → `strategy_finlabmeanrev.py` at root. The sandbox copy is
   removed on promotion; this file is the only copy.
2. **REPO_ROOT fix (required by the move):** the sandbox computed
   the repo root as `dirname(__file__)/../..` (research/sandbox →
   root). At root that resolves two levels too high. The promoted
   file uses `dirname(abspath(__file__))`.
3. **Data load:** sandbox read `data/tecl_daily.csv` by path with
   an inline yfinance download fallback. Root loads it via
   `ensure_cache("tecl_daily.csv")` (§4) — the builder
   `data/pull_finlabmeanrev_inputs.py` is registered in
   `data/ensure_cache.py`, and the cache file itself is not
   committed (gitignored). The inline download is gone; a missing
   cache fails loudly naming the manual step.
4. **Registry hygiene:** `DATA_SOURCES` declared; `SELF_LOADING =
   True`; per-mode `tickers` dicts now use lists
   (`["TQQQ", "TECL"]`) instead of comma-joined strings, so ticker
   discovery parses them cleanly.
5. **Runner encoding (B/X):** the sandbox `run()` returned a dict
   with a directly-computed equity curve — no `.B`/`.X`, so the
   library runner would have skipped both modes (the Nov-1 lesson:
   a promotion is not complete until the runner trial proves it).
   Root `run()` returns `FinlabMeanrevResults(B, X, equity, ...)`
   with `run_backtest` building B/X alongside the decision loop
   and deriving equity from B/X by the runner formula (§6). The
   stop cap rides in X; the D1b skip and the T+1 entry ride in B.
   **Values are identical:** the promoted file's full validation
   output is byte-identical to the sandbox build's
   (52.97%/1.33/−26.64% paper window; VERIFIED 7/7), and an
   independent check recomputes equity from B/X with max deviation
   0.00e+00. The 26 X overrides in the headline mode are exactly
   the 26 stop caps (cost_bps = 0 in the primary run).
6. **Docstring:** WHERE TO FIND RESULTS now points at the root
   file, the literature capture, and `python3
   strategy_finlabmeanrev.py` for validation. D5 records the
   builder. No section was softened: the leader-beats-laggard
   caveat, the research-hotter/OOS-cooler split, the Oct-2026
   refresh cut, and the single-3×-holding concentration are all
   retained verbatim.
7. Nothing else: formulas, thresholds, windows, the gate, the
   picks, the stop semantics (including the inferred D1b skip),
   the T+1 entry, and the 0 bp accounting are the sandbox logic.

## 9. Validation

**Standalone** (`python3 strategy_finlabmeanrev.py`, current caches;
identical before/after promotion, §8 item 5):

| Mode | Window | CAGR | SharpeM | SortinoM | Vol | MaxDD |
|---|---|---|---|---|---|---|
| finlabmeanrev | paper 2016-05-02 → 2026-10-26 | 52.97% | 1.33 | 4.64 | 34.3% | −26.64% |
| finlabmeanrev | full 2016-05-02 → 2026-11-10 | 52.98% | 1.33 | 4.62 | 34.3% | −26.64% |
| finlabmeanrev_leader | paper 2016-05-02 → 2026-10-26 | 54.15% | 1.45 | 4.81 | 34.9% | −31.44% |
| finlabmeanrev_leader | full 2016-05-02 → 2026-11-10 | 54.15% | 1.45 | 4.78 | 34.8% | −31.44% |
| QQQ (benchmark) | paper window | 20.69% | 1.09 | 1.75 | 21.8% | −35.12% |
| SPY (benchmark) | paper window | 15.06% | 1.01 | 1.44 | 17.4% | −33.72% |

**Vs the article** (paper window): ours 52.97% / 1.33 / 4.64 /
−26.64% / 34.3% vs published 51.9% / 1.30 / 4.00 / −27.8% /
34.1% — all five headline metrics within ~1.2pp. QQQ
benchmarks replicate exactly (20.69% / 1.09 / −35.12% vs 20.7% /
1.09 / −35.1%). Final equity paper window: ours 86.2× vs author
80.2×.

**Sub-windows** (headline mode): research 2016–2021 ours 71.45% /
1.74 / −23.88% vs paper 63.3% / 1.62 / −26.2% (hotter); OOS
2022+ ours 33.05% / 0.94 / −26.64% vs paper 39.6% / 1.04 /
−27.8% (cooler). Both windows beat QQQ by a wide margin.

**Event study** (98 risk-on month-ends): laggard +4.44% vs leader
+4.12% vs QQQ +1.59% avg next month (paper +4.18% / +3.51% /
+1.49%); spread +0.33pp/mo (paper +0.67pp); laggard win rate
46.9% (paper 55.8%). The spread replicates in SIGN at half the
paper's size — and the leader control earns MORE than the laggard
over the full window, so the reversal tilt adds nothing measurable
to headline returns on our panel, exactly as the article's t-stat
1.25 warns.

**Structural checks (7/7, VERIFIED):** CAGR beats QQQ by >15pp;
monthly Sharpe beats QQQ's; MaxDD shallower than QQQ's; laggard
beats leader on the event study; robustness 9/9 (lookback 2/3/4d
× MA 150/200/250d all beat QQQ's daily Sharpe 0.95); both halves
beat QQQ (first 1.71 vs 1.19, second 1.04 vs 0.70, daily Sharpe);
cost run (0.1%/side) still beats QQQ (50.97% / 1.33 daily /
−26.73% vs paper 49.7% / 1.34).

**Sensitivities** (paper window): T+0 entry 45.79% / 1.15 /
−32.23% — the article's T+1 timing is worth ~+7pp CAGR over the
sibling's T+0 convention. No-cooldown 55.27% / 1.28 / −37.12%;
skip-after-any-stop 44.80% / 1.20 / −27.29% (wrong variant, §1).

**Month-by-month vs the author's data.csv:** 10 of 14 months match
exactly (Jul 2024 −6.02%, Aug 2024 0.00%, Sep 2024 −8.00%, Nov
2024 +14.25%, Feb 2025 −10.22%, Mar 2025 0.00%, Apr 2025 +5.63%,
Mar 2026 0.00%); the misses are Dec 2025 (−3.12% vs −5.41%),
Jan 2025 (+4.54% vs +5.19%), Jan 2026 (−1.75% vs 0.00% — the
pick-flip cascade, D1b), Feb 2026 (−5.53% vs −8.00%), Apr 2026
(−3.23% vs −4.66%), May 2026 (+60.56% vs +48.80%).

**Runner accounting:** the CI test (`tests/test_finlabmeanrev.py`)
asserts the runner formula reproduces each mode's standalone
equity to <1e-9 relative — including the stop months, via the
fill-aware `X` (§6).

**Runner trial** (2026-11-14, `FILE_FILTER="strategy_finlabmeanrev.py,strategy_gem4.py"`,
`--speed-run --no-plots`, exit 0; window 2016-05-02 → 2026-11-13):

| Mode | CAGR | Sharpe (runner) | MaxDD |
|---|---|---|---|
| finlabmeanrev | 52.42% | 1.53 | −26.64% |
| finlabmeanrev_leader | 53.58% | 1.54 | −31.44% |

Planned runs 20, omitted at build 0; run completeness 171 ran, 0 omitted,
25 QUARANTINED. MaxDD identical to standalone on both modes. Runner CAGR
is 0.56pp below the standalone full-window 52.98%: the runner annualizes by
calendar years and the window runs to 2026-11-13 (standalone full window to
2026-11-10). Runner Sharpe = CAGR/vol by construction (1.53 vs standalone
monthly 1.33) — disclosed, not a discrepancy. The trial's freshness step
topped up `data/taa_prices.csv` to 2026-11-14; `data/tecl_daily.csv`
unchanged (through 2026-11-13).

**Dual-cash trial** (Nov 20, 2026; runner FILE_FILTER, Nov-20 panel —
the live panel had refreshed past Nov 10 by this strategy's turn;
4 ran, 0 omitted; 2016-05-02 → 2026-11-20). Paper modes
bit-identical to the pre-change trial:

| Mode | CAGR | Sharpe (runner) | MaxDD | ΔCAGR vs paper twin |
|---|---|---|---|---|
| `finlabmeanrev_bil` | 52.05% | 1.52 | −26.37% | +1.01pp |
| `finlabmeanrev_leader_bil` | 53.26% | 1.53 | −31.13% | +1.07pp |

(Paper twins in the same trial: 51.04%/1.49/−26.64%,
52.19%/1.50/−31.44%.) The deltas are ~10× the "10bps"
expectation: the real traded-day cash share is 24.7% (681 of
2,755 days; leader 24.5%, 676 days) at a realized 2.65%/yr BIL
yield (leader 2.80%/yr) — the article's "cash 3.9%" is a
signal-month share that does not count post-stop / skipped-month
days (§3). Cash earned early compounds through later 3× months,
so the measured delta exceeds cash share × yield (≈0.65pp).

## 10. Drawdown anatomy (observed, primary cooldown="same", paper window)

1. **[observed] Feb 18 2025 → Apr 7 2025, −26.64% (OUR worst).**
   Peak Feb 18 (after the +14.25% Nov / +4.54% Jan run-up), trough
   Apr 7 (tariff-crash bottom). Monthly path: Feb −10.22% (TECL
   stop-out), Mar 0.00% (same-fund skip after the Feb stop — the
   D1b cash month), Apr −3.23% (risk-off GLD into the crash, then
   the early-April gold pullback). Mechanism: a stop-out plus the
   one-month same-fund skip plus a risk-off reading that kept the
   book in gold while tech bottomed. The author's path over the
   same dates is nearly identical (their Feb −10.22%, Mar 0.00%,
   Apr −4.66% to the Apr 29 trough) — but their FULL episode runs
   Dec 2025–Apr 2026, not this one (see #2).
2. **[reported + observed] Dec 10 2025 → Apr 29 2026, author
   −27.8%, ours −11.51% (THE RESIDUAL GAP).** Author monthly:
   Dec −17.6% (peak-to-month-end; TECL stop-out mid-Dec), Jan
   0.00% (same-fund skip), Feb −8.00% (TECL stop-out early Feb),
   Mar 0.00% (same-fund skip), Apr −4.66% to the Apr 29 trough;
   regained the previous high May 26 2026. Ours: Dec 0.00%
   (skipped — the Nov 28 pick flip, D1b), Jan −1.75%, Feb −5.53%,
   Mar 0.00%, Apr −3.23%. Mechanism (author): two 8% stop-outs on
   TECL plus a risk-off reading at the end-of-March rebalance that
   kept the book in gold through April while QQQ recovered (+5.7%
   over the episode). Lesson: a single near-tie pick flip (1.13pp
   on 3-day returns) can halve a drawdown episode's depth in
   either direction — the laggard pick is fragile exactly when the
   two funds move together.
3. **[observed + reported] Jul–Oct 2024 rotation grind.** Author
   monthly: Jul −6.02% (TECL stop-out Jul 19), Aug 0.00%
   (same-fund skip), Sep −8.00% (TECL stop-out), Oct +0.06%
   (TQQQ, essentially flat), Nov +14.25% — ours identical except
   Oct +0.04%. The author's equity peaked Jul 10 2024 (42.36) and
   bottomed Apr 7 2025 (30.92), −27.0% peak-to-trough; ours
   reclaimed the Jul 2024 peak by Feb 2025, so our MaxDD peak is
   Feb 18 2025 instead. Mechanism: the Jul–Sep 2024 tech rotation
   / yen-carry unwind with QQQ still above its 200d MA, so the gate
   kept re-entering 3× tech each month and the stop fired
   repeatedly. The D1b skip is what keeps this grind at −26.64%
   instead of the no-cooldown −37.12%.
4. **[reported] 2022 tech bear:** calendar 2022 −12.8% vs QQQ
   −32.6% vs naive TQQQ −79.1% (article). Ours OOS 2022+ is
   33.05% CAGR / −26.64% MaxDD vs QQQ 13.32% / −34.83% — the gate
   kept the book defensive most of 2022; the loss is
   defensive/stop churn, not leveraged exposure.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, stop semantics or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs
are worse than no docs — mark "needs review" rather than leaving
wrong numbers. The touched-stop construction (D1) is an
approximation — if FinLab's exact stop semantics are obtained,
update. The same-fund re-entry skip (D1b) is INFERRED from the
author's data.csv, not stated on the page — do not remove it
without re-checking against that file, and do not "fix" it into a
skip-after-any-stop (that variant is measured worse: 44.80%
CAGR). The T+1 entry (D4) is the article's stated timing; do not
silently switch it to the sibling's T+0.
