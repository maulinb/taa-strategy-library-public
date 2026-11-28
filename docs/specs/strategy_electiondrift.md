# Implementation Spec — Election Drift (Post-Election Multi-Asset Drift)

**File:** `strategy_electiondrift.py` (class `ElectionDrift`)
**Source:** Dujava, C. (Quantpedia, Oct 7, 2026), "Trading the Multi-Asset
Drift Around U.S. Elections"
(https://quantpedia.com/trading-the-multi-asset-drift-around-u-s-elections/;
PDF snapshot `docs/literature/web/electiondrift-quantpedia/paper-page.pdf`,
2026-10-17).
**Replication status:** RULE REPLICATION on the same event set — the post's
exact 7-leg basket and D+1 short rule are implemented; per-leg per-trade
means match the post's +0.13% tech / +1.81% EM exactly. PARTIAL VALIDATION:
rule, dates, and legs verified to the basis point, but the headline 1.86%
p.a. does not reproduce under standard annualization (the post's
annualization is unclear; see §12).
**Spec scope:** the `ElectionDrift` class and its three registry modes.

## 1. Modes

| Mode | Direction | Window | Trade |
|---|---|---|---|
| `electiondrift` | `short` | `d1` | Equal-weight SHORT of the 7-leg basket on D+1 (first trading day after the election); flat otherwise. The post's headline trade. |
| `electiondrift_d0long` | `long` | `d0` | Equal-weight LONG of the same basket on D0 (election day itself); flat otherwise. The post's documented control arm (not traded in the post). |
| `electiondrift_ief` | `ief_rotation` | `ief` | Short IEF over D−4 → D−1, long IEF over D0 → D+2 around each election; flat otherwise. |

Per-mode parameter table:

| Mode | `direction` | `window` | `tickers` (roles) |
|---|---|---|---|
| `electiondrift` | short | d1 | {tech: XLK, tech_bench: SPY, em: EEM, em_bench: SPY, re: IYR, re_bench: SPY, hy: HYG, gold: GLD, oil: USO, fx: UDN} |
| `electiondrift_d0long` | long | d0 | same 7-leg basket roles |
| `electiondrift_ief` | ief_rotation | ief | {duration: IEF} |

## 2. Universe (exact tickers and roles)

- **Spread legs** (3): `XLK−SPY` (tech), `EEM−SPY` (EM), `IYR−SPY` (RE).
  Shorting a spread leg = short the sector leg and long SPY.
- **Outright legs** (4): `HYG`, `GLD`, `USO`, `UDN`.
- **IEF mode:** `IEF` only.
- Each leg carries 1/7 of the basket notional (over the legs with data).
  Uninvested capital earns zero (the post's Sharpe footnote assumes a 0%
  risk-free rate).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/taa_prices.csv` (via `ensure_cache`), self-loaded by
  `run_daily_direct()` when no panel is passed — which is always the case
  in the runner path (`run(S)` calls `run_daily_direct()` with no
  arguments; S is ignored — see §8).
- **Trading calendar:** `tdays` = index dates where SPY is non-NaN.
- **Election calendar:** statutory U.S. federal election date = Tuesday
  after the first Monday in November, generated for even years 1998–2032
  and **asserted** against the 13 verified dates 2000-11-07, 2002-11-05,
  2004-11-02, 2006-11-07, 2008-11-04, 2010-11-02, 2012-11-06, 2014-11-04,
  2016-11-08, 2018-11-06, 2020-11-03, 2022-11-08, 2024-11-05 (rule mismatch
  raises). Election dates are known years in advance — no lookahead.
  D+1 = first trading day after election day; D0 = election day itself
  (always a Tuesday, always a trading day).
- **Leg inception cutoffs (per the post):** XLK 1998-12-16, IYR 2000-06-12,
  EEM 2003-04-07, GLD 2004-11-18, USO 2006-04-10, UDN 2007-02-20, HYG
  2007-04-04. Full 7-leg basket live from the 2008-11-04 election.

## 4. Signal computation (per election D0)

For each election date D0 present in the trading calendar:

**Basket modes (`d1` / `d0`):** `_apply_basket(B, px, d_prev, d_day, sign)`:

- Legs are PIT-filtered: a spread leg is used only if both its ETFs have
  valid prices on **both** `d_prev` and `d_day`; an outright leg only if
  valid on both days. Legs without data are skipped (2000–2006 elections
  trade partial baskets).
- `w = 1 / (# available legs)` — notional split equally over available
  legs (vs the post's full-basket table, which is 2008–2024 only).
- Spread leg: `B[a] += sign·w`, `B[b] −= sign·w` (b = SPY).
- Outright leg: `B[t] += sign·w`.
- `d1` mode: `d_day` = first trading day after D0, `d_prev` = D0,
  `sign = −1` (short the basket). The basket thus earns the close-to-close
  D0 → D+1 return.
- `d0` mode: `d_day` = D0, `d_prev` = prior trading day, `sign = +1` (long
  the basket on election day).

**IEF mode:** for X-days `D−4..D−1`: `B[IEF] = −1.0`; for X-days
`D0..D+2`: `B[IEF] = +1.0`; flat otherwise. (Requires `pos−4 ≥ 0` and
`pos+2 < len(tdays)`; edge elections are skipped.)

## 5. Portfolio construction

- B is marked on the **holding X-days** directly, then shifted back one:
  `B = B.shift(−1, fill_value=0.0)` — the decision for X-day T is encoded
  at close T−1 (Convention A, same pattern as `strategy_preholiday.py`).
  The runner's `B.shift(1)` then holds the intended X-day, capturing each
  leg's **full close-to-close return including the overnight gap**.
  Without this shift-back the runner would hold T+1 and miss the window.
- `X_d` = daily gross returns of the needed columns;
  `AlgoResult(X_d, B)`. `res.n_events` counts processed elections;
  `res.event_frac` = fraction of days with non-zero |B|.
- ~13 trading days held over 26 years (d1/d0 modes); the next event is
  2026-11-03.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Partial-coverage elections | Equal weight over legs with data (not 1/7 over all legs) |
| Election outside price history | Skipped (`D0 not in tset`, or insufficient X-days for IEF) |
| Sign of the short | `sign = −1` iff `direction == "short"` |
| Uninvested days | Exactly 0 (flat), earning zero |

## 7. Convention-A shift and partial-coverage handling

Two details a builder must reproduce exactly: (1) the weights are written
onto the X-day and then shifted **back** one day (`shift(−1)`), so the
returned B is a *decision-date* series — the runner's forward `shift(1)`
is what puts the position on the X-day; (2) pre-2008 elections use
**fewer than 7 legs** (equal-weighted over available legs), e.g. the 2000
election has no EEM/GLD/USO/UDN/HYG — a builder using a fixed 1/7 split
will mismatch the early events.

## 8. Warmup, validity, and start of track record

- **Warmup:** none — the strategy is event-driven; the calendar is
  statutory.
- **Track record:** d1: 2000-11-07 → latest; d0long: 2000-11-06 → latest;
  ief: 1998-10-27 → latest (first encoded decision dates after the
  shift-back).
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — **self-managed
  (self-loading) panel.** `run(S)` ignores the runner's panel and
  self-loads the full `data/taa_prices.csv`; the runner's pre-trim cannot
  affect the results (and must not be assumed to bound the sample — the
  strategy needs history back to 1998, before several legs existed).
  **Code follow-up pending:** the class declares neither
  `SELF_LOADING`/`PIT_MANAGED_UNIVERSE` nor a `prepare_panel` override
  (none of the batch defines one), so the self-loading contract is
  implicit. The intended declaration: `prepare_panel` returns the panel
  untouched / documents that the runner panel is unused. Behavior is
  correct today; the contract needs to be made explicit.

## 9. Rebalance schedule and execution timing

- **Frequency:** event-driven — ~1 event every two years. Positions are
  held for exactly the window's X-days (1 day for d1/d0; 7 X-days for
  ief), flat otherwise.
- **Execution:** decision encoded at the prior close; the runner holds the
  X-day and earns close-to-close (overnight gap included) — matching the
  post's close-to-close trade.

## 10. Worked example

Election D0 = 2024-11-05 (Tuesday). `electiondrift`: d1 = 2024-11-06
(Wednesday). All 7 legs have data → w = 1/7 each. B is marked on 2024-11-06:
XLK −1/7, EEM −1/7, IYR −1/7, SPY +3/7 (three spread shorts), HYG/GLD/USO/UDN
−1/7 each; then shifted back to 2024-11-05. The runner holds it on
2024-11-06, earning each leg's 11-05-close → 11-06-close return with the
short sign. `electiondrift_ief`: B[IEF] = −1 on 2024-10-30..11-01
(shifted-back encodings on 10-29..10-31), +1 on 11-05..11-07 (encodings
11-04..11-06).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `electiondrift`: **0.31% CAGR / 0.35 Sharpe / −0.59% MaxDD**
  (2000-11-07 → 2026-10-17).
- `electiondrift_d0long`: **0.14% CAGR / 0.17 Sharpe / −1.88% MaxDD**
  (2000-11-06 → 2026-10-17).
- `electiondrift_ief`: **0.39% CAGR / 0.33 Sharpe / −3.29% MaxDD**
  (1998-10-27 → 2026-10-17).

Post's published (2008–2024): D+1 short 1.86% p.a. / Sharpe 0.31 /
MaxDD −4.16%; D0 long 1.03% / 0.19 / −5.83%; IEF rotation 0.43% / 0.48 /
−2.87%. Ours on the same window: D+1 short 0.47% / Sharpe(QP) 0.37 /
−0.59%; D0 long 0.08% / −0.31 / −0.49%; IEF 0.32% / 0.34 / −3.29% —
rule/dates/legs exact, headline figures not reproduced (§12).

## 12. Known deviations from the paper / write-up

1. **Convention-A entry:** the post trades close-to-close (enter D0 close,
   exit D+1 close); the library encodes the decision at the prior close so
   the runner's `B.shift(1)` captures each leg's full close-to-close
   return, overnight gap included. Economically identical.
2. **Partial-coverage elections** (2000–2006) are traded with equal weight
   over available legs; the post's full-basket table is 2008–2024 only.
3. **Uninvested capital earns zero** (post's Sharpe footnote assumes 0%
   risk-free).
4. **Headline non-replication:** per-leg per-trade means match exactly
   (+0.13% tech … +1.81% EM), but the post's 1.86% p.a. does not reproduce
   under standard annualization and its −4.16% MaxDD reproduces exactly
   only at 7× per-leg notional (which overshoots CAGR/vol at 3.11%/6.99%).
   The build keeps the standard equal-weight 1/7 reading. The post's
   annualization is unclear.

## 13. Pseudocode

```
INPUT: full price CSV (self-loaded); statutory election calendar
tdays = dates with valid SPY
B = zeros(index=prices, columns=needed tickers);  X = pct_change()+1
for each election D0 in tdays:
    if window == d1:
        d1 = next trading day after D0
        apply_basket(B, px, D0, d1, sign = −1 if short else +1);  n_events++
    elif window == d0:
        apply_basket(B, px, prev trading day, D0, sign=+1);  n_events++
    elif window == ief:
        B[D−4..D−1, IEF] = −1;  B[D0..D+2, IEF] = +1;  n_events++
apply_basket(B, px, d_prev, d_day, sign):
    legs = spread legs valid on both days + outright legs valid on both days
    w = 1/len(legs)
    spread: B[d_day,a] += sign·w; B[d_day,b] −= sign·w   (b = SPY)
    outright: B[d_day,t] += sign·w
B = B.shift(−1, fill_value=0)     # decision-date encoding (Convention A)
return AlgoResult(X, B)           # runner shift(1) puts the position on X-day
```
