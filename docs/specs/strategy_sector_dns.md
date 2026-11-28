# Implementation Spec — DNS Research Sector Rotation and Momentum Trading

**File:** `strategy_sector_dns.py` (class `DNSSectorRotation`)
**Source:** DNS Research, "Sector Rotation and Momentum Trading:
Capturing Leading Industries" (Sep 2026).
URL: https://digitalninjasystems.wpcomstaging.com/2026/09/13/sector-rotation-and-momentum-trading-capturing-leading-industries/
**Replication status:** specified core; **macro overlay rules not
specified → core only** (labeled omission — we do NOT invent macro
rules). Forensic replication (Oct 2026): spec verified line-by-line
against the Sep 2026 article; six implementation readings tested —
this file's reading (absolute composite + golden-cross MA filter)
performs best and still trails SPY.
**Spec scope:** the `DNSSectorRotation` class and its 2 registry modes
(`MODE_REGISTRY` — note: this file names it `MODE_REGISTRY`).

## 1. Modes

| Mode | `top_n` | Rule |
|---|---|---|
| `dns_top3` | 3 | Hold top 3 by composite score behind the MA overlay |
| `dns_top4` | 4 | Hold top 4 by composite score behind the MA overlay |

Per-mode parameters (module constants, shared):

| Parameter | Value | Meaning |
|---|---|---|
| `SCORE_W` | {1: 0.20, 3: 0.40, 6: 0.30, 12: 0.10} | composite weights on 1/3/6/12-mo month-end total returns |
| `SMA_FAST` / `SMA_SLOW` | 50 / 200 | MA overlay windows (trading days) |
| `ELIG_DAYS` | 200 | minimum trading-day history for eligibility |
| `COST_BPS` | 0.0002 | 2bps on one-way turnover |

## 2. Universe (exact tickers and roles)

- **11 XL* sector ETFs** (fixed list `SECTORS_11`, stored in
  `config["sectors"]` — not in the ticker-role dict): XLB, XLC, XLE,
  XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE.
- Registry ticker roles (`config["tickers"]`):

| Role | Ticker | Meaning |
|---|---|---|
| `cash` | BIL | MA-overlay failures park here |

> **Flag:** the 11 sector tickers are NOT ticker roles — they live in
> `config["sectors"]` as a hardcoded list. Only `cash` is a role.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes for the 11 XL* ETFs from
  `data/sector_etf_prices_11.parquet` (`read_panel_parquet`).
- **Cash/benchmark:** BIL/SPY daily closes. `main()` loads them via
  yfinance and joins to the sector panel. **`run_daily_direct`
  does NOT self-load them** — it indexes `prices_daily[cols]`
  directly and raises `KeyError` if BIL is missing. The runner must
  supply all 12 columns (`DATA_SOURCES["yahoo"]` lists them).
- **Signal calendar:** month-end signals on actual last trading days
  (`month_end(px, "last")`); daily MA booleans are sampled at
  month-ends via forward-fill.

## 4. Signal computation (per month-end me)

**Step 1 — composite RS score** (on month-end closes, PIT-safe):

`score_s(me) = 0.40·R3 + 0.30·R6 + 0.20·R1 + 0.10·R12`

where `Rk = px_m(s,me)/px_m(s,me−k mo) − 1` are month-end total
returns **ending AT the signal month-end** (no skip-month; the source
does not mention skipping). The score frame is masked to valid closes
(`score.where(px_m[sec].notna())`).

**Step 2 — 50/200d MA overlay** (documented interpretation of the
source's "50/200-day MA overlay" — read as an absolute trend filter):

a sector is eligible iff `close > 200d SMA AND 50d SMA > 200d SMA`
(golden-cross alignment), both on trailing daily data only
(`min_periods` = window), sampled at me via ffill; PLUS ≥ 200 trading
days of price history.

**Step 3 — selection:** rank eligible sectors by score descending;
take the top `top_n`. Each held sector gets `1/top_n`. **Failed
overlay slots park in cash:** `w_cash = (top_n − len(held))/top_n`;
if NO sector passes the overlay → **100% BIL**. (Note: held sectors
are always `1/top_n` each — not re-scaled to the number actually
held.)

A month-end is skipped (NaN row → previous weights held via ffill) if
fewer than `top_n` sectors have scores or BIL has no price that month.

## 5. Portfolio construction

Monthly target frame `Bm` (month-end rows, 12 columns = 11 sectors +
BIL). `run_daily_direct` forward-fills to daily (`B_d`); the file's
own `port_rets_` uses `B_exec = B_d.shift(1)` (Convention A); the
runner applies its own shift. Long-only; rows sum to 1.0. No
strip-until-valid: the 200d eligibility filter is the warmup
mechanism — sectors join as history builds.

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| Score ties | `sort_values(ascending=False)` — pandas default; no explicit tie-break |
| Overlay exactly at the lines | Strict `>`/`<` semantics via boolean masks (`px > sma200`, `sma50 > sma200`) |
| Fewer than `top_n` scored sectors | Month skipped (NaN row; ffill holds prior) |
| All sectors fail overlay | 100% BIL |

## 7. Costs

2bps on one-way turnover:
`turnover = B_exec.diff().abs().sum(axis=1)/2`;
`port = (B_exec·(X_d−1)).sum() − turnover·COST_BPS`.

## 8. Warmup, validity, and start of track record

- Binding: 200 trading days (SMA200/eligibility) + 12 calendar months
  (R12 in the composite) → first live signals need ~1 year of sector
  history; the docstring's window is 2008–2026 (BIL inception
  constrains the start; forensic work used FRED DTB3 pre-2007 and a
  French 48→11 GICS proxy for 1990–98 in a separate extension).
- **Panel contract:** no `prepare_panel` override. The strategy does
  **not** self-load inside `run_daily_direct` — it consumes the
  supplied `prices_daily` (12 columns required, incl. BIL); `main()`
  self-loads the sector parquet + yfinance BIL/SPY and joins them.
  In production the runner supplies the full panel.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end close; the full book
  (top-N + cash residual) is rebuilt every month.
- **Signal → execution:** Convention A — `B_d[t]` decided at close t,
  positions from the **next trading day** (`B_d.shift(1)` in the
  file's own path; runner shifts `res.B`).

## 10. Worked example

`dns_top4`, month-end me. Composite scores: XLK +9.2%, XLE +7.1%,
XLI +5.4%, XLF +4.8%, XLV +3.9%, … Overlay: XLI fails (close <
200d SMA). Eligible ranked: XLK, XLE, XLF, XLV → hold 4 at 25% each,
BIL 0%.

Same month, `dns_top3`: hold XLK, XLE, XLF at 1/3 each; XLV's slot
fails → BIL 1/3.

Crash month: all 11 sectors below their 200d SMAs → **100% BIL**.

## 11. Reference results (for validation, not for fitting)

**No full-window headline CAGR/Sharpe/MaxDD is recorded in the
docstring — re-run before quoting.** The docstring says "our CAGR vs
SPY over the same window recorded below honestly" and "Validated:
ours printed below (full window 2008-2026)" but **no headline
figures appear** — flagged in §14. What IS recorded (relative
figures):

- Forensic replication (Oct 2026): this file's reading **trails SPY
  −0.82%/yr** (`dns_top4`, 2007–2026).
- 1990–2023 extension (French 48→11 GICS monthly proxy 1990–98, FRED
  DTB3 T-bill cash pre-2007, validated vs BIL at corr 0.95): top4
  **−1.91%/yr vs SPX**; 1990–2007 subperiod **−4.95%/yr** (dot-com:
  held tech through the crash on the slow MA overlay).
- The paper's +3–5%/yr-over-S&P-500 headline (1990–2023) does not
  replicate in any tested reading (six readings tested).

## 12. Known deviations / labeled omissions

1. **Macro overlay (yield curve, PMI, credit) OMITTED by design** —
   the survey gives no tradable rules; we do not invent macro rules.
2. "50/200-day MA overlay" read as an absolute trend filter
   (close > 200d SMA AND 50d SMA > 200d SMA) — documented
   interpretation; the filter-vs-multiplier reading was tested and
   this one kept.
3. "Hold top 3-4" → two modes (`dns_top3`, `dns_top4`).
4. Composite on month-end total returns ending AT the signal
   month-end (no skip-month; source silent).
5. 2bps costs; cash = BIL.

## 13. Pseudocode

```
INPUT: daily closes P for 11 XL* + BIL
px_m = month-end closes (last trading day)
score = 0.40*(px_m/px_m.shift(3)-1) + 0.30*(px_m/px_m.shift(6)-1)
      + 0.20*(px_m/px_m.shift(1)-1) + 0.10*(px_m/px_m.shift(12)-1)
      masked to valid closes
sma50 = P[sec].rolling(50).mean();  sma200 = P[sec].rolling(200).mean()
overlay_d = (P[sec] > sma200) & (sma50 > sma200)
elig_d    = count(notna, 200d) >= 200
for each month-end me:
    sc = score(me).dropna();  if len(sc) < top_n: continue
    if BIL NaN at me: continue
    ok = [s : elig(me,s) and overlay(me,s)]
    top = top top_n of sc among ok, by score desc
    row[s] = 1/top_n for s in top
    row[BIL] = (top_n - len(top))/top_n if top else 1.0
    Bm[me] = row
B_d = Bm forward-filled to daily
# Convention A: positions from next trading day via B.shift(1)
port = (B_d.shift(1) * (X_d - 1)).sum() - turnover*0.0002
```

## 14. Notes / honest ambiguity flags

1. **Missing headline figures:** despite "recorded below honestly"
   and "Validated: ours printed below", the docstring contains no
   full-window CAGR/Sharpe/MaxDD for either mode. **Not recorded —
   re-run before quoting.**
2. **Sector tickers are not roles** (§2) — hardcoded in
   `config["sectors"]`.
3. **`run_daily_direct` requires BIL in the input panel**
   (`prices_daily[cols]` raises `KeyError` otherwise); only `main()`
   self-loads it via yfinance. The runner must supply all 12 columns.
4. The score's 12-month leg means a sector needs ~12 months of history
   to be scored at all (NaN → unpickable), on top of the 200d
   eligibility — the binding warmup for young sectors (XLC 2018,
   XLRE 2015) is the 12-month score leg.
