# Algorithm Strat: Triple RSI on SPY — Quantified Strategies / Nullius Research, 2026 (triplersi)

Source: Quantified Strategies, "12 Mean Reversion Trading Strategies With Backtests" (2026-11-20), rule 2 (Triple RSI on SPY): 103 trades since 1993, 90% win, +1.2%/trade, profit factor 4. Independently replicated trade-by-trade by Nullius Research, "Triple RSI: 90% Claimed, 89.9% on SPY. Before 1993: 70.6% and No Gain." (2026-11-14): 89 trades, 89.9% win, +1.29%/trade, profit factor 6.08 (SPY 1994-2026, ex-dividend, 2bp/round-trip; with dividends 91 trades, 90.1%, +1.38%).
Literature: `docs/literature/web/quantifiedstrategies-triple-rsi/` and `docs/literature/web/nulliusresearch-triple-rsi-90-claimed/` (`source.md` claims ledger + `page-text.md` full page copy each; NO full-page PDF — no live browser at promotion time; recorded gap).
Build: `strategy_triplersi.py` (promoted from `research/sandbox/sandbox_strategy_triplersi.py` on 2026-11-24; sandbox copy retained as the research record, unchanged).
Status: PROMOTED 2026-11-24 (branch `promote/triplersi-20261124`; PR: see promotion branch; Maulin's merge). PARTIAL, LABELED RECONSTRUCTION — a practitioner blog backtest, no paper. The rule is fully specified and independently replicated, so the replication is tight; the verdict is PARTIAL because the two published trade counts (QS 103 vs the Sep 2026 video's 83) do not match each other, the QS endpoint/costs are unstated, and the rule FAILS on the pre-1993 window (see KNOWN DISCREPANCIES).
KNOWN DISCREPANCIES (paper-results rule — stated, not excused): (D5a) trade count, Nullius window: ours 91 vs Nullius 89 (+2) on the ex-dividend headline — primarily dividends (our adjusted closes; Nullius's own with-dividends variant is exactly 91), with a one-trade RSI-seeding residual (we count 90 trades to Sep 30, 2026 vs their with-dividends 91) plus one post-video trade (entry 2026-11-17, −1.39%). (D5b) trade count, full window: ours 92 vs QS 103 (−11) — QS's count is not trade-by-trade verifiable from the article (no trade list) and most likely reflects a different window/RSI seeding; the Nullius replication is the tighter target and it matches. (D5c) win/avg/PF, Nullius window: ours 89.0% / +1.36% / PF 6.86 vs 89.9% / +1.29% / PF 6.08 — against the with-dividends variant (91 / 90.1% / +1.38%) the count matches exactly, the average within 0.02pp, the win rate within 1.1pp (one trade); residual PF gap +0.78 is PF's sensitivity to single large trades plus the post-video losing trade. (D5d) PRE-1993 FAILURE (source's own finding, bounds any promotion claim): same rule on the S&P 500 index 1950–Jan 1993 won 70.6% but averaged −0.03%/trade, BELOW a random control (PF 0.97, percentile vs control 4.2) — the edge is era-dependent (post-1993), not timeless. (D5e) Single-asset, rarely invested: in the market only 5.1% of days; cash earns 0% (no BIL leg — the sources trade the rule standalone).
CORRECTION at promotion (Nov 24, 2026): the sandbox docstring quoted the Nullius PF as "~5.5"; the live Nullius page states 6.08 (6.77 to Feb 20, 2026). The 6.08 figure is used in the docstring, this spec, and the paper-map row from here on. The correction NARROWS the gap (ours 6.86 vs 6.08, not vs ~5.5).
Library context: the Nov 23, 2026 full-library run (attempt 37, 1,959 modes) predates this promotion, so the strategy has no row in any run CSV yet; the validation figures below are the Nov 24, 2026 standalone validation on the repo panel through Nov 23, reproduced bit-identically by the promoted root file (equity max abs diff 0.0, trades equal, 0 held-weight mismatches). The mode's first dashboard row needs the next full run after merge (attempt 39, pending).

## Data

- `data/taa_prices.csv` (daily Yahoo adjusted closes = total-return closes), SPY only, 1993-01-29 → 2026-11-23 (8,513 trading days). Registered cache (`data/ensure_cache.py` → `pull_taa_prices.py`); a missing file is rebuilt by its builder or fails loudly under `TAA_OFFLINE=1`, never silently degraded.
- Panel contract: SELF_LOADING — the runner's panel is ignored; `run(price_df)` accepts and ignores `price_df`. The strategy self-loads the panel, drops all-NaN rows, and trims to `START = 1993-01-29` (the first SPY bar). Compute-then-trim ordering: the RSI(5) and 200-day MA are computed on the FULL panel from 1993-01-29 (the RSI seeds from the panel start), and only the trade walk starts after the warmup — nothing trims the panel before signal computation. The 200-day MA means the first possible signal is ~Nov 1993.
- Universe: SPY only (single-asset short-term mean reversion). No other ticker is touched.
- Backtest window: first signal Nov 1993; last held day 2026-11-23. Validation window (Nullius): 1994-01-01 → 2026-11-20 (8,278 days). N = 92 trades full window, 91 in the Nullius window.
- Deviations (from the docstring): (D1) EXECUTION: entry/exit at the signal-day close, as the sources state ("buy at the close" / "exit ... at the close") — NOT the repo's usual next-close convention. A market-on-close order on the signal cannot be placed from the signal itself in live trading; the trade-based accounting is retained because the validation targets are the sources' trade statistics. (D2) "DECLINED 3 CONSECUTIVE DAYS": read as three daily declines, RSI[t] < RSI[t−1] < RSI[t−2] < RSI[t−3]. (D3) RSI: Wilder's RSI(5) (exponential smoothing, alpha 1/5) — the sources do not state the smoothing; Wilder's is the standard RSI definition and the one Nullius's replication implies (their 89-trade count is the check; Nullius states "The RSI type (Wilder) ... [is] my translation"). (D4) WINDOW: panel starts 1993-01-29; first possible signal ~Nov 1993. (D5) See KNOWN DISCREPANCIES above. Costs: gross, 0 bps (Nullius charges 2bp/round-trip; at 0/4bp their average was +1.31%/+1.27% vs +1.29% — immaterial).

## Signals (DAILY, close)

- Filter: SPY close above its 200-day simple moving average.
- Entry (ALL four conditions, evaluated at the close; signals are skipped while a trade is open — Nullius: "skipping signals during an open trade"):
  1. Close > 200-day SMA.
  2. Wilder's RSI(5) < 30.
  3. RSI declined on each of the last three days: RSI[t] < RSI[t−1] < RSI[t−2] < RSI[t−3].
  4. RSI three days ago < 60: RSI[t−3] < 60 (i.e. a fast fall, not a slow grind).
- Entry execution: buy at the close on the signal day (D1).
- Exit: Wilder's RSI(5) crosses above 50 — RSI[t−1] ≤ 50 and RSI[t] > 50 — at the close on the exit day. No stop, no profit target, no time exit.
- Holding: 100% SPY while in a trade, 0% (cash, earning 0%) otherwise. Average trade 4.7 days, longest 15 days (Nullius: 4.9 days, longest 15). In the market 5.1% of days (Nullius: 433 of 8,256 days, ~5%).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule |
|---|---|
| `triplersi` | Triple RSI on SPY: 200-day trend filter + RSI(5) < 30 + 3-day RSI decline + RSI < 60 three days ago; exit RSI(5) > 50 (primary, as published) |

### Per-mode parameter tables (every `MODE_REGISTRY` entry)

| `triplersi` parameter | Value |
|---|---|
| `tickers` (role → ticker) | SPY → SPY (single asset) |
| `RSI_PERIOD` | 5 (Wilder's RSI, alpha 1/5, D3) |
| `MA_PERIOD` | 200 (simple moving average) |
| `RSI_ENTRY` | 30.0 |
| `RSI_EXIT` | 50.0 (cross: RSI[t−1] ≤ 50 < RSI[t]) |
| `RSI_THREE_DAYS_AGO_MAX` | 60.0 (RSI[t−3] < 60) |
| Decline structure (D2) | RSI[t] < RSI[t−1] < RSI[t−2] < RSI[t−3] |
| `START` | 1993-01-29 (first SPY bar in the repo panel) |
| `PUB_START` / `PUB_END` | 1994-01-01 / 2026-11-20 (Nullius replication window) |
| Holding | 100% SPY in a trade, cash (0%) otherwise |
| Execution | Signal-day close, both ends (D1 — NOT next-close) |
| Costs | Gross, 0 bps |
| Label | "Triple RSI on SPY: close > 200d MA, RSI(5) < 30 + 3-day RSI decline + RSI < 60 three days ago, exit RSI(5) > 50 (primary, as published)" |

## Portfolio construction

- One position at a time, 100% SPY or 100% cash. Weights always sum to 1 or 0 (cash is the residual; there is no BIL leg). 92 trades, 82 wins / 10 losses (full window); 2.8 trades/yr.
- Runner representation: `run()` returns an `AlgoResult` with `B` = DECISION weights (Convention A) and `X` = gross price relatives (`pct_change + 1`, NaN → 1.0). A trade entered at close e and exited at close x is decided 1 on days e..x−1, so `AlgoResult`'s `B.shift(1)` holds it over e+1..x and the equity-curve return over those days equals the source's close-to-close trade return (exit/entry − 1) exactly. (The sandbox held-weights B was 1 on e+1..x; returning that directly would double-lag by one day on both ends — verified: promoted-file equity vs sandbox equity max abs diff 0.0, trades equal, 0 held-weight mismatches.) The result also carries `res.trades` (entry/exit dates, prices, returns, bars) for the CI test.
- The first B row is 1993-01-29 (all zero until the first signal ~Nov 1993); the runner drops that row via `dropna()` after its own shift, which loses one flat day and nothing else. No zero-filling through the warmup is needed because B is 0 (cash) before the first signal by construction.
- Latest decisions: last trade entered 2026-11-17, exited 2026-11-23 (−1.39%, 4 bars). Current position at the Nov 23 panel end: cash (no open trade). The Nov 17 trade is inside the validation window (entry ≤ 2026-11-20) but exits after it; the smoke test counts trades by entry date, matching the sandbox convention.

## Validation (2026-11-24 standalone validation, repo panel through Nov 23; Sharpe vs zero, daily, n/252 years)

| Window | Ours (trades / win / avg/trade / PF) | Published |
|---|---|---|
| Nullius 1994-01-01 → 2026-11-20 | 91 / 89.0% / +1.36% / 6.86 | 89 / 89.9% / +1.29% / 6.08 (ex-div); with-divs 91 / 90.1% / +1.38% |
| Full (first signal Nov 1993) | 92 / 89.1% / +1.36% / 6.90 | QS 103 / 90% / +1.2% / 4 |

Equity (standalone, always-invested framing, cash earns 0%): Nullius window CAGR 3.62%, Sharpe 0.71, MaxDD −13.79%; $1 → $3.22 on the Nullius window, $3.40 full window (1993-01-29 → 2026-11-23). In market 5.1% of days. Worst trades: 2011-07-28 → 2011-08-15 −7.37% (12 bars, the debt-ceiling selloff — the bounce that never came); 2025-02-25 → 2025-03-17 −4.56% (14 bars); 2000-09-12 → 2000-09-28 −2.11% (12 bars). Best trades: 1997-10-27 → 1997-11-03 +7.81% (5 bars); 2014-12-16 → 2014-12-18 +4.48% (2 bars); 1999-04-19 → 1999-04-21 +4.15% (2 bars). Nullius's own worst trade was −7.4% and their deepest intra-trade drop 13.8% — ours match both (−7.37% worst trade; −13.79% MaxDD, see below).
Yearly equity returns (calendar year): 1993 +0.95% (partial year from Jan 29; one trade, Nov 22–24), 1994 −0.8%, 1995 +0.9%, 1996 +10.1%, 1997 +18.1%, 1998 +5.8%, 1999 +3.9%, 2000 +4.3%, 2003 +2.1%, 2004 +5.4%, 2005 +3.8%, 2006 +2.3%, 2007 +4.9%, 2009 +7.8%, 2010 +5.6%, 2011 −1.2%, 2012 +5.5%, 2013 +3.6%, 2014 +5.4%, 2015 +9.8%, 2016 +2.6%, 2017 +1.6%, 2018 +4.3%, 2019 +2.2%, 2020 +5.2%, 2021 +2.6%, 2022 +1.9%, 2023 +3.1%, 2024 +8.6%, 2025 −0.5%, 2026 −2.8% (through Nov 23). Years not listed are 0.0% — no trades at all in 2001, 2002, or 2008.

Worst drawdowns (daily equity curve, observed): (1) Aug 2011, −13.79%, peak 2011-08-02 → trough 2011-08-08, recovered 2013-12-16: the Jul 28 trade was open through the debt-ceiling crash and marked to market daily — the intra-trade trough (−13.79% on Aug 8) is deeper than the realized trade loss (−7.37% at the Aug 15 exit); the 28-month recovery is the strategy's own character (in cash ~95% of days, ~3 trades/yr, so the equity flatlines near the trough and creeps back on small winners). This matches Nullius's "deepest drop inside a trade was 13.8%" exactly. (2) Mar 2025 → Nov 2026, −8.83%, peak 2025-03-04 → trough 2026-11-20, recovered 2026-11-23: two losing trades (Feb–Mar 2025 −4.56%, Nov 2026 −1.39%) plus the intervening flat cash stretches. (3) Apr 2000, −5.72%, peak → trough 2000-04-14, recovered 2000-04-18: a single losing trade's intra-trade dip.

Runner trial Nov 24, 2026 (`FILE_FILTER=strategy_triplersi.py`, pandas 3.1.1 venv, `TAA_OFFLINE=1`, `TAA_SKIP_TAX_STATS=1`, `--no-plots`, exit 0): 9 runs (triplersi + LAA/GTT/SPY benchmarks), 0 omitted, 7 QUARANTINED (sandbox, unrelated); TripleRsi [triplersi] 3.78% CAGR / 0.72 Sharpe / −13.79% MaxDD, 1993-11-22 → 2026-11-23, $1 → $3.40, Vol 5.24%, MaxMonthlyDD −7.37%, WorstMonth −6.73%, YTD −2.84%, 1YR −1.22%, current composition 100% cash/none, 0 warnings. Runner-vs-standalone deltas are stat conventions only: the runner window starts at the first signal (1993-11-22) vs the panel start (1993-01-29) and uses calendar years for CAGR and CAGR/vol for Sharpe (0.0378/0.0524 = 0.72); the runner equity curve reproduces the standalone equity exactly (max abs diff 0.0 over 8,307 days, terminal $3.3993 both, MaxDD identical). SPY Buy & Hold on the same run: 10.56% / 0.58 / −55.19%.

Distinct from the Connors RSI(2) family already in the library (`strategy_rsi2.py`, sandbox Connors RSI): Triple RSI uses RSI(5) with a 3-day decline structure, not RSI(2). Distinct from the QS Facebook variant (RSI(2) < 10 + RSI(5) < 20 + RSI(14) < 30) — same family, different parameterisation, NOT built. No other library/sandbox file runs this four-condition rule (dedup verified by filename + paper-map grep, 2026-11-24).
