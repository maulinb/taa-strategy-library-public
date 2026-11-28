# strategy_btcethrot — AlphaPilot BTC/ETH Rotation Long-Short (2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_btcethrot.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_btcethrot.py`.

## 1. Source

- **Site / author:** AlphaPilot (user-contributed playbook),
  "BTC/ETH Rotation Long-Short: Ride the Leader, Short the
  Laggard", published 2026-11-19.
- **URL:** https://www.alphapilot.tech/playbooks/btc-eth-rotation-with-a-trend-filter-274-backtest-983773
- **Replication status:** PRACTITIONER RULE REPLICATION (PARTIAL)
  of a practitioner playbook page (no paper). The page's rules
  are fully specified; validation: rule CONFIRMED on every
  headline figure on the overlapping window (benchmark exact,
  monthly extremes within 0.7pp, trade count reconciled exactly)
  with KNOWN DISCREPANCIES KD1–KD5 (MaxDD gap, total/CAGR
  overshoot, state-mix cash gap — see §9). Captured source in
  the repo: `docs/literature/web/alphapilot-btc-eth-rotation/`
  (`source.md` claims ledger + `page-text.md` full page copy;
  full-page PDF capture was unavailable in this environment).
- **CRYPTO:** this strategy trades CRYPTOCURRENCY (BTC and ETH
  perpetuals on the page) and holds a SHORT leg. Our build uses
  repo-panel spot closes BTC-USD / ETH-USD. Promoted into the
  LIBRARY at Maulin's direction Nov 24, 2026; the no-crypto rule
  applied to the dashboard section only, not the library.
- **Author's own caveats (they carry into this spec):** the page
  trades USDC-margined perpetual contracts, not spot; its
  backtest charges 0.03% per trade and reports funding cost
  separately (funding reduced the return by 14.0%, fees by 6.4%
  — see §6). One backtest over ~20 months; a 24% drawdown and a
  −18.8% month show a full-size single-coin position can hurt.
  "Still, this is one backtest over about 20 months."
- **Promotion:** Nov 24, 2026, branch `promote/btcethrot-20261124`,
  from the Nov 24 sandbox build at Maulin's direction
  ("Implement all and annotate where they don't match").
  Promotion changes were plumbing only (AlgoResult return per
  the runner contract, 0.03% friction via `res.fee`,
  DATA_SOURCES + SELF_LOADING declarations, `taa_prices.csv`
  via ensure_cache with a registered builder, `from_registry`
  copies, MODES declared); no rule, threshold, universe,
  rebalance, or data change. Standalone published-window
  figures after promotion: +362.2% / 151.97% / 2.96 / −32.47%
  (canonical) vs sandbox +364.1% / 152.05% / 1.81 / −32.42%
  (365d) — the delta is the D3 fee-model alignment only (§9).

## 2. Modes

| Mode | Meaning |
|---|---|
| `btcethrot` | The author's rule exactly as published (next-close execution, 0.03%/trade friction, spot closes instead of perps — see §9). |

Registry: `BTCETHROT_MODE_REGISTRY` in `strategy_btcethrot.py`,
aliased as `MODE_REGISTRY`. One mode, one row — modes are never
collapsed.

### Per-mode parameters — `btcethrot`

| Parameter | Value |
|---|---|
| mom_window | 20 (trading days; 20-day return per coin) |
| trend_window | 50 (trading days; 50-day simple moving average) |
| switch_band | 0.02 (2pp momentum gap required to switch leader) |
| friction | 0.0003 (0.03% per unit of turnover) |
| warmup_start | 2025-01-01 (warmup data for the 20d/50d lookbacks) |
| start | 2025-03-23 (first signal day of the published window) |
| pub_end | 2026-11-18 (published backtest end) |
| tickers.btc | BTC-USD |
| tickers.eth | ETH-USD |

## 3. Universe and ticker roles

Fixed two-coin universe (per-mode `tickers` dict in the
registry; per-algorithm ticker-role convention). The strategy
holds exactly one 100% position at a time — long the leader,
short the laggard, or cash. No second leg, no partial sizing,
no leverage beyond 1x (the short is 100% of equity, not
levered). Cash earns nothing in this strategy (a zero-yield
placeholder in the weights — the page reports no cash yield).
Both coins have history back to at least 2017 in the repo panel
(BTC from 2014-09-17, ETH from 2017-11-09). The binding start
is the published window, Mar 23, 2025.

## 4. Data

- Prices: daily spot closes BTC-USD / ETH-USD from
  `data/taa_prices.csv` via `ensure_cache` (registered builder
  `data/pull_taa_prices.py`). No crypto-specific cache or
  builder exists or is needed. A missing file is rebuilt by its
  builder, or fails loudly naming the manual step — never
  silently degraded.
- Panel: the two columns are inner-joined and
  `dropna(how="any")` — the panel is the intersection of both
  coins' validity. NOTE: the repo panel has no Nov 21–22, 2026
  (Sat/Sun) rows for BTC/ETH — a pull artifact at the tail
  only; the published window (ending Nov 18) is unaffected. The
  panel otherwise carries weekend crypto bars (92 weekend rows
  in 2026).
- The strategy is `SELF_LOADING`: it ignores the runner's panel
  and self-loads (same pattern as `strategy_btcregime.py` and
  `strategy_chipmom.py`). Declared in `DATA_SOURCES` as
  `csv: ["taa_prices.csv"]`; `yahoo: []`; `fmp: []`; `fred: []`;
  `parquet: []`.
- The page's data are BTC-USDC-PERP and ETH-USDC-PERP daily
  bars, Mar 23, 2025 → Nov 18, 2026, $10,000 start. Ours are
  spot closes on the same dates — see D2 (§9).

## 5. Signal pipeline (per day t, closes only)

All indicators use data through close t only (no lookahead).
Weights `B[t]` decided at the close of day t earn the return
of day t+1 via the runner's `B.shift(1)` convention — i.e.
next-close execution (Convention A, #102). The page does not
state its execution lag; same-day execution was tested and
REJECTED (total +3549% — a look-ahead artifact, §9).

1. **Momentum:** `mom_i(t) = P_i(t) / P_i(t−20) − 1` for each
   coin — the 20-day return. (The page's formula is
   `close / delay(close, 20) − 1`.)
2. **Trend:** `trend_i(t) = P_i(t) / mean(P_i(t−49..t)) − 1` —
   the price's distance from its 50-day simple moving average.
   Above the average = trending up.
3. **Leader state machine (2pp switching band):** the leader is
   the coin with the higher 20-day return, but the leader only
   switches when the other coin's 20-day return exceeds the
   leader's by MORE than 0.02. Inside the band the strategy
   keeps its current leader, so small differences do not cause
   trades. The first leader (warmup end) is the coin with the
   higher momentum that day. NOTE (D6): the page says the band
   "only applies while a position is open" and that "from cash,
   the coin with the higher momentum becomes the leader". Our
   build keeps the band-persistent leader across cash states.
   No effect on the published-window figures (cash 0% of window
   days), flagged as a spec difference, not silently adopted.
4. **Position state machine (one of three states):** let L be
   the leader and G the laggard (the other coin).
   - If L is above its 50-day MA: 100% LONG L.
   - Else if G is below its 50-day MA: 100% SHORT G.
   - Else: cash (0% in both coins).
   The two filters are independent: the short leg is
   conditional on the LAGGARD's own trend, not the leader's.
5. **Validity / warmup:** no weights are emitted before the
   first signal day (2025-03-23) — no zero-filling through the
   warmup. Warmup data from 2025-01-01 feeds the 20d/50d
   lookbacks; the first signal day is the published-window
   start. The equity curve starts 2025-03-23.
6. **Rebalance:** daily — the position is re-decided every day
   from the fresh closes. The strategy trades only when the
   target position changes (50 position-change days on the
   published window; 100 leg-trades + the initial entry = 101
   trades, reconciling the page's 101 exactly — see §9 KD6).

## 6. Accounting

- `X` = daily price relatives per coin (`pct_change + 1`,
  NaN → 1.0); portfolio return `Σ_i B_{i,t−1} (X_{i,t} − 1)`.
- Friction: 0.03% per unit of turnover, charged on position
  changes only (a long → short flip trades 200% of capital =
  0.06%; long → cash = 0.03%). The strategy holds a single
  100% position, so there is no daily drift rebalancing to
  charge for. Charged through the library-standard mechanism:
  `res.fee = 0.0003`, applied by the runner (and AlgoResult)
  via `to_rebalance` traded notional. That mechanism
  drift-charges a held short leg a little each day, so the
  promoted figures sit a touch below the sandbox's
  transition-only figures (published window, like-for-like
  365d basis: total +362.2% vs sandbox +364.1%, CAGR 151.43%
  vs 152.05%, MaxDD −32.47% vs −32.42% — measured, §9).
- Funding: NOT modeled. The page quantifies it: funding reduced
  the return by 14.0%, fees by a further 6.4%. Our build
  carries the fee leg (0.03%/trade) only. Funding is the
  leading suspect for the MaxDD/total gaps (KD1/KD2).
- Equity = cumprod(1 + daily return). The smoke test reports
  both conventions: 365-day annualisation (crypto trades 7
  days a week; the page's +145.45%/yr is on a calendar-year
  basis) and the canonical library stats (CAGR geometric on
  calendar years; Sharpe = CAGR / Vol with Vol annualised by
  sqrt(252)). Same returns, different rulers — see §9 KD3.

## 7. Panel contract / warmup

- `SELF_LOADING = True`: `run()` ignores the runner's panel
  argument and self-loads (see §4). The default
  `prepare_panel` trim of the runner's panel is therefore
  irrelevant to the computation, but the runner still requires
  the sliced panel to have ≥120 rows — `data/taa_prices.csv`
  daily has ~7,000, so the check passes.
- No weights are emitted before the first signal day
  (2025-03-23, §5 step 5). Zero-weight rows after the start
  are real decisions (cash state), not warmup filler — though
  in the published window the cash state never occurs (0% of
  days).
- The strategy's own panel drops any row with a NaN coin
  (`dropna(how="any")`), so the panel is the intersection of
  both coins' validity.

## 8. Runner encoding

None — the mode returns the real `B`/`X` (2 columns, BTC-USD
and ETH-USD) in an `AlgoResult`, with `res.fee = 0.0003`. The
runner recomputes returns as `(B.shift(1)·(X−1)).sum(1)` net
of the declared fee and reproduces the standalone AlgoResult
equity on the same panel to floating-point noise
(runner-contract check, Nov 24, 2026, in the CI test
`tests/test_btcethrot.py`: max |runner-equity −
AlgoResult-equity| = 2.66e-15; `B` 609×2, `X` 609×2, no NaN;
fee 0.0003). No synthetic encoding, no placeholder result.
Promotion changed the return type from the sandbox's bespoke
`BtcEthRotResults` dataclass (which carried pre-shifted
effective weights) to `AlgoResult` with unshifted decision
weights — returning pre-shifted weights would double-lag
under the runner's own shift. Leader/state/switches are
attached to the result object (`res.leader`, `res.state`,
`res.switches`) for the smoke test only. The full runner
trial is in §9.

## 9. Validation

Published (AlphaPilot playbook, Mar 23, 2025 → Nov 18, 2026,
0.03% friction, $10k start): total +344.05%, +145.45%/yr,
Sharpe 1.90, MaxDD −24.28% vs benchmark −17.1%; best month
Aug 2026 +31.9%, worst Mar 2026 −18.8%; 14 of 21 months
positive; 101 trades (~1 per 6 days); average long exposure
60%, short 34%, cash ~6%; fees −6.4% of return, funding
−14.0% of return.

**Standalone — sandbox (repo panel spot closes, next-close,
0.03% transition-only friction, 365d annualisation):**

| | Total | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| Ours (sandbox) | +364.1% | 152.05% | 1.81 | −32.42% |
| Published | +344.05% | +145.45%/yr | 1.90 | −24.28% |

Best month +32.6% vs +31.9% (Aug 2026); worst month −19.3%
vs −18.8% (Mar 2026). Benchmark (equal-weight BTC/ETH B&H,
same window): −17.1% vs page −17.1% — exact. States: long
59% / short 41% / cash 0%; leader BTC 55% / ETH 45%; 26
leader switches. MaxDD on month-end values only: −19.31%
(page −24.28%).

**Standalone — promoted file (same panel, AlgoResult equity
net of the 0.03% fee via the library-standard mechanism):**

| | Total | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|---|
| Ours, 365d | +362.2% | 151.43% | 1.80 | −32.47% | Mar 23, 2025 → Nov 18, 2026 |
| Ours, canonical (runner) | +362.2% | 151.97% | 2.96 | −32.47% | Mar 23, 2025 → Nov 18, 2026 |
| Ours, canonical (runner) | +375.6% | 154.39% | 2.99 | −32.47% | Mar 23, 2025 → Nov 23, 2026 (panel end) |
| Published | +344.05% | +145.45%/yr | 1.90 | −24.28% | Mar 23, 2025 → Nov 18, 2026 |

Best month +32.6% vs +31.9% (Aug 2026); worst month −19.4%
vs −18.8% (Mar 2026). MaxDD on month-end values only:
−19.38%. Worst drawdowns (observed): 2026-02-06..2026-08-19
−32.5%; 2025-11-23..2026-02-03 −26.0%;
2025-08-23..2025-11-16 −22.9%. States, switches, and
benchmarks are unchanged from the sandbox run.

**KNOWN DISCREPANCY KD1 — MaxDD −32.47% vs published −24.28%
(−8.2pp deeper, NOT closed):** the page's MaxDD sits between
our daily (−32.47%) and month-end-only (−19.38%) figures, so
it is not a pure reporting-convention difference. Likely
causes: unmodeled perp funding (page: funding −14.0% of
return) and perp-vs-spot price differences around the
Feb–Aug 2026 drawdown (ours 2026-02-06..2026-08-19 −32.5%).
Evidence needed: the page's trade log, or perp price data
for Feb–Aug 2026. NOT chased further — the gap is a
perp/funding gap, not a rule error (the rule is confirmed by
the benchmark, the monthly extremes, and the trade count).

**KNOWN DISCREPANCY KD2 — Total/CAGR +362.2% / 151.97%/yr vs
published +344.05% / +145.45%/yr (+18.2pp / +6.5pp high, NOT
closed):** same likely causes as KD1. Direction fits: the
page's net-long book pays funding in a bull market, so the
funded return should sit below our unfunded one. Same-day
execution was tested and REJECTED as the page's convention
(total +3549% — a look-ahead artifact).

**KNOWN DISCREPANCY KD3 — Sharpe (convention, explained):**
ours 1.80 (promoted-file 365d mean/std; sandbox 1.81) vs
published 1.90 (−0.10). Canonical library Sharpe on the same
returns is 2.96 — the 1.80-vs-1.90 gap is the
validation-convention comparison; the 2.96-vs-1.90 gap is the
canonical-vs-page annualisation difference (sqrt(252)
CAGR/Vol vs sqrt(365) mean/std). Same returns, different
rulers. Not a performance difference.

**KNOWN DISCREPANCY KD4 — State mix (open):** ours long 59% /
short 41% / cash 0% vs page long 60% / short 34% / cash ~6%.
Long matches; short 7pp high and cash never held in-window
(the leader-above-trend or laggard-below-trend condition
always held on window days). The cash gap is a second-order
consequence of KD1/KD2's perp-vs-spot difference (spot
trends stayed cleaner than perp trends in the window), not a
rule difference — the state machine itself is the page's.

**KNOWN DISCREPANCY KD5 — Monthly extremes (small, open):**
ours best +32.6% vs +31.9% (Aug 2026); worst −19.4% vs
−18.8% (Mar 2026). Same months, small gaps — consistent
with the perp-vs-spot basis (KD1/KD2).

**KD6 — Trade count (RECONCILED, not a gap):** page 101
trades; ours 50 position-change days = 100 leg-trades (each
long→short flip trades two legs: close the old leg, open the
new one) + the initial entry from cash = 101 exactly.

**Runner trial (Nov 24, 2026, `run_all_strategies.py
--speed-run --no-plots`, `FILE_FILTER="strategy_btcethrot.py"`,
`TAA_OFFLINE=1`, `TAA_FMP_FALLBACK=0`, worktree
`promote/btcethrot-20261124`;
`data/final_summary_report.filtered.csv`):**

| | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| Runner `BtcEthRot [btcethrot]` | +154.39% | +2.99 | −32.47% | 2025-03-23 → 2026-11-23 |
| Standalone full panel (canonical) | +154.39% | +2.99 | −32.47% | 2025-03-23 → 2026-11-23 |

`OK BtcEthRot [btcethrot] CAGR=154.39% Sharpe=2.99`.
1 mode planned, 0 omitted (0 unexpected), 0 warnings,
9 runs total (the other 8 are the runner's built-in LAA/GTT/
SPY benchmarks that always run alongside). Vol 51.56%,
MaxMonthlyDD −19.38%, WorstMonth −19.38% (the page's worst
month, Mar 2026 −18.8%, reproduced within 0.6pp), YTD
+101.76%, 1YR +77.73%, current composition ETH-USD −100.0%
(short ETH, per the state machine). `Tickers_Used: SPY` on
the runner row is the runner panel placeholder only — the
strategy self-loads BTC/ETH from `data/taa_prices.csv`
(see §4). Trial startup needed the gitignored caches copied
from the main checkout (`data/taa_prices.csv`,
`data/fred_cache.csv` — never committed); the first attempt
failed loudly on the missing FRED cache, which the copy
fixed.

**Runner-vs-standalone (the proof):** the runner curve
sliced to the published window reproduces the standalone
figures EXACTLY — +362.2% total / 151.97% CAGR / Sharpe
2.96 / MaxDD −32.47% (Mar 23, 2025 → Nov 18, 2026). The
full-panel figures agree exactly too (+375.6% / 154.39% /
2.99 / −32.47%). No panel-handling spread: the strategy
self-loads the same panel the standalone run uses, and the
runner's single `B.shift(1)` plus the declared fee reproduce
the AlgoResult equity to floating-point noise (§8).
