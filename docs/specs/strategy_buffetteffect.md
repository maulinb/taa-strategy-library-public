# Implementation Spec — The Buffett Effect (Smolinski & Saridevi 2026)

**File:** `strategy_buffetteffect.py` (class `BuffettEffect`)
**Source:** Pawel Robert Smolinski & Siddharth Saridevi, "The Buffett
Effect", working paper v. Oct 12, 2026 (arXiv:2610.17231, q-fin.ST).
Read Oct 14, 2026 via the arXiv HTML full text.
**Replication status:** labeled reconstruction (original research with
implementable rules; no author code/data). The Investor Recognition
Index is NOT recomputed (needs ProQuest news-mention counts); the
paper's published fund lists (Tables I & II) are used as of the paper
date.
**Validation:** the paper reports NO exact CAGR/Sharpe figures — only
Carhart four-factor alphas of the copy portfolios: high-recognition buys
+9.8 bps/day at 21-day hold (p<0.001), +4.4 bps/day at 63-day (p=0.003),
+1.4 bps/day at 126-day (n.s.); control buys ~0 at all horizons
(+0.3/+0.5/+0.8 bps, all n.s.); high-minus-control +10.4 bps/day at 21d,
+4.8 at 63d. Our validation is therefore internal/qualitative:
recognized-vs-control spread and the persistence profile of our own
long-only legs. Measured numbers are in the paper-map row; NO published
CAGR/Sharpe exists to replicate — stated plainly.
**Spec scope:** the three registry modes below.

## 1. Modes

| Mode | Fund groups | Holding period | Min open positions |
|---|---|---|---|
| `buffetteffect_highrec` | `["highrec"]` (paper Table I ranks 1–12) | 63 trading days | 5 |
| `buffetteffect_recognized` | `["highrec", "moderate"]` (Table I ranks 1–24) | 63 trading days | 5 |
| `buffetteffect_control` | `["control"]` (Table II matched funds) | 63 trading days | 5 |
| `buffetteffect_highrec_bil` | `["highrec"]` (paper Table I ranks 1–12) | 63 trading days | 5 |
| `buffetteffect_recognized_bil` | `["highrec", "moderate"]` (Table I ranks 1–24) | 63 trading days | 5 |
| `buffetteffect_control_bil` | `["control"]` (Table II matched funds) | 63 trading days | 5 |

All modes: `holding_days=63`, `min_open=5`, equal-weighted with weights
reset daily. The three paper modes earn 0% on idle days (the paper's
Figure IA.5 growth chart is flat there — paper-specified zero); the
three `_bil` twins (Nov 20, 2026, dual-mode precedent) earn the
3-month T-bill rate via BIL on idle days (see §5).

## 2. Universe (exact tickers and roles)

- **Equity leg:** event-driven — disclosed tickers from the 13F cache
  (`data/thirteenf_events.csv`), owned point-in-time by this strategy.
  The traded set is whatever tickers appear in the mode's groups' new-
  position events with price data.
- **Cash role (dual mode, Nov 20, 2026):** `{"cash": "BIL"}` per the
  ticker-role convention. Paper modes: idle days earn 0% (the paper's
  Figure IA.5 chart is flat on idle days — paper-specified zero, kept
  bit-identical). `_bil` twins: BIL daily returns loaded from the shared
  `taa_prices.csv` panel via `ensure_cache` (`_load_bil_returns`, raises
  loudly if missing); the uninvested remainder is an explicit cash
  position. The cash column is named **TBILL**, not BIL: the 13F universe
  is dynamic and can itself contain BIL shares (the control leg does),
  so a "BIL" cash column would overwrite that stock's weights/relatives.
  `X["TBILL"]` carries BIL's daily returns; a stock BIL column (when
  present) keeps its own 13F price relatives.
- `PIT_MANAGED_UNIVERSE = True`: the runner must not apply the common-
  valid-period filter.

## 3. Data inputs and point-in-time timing

- **Events** (self-loaded): `data/thirteenf_events.csv` — new-position
  events with `filing_date`, `group`, `ticker`. Built by
  `data/pull_13f.py` (registered in `data/ensure_cache.py`).
- **Prices** (self-loaded): `data/thirteenf_prices.parquet` — daily
  closes; deduplicated; zeros replaced by NaN then forward-filled.
- **CUSIP→ticker:** via FMP search (paper uses CRSP); CUSIPs with no
  US-listed ticker are dropped (audit trail:
  `data/cusip_ticker_map.csv`).
- **Event dating:** entry = first trading day STRICTLY after the filing
  date (`searchsorted(filing.normalize() + 1 day)`); exit = entry + 62
  trading days (inclusive HOLDING window = 63 trading days). Filing-day
  information is public on the filing date — no lookahead.
- **Recording convention (entry-timing fix, Nov 17, 2026):** the window
  is RECORDED in `B` one trading day earlier — `B[entry−1 .. exit−1]` —
  so under the runner's Convention-A earning (`B.shift(1)·(X−1)`) the
  position is held on entry..exit and earns the entry day's
  close-to-close move: the paper's headline convention. Before the fix
  the window was recorded at [entry..exit], which under the same shift
  earned entry+1..exit+1 — the paper's delayed-entry variant,
  contradicting deviation (3) below.
- New position = CUSIP absent from the immediately preceding quarter's
  holdings (with the truncated 2013 start, first-ever appearance is
  unknowable; a fund's first observed quarter yields no events).
- **Amendments:** per (fund, reportDate) the original and all 13F-HR/A
  amendments are UNIONED (amendments are often partial, e.g. Berkshire's
  confidential-treatment reveals); a CUSIP's disclosure date is the
  earliest filing that revealed it — exactly the paper's event dating.
- 13F history from 2013-01-01 (XML information-table era); pre-2013
  SGML .txt filings are not parsed. CIK roster resolved Oct 14, 2026
  against submissions-JSON filer names (`FUND_ROSTER` in
  `data/pull_13f.py`); Greenbriar (control) could not be resolved and
  is excluded — 46 of 48 paper funds covered.

## 4. Signal computation (per day T)

Calendar-time copy portfolio:
- Each (filing, ticker) event maps to a holding window [entry, exit] as
  in §3, recorded in `B` one trading day earlier:
  `B[entry−1..exit−1, ticker] = 1.0` for every open window (overlapping
  windows for the same ticker are idempotent — the cell is just 1.0).
- `n_open(T)` = number of open windows recorded on day T (= positions
  held on day T+1 under the shift).
- **Investability rule (paper):** portfolio days require ≥ 5 open
  positions. If `n_open(T) ≥ 5`: each open ticker gets `1/n_open(T)`;
  else all weights are 0.0 (idle day).
- Weights are **reset daily** (equal-weight among the currently open
  set — the paper's calendar-time convention; its buy-and-hold variant
  gives identical estimates per Internet Appendix IA.7).
- The weight matrix is trimmed to start at the first day with any
  weights (`held.idxmax()`) — no warmup fill.

## 5. Portfolio construction (per day T)

- Long-only, equal-weighted among open positions; sums to 1.0 on
  investable days, 0.0 on idle days (paper modes).
- **Idle days:** paper modes earn 0%. `_bil` twins carry an explicit
  `TBILL` column in B (`1 − stock weights`; 1.0 on idle days, 0.0 when
  invested) and in X (`1 + BIL daily return`), so B rows sum to 1.0 and
  the runner credits idle days at the 3-month T-bill rate. Idle shares
  are small: highrec 2.12%, recognized 1.34%, control 0.12% of days.
- `X` = daily price gross returns (`pct_change + 1`, NaN → 1.0).
- Convention: `B[t]` = weights decided at day t; returns are earned via
  `B.shift(1)·(X−1)` — the `equity` field returned by `run()` applies
  this same shift internally. Because windows are recorded one trading
  day early (§3), the earned holding span is entry..exit and the entry
  day's move is included.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Entry | First trading day strictly after filing (`searchsorted` + 1 day); recorded in `B` one trading day earlier so the shift earns it from the entry day |
| Exit | `min(entry + 62 trading days, last trading day)` — clipped at panel end; recorded one trading day earlier likewise |
| Open-position count | `>= 5` investable (inclusive); 4 or fewer = idle day, 0% in paper modes / BIL return in `_bil` twins |
| Duplicate windows (same ticker) | Idempotent — cell stays 1.0 |
| Ticker without price data | Event dropped (`ev[ticker].isin(prices.columns)`) |
| Filing after the last trading day | Skipped (`pos >= len(trading)`) |

## 7. Gates/filters

The 5-open-position minimum is the only gate. No hedge, no sector
filter, no single-manager cap — the portfolio inherits the disclosed
names' drawdowns; filing-season clustering gives correlated event risk.

## 8. Warmup, validity, and start of track record

- **No warmup** (`min_history_days=0`); the track record starts at the
  first recording day, one trading day before the first entry
  (2013-08-14 control / 2013-11-12 recognized / 2013-11-14 highrec
  since the Nov 17, 2026 recording fix; previously the first entry day
  itself: 2013-08-15 / 2013-11-13 / 2013-11-15).
- **Panel contract (Oct 18, 2026):** explicitly **exempt** —
  `PIT_MANAGED_UNIVERSE = True`, so `prepare_panel` returns the panel
  untrimmed by contract; the strategy additionally ignores the runner
  panel entirely and self-loads its 13F events + price panel. No
  override needed; no follow-up pending. (This is the standing
  quarantine-exempt pattern per the pre-trim analysis bucket of 50
  exempt files.)

## 9. Rebalance schedule and execution timing

- **Rebalance:** daily — the open set changes as windows enter/expire;
  weights are re-equalized every day among the open positions.
- **Signal → execution:** the event window is recorded in `B` one
  trading day before the entry day (the filing date is known before the
  entry day opens, so the decision is causal); the runner/shift
  convention (`B.shift(1)`) then earns the position starting with the
  entry day's close-to-close move — the paper's headline convention.
  (The internal `equity` field uses the identical shift.) Before
  Nov 17, 2026 the window was recorded at [entry..exit] and the first
  earned return was entry→entry+1 — the delayed-entry variant.

## 10. Worked example (`buffetteffect_highrec`)

Fund X files a 13F on Friday 2024-02-16 disclosing a new position in
ticker AAA. Entry = Monday 2024-02-19 (first trading day strictly
after); exit = entry + 62 trading days. The window is recorded in `B`
from Friday 2024-02-16 (one trading day before entry) so AAA is held —
and earns — from the entry day itself. On 2024-03-01, 8 windows are
open (≥ 5) → AAA gets 1/8 that day. On a thin day with only 3 open
windows, all weights are 0.0 and the day earns 0% in the paper mode
(BIL return in the `_bil` twin).

## 11. Reference results (for validation, not for fitting)

Nov 17, 2026 runner trial on the Nov 16 baseline vintage
(`data/final_summary_report.filtered.csv`, File =
`strategy_buffetteffect.py`), after the entry-timing fix:

- `buffetteffect_highrec`: **10.04% CAGR / 0.41 Sharpe / −58.90% MaxDD**
  (2013-11-14 → 2026-10-14). Pre-fix: 9.25% / 0.38 / −59.23%.
- `buffetteffect_recognized`: **14.90% CAGR / 0.62 Sharpe / −55.38% MaxDD**
  (2013-11-12 → 2026-10-14). Pre-fix: 14.69% / 0.62 / −55.95%.
- `buffetteffect_control`: **11.14% CAGR / 0.57 Sharpe / −37.76% MaxDD**
  (2013-08-14 → 2026-10-14). Pre-fix: 11.53% / 0.59 / −37.76%.

Dual cash (Nov 20, 2026 runner trial, Nov-20 panel, 0 omitted): the
three paper modes are BIT-IDENTICAL to the figures above. Twins —
`buffetteffect_highrec_bil` 10.06% / 0.42 / −58.90% (+0.02pp CAGR),
`buffetteffect_recognized_bil` 14.91% / 0.62 / −55.38% (+0.01pp),
`buffetteffect_control_bil` 11.14% / 0.57 / −37.76% (unchanged).
Idle shares: highrec 2.12%, recognized 1.34%, control 0.12% of days —
the twins move only modestly because the portfolios are almost always
invested (filing seasons keep ≥ 5 positions open).

The paper's validation currency is Carhart alpha (see header), not
CAGR — the highrec-vs-control spread direction is the qualitative
check. Note the control leg's higher CAGR here vs the paper's ~zero
alpha: different metric (raw return vs factor alpha) and different
window — do not compare directly.

## 12. Known deviations from the paper

1. 13F history from 2013-01-01 (XML era) vs the paper's 2000–2025
   (Thomson Reuters); pre-2013 SGML not parsed.
2. New position = absent from the immediately preceding quarter's
   holdings (truncated-start approximation of "first appearance").
3. Entry = first trading day after filing (the paper's headline
   convention), not its delayed-entry robustness variant.
4. CUSIP→ticker via FMP (paper: CRSP); unmappable CUSIPs dropped.
5. CIK roster resolved by us Oct 14, 2026; Greenbriar excluded (46/48
   funds).
6. Amendment unioning per (fund, reportDate); earliest-revealing filing
   dates the event (matches the paper).
7. **Ambiguity flagged for the reviewer — RESOLVED Nov 17, 2026:** the
   docstring's deviation (3) claims the paper's headline entry, but as
   originally coded (`B[entry..]` + `B.shift(1)` earning) the first
   earned return was entry→entry+1 — the paper's delayed-entry variant.
   The code now records each window one trading day early
   (`B[entry−1..exit−1]`), so the first earned return is the entry
   day's move and the code matches deviation (3) as written. (The
   docstring's "filing-day close move" phrasing refers to the
   after-filing entry move a same-day copier may not capture in
   practice; the earned span starts at the entry day, not the filing
   day.)

## 13. Pseudocode

```
INPUT: 13F new-position events (filing_date, group, ticker); daily price panel
trading = price panel trading days
for each (filing, ticker) in the mode's groups with price data:
    pos = searchsorted(trading, filing.normalize() + 1 day)   # strictly after
    if pos >= len(trading): skip
    entry = trading[pos]; exit = trading[min(pos+62, len-1)]
    # recorded one trading day early: held (and earning) entry..exit
    B[trading[max(pos-1,0)] .. trading[min(pos+61, len-1)], ticker] = 1.0
n_open = B.sum(axis=1)
investable = (n_open >= 5)
B = B / n_open on investable days, else 0.0        # equal-weight, reset daily
B = B trimmed to the first day with weights
X = price pct_change gross (NaN -> 1.0)
_bil twins only: B["TBILL"] = 1 - B.sum(axis=1); X["TBILL"] = 1 + BIL daily returns
    (column named TBILL because the 13F universe can contain BIL shares)
weights in B[t]; returns earned via B.shift(1) (runner convention);
    run()'s equity field applies the same shift
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Revised Nov 17, 2026
(verdict batch C1): the deviation-(3) timing ambiguity (§12.7) is
resolved — the code now records windows one trading day early so the
earned span matches the documented headline entry; §§3–6, 8–11, 13
updated accordingly. Revised Nov 20, 2026 (cash-leg dual mode): three
`_bil` twins added, paper modes bit-identical; §§1–2, 5–6, 10–11 updated.
