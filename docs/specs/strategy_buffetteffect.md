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

All modes: `holding_days=63`, `min_open=5`, equal-weighted with weights
reset daily, cash ticker role `BIL` (declared, never loaded — §5).

## 2. Universe (exact tickers and roles)

- **Equity leg:** event-driven — disclosed tickers from the 13F cache
  (`data/thirteenf_events.csv`), owned point-in-time by this strategy.
  The traded set is whatever tickers appear in the mode's groups' new-
  position events with price data.
- **Cash role:** `{"cash": "BIL"}` — declared per the ticker-role
  convention but **no BIL price data is ever loaded**; idle days earn
  0% (see §5).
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
  trading days (inclusive window = 63 trading days). Filing-day
  information is public on the filing date — no lookahead.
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
- Each (filing, ticker) event maps to a window [entry, exit] as in §3.
- `B[entry..exit, ticker] = 1.0` for every open window (overlapping
  windows for the same ticker are idempotent — the cell is just 1.0).
- `n_open(T)` = number of open windows on day T.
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
  investable days, 0.0 on idle days.
- **Idle days earn 0%** — no BIL prices are loaded despite the declared
  cash role (the docstring flags this explicitly).
- `X` = daily price gross returns (`pct_change + 1`, NaN → 1.0).
- Convention: `B[t]` = weights for day t; returns are earned via
  `B.shift(1)·(X−1)` — the `equity` field returned by `run()` applies
  this same shift internally. (See the §6 ambiguity note on the
  docstring's deviation-(3) wording.)

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Entry | First trading day strictly after filing (`searchsorted` + 1 day) |
| Exit | `min(entry + 62 trading days, last trading day)` — clipped at panel end |
| Open-position count | `>= 5` investable (inclusive); 4 or fewer = idle day, 0% |
| Duplicate windows (same ticker) | Idempotent — cell stays 1.0 |
| Ticker without price data | Event dropped (`ev[ticker].isin(prices.columns)`) |
| Filing after the last trading day | Skipped (`pos >= len(trading)`) |

## 7. Gates/filters

The 5-open-position minimum is the only gate. No hedge, no sector
filter, no single-manager cap — the portfolio inherits the disclosed
names' drawdowns; filing-season clustering gives correlated event risk.

## 8. Warmup, validity, and start of track record

- **No warmup** (`min_history_days=0`); the track record starts at the
  first day with an open position (2013-08-15 control / 2013-11-13
  recognized / 2013-11-15 highrec in the reference run).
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
- **Signal → execution:** the event window's entry day carries the
  weight in `B`; the runner/shift convention (`B.shift(1)`) applies the
  one-day execution lag, so the first earned return is the entry→entry+1
  close-to-close move. (The internal `equity` field uses the identical
  shift.)

## 10. Worked example (`buffetteffect_highrec`)

Fund X files a 13F on Friday 2024-02-16 disclosing a new position in
ticker AAA. Entry = Monday 2024-02-19 (first trading day strictly
after); exit = entry + 62 trading days. On 2024-03-01, 8 windows are
open (≥ 5) → AAA gets 1/8 that day. On a thin day with only 3 open
windows, all weights are 0.0 and the day earns 0%.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_buffetteffect.py`):

- `buffetteffect_highrec`: **9.25% CAGR / 0.38 Sharpe / −59.23% MaxDD**
  (2013-11-15 → 2026-10-14).
- `buffetteffect_recognized`: **14.69% CAGR / 0.62 Sharpe / −55.94% MaxDD**
  (2013-11-13 → 2026-10-14).
- `buffetteffect_control`: **11.53% CAGR / 0.59 Sharpe / −37.76% MaxDD**
  (2013-08-15 → 2026-10-14).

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
7. **Ambiguity flagged for the reviewer:** the docstring's deviation (3)
   says headline entry "credits the filing-day close move a real copier
   may not get", but as coded (`B[entry..]` + `B.shift(1)` earning) the
   first earned return is entry→entry+1 — the filing-date close move is
   NOT captured. The code is unambiguous; the docstring wording may
   describe the paper's convention rather than ours. Marked "needs
   review" in the code docstring's deviation list.

## 13. Pseudocode

```
INPUT: 13F new-position events (filing_date, group, ticker); daily price panel
trading = price panel trading days
for each (filing, ticker) in the mode's groups with price data:
    pos = searchsorted(trading, filing.normalize() + 1 day)   # strictly after
    if pos >= len(trading): skip
    entry = trading[pos]; exit = trading[min(pos+62, len-1)]
    B[entry..exit, ticker] = 1.0
n_open = B.sum(axis=1)
investable = (n_open >= 5)
B = B / n_open on investable days, else 0.0        # equal-weight, reset daily
B = B trimmed to the first day with weights
X = price pct_change gross (NaN -> 1.0)
weights in B[t]; returns earned via B.shift(1) (runner convention);
    run()'s equity field applies the same shift
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
the deviation-(3) docstring wording vs coded timing (§12.7) — code is
spec'd exactly as written; the docstring sentence is marked "needs
review".
