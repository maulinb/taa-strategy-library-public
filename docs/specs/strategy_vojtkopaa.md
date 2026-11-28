# Algorithm Strat: Vojtko & Javorska Pragmatic Asset Allocation (vojtkopaa)

## Source

- Vojtko & Javorska, *Pragmatic Asset Allocation Model for Semi-Active
  Investors*, SSRN 4715415 (posted Feb 18, 2024). Full PDF:
  `docs/literature/ssrn-4715415.pdf` (read in full Nov 8, 2026).
  Authors' backtest Dec 1927–Aug 2023: **10.73%/yr, Sharpe 0.93,
  MaxDD −23.98%** (return/Sharpe from the abstract; MaxDD from the
  Quantpedia article on the paper).
- Secondary sources used before the full PDF was available:
  AllocateSmartly's replication writeup
  (`allocatesmartly.com/pragmatic-asset-allocation-from-vojtko-and-javorska-of-quantpedia/`)
  and the Quantpedia article. The Quantpedia article corrected an
  earlier staggered-monthly misreading of the tranche calendar.
- Replication status: **PARTIAL — labeled reconstruction
  (modern-window, ETF proxies)**. The paper's window
  (Dec 1927–Aug 2023) is unreachable with ETF proxies (ACWI starts
  2008), so our numbers are a modern-window reconstruction, NOT a
  replication of the paper window. The windows do not overlap; the
  comparison is directionally consistent only (see Measured results).
- **CANONICAL STATUS: mode `vojtkopaa` in `strategy_vojtkopaa.py` is
  the CANONICAL Pragmatic AA implementation** — the most
  paper-faithful: four 25% tranches, one re-set per quarter, signals
  Dec 31/Mar 31/Jun 30/Sep 30, invest one month later, 12-month
  minimum hold, six steps verified against the full paper
  (Nov 8, 2026). Two earlier implementations of the same paper are
  modes of this same file (duplicate rule, §4.1), not separate
  strategies: `PragmaticAA` modes `pragmatic_aa_original`,
  `pragmatic_aa_amended`, `pragmatic_yc12m` (formerly
  `strategy_pragmaticaa.py`; invests about one month early and
  splits the hedge sleeve differently) and
  `PragmaticAssetAllocation` modes `paa_mom_only`, `paa_mom_trend`,
  `paa_full` (formerly `strategy_pragmatic_aa.py`; step ablation,
  BIL cash sleeve since the Nov 2026 cash-leg fix, curve from
  `treasury_inputs.csv`). Their
  engines are unchanged. Builder notes for those modes are appended
  below.
- This is NOT Keller & Keuning's PAA. Keller & Keuning's Protective
  Asset Allocation (library root `strategy_paa2.py`) is a different
  strategy: a single monthly portfolio ranked on 12-month momentum
  with a crash-protection cash rule. Vojtko & Javorska's Pragmatic
  Asset Allocation (PAA in their paper's own naming, hence the
  confusion) is the four-tranche, quarterly-staggered,
  yield-curve-gated model built here.

## Universe and data

- Price source: `data/taa_prices.csv`, Yahoo adjusted closes
  (total return). Canonical mode and the `PragmaticAA` modes read
  `data/fred_cache.csv` columns `TB3MS` and `GS10` (monthly values;
  the authors used FRED monthly averages, and using the cache's
  monthly values is paper-faithful). The `paa_*` modes read the
  month-end curve from `data/treasury_inputs.csv` column `spread`
  instead.
- `DATA_SOURCES` declares yahoo `[ACWI, BIL, EEM, GLD, IEF, QQQ,
  SPY]`, fred `[GS10, TB3MS]`, csv `[fred_cache.csv,
  taa_prices.csv, treasury_inputs.csv]`. SPY is declared because
  the standalone validation benchmarks against it; SPY is never a
  holding.
- Candidates, by role (per-algorithm ticker roles, from the mode
  registry — logic never uses ticker literals):

  | Role | Ticker | Sleeve | Paper asset |
  | --- | --- | --- | --- |
  | risk_global | ACWI | Risk | MSCI ACWI |
  | risk_nasdaq | QQQ | Risk | Nasdaq |
  | risk_em | EEM | Risk | MSCI EM |
  | def_treasury | IEF | Defensive / hedging | US 10Y |
  | def_gold | GLD | Defensive / hedging | Gold |
  | def_bills | BIL | Defensive / hedging (cash) | Cash |

- The paper's universe is factor/index data back to 1927
  (Nasdaq, MSCI ACWI, MSCI EM; US 10Y, Gold, Cash). The
  implementation substitutes the ETF proxies above; no other
  substitution is made.
- First tradeable signal is forced by ACWI history: ACWI starts
  2008-03-28 in the panel, so the first signal month with a full
  12 months of history is 2009-03 and the first trading month is
  2009-04 (first trading month-end 2009-04-30). No weights are
  emitted before full 12-month history exists for the traded
  assets (no zero-filling through warmup).
- Data vintage at promotion (Nov 8, 2026): `taa_prices.csv` runs
  to 2026-11-08 (weekend/stub rows dropped before use; last
  trading day with data is 2026-11-06). ACWI's last close in this
  vintage is 2026-10-30 while the other ETFs run to 2026-11-06;
  the code's `pct_change(...).fillna(1.0)` treats the missing ACWI
  closes as zero return for those days (4 trading days at 12.5%
  weight — immaterial, but a data-vintage artifact, not a rule).
  `fred_cache.csv` runs to 2026-10-01, whose TB3MS/GS10 row is
  NaN (Oct 2026 FRED values not yet published); a signal month
  with missing FRED values is a hold (state unchanged, no gate
  recorded).

## Signal computation — the six steps, in exact order

The paper builds the strategy in six progressive steps; the code
implements the final composed model (all six steps at once).
All signals are computed on **month-end closes** (last trading
day of the month, never calendar month-end) as of the **signal
month** `S`, which is always the month before the trading month.

Definitions (per candidate, at signal month `S`):

- 12-month momentum: `mom = P[S] / P[S-12] - 1`, where `P` is the
  month-end close (paper: "monthly performance / monthly
  performance before 12 months − 1").
- 12-month moving average: `ma = mean of the 12 month-end closes
  ending at S` (inclusive). A candidate is in an **uptrend** iff
  `P[S] > ma[S]`; otherwise it is in a downtrend.
- Yield-curve gate: `risk_gate = (GS10[S] > TB3MS[S])`, using the
  FRED monthly values for the signal month. Risk iff the curve is
  NOT inverted (10Y above 3M); defensive iff inverted
  (3M above 10Y).

Step 1 — Momentum: rank the three risk assets (ACWI, QQQ, EEM)
by 12-month momentum, descending. Take the top two. (Step 1
alone is always invested; it is the return engine.)

Step 2 — Trend: a top-two pick is bought ONLY if it is in an
uptrend (`P[S] > ma[S]`). A top-two pick in a downtrend is
omitted for the next 12 months. The third-ranked asset is NEVER
promoted into a vacated slot: selection is top-2-by-momentum
first, MA test second, exactly as the paper describes ("we
select two of the three assets based on their performance...
but only if they are not in a downtrend. If one asset (out of
the 2 we picked) is in a downtrend, then it is omitted").

Step 3 — Cash: in the paper's progression, an omitted risk slot
becomes cash (one downtrend pick → 12.5% cash; all three in
downtrend → 25% cash). In the final six-step model this cash
role is replaced by the hedging portfolio (Step 5, below); the
code implements the final model, so a risk shortfall flows to
defensive selection, and only a defensive shortfall is left
uninvested (zero weight).

Step 4 — Yield Curve: if the curve is inverted at the signal
month (`TB3MS > GS10`), stop investing in the risk universe for
this tranche: skip risk selection entirely and send the whole
tranche to defensive selection (Step 5). The paper's wording is
"stay only in Cash" when the 3-month yield exceeds the 10-year
yield; Step 5 replaces that cash with the hedging portfolio.
(Macro factors beyond the curve were explored by the authors
and rejected as adding almost nothing under quarterly
tranching; none are used.)

Step 5 — Hedging Portfolio: duplicate Steps 1–2 on the
defensive sleeve (IEF, GLD, BIL): rank by 12-month momentum,
take the top two, each gated by its own 12-month MA. The
hedging portfolio receives whatever tranche weight remains
after risk selection (the full 25% tranche if the gate is
defensive, the remainder if the gate is risk). Each qualifying
defensive asset gets **half of the remaining tranche** — e.g.
if risk took one 12.5% slot, the remaining 12.5% splits as
6.25% + 6.25% between two qualifying defensive assets. A
defensive slot with no qualifier is left uninvested (zero
weight); it is NOT reallocated. Cash in the hedging portfolio
is **held as BIL** (T-Bill ETF, earning T-bill returns): the
paper's cash is a performance-ranked asset in its factor
database, so a selected BIL share is a real holding, not zero
cash. (This is the Nov 8, 2026 full-PDF correction; an earlier
draft followed AllocateSmartly and placed BIL-destined funds in
zero-return cash, understating CAGR by ~0.45pp on the modern
window. See "Documented corrections" below.)

Step 6 — Stop Loss (the authors' term, not a conventional price
stop): at each trading month, for each NON-trading tranche,
using the previous-month-end signals, check each holding except
BIL: if it closed **below** its 12-month MA **and** it has been
held continuously for **more than 12 months**, move that
portion to BIL until the tranche trades again. The check is done
only on the quarterly signal dates (Dec 31, Mar 31, Jun 30,
Sep 30 in signal terms) and the sale happens at the next
tranche rebalancing day — the code implements this as: signals
from month `S`, ejection recorded in the trading month's
weights. Entry month per tranche-asset is tracked: an asset
re-selected at its tranche's annual trade keeps its original
entry month (continuous holding); an asset dropped (by
selection or by stop-loss) clears its entry. A holding can
exceed 12 months only by being re-selected at its tranche's
annual trade — which is exactly when the stop-loss can then act
on it at later quarterly checks. BIL itself is never
stop-lossed (cash is the parking asset). The ">12 months" test
is strict: `(current_period - entry_period).n > 12`, so a
holding exactly 12 months old is NOT ejected.

Signal-month failure modes (all are holds, never guesses): if
the signal month lacks full 12-month momentum/MA history for
any universe asset, or FRED has no TB3MS/GS10 values for the
signal month, the whole month is skipped — state (holdings,
entries, rotation) is unchanged, no gate is recorded, no trade
and no stop-loss occur.

## Portfolio construction

- The portfolio is the sum of the four tranche targets. Each
  tranche is 25% of total portfolio; each selected asset inside a
  tranche is 12.5% of total portfolio (risk picks) or half of the
  tranche remainder (defensive picks, see Step 5).
- A tranche's target weights persist unchanged between its annual
  trades (monthly rebalance to target percentages is automatic:
  weights = sum of tranche targets each month). Only two things
  change a non-trading tranche between its trades: the quarterly
  stop-loss (Step 6).
- Total weights never exceed 1.0 (the code raises `RuntimeError`
  on violation). The only uninvested weight is the remainder of a
  tranche whose defensive selection has fewer than two qualifying
  candidates. Selected cash is held as BIL, not zero cash.
- Worked example (last month-end in the promotion run,
  2026-11-06): tranche 1 = EEM 12.5% + GLD 6.2% + BIL 6.2%
  (one risk qualifier, remainder split across two defensive
  qualifiers); tranches 2–4 = EEM 12.5% + QQQ 12.5% each, except
  tranche 4 = EEM 12.5% + ACWI 12.5%. Total: ACWI 12.5%,
  QQQ 25.0%, EEM 50.0%, GLD 6.2%, BIL 6.2%.
- Costs: 0 bps in the validation run (AllocateSmartly's
  replication is net of unspecified transaction costs).
  Turnover is computed (`B_s.diff().abs().sum(axis=1) / 2`) but
  multiplied by 0 bps, so it carries no cost drag.
- No leverage, no shorting, no weights before 12 months of
  history.

## Tranche calendar and the one-month implementation lag

This timing is the key difference from the other root
implementation (`strategy_pragmaticaa.py`, which invests ~1
month early — see below). Implement exactly as follows:

| Tranche | Signal date (S) | Invest / decision date (D) | Held until |
| --- | --- | --- | --- |
| 1 (rotation 3) | Dec 31 | Jan 31 | Jan 31 next year |
| 2 (rotation 0) | Mar 31 | Apr 30 | Apr 30 next year |
| 3 (rotation 1) | Jun 30 | Jul 31 | Jul 31 next year |
| 4 (rotation 2) | Sep 30 | Oct 31 | Oct 31 next year |

- Exactly one tranche trades per quarter, at the Jan/Apr/Jul/Oct
  month-ends. The rotation counter starts at 0; the first trading
  month (Apr 2009) trades tranche rotation 0 (signal Mar 31),
  then 1 (Jul, signal Jun 30), 2 (Oct, signal Sep 30), 3 (Jan,
  signal Dec 31), then 0 again. Each tranche therefore trades
  once per year and holds ~12 months (the paper's "4x tranche,
  12-month holding period, quarterly rebalancing").
- The 1-month lag: a tranche trading at the close on the last
  trading day of month `M` uses signals computed as of the close
  of the previous month (`M-1`). In code: for trading month-end
  `d = months[i]`, the signal rows are `months[i-1]`. The same
  previous-month-end signals drive that month's stop-loss checks
  for the non-trading tranches.
- The paper's reason for the lag: realism for semi-active
  investors — one month to perform the portfolio adjustments —
  at a small cost ("the model gives slightly better results when
  tranches are rebalanced right after the signal is generated").
- All dates are last TRADING days (`groupby(period("M")).tail(1)`
  on the cleaned daily panel), never calendar month-ends.

## Rebalance schedule and execution timing

- Trading months: Jan/Apr/Jul/Oct month-ends only. Signals on
  the previous month-end. Positions held until the tranche's next
  annual trade (or a stop-loss ejection).
- Convention A: `B` holds the weights DECIDED at each month-end
  close, unshifted. The single execution lag is applied once in
  returns: positions decided at month-end close earn returns from
  the next trading day (`B_d.shift(1)` in `run_daily_direct`,
  used only for the internal return computation). `AlgoResult`
  receives the unshifted `B_d`; the runner applies its own single
  shift. No double-shifting anywhere.
- Consequence for the lag: signal Dec 31 → decision recorded at
  the Jan 31 close → positions effective the next trading day
  (Feb 1). The paper's "invest at 31.1" is the decision at the
  Jan 31 close; the one trading day to Feb 1 is the standard
  next-day execution, identical to the rest of the library.
- All-NaN panel rows (US market holidays when the market was
  fully closed, plus stub weekend/future rows) are dropped before
  return math; only trading days (`dayofweek < 5`) enter the
  month-end selection.

## Panel contract

- The strategy is self-loading: when called with
  `prices_daily=None`, `run_daily_direct` reads
  `data/taa_prices.csv` itself via `_load_prices` (a panel passed
  in is used as-is) and reads `data/fred_cache.csv` via
  `_load_fred` in both paths.
- **Compute-then-trim ordering (verified against the code):**
  `_compute_monthly_weights` computes 12-month momentum and the
  12-month MA on the FULL daily panel first, then trims `B` to
  its first active (non-zero) row; `run_daily_direct` trims the
  daily panel to the first active `B` date only AFTER the monthly
  weights are computed. The runner (or any caller) must NOT
  pre-trim the panel to the first signal month or to a common
  valid period before the strategy computes its signals: the
  12-month momentum/MA need the pre-trim history (ACWI from
  2008-03 for a first signal in 2009-03). This is the same class
  of ordering subtlety as the PAA precedent in AGENT_PROCEDURES
  §4.4 — a spec that trimmed first would shift the track
  record's start.
- The self-load path additionally filters to trading days and
  drops all-NaN rows BEFORE extracting month-ends; a panel
  passed in by the runner is used as-is (the runner's panel is
  already trading days).
- **PANEL_UNIVERSE (Nov 24, 2026):** every mode in this file sets
  `self.PANEL_UNIVERSE` to its own universe, so the runner trims
  the panel to the mode's tickers only. Without this the runner's
  per-run ticker discovery merges every mode's tickers in the
  file, and the `_ext` modes were silently truncated to the
  original 2009/2010 windows in the FILE_FILTER trial (ext starts
  came back 2009-04-30 / 2010-01-01). Same opt-in as gem4/defrot;
  original modes unaffected (their universes already bind on
  ACWI/BIL).
- Result contract (verified): `run_daily_direct` returns an
  `AlgoResult` with `.B` (decision-date-aligned, unshifted) and
  `.X` (price relatives) over the six universe columns; returns
  rebuilt from `.B.shift(1) * (.X - 1)` reproduce the mode's own
  `port_rets_` exactly (max abs diff 0.0 in the promotion check),
  and `.equity` matches the rebuilt curve.

## Per-mode parameter table

| Mode | Risk sleeve | Defensive sleeve | Gate | Momentum / MA | Tranche | Lag | Stop-loss | Costs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `vojtkopaa` | Top-2 of ACWI/QQQ/EEM by 12m change, each > 12m MA, 12.5% of portfolio each | Top-2 of IEF/GLD/BIL by 12m change, each > 12m MA, half of tranche remainder each; BIL held as cash | Risk iff GS10 > TB3MS (monthly FRED, signal month); else defensive | 12m change `P[S]/P[S-12]-1`; 12m MA = mean of 12 month-end closes ending at S | 4 × 25%, one trades per quarter (Jan/Apr/Jul/Oct), 12m minimum hold | 1 month (signal Dec 31/Mar 31/Jun 30/Sep 30 → invest Jan 31/Apr 30/Jul 31/Oct 31) | Non-trading tranches only, at trading months, below-MA + held > 12m → park in BIL | 0 bps |
| `pragmatic_aa_original` | Top-2 of QQQ/ACWI/EEM by 12m return, held only above 12m SMA, 50% of the tranche each | Top-2 of GLD/IEF/BIL by 12m momentum, uptrend only, equal-weight; replaces cash. Cash role is BIL | 3m yield > 10y yield (TB3MS > GS10) → no equities for 12 months | 12m total return and 12m SMA of month-end closes, inclusive | 4 tranches, signal at quarter-ends (Mar/Jun/Sep/Dec), 12m minimum hold | Same-month signal (about one month earlier than `vojtkopaa`) | Quarterly check; sale at the next month-end; proceeds to BIL | 0 bps |
| `pragmatic_aa_amended` | Same as `pragmatic_aa_original` | Same as `pragmatic_aa_original` | Same as `pragmatic_aa_original` | Same as `pragmatic_aa_original` | Same as `pragmatic_aa_original` | Same as `pragmatic_aa_original` | Monthly check, sold immediately | 0 bps |
| `pragmatic_yc12m` | Same as amended, plus a mid-cycle re-entry when the override holds | Same hedge sleeve | Inversion veto expires after 12 consecutive inverted months when ≥2 of 3 equity legs are above their 12m SMA | Same | Same | Same as `pragmatic_aa_original` | Monthly, as amended | 0 bps |
| `paa_mom_only` | Top-2 of QQQ/ACWI/EEM by 12m momentum, 12.5% each, no trend filter | None (steps = momentum only) | Off | 12m momentum on month-end closes | 4 × 25%, invest Jan/Apr/Jul/Oct, signal = prior month-end | 1 month | Off | 0 bps |
| `paa_mom_trend` | Top-2 kept only if above the 12m MA; a failed pick sits in cash | None | Off | Same | Same | 1 month | Off | 0 bps |
| `paa_full` | Same momentum + trend, with the yield-curve and hedging steps | Gold/IEF/BIL, top-2 by 12m momentum, cash momentum = 0 and always passes trend; 50% each of the sleeve | Defensive when `treasury_inputs.csv` spread (DGS10−DGS3MO) < 0 | Same | Same | 1 month | Quarterly, equity legs only, proceeds to BIL | 0 bps |
| `vojtkopaa_ext` | Same as `vojtkopaa`, with VGTSX for ACWI | Same as `vojtkopaa`, with VFISX for BIL | Same as `vojtkopaa` | Same | Same | Same | Same | 0 bps |
| `pragmatic_aa_original_ext` | Same as `pragmatic_aa_original`, with VGTSX for ACWI | Same as `pragmatic_aa_original`, with VFISX for BIL | Same as `pragmatic_aa_original` | Same | Same | Same | Same | 0 bps |
| `pragmatic_aa_amended_ext` | Same as `pragmatic_aa_amended`, with VGTSX for ACWI | Same as `pragmatic_aa_amended`, with VFISX for BIL | Same as `pragmatic_aa_amended` | Same | Same | Same | Same | 0 bps |
| `pragmatic_yc12m_ext` | Same as `pragmatic_yc12m`, with VGTSX for ACWI | Same as `pragmatic_yc12m`, with VFISX for BIL | Same as `pragmatic_yc12m` | Same | Same | Same | Same | 0 bps |
| `paa_full_ext` | Same as `paa_full`, with VGTSX for ACWI | Same as `paa_full`, with VFISX for BIL/cash | Same as `paa_full` | Same | Same | 1 month | Same | 0 bps |
| `vojtkopaa_ext_gcf` | Same as `vojtkopaa_ext`, with GC=F gold futures for GLD | Same as `vojtkopaa_ext` | Same as `vojtkopaa` | Same | Same | Same | Same | 0 bps |
| `pragmatic_aa_original_ext_gcf` | Same as `pragmatic_aa_original_ext`, with GC=F for GLD | Same as `pragmatic_aa_original_ext` | Same as `pragmatic_aa_original` | Same | Same | Same | Same | 0 bps |
| `pragmatic_aa_amended_ext_gcf` | Same as `pragmatic_aa_amended_ext`, with GC=F for GLD | Same as `pragmatic_aa_amended_ext` | Same as `pragmatic_aa_amended` | Same | Same | Same | Same | 0 bps |
| `pragmatic_yc12m_ext_gcf` | Same as `pragmatic_yc12m_ext`, with GC=F for GLD | Same as `pragmatic_yc12m_ext` | Same as `pragmatic_yc12m` | Same | Same | Same | Same | 0 bps |
| `paa_full_ext_gcf` | Same as `paa_full_ext`, with GC=F for GLD | Same as `paa_full_ext` | Same as `paa_full` | Same | Same | 1 month | Same | 0 bps |

**Further extension (`_ext_gcf`, Nov 24, 2026 amendment — "extend
to pre GFC", push to the honest limit):** GC=F gold futures proxy
GLD, so EEM (Apr 2003) binds instead of GLD. Legitimate: the repo
already splices GLD ← GC=F for pre-2004 gold (smartstack, labeled)
and holds GC=F as the gold leg in paa2; overlap vs GLD corr 0.9922,
mean +0.41pp/yr, vol 17.30% vs 17.38%. The gold leg is futures, not
a bullion ETF, for the whole window (not a splice). Checked and
REJECTED: SGGDX (in-panel since 1993) is a gold-miners fund, not
bullion (corr 0.8554 vs GLD, vol 29.51% vs 17.38%); SCGDX is not in
the panel. No gold series is synthesized. Next binder is EEM itself;
VEIEX-for-EEM is a his-call item (MSCI-vs-FTSE question), not
implemented.

`vojtkopaa` is the canonical engine (`VojtkoPAA`). The other six rows are the preserved legacy engines (`PragmaticAA`, `PragmaticAssetAllocation`). Full builder notes for those engines follow the maintenance section. They are not parameter variants of `vojtkopaa`; running one does not reproduce another.

**Extended (`_ext`) modes (Nov 24, 2026, defensive-extension
program):** labeled proxy modes — VGTSX for ACWI, VFISX for BIL —
that extend the window back to Jan 2006 (`vojtkopaa_ext`,
`paa_full_ext`) and Oct 2006 (`pragmatic_aa_*_ext`, after the
tranche-date bug fix below). **Fidelity warning:** VGTSX is ex-US
only while ACWI is ~60% US (overlap mean return 4.62% vs 8.09%),
so the "global" leg becomes a pure ex-US leg and US exposure
collapses to QQQ alone; VFISX-for-BIL is minor. The more faithful
alternative — a synthetic ~60% VFINX + ~40% VGTSX blend for ACWI —
is documented in the file docstring and NOT implemented (needs a
decision). The original modes are unchanged.

## Measured results (builder's own, NOT published)

- Promotion window, 2009-04-30 → 2026-10-30 (0 bps, single
  shift, holiday rows dropped): **CAGR 10.30% / Sharpe 0.76 /
  MaxDD −22.68%**. SPY same window: 14.94% / 0.91 / −33.72%.
- Same run extended to latest data, → 2026-11-06: **CAGR 10.14% /
  Sharpe 0.75 / MaxDD −22.68%**. SPY same window: 14.74% /
  0.89 / −33.72%.
- Paper (Dec 1927–Aug 2023): 10.73% / 0.93 / −23.98%. The
  windows do not overlap; no replication is claimed. The
  strategy trails SPY on CAGR over this equity-bull-dominated
  window while cutting drawdown by ~11.0pp — directionally
  consistent with the paper's claim.
- Diagnostics (to 2026-11-06): 71 tranche trades (one per
  quarter, as designed), 20 stop-loss events, 211 gate signal
  months (181 risk / 30 defensive).
- Worst drawdown episodes (observed, equity curve 2009-04-30 →
  2026-11-06): Nov 2021 – Oct 2022: −22.68% (2022
  inflation/rate-shock bear; risk tranches carried equity losses
  and the defensive sleeve's IEF leg fell with rising rates);
  Jul 2011 – Oct 2011: −19.70% (debt-ceiling/euro-crisis
  selloff; curve gate not inverted, risk sleeve held); Jan 2018
  – Dec 2018: −16.83% (Q4 selloff; 1-month lag + annual tranche
  cycle kept risk exposure, stop-loss too slow). See the file's
  DRAWDOWN ANATOMY section for the full episode list.
- Extended modes (runner path, `prepare_panel` → `algo.run`,
  ffilled weekday panel, verified Nov 24, 2026): `vojtkopaa_ext`
  2006-01-31 → 2026-11-23: **CAGR 7.84% / Sharpe 0.58 / MaxDD
  −34.56%**; `paa_full_ext` 2006-01-31 → 2026-11-23: **CAGR
  8.49% / Sharpe 0.72 / MaxDD −19.93%**; `pragmatic_aa_original_ext`
  2006-10-02 → 2026-11-23: **8.27% / 0.62 / −26.30%**;
  `pragmatic_aa_amended_ext`: **8.70% / 0.70 / −26.57%**;
  `pragmatic_yc12m_ext`: **8.21% / 0.65 / −26.57%**. The
  `vojtkopaa_ext` MaxDD worsening is mostly the GFC entering the
  window (May–Oct 2008), not proxy damage; overlap-window proxy
  cost −0.67pp CAGR / +1.30pp MaxDD (`vojtkopaa`), −0.79pp /
  +0.37pp (`paa_full`). All five extended modes start ≤
  2007-12-31 (strict GFC-window set). (Audit proof Sharpes were
  0.01 lower for the two Jan-2006 modes — Sharpe-definition
  rounding; CAGR and MaxDD match exactly.)
- Further extension to the honest limit (`_ext_gcf`, GC=F gold
  futures for GLD; same runner-path verification): `vojtkopaa_ext_gcf`
  2004-07-30 → 2026-11-23: **CAGR 9.46% / Sharpe 0.69 / MaxDD
  −34.43%**; `paa_full_ext_gcf` 2004-08-02 → 2026-11-23: **10.21% /
  0.83 / −21.50%**; `pragmatic_aa_original_ext_gcf` 2005-04-01 →
  2026-11-23: **9.37% / 0.68 / −26.06%**;
  `pragmatic_aa_amended_ext_gcf`: **9.78% / 0.76 / −26.38%**;
  `pragmatic_yc12m_ext_gcf`: **9.31% / 0.71 / −26.38%**. Earliest
  honest starts (binder EEM, Apr 2003); SGGDX rejected as a gold
  proxy (miners fund); no gold series synthesized.

## Documented corrections and paper typos

- **BIL cash fix (Nov 8, 2026, full-PDF audit):** cash is HELD
  as BIL (was zero-return cash per AllocateSmartly). The pre-fix
  build was re-run and reproduced before the change (9.85%/0.73/
  −22.86% to 2026-10-30); the fix lifts the same window to
  10.30%/0.76/−22.68% (+0.45pp CAGR, MaxDD 0.18pp shallower).
  That audit fixed the canonical `vojtkopaa` engine only. The
  tranche modes (`paa_mom_only` / `paa_mom_trend` / `paa_full`)
  kept synthetic zero-return `CASH` until the **Nov 2026
  cash-leg fix** completed it: cash role `CASH` → `BIL`, BIL
  added to `required_tickers()`, engine fails loudly if the cash
  series is missing. Runner trial (2009-04-30 → 2026-11-20,
  Nov-10 panel): `paa_mom_only` 12.79%/0.6923/−31.10% unchanged
  (cash weight exactly 0 — step-1 only, no cash path);
  `paa_mom_trend` 9.86%/0.6046/−30.64% → 10.16%/0.6232/−30.64%
  (+0.30pp CAGR, mean cash weight ~17%); `paa_full`
  8.38%/0.6771/−19.56% → 8.85%/0.7152/−19.56% (+0.47pp CAGR,
  mean cash weight ~24%). MaxDDs unchanged; all other modes in
  the file bit-identical.
  Stop-loss proceeds likewise park in BIL (the paper is silent
  on the destination; the root implementation's A2 agrees; the
  tranche stays fully allocated). The code verifies this in two
  places: `_select_tranche` adds a qualifying BIL to holdings
  like any other defensive asset (no skip), and the stop-loss
  moves ejected weight into BIL while never stop-lossing BIL
  itself.
- **Paper typos — signal dates written 31.7/31.10:** in the
  worked tranche example the paper writes "The same is done for
  31.7.1928, held until 31.7.1929, and finally, 31.10.1928" in
  the signal-date position of its parallel construction ("in
  31.3.1928, we calculate the signal ... then 30.4.1928 is being
  invested"). 31.7 and 31.10 are the INVEST dates, one month
  after the Jun 30 / Sep 30 signals, as the paper's own
  rebalancing list (31.1, 30.4, 31.7, 31.10) confirms.
  Implemented as signals Dec 31/Mar 31/Jun 30/Sep 30 → invests
  Jan 31/Apr 30/Jul 31/Oct 31.
- **Earlier corrected misreading (Nov 3, 2026):** a draft
  implemented a staggered-monthly calendar (a tranche trading
  every month); that was WRONG — it traded up to 50% of the
  portfolio in a month and produced 9.57%/0.60/−31.63% — and was
  corrected to the paper's one-tranche-per-quarter design before
  reporting.
- **BUG FIX — tranche-date matching (Nov 24, 2026, defensive-
  extension audit defect 2):** the `PragmaticAA` legacy engine
  built annual signal dates as calendar anniversaries
  (`first_signal + DateOffset(months=12k)`) and matched them
  EXACTLY against trading-day month-ends, so anniversaries
  landing on weekends/holidays never fired: baseline anchor hit
  only 52/71 annual signals (13/13/14/12 per tranche), extended
  Dec-2005 anchor only 37/84 (tranche 0: 4/21, tranche 1: 3/21).
  The match is now by month (`Period("M")`): 71/71 baseline,
  84/84 extended. Defect fix, NOT tuning — the paper requires one
  annual re-set per tranche. Published figures move (MaxDD
  unchanged): attempt-37 window to 2026-11-20, original 7.38% →
  8.97%/0.65/−23.24%, amended 7.93% → 9.52%/0.75/−19.80%, yc12m
  7.89% → 9.47%/0.72/−19.80%; full window to 2026-11-23, original
  7.76% → 9.36%/0.68/−23.24%, amended 8.14% →
  9.73%/0.76/−19.80%, yc12m 8.10% → 9.69%/0.73/−19.80%. The
  audit's defect-embedded extended figures (6.97%/0.82/−15.80%,
  7.46%/0.93/−13.84%, 6.09%/0.84/−13.84% over 2008-10-01 →
  2026-11-23) are SUPERSEDED — their flattering MaxDDs came from
  stale defensive tranches.

## Differences from the legacy modes in this file

- `PragmaticAA` (`pragmatic_aa_original`, `pragmatic_aa_amended`,
  `pragmatic_yc12m`): invests about one month early (same-month
  signals plus the runner shift, versus this mode's signal
  Dec 31 → invest Jan 31) and gives a single qualifying hedge
  asset 100% of the hedge sleeve (versus half-of-remainder
  each here). Cash is the registry role `tickers["cash"]` (BIL).
- `PragmaticAssetAllocation` (`paa_mom_only`, `paa_mom_trend`,
  `paa_full`): a step-ablation stack. Cash is BIL since the Nov
  2026 cash-leg fix (was the synthetic `CASH` column, constant
  price 1.0, 0% return). The curve gate reads
  `data/treasury_inputs.csv` column `spread`, not TB3MS/GS10.
  Stop-loss, when on, applies to the three equity legs only.

## Maintenance

- Any change to logic, thresholds, universe, rebalance, or data
  MUST update this spec, the file's 7-section docstring, and
  the paper-map row together. Stale docs are worse than no docs.
- The one-month lag and the tranche calendar are the
  paper-defining mechanics: any change to them is a new
  strategy, not a parameter tweak — do not "fix" the lag away.

## Legacy engine: PragmaticAA (modes pragmatic_aa_original, pragmatic_aa_amended, pragmatic_yc12m)

Formerly `strategy_pragmaticaa.py`. The class is `PragmaticAA`. Cash is read from `config["tickers"]["cash"]` (BIL). Equity and hedge universes are QQQ/ACWI/EEM and GLD/IEF/BIL. The builder notes below are the previous spec, unchanged in substance.

### Implementation Spec — Pragmatic Asset Allocation (Vojtko & Javorska 2024)

**File:** `strategy_pragmaticaa.py` (class `PragmaticAA`)
**Source:** Vojtko, R. & Javorska, J., "Pragmatic Asset Allocation Model for
Semi-Active Investors", SSRN 4715415, Feb 2024 (authors' own full-rules
writeup: Quantpedia, "Pragmatic Asset Allocation Model for Semi-Active
Investors"). Saved: `docs/literature/web/pragmaticaa-quantpedia/paper-page.pdf`
(PDF snapshot, 2026-10-17).
**Replication status:** verified replication (rules from the authors' Quantpedia
article; the SSRN PDF sits behind a bot challenge, so extraction is from the
article — same authors, same six steps).
**Spec scope:** all 3 modes in `PRAGMATICAA_MODE_REGISTRY`.

## 1. Modes

| Mode | Stop-loss check | YC 12-month expiry | Label |
|---|---|---|---|
| `pragmatic_aa_original` | quarterly (Mar/Jun/Sep/Dec), sale executed at next month-end | no | paper spec |
| `pragmatic_aa_amended` | monthly, sold right away | no | authors' suggested amendment |
| `pragmatic_yc12m` | monthly, sold right away | yes | Quantpedia 2024 amendment (labeled reconstruction) |
| `pragmatic_aa_original_ext` | quarterly, as original | no | extended proxy mode (Nov 24, 2026): VGTSX for ACWI, VFISX for BIL/cash |
| `pragmatic_aa_amended_ext` | monthly, as amended | no | extended proxy mode (Nov 24, 2026) |
| `pragmatic_yc12m_ext` | monthly, as amended | yes | extended proxy mode (Nov 24, 2026) |
| `pragmatic_aa_original_ext_gcf` | quarterly, as original | no | honest-limit proxy mode (Nov 24, 2026 amendment): + GC=F gold futures for GLD |
| `pragmatic_aa_amended_ext_gcf` | monthly, as amended | no | honest-limit proxy mode (Nov 24, 2026 amendment) |
| `pragmatic_yc12m_ext_gcf` | monthly, as amended | yes | honest-limit proxy mode (Nov 24, 2026 amendment) |

Per-mode registry parameters: `stop_loss` ∈ {"quarterly", "monthly"};
`yc12m` ∈ {False, False, True}. All three modes share the identical
tranche/allocation machinery. The `_ext` modes add registry keys
`equity_tickers: ["QQQ", "VGTSX", "EEM"]` and `hedge_tickers:
["GLD", "IEF", "VFISX"]` (plus `tickers: {"cash": "VFISX"}`); the
engine reads the universe from `self.equity_tickers` /
`self.hedge_tickers` (defaulting to the module constants for the
originals). Only addable after the Nov 24, 2026 tranche-date bug
fix (§12 item 8): on the old exact-date match the Dec-2005 anchor
fired only 4/21 (tranche 0) and 3/21 (tranche 1) annual signals.

## 2. Universe (exact tickers and roles)

**Equity sleeve (role-less list `EQUITY_TICKERS`):** `QQQ` (Nasdaq-100),
`ACWI` (MSCI ACWI), `EEM` (MSCI EM).
**Hedging sleeve (role-less list `HEDGE_TICKERS`):** `GLD` (gold), `IEF`
(US 10Y Treasuries proxy), `BIL` (cash).
**Named ticker role:** `{"cash": "BIL"}` — the only entry in the registry
`tickers` dict; the fallback cash destination for stop-loss sales (A2) and
the hedge-sleeve fallback (A4). The equity/hedge sleeves are kept as module
constants, never merged into the `tickers` dict.

`INVESTABLE = EQUITY_TICKERS + HEDGE_TICKERS` (6 tickers).

**Extended modes (`_ext`, Nov 24, 2026):** equity sleeve `QQQ` /
`VGTSX` / `EEM`, hedging sleeve `GLD` / `IEF` / `VFISX`, cash role
`VFISX`. **Honest-limit modes (`_ext_gcf`):** as `_ext`, with the
hedging sleeve `GC=F` / `IEF` / `VFISX` (gold futures, not bullion
ETF). Same 12m momentum / 12m SMA / YC-veto machinery; only the
proxy tickers change. Fidelity warning: VGTSX is ex-US only
while ACWI is ~60% US (overlap mean return 4.62% vs 8.09%); the
more faithful alternative (synthetic ~60% VFINX + ~40% VGTSX blend
for ACWI) is documented, not implemented.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo): ACWI, BIL, EEM, GLD, IEF, QQQ.
  Monthly signals are computed from the last trading day of each calendar
  month present in the panel (`groupby(to_period("M")).tail(1)` on rows with
  any data).
- **Yield curve (FRED):** `TB3MS` (3-month) vs `GS10` (10-year), monthly.
  Loaded via `load_fred_with_fallback` from the local `data/fred_cache.csv`
  when `from_registry` is called without explicit series. Resampled to
  month-end via `month_end(..., "last")`, forward-filled, then aligned to
  trading-day month-end labels (weekend month-end fix, Oct 2026: ~28% of
  months whose calendar month-end is a weekend are mapped to the actual last
  trading day). **No reporting lag is applied** (A6; paper does not state
  one). **If FRED data is unavailable, the inversion veto defaults to OFF
  (fail-open)** rather than raising.
- **Signal values use only data ≤ the signal month-end** — no lookahead.

## 4. Signal computation (per signal month-end T)

Let P_m be the month-end-close panel.

- **12-month momentum:** `mom12 = P_m / P_m.shift(12) − 1` (total return).
- **Trend:** `uptrend = (P_m > sma12) & sma12.notna()`, where
  `sma12 = P_m.rolling(12).mean()` — the 12-month SMA of month-end closes
  **including the current month** (A5, Faber-style).
- **Yield-curve veto:** `yc_stop = (TB3MS > GS10)` at T (strict; equal is
  not inverted), forward-filled to T. For `pragmatic_yc12m` the effective
  veto is `yc_stop & ~((months_since_inversion > 12) & trend_positive)`,
  where consecutive inverted months are counted, and `trend_positive`
  means ≥ 2 of the 3 equity legs are above their 12m SMA (our definition —
  the amendment text is summary-level).

## 5. Tranche allocation (per annual re-set at signal month-end t)

Four tranches, each 25% of the portfolio (§8). At a tranche's annual re-set:

1. **Hedge sleeve** = top-2 of (GLD, IEF, BIL) by `mom12` at t, kept only if
   in `uptrend` at t, equal-weighted. If zero qualify (both momentum
   leaders in downtrend and cash ranked 3rd) → 100% BIL (A4).
2. **If the YC veto is active at t:** the whole tranche goes to the hedge
   sleeve.
3. **Else:** rank the 3 equity tickers by `mom12` at t, take the top 2;
   hold each pick that is in `uptrend` at 0.50 each. For each of the 2
   picks dropped by the trend filter, its 0.50 is redirected into the
   hedge sleeve (steps 3+5 combined — there is no separate "cash leg" in
   the final model).
4. The resulting weight dict must sum to exactly 1.0 (tolerance 1e-10),
   else `RuntimeError`.

## 6. Tranche state machine (stop-loss)

- **Purchase clock:** each holding records its purchase month-end. A
  continued holding at an annual re-set keeps its original purchase date
  (A9 — no tax event on "continue holding").
- **Check cadence:** `pragmatic_aa_original` checks only in quarter-end
  months (Mar/Jun/Sep/Dec); the amended/yc12m modes check every month.
- **Sale trigger:** a non-cash holding with weight > 0, held ≥ 12 months
  (`months_between(purchase, t) ≥ 12`, A1 — the paper's tax-optimization
  design never sells intra-year), whose trend flips to downtrend
  (`not uptrend` at t). Applies to hedge-sleeve components too (A3;
  paper's example shows equities only).
- **Original mode:** the sale is queued (`pending`) and executed at the
  next month-end (`<=` comparison, not `==`, because
  `DateOffset(months=1)` from a quarter-end need not land on a trading
  month-end). Proceeds are parked in BIL until the tranche's next annual
  re-set (A2).
- **Amended / yc12m:** the sale executes immediately in the same month.
- A re-set cancels any pending sale for that tranche.
- **yc12m re-entry (between annual signals):** a tranche sitting
  defensively on an expired veto re-enters equities at the month-end the
  override first holds (raw inversion still on, but effective veto off).
  If the inversion simply ends without the override, the tranche keeps
  its signal allocation until its next annual re-set (paper behavior).

## 7. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Equity/hedge ranking ties | `sort_values(ascending=False)` — pandas default quicksort; ties broken by position in the `mom12` column order (= `INVESTABLE` order). Deterministic for a fixed panel. |
| Trend filter | Strict `P_m > sma12`; equal-to-SMA is a downtrend |
| YC inversion | Strict `TB3MS > GS10`; equal is not inverted |
| Stop-loss age | `months_between ≥ 12` sells; 11 months does not |
| yc12m expiry | `months_since > 12` (strictly more than 12) AND `trend_pos` |

## 8. Warmup, validity, and start of track record

- `s0` = first month-end with full 12-month momentum history on **every**
  investable ticker (no per-ticker warmup restart; late tickers gate the
  whole strategy).
- **4 tranches:** tranche 0's first signal is the first quarter-end
  (Mar/Jun/Sep/Dec) ≥ s0; tranche k's first signal is +3k months later.
  Each tranche then re-sets annually (every 12 months from its own signal).
- **No weights are emitted until all 4 tranches are live** (never
  zero-filled through the warmup; the runner trims the leading empty
  period). With real tickers ACWI (Mar 2008) is the binding constraint →
  backtest starts Jan 2010 (first month all 4 tranches live).
  **Extended modes:** GLD (Nov 2004) binds → first signals Dec 2005 /
  Mar / Jun / Sep 2006, all 4 tranches live Sep 2006 → track record
  starts Oct 2006 (first trading day Oct 2), inside the strict
  GFC-window set.
  **Honest-limit modes (`_ext_gcf`):** GC=F (Aug 2000) replaces GLD, so
  EEM (Apr 2003) binds → first signals Jun / Sep / Dec 2004, Mar 2005,
  all 4 tranches live Mar 2005 → track record starts Apr 2005 (Apr 1).
  Earliest honest start; the next binder would be EEM itself (VEIEX
  proxy is a his-call item, not implemented).
- `min_history_months` is not passed to `Algo.__init__` (default 0); the
  effective warmup is the 12-month signal history + the tranche
  staggering described above.
- **Panel contract:** no `prepare_panel` override. `run()` calls
  `self.strip_until_all_tickers_valid(S)` itself, i.e. the strategy
  consumes the runner's **default trim-to-common-valid-period panel**.
  Signals are computed on that stripped panel, so the 12-month warmup is
  panel-relative to the stripped start. **PANEL_UNIVERSE (Nov 24,
  2026):** the class sets `self.PANEL_UNIVERSE = set(self.investable)`
  so the runner trims to the mode's own tickers — without it the
  `_ext` modes were silently truncated to the 2010 window in the
  FILE_FILTER trial (runner's per-run ticker discovery merges every
  mode's tickers in the file).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (tranche re-sets are annual per tranche,
  but the stop-loss monitor runs monthly/quarterly and portfolio rows are
  written every month-end). Each month-end row = equal-weight mean of the
  4 tranche allocations.
- **Signal → execution:** `run_daily_direct` returns **decision-date
  weights (unshifted)** — Convention A; the runner applies `B.shift(1)`,
  so a month-end signal becomes effective on the next trading day and is
  held (forward-filled) until the next signal. (An older revision shifted
  inside `run_daily_direct`, which double-lagged every signal under the
  runner; the current code does not shift.)
- **Between signals:** target weights held constant on each daily trading
  day. No intra-month trading.

## 10. Worked example

At a tranche's annual signal month-end T, suppose
`mom12`: QQQ +18%, ACWI +11%, EEM −4%; trend: QQQ and ACWI above their
12m SMA, EEM below; YC not inverted.
Picks = [QQQ, ACWI]; both in uptrend → tranche holds 50% QQQ / 50% ACWI.
If instead ACWI were below its SMA: tranche holds 50% QQQ + 50% into the
hedge sleeve. Hedge sleeve example: `mom12` GLD +9%, IEF +2%, BIL +4%;
trend: GLD and BIL above SMA, IEF below → hedge = 50% GLD / 50% BIL.
Portfolio row that month = mean of the 4 tranche dicts.

## 11. Reference results (for validation, not for fitting)

From the file docstring (window **2010-01-05 → 2026-10-13**):

- `pragmatic_aa_original`: **8.11% CAGR / −23.23% MaxDD**
- `pragmatic_aa_amended`: **8.35% CAGR / −20.04% MaxDD**
- `pragmatic_yc12m`: **8.36% CAGR / −20.04% MaxDD**

Sharpe ratios are **not recorded in the docstring** for these modes —
re-run before quoting Sharpe. The paper's headline (10.73% / 0.93 /
−23.98%, Dec 1927 – Aug 2023) is unreachable with clean ETF tickers and
is not a validation target; window-driven gaps are expected.

**BUG FIX (Nov 24, 2026) — tranche-date matching, see §12 item 8.**
Re-verified on the runner path (`prepare_panel` → `algo.run`,
ffilled weekday panel). Attempt-37 window (2010-01-01 →
2026-11-20): original **8.97% / 0.65 / −23.24%** (pre-fix 7.38% /
0.58 / −23.24%), amended **9.52% / 0.75 / −19.80%** (pre-fix 7.93% /
0.68 / −19.80%), yc12m **9.47% / 0.72 / −19.80%** (pre-fix 7.89% /
0.65 / −19.80%). Full window (2010-01-01 → 2026-11-23): original
**9.36% / 0.68 / −23.24%**, amended **9.73% / 0.76 / −19.80%**,
yc12m **9.69% / 0.73 / −19.80%** (pre-fix 7.76% / 8.14% / 8.10%).
MaxDD unchanged in all three — the fix restores missed annual
re-sets, it does not change risk.

**Extended modes (same runner-path verification, 2006-10-02 →
2026-11-23):** `pragmatic_aa_original_ext` **8.27% / 0.62 /
−26.30%**; `pragmatic_aa_amended_ext` **8.70% / 0.70 / −26.57%**;
`pragmatic_yc12m_ext` **8.21% / 0.65 / −26.57%**. These supersede
the audit's defect-embedded extended figures (6.97% / 7.46% /
6.09% over 2008-10-01 → 2026-11-23, MaxDDs −15.80% / −13.84% /
−13.84%), whose flattering MaxDDs came from stale defensive
tranches.

**Honest-limit modes (same runner-path verification, 2005-04-01 →
2026-11-23):** `pragmatic_aa_original_ext_gcf` **9.37% / 0.68 /
−26.06%**; `pragmatic_aa_amended_ext_gcf` **9.78% / 0.76 /
−26.38%**; `pragmatic_yc12m_ext_gcf` **9.31% / 0.71 / −26.38%**.
Earliest honest starts (binder EEM, Apr 2003).

## 12. Known deviations from the paper / write-up

1. **ETF proxies** for the paper's index universes (QQQ/ACWI/EEM for
   Nasdaq-100, MSCI ACWI, MSCI EM; IEF 7–10Y for the 10Y note — no single
   10Y-note ETF exists, A8).
2. **Stop-loss sale destination:** paper says "sell" without naming the
   reinvestment; this implementation parks proceeds in BIL (A2).
3. **Stop-loss applies to hedge components** too, not just equities (A3).
4. **Minimum 12-month holding** before any stop-loss sale (A1).
5. **No FRED lag; fail-open veto** when FRED is unavailable (A6).
6. **yc12m mode is a labeled reconstruction** of the summary-level
   Quantpedia 2024 amendment (trend-override definition is ours).
7. **Execution timing:** the module docstring's "Rules" paragraph states a
   one-month implementation lag ("signal Dec 31 → invest Jan 31"), but
   the CODE applies each month-end signal from the next trading day
   (Convention A, §9). **Follow the CODE.** The docstring paragraph is
   stale on this point — flagged for the maintenance note.
8. **BUG FIX (Nov 24, 2026) — annual signal dates matched by
   month/period, not exact calendar date.** The old code built each
   tranche's annual signals as `first_signal + DateOffset(months=12k)`
   and tested `t in sig_sets[k]` against trading-day month-ends, so
   anniversaries landing on weekends/holidays never fired (baseline
   52/71 signals; extended Dec-2005 anchor 37/84). The code now builds
   `sig_periods[k]` as a set of `Period("M")` and tests
   `pd.Period(t, freq="M") in sig_periods[k]` (71/71 baseline, 84/84
   extended). The `pending`-sale `<=` comparison was already correct
   and is unchanged. This moves the published figures — see §11 —
   and is a defect fix, not tuning.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 6 investable tickers (stripped
       to the common valid period); FRED TB3MS/GS10 monthly series
P_m = last-trading-day-of-month closes from P
mom12 = P_m / P_m.shift(12) - 1
sma12 = P_m.rolling(12).mean();  uptrend = (P_m > sma12) & sma12.notna()
yc_stop = (TB3MS > GS10) at each month-end               # A6, no lag
if yc12m: yc_veto = yc_stop & ~((consec_inverted_months > 12) & trend_pos)
        else: yc_veto = yc_stop                          # trend_pos = ≥2/3 equity legs in uptrend
s0 = first month-end with mom12 non-NaN on all 6 tickers
qe0 = first quarter-end (Mar/Jun/Sep/Dec) >= s0
for k in 0..3:
    signals_k = { qe0 + 3k months, +12m, +24m, ... }     # annual re-sets
    for each signal month t:
        hedge = top-2 of (GLD,IEF,BIL) by mom12(t) with uptrend(t), EW;
                empty -> {BIL: 1.0}
        alloc = hedge                                    if yc_veto(t)
              = {p:0.5 for p in top-2 equity mom12(t) if uptrend(t)}
                + (0.5 per dropped pick) * hedge          otherwise
        holdings[k] = alloc; purchase dates kept per A9; vetoed[k] = yc_veto(t)
        cancel pending sales for k
for each month-end t >= first month with all 4 tranches live:
    execute due pending sales (original mode: 1-month delay) -> BIL
    stop-loss check (quarterly for original, monthly otherwise):
        for each tranche, each non-cash holding aged >= 12m in downtrend:
            original -> queue sale for next month-end; else sell now -> BIL
    yc12m: vetoed tranche with expired veto re-enters via _tranche_allocation(..., veto=False)
    B[t] = mean of the 4 tranche weight dicts            # each sums to 1.0
DAILY: B_d = monthly B forward-filled onto trading days (unshifted);
       the runner applies B.shift(1): signal at T effective T+1
```

**Ambiguity flags (code-vs-docstring):**
- The module docstring is internally inconsistent on the tranche count:
  the header "Rules" paragraph says **four tranches** (and the code builds
  4), but the SOURCE "What we implemented" block and PAPER-UNIQUE ITEMS
  say **"3 tranches"**. **The CODE (4 tranches) is authoritative.**
- The header "Rules" paragraph claims a one-month implementation lag;
  the code executes next-trading-day (§12.7). **Follow the code.**

## Legacy engine: PragmaticAssetAllocation (modes paa_mom_only, paa_mom_trend, paa_full)

Formerly `strategy_pragmatic_aa.py`. The class is `PragmaticAssetAllocation`. Registry name in this file: `TRANCHEPAA_MODE_REGISTRY`. Cash role is the synthetic ticker `CASH` (price 1.0). The curve gate uses `data/treasury_inputs.csv` column `spread`.

### Implementation Spec — Pragmatic Asset Allocation (Quantpedia 2023)

**File:** `strategy_pragmatic_aa.py` (class `PragmaticAssetAllocation`)
**Source:** Quantpedia, "Pragmatic Asset Allocation Model for
Semi-Active Investors" (2023; Quantpedia own-research):
https://quantpedia.com/pragmatic-asset-allocation-model-for-semi-active-investors/?a=6080.
Saved: `docs/literature/web/pragmaticaa-quantpedia/paper-page.pdf`
(2026-10-17). Builds on Faber (2007), Antonacci (2014), Keller &
Keuning PAA (2016).
**Replication status:** implemented from the public rules as stated in
the article (labeled reconstruction of a practitioner research note,
not a peer-reviewed paper).
**Spec scope:** all 3 modes in `PAA_MODE_REGISTRY`.

## 1. Modes

| Mode | `steps` | Rule |
|---|---|---|
| `paa_mom_only` | `[momentum]` | Step 1 only: 12M momentum top-2 of Nasdaq/ACWI/EM per tranche |
| `paa_mom_trend` | `[momentum, trend]` | Steps 1–2: + 12M trend filter; omitted sleeves → cash |
| `paa_full` | `[momentum, trend, cash, yc, hedging, stoploss]` | Full six-step stack: + yield-curve gate + hedging sleeve + quarterly stop-loss |
| `paa_full_ext` | `[momentum, trend, cash, yc, hedging, stoploss]` | Full six-step stack, extended proxy mode (Nov 24, 2026): VGTSX for ACWI, VFISX for BIL/cash; window starts Jan 2006 (GLD binds) |
| `paa_full_ext_gcf` | `[momentum, trend, cash, yc, hedging, stoploss]` | Full six-step stack, honest-limit proxy mode (Nov 24, 2026 amendment): + GC=F gold futures for GLD; window starts Jul 2004 (EEM binds) |

Per-mode parameter table (from `PAA_MODE_REGISTRY` — every mode shares
the same `_PAA_TICKERS` dict):

| Mode | `tickers` (roles) | `steps` |
|---|---|---|
| `paa_mom_only` | nasdaq=QQQ, acwi=ACWI, em=EEM, ust10y=IEF, gold=GLD, cash=CASH | `[momentum]` |
| `paa_mom_trend` | same | `[momentum, trend]` |
| `paa_full` | same | `[momentum, trend, cash, yc, hedging, stoploss]` |
| `paa_full_ext` | nasdaq=QQQ, acwi=VGTSX, em=EEM, ust10y=IEF, gold=GLD, cash=VFISX | `[momentum, trend, cash, yc, hedging, stoploss]` |
| `paa_full_ext_gcf` | nasdaq=QQQ, acwi=VGTSX, em=EEM, ust10y=IEF, gold=GC=F, cash=VFISX | `[momentum, trend, cash, yc, hedging, stoploss]` |

NOTE: the `cash=CASH` entries above are stale — since the Nov 2026
cash-leg fix the cash role is **BIL** (synthetic zero-return CASH was
removed; the engine fails loudly if the cash series is missing).
`paa_full_ext` uses **VFISX** for the cash role. Fidelity warning for
the `_ext` mode: VGTSX is ex-US only while ACWI is ~60% US (overlap
mean return 4.62% vs 8.09%); the more faithful alternative (synthetic
~60% VFINX + ~40% VGTSX blend for ACWI) is documented, not
implemented.

Published figures cited per mode (paper's 1927–2023 index backtest —
the paper's, not ours): mom_only 11.84% CAR / −67.31% MaxDD; mom_trend
9.73% CAR / −41.45% MaxDD; full 10.73% CAR / 0.93 Sharpe / −23.98%
MaxDD (pre-stop-loss ~−38%).

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (`_PAA_TICKERS`, identical for all modes) —
ETF proxies for the paper's index universe (D1):

| Role | Ticker | Notes |
|---|---|---|
| `nasdaq` | QQQ | Nasdaq-100 (tech/high-beta leg) |
| `acwi` | ACWI | MSCI All-Country World (core equity) |
| `em` | EEM | MSCI Emerging Markets (cyclical leg) |
| `ust10y` | IEF | US 10Y Treasury (hedging-sleeve leg) |
| `gold` | GLD | gold (hedging-sleeve leg) |
| `cash` | BIL | cash (hedging-sleeve leg + fallback) — **BIL since the Nov 2026 cash-leg fix** (was synthetic constant-1.0 CASH, 0% return) |

`required_tickers()` returns the six real tickers; `run()` fails loudly
if the cash series is missing. The paper's backtest starts Dec 1927 on
index data; ours starts at first common ETF data (ACWI: 2008) — D1.
(`paa_full_ext` uses VGTSX for `acwi` and VFISX for `cash`; see §1.)

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for QQQ, ACWI, EEM, IEF, GLD
  (Yahoo); CASH synthesized as constant 1.0.
- **Yield-curve gate:** month-end (DGS10 − DGS3MO) spread from the
  repo's `data/treasury_inputs.csv` (via `ensure_cache` fallback);
  **inverted ⇔ spread < 0** (D2).
- **Signal calendar:** monthly. Tranche invest month-ends: **Jan / Apr
  / Jul / Oct**; the signal for an invest month m is the **prior
  month-end** `s = m − 1 calendar month` — always a quarter-end
  (Dec/Sep/Jun/Mar), giving a deliberate 1-month signal-to-invest
  delay (built for 12-month long-term capital-gains treatment).

## 4. Signal computation

Definitions on month-end closes (`pxm`):

- `mom12(t) = P_t / P_{t−12} − 1` (month-end closes).
- `uptrend(t) = P_t > mean(P_{t−11..t})` (12M moving average,
  inclusive; requires 12 valid observations).

**`_tranche_target(pxm, s, t, yc)`** — target weights summing to 0.25
for one tranche at signal s (risky = [QQQ, ACWI, EEM]):

1. `mom` = mom12 at s; `up` = uptrend at s. If any NaN → return all
   zeros (insufficient history: the tranche's 25% is zeros, not CASH —
   immaterial since CASH = 1.0 and this only hits the first invest month
   pre-trim; returns identical).
2. `ranked` = risky sorted by mom12 desc; `top2` = first two;
   `n_down` = number of risky in downtrend.
3. If `"trend"` not in steps (**mom_only**): top-2 at 0.125 each;
   done.
4. Yield-curve state: `yc_inv = (yc[s] < 0)` if the `yc` step is on and
   s is in the spread index.
5. **Hedging sleeve** (`_hedging_sleeve`, when `"hedging"` in steps):
   rank {GLD, IEF, CASH} by mom12 (cash mom = 0, cash always passes
   the trend filter); top-2 qualifying at 50% each **of the sleeve**;
   remainder cash. Applied:
   - if `yc_inv` or `n_down == 3` → the whole 0.25 tranche to the
     hedging sleeve;
   - elif `n_down == 2` → the lone uptrend asset at 0.125 + 0.125 to
     the hedging sleeve;
   - else → each top-2 pick: 0.125 if in uptrend, else its 0.125 sits
     in cash (**D3**: a top-2 pick that fails the trend filter when
     fewer than 2 of the 3 risky assets are in downtrend is left in
     cash — the paper says "omitted"; step 3's cash rule only covers
     the 2-or-3-downtrend cases).
6. Returns `(w_dict, cash_w)`; the caller adds `cash_w` into the
   tranche's CASH column so monthly targets sum to 1.0 (D4 — Oct 13
   2026 audit: previously the cash weight was silently dropped;
   identical returns since CASH is constant 1.0, but weights did not
   sum to 1).

**`run(price_df)`** — tranche bookkeeping over `months[12:]` (needs 13
months of history):

1. For each month-end m: if m.month ∉ {1,4,7,10} → carry the previous
   month's targets (no action).
2. At an invest month: signal s = prior month-end; the anniversary
   tranche (`_INVEST_MONTH_TO_TRANCHE[m.month]`) gets a full
   `_tranche_target` recompute; the other three tranches get a
   **stop-loss sweep** (if `"stoploss"` in steps): any risky holding
   with weight > 0 that is no longer in uptrend at s is sold to cash
   (proceeds sit in cash until that tranche's next annual rebalance —
   D4; the paper does not specify the parking asset). Stop-loss
   applies to the three risky equity legs only, not to hedging-sleeve
   holdings (D5).
3. Aggregate: `W[m] = Σ tranches` (each 0.25 → total 1.0 incl. the
   explicit CASH column).
4. Monthly targets forward-filled to daily (decision-date convention);
   trim the pre-signal period (first month with non-zero targets).
5. Portfolio returns computed **inside** `run()` as
   `port = (B.shift(1) * (X − 1)).sum(axis=1)` — the internal shift is
   part of this class's own accounting; the docstring states "the
   runner shifts by 1 day (no lookahead)". Returns
   `PragmaticAAResults(B, X, equity)` — **not** an `AlgoResult`.
6. D6: monthly forward-fill vs the paper's tranches-buy-and-hold-with-
   drift is a second-order difference at 25% per tranche. D7: no taxes
   modeled.

## 5. Portfolio construction

- Four annual 25% tranches; within a tranche the six-step stack
  decides the split. Fully invested counting the explicit CASH leg
  (monthly targets sum to 1.0 by construction).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Momentum ranking ties | `sort_values(ascending=False)` (pandas order) |
| Yield curve | Inverted ⇔ month-end spread strictly < 0 |
| Trend filter | Strict `P > MA12`; equality → downtrend |
| Hedging sleeve | Cash mom = 0, always passes the trend filter |
| Stop-loss | Strict: holding sold iff `not uptrend` at the sweep signal |

## 7. Yield-curve gate detail

`_load_yc()` reads `data/treasury_inputs.csv` (`spread` column,
month-end DGS10 − DGS3MO). If the file is missing/empty, falls back to
`ensure_cache("treasury_inputs.csv")`. Inverted (spread < 0) → the
tranche goes fully defensive via the hedging sleeve (§4.5).

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_days = 14 × 30 = 420` (note: days,
  not months — the only strategy in this batch using `min_history_days`).
- The signal loop starts at `months[12:]` (13 months of history for
  mom12 + MA12); the first invest month also needs its signal s in the
  index.
- Track record trimmed to the first month with non-zero targets.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** each tranche rebalances **annually** on its
  anniversary invest month-end (Jan/Apr/Jul/Oct); stop-loss sweeps on
  the other three tranches happen at the same invest month-ends
  (quarterly sweep months).
- **Signal → execution:** 1-month signal-to-invest delay by design
  (signal = prior quarter-end); monthly targets are decision-date
  forward-filled to daily and `run()` applies `B.shift(1)` for
  next-day execution. No lookahead.

## 10. Worked example

Tranche 0's anniversary: invest month-end Jan 2025, signal s = Dec
2024 month-end. mom12: QQQ +28%, ACWI +19%, EEM +11%; uptrends: QQQ and
ACWI up, EEM down (`n_down = 1`). `paa_full`: top-2 = QQQ, ACWI, both
in uptrend → QQQ 0.125, ACWI 0.125 (of the 25% tranche). If instead the
curve were inverted at s → the whole 0.25 goes to the hedging sleeve
(e.g. GLD/IEF top-2 by mom12 → 0.125 each). Meanwhile tranches 1–3 get
a stop-loss sweep at s: any risky holding that flipped to downtrend is
sold to CASH.

## 11. Reference results (for validation, not for fitting)

Not recorded in docstring — re-run before quoting. (No
strategy-specific validation file; see the paper map and full library
run.)

**Extended mode (runner path, verified Nov 24, 2026):**
`paa_full_ext` 2006-01-31 → 2026-11-23: **CAGR 8.49% / Sharpe 0.72 /
MaxDD −19.93%**, vs original `paa_full` 8.93% / 0.72 / −19.56% over
2009-04-30 → 2026-11-23 (same end). Overlap-window proxy cost −0.79pp
CAGR, +0.37pp MaxDD. (Audit proof Sharpe was 0.71 — 0.01 =
Sharpe-definition rounding; CAGR and MaxDD match exactly.)

**Honest-limit mode (same runner-path verification):**
`paa_full_ext_gcf` 2004-08-02 → 2026-11-23: **CAGR 10.21% / Sharpe
0.83 / MaxDD −21.50%**. Earliest honest start (binder EEM, Apr 2003);
gold leg is GC=F futures, not a bullion ETF, for the whole window.

The paper's published figures (Dec 1927–Aug 2023, index data —
**the paper's, not ours**): full stack 10.73% CAR / 0.93 Sharpe /
−23.98% MaxDD (pre-stop-loss ~−38%). Step attribution (from source):
momentum-only −67.31% → +trend −41.45% → +cash −39.26% → +YC (vol
13.04% → 11.95%) → +hedging (Sharpe 0.86 → 0.90) → +stop-loss
−23.98%. Mechanism: annual tranches cannot exit fast enough in
waterfall declines (1987-style single-day −20% events are the stated
limit of a quarterly/monthly system); the stop-loss converts
year-long rides into quarter-long ones.

## 12. Known deviations from the source (per docstring, D1–D7)

1. **D1:** ETF proxies (QQQ/ACWI/EEM/IEF/GLD) for the paper's index
   universe; our window starts at first common ETF data (ACWI: 2008)
   vs the paper's Dec 1927.
2. **D2:** yield-curve signal from `data/treasury_inputs.csv`
   month-end spread; inverted ⇔ spread < 0.
3. **D3:** top-2 pick failing the trend filter with <2 downtrends →
   cash (paper says "omitted").
4. **D4:** stop-loss proceeds sit in cash until the tranche's next
   annual rebalance (paper unspecified); cash sleeve tracked
   explicitly in the synthetic CASH column so targets sum to 1.0
   (Oct-13 audit fix).
5. **D5:** stop-loss applies to the three risky equity legs only.
6. **D6:** monthly targets forward-filled to daily (repo TAA
   convention); the paper's tranches buy-and-hold with drift —
   second-order at 25% per tranche.
7. **D7:** no taxes modeled (the paper's motivation, not its backtest).

## 13. Pseudocode

```
INPUT: daily closes QQQ, ACWI, EEM, IEF, GLD; CASH = 1.0; yc = month-end (DGS10-DGS3MO)
pxm = month-end closes
mom12 = pxm/pxm.shift(12)-1; uptrend = pxm > rolling(12).mean()
INVEST = {1:0, 4:1, 7:2, 10:3}; tranches = [zero x4]
for each month-end m in pxm.index[12:]:
    if m.month not in INVEST: W[m] = W[prev]; continue
    s = m - 1 calendar month                       # prior quarter-end
    tw, cash_w = tranche_target(pxm, s)            # §4, sums to 0.25
    tranches[INVEST[m.month]] = tw + cash_w->CASH
    if stoploss on:
        for other tranches: risky holdings with !uptrend[s] -> sold to CASH
    W[m] = sum(tranches)                           # sums to 1.0
B = W ffill'd to daily (decision-date); trim pre-signal
port = (B.shift(1) * (X-1)).sum(axis=1); equity = cumprod(1+port)
return PragmaticAAResults(B, X, equity)
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period, `dropna(how="any")`) applies
to the price panel handed to `run()`. **PANEL_UNIVERSE (Nov 24,
2026):** the class sets `self.PANEL_UNIVERSE = set(self.required_tickers())`
so the runner trims to the mode's own tickers — without it
`paa_full_ext` was silently truncated to the 2009 window in the
FILE_FILTER trial (runner's per-run ticker discovery merges every
mode's tickers in the file). Note `run()` has a custom
signature returning `PragmaticAAResults`, not `AlgoResult`; the runner
consumes `.B` from it. Cash is BIL, held explicitly (Nov 2026
cash-leg fix — the old "CASH synthesized as constant 1.0" line is
superseded; see §1).

## 15. Notes for builders

- `DATA_SOURCES`: yahoo `[ACWI, EEM, GLD, IEF, QQQ]`; csv
  `[treasury_inputs.csv]`; CASH is synthetic (never downloaded).
- No `PRICE_TYPE` set on this class (it does not use the standard
  `run_daily_direct` path); `min_history_days = 420`.
- `__main__` is a construction smoke test only (no backtest).
- Web source archived per the Oct-17 rule:
  `docs/literature/web/pragmaticaa-quantpedia/paper-page.pdf`.
