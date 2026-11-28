# Algorithm Strat: Trigger Ratchet (triggerratchet)

Source: BestFolio blog, "Buying leverage after a crash: a retiree's rule,
tested back to 1928", published 2026-10-28, rules as of 2026-10-25.
https://bestfolio.app/blog/trigger-ratchet-leverage-after-a-crash
Rule author: Zack Hughes (YouTube "Zack Going FIRE"); BestFolio
independently re-tested it in its own simulator on Hughes's code and data
(reproduced his main result to within 0.04%) and then on its own data.
NOT a paper — attribution must say so on promotion.
Literature: `docs/literature/web/bestfolio-trigger-ratchet/` (source.md +
page text ONLY — no paper-page.pdf; PDF capture vs waiver still open).
Build: `strategy_triggerratchet.py` (root copy of the sandbox build;
sandbox file retained). Simple base only — Hughes's 13-fund portfolio
was NOT built.
Status: promotion package prepared (root copy, uncommitted; paper-map
row, README count, and PROMOTED.md held for the parent). Verdict:
PARTIAL — the rule is implemented faithfully, including the post-F1-fix
per-sleeve quarterly top-up, and the monthly reconstruction reproduces
the article's episode dates and the direction of every published
comparison, but the daily window (2002-2026) is too short and too
bull-market-dominated to replicate the 1928-2026 headline figures, and
on that window the trigger UNDERPERFORMS the no-trigger base on
terminal wealth ($18.45 vs $27.89) because the no-trigger base's 5% 3x
sleeve drifted to 68% of the portfolio by Nov 2021. The trigger still
cut MaxDD (-52.97% vs -61.42%) and won the spending leg.

## Data

- Daily modes: `data/taa_prices.csv` (daily Yahoo adjusted closes;
  registered builder `pull_taa_prices.py`). Window 2002-07-30 (IEF
  inception, the last leg to exist) to 2026-10-28 (6,101 sessions).
- Legs: SPY (S&P 500 total return), IEF (7-10y Treasuries — the article
  says "US bonds" with no duration; IEF is the closest liquid in-panel
  proxy), IJS (US small value), 3x growth sleeve = real TQQQ from
  2010-02-11, SYNTHETIC 3x QQQ before (3x daily QQQ return − 2x ^IRX
  13-week T-bill rate − 0.95%/yr expense drag). Trigger signal: ^GSPC
  daily closes (price index, as the article uses "the S&P 500 index as
  the trigger"). CPI for inflation-adjusted withdrawals: FRED CPIAUCSL
  (`data/eqercarry_us_cpi.csv`, 1947-01 to 2026-09), forward-filled to
  daily.
- Monthly reconstruction (validation harness only, NOT a mode):
  1953-04 to 2023-09 (845 months). S&P 500 total return from Shiller
  (`data/shiller_ie_monthly.parquet`: (P + D/12)/P_prev − 1 — D is the
  ANNUAL dividend per share, so D/12 is the monthly dividend; using full
  D each month fabricates ~5%/mo and was caught during this build);
  small value = French SMALL HiBM; growth = French BIG LoBM
  (`data/french_6port_2x3_monthly.parquet`); 3x sleeve = 3x BIG LoBM −
  2x TB3MS (borrowing at the short rate, no expense ratio); bonds =
  SYNTHETIC constant-maturity 10y Treasury total return from GS10
  (y/12 − 7.5·Δy, duration 7.5); CPI = FRED CPIAUCSL. GS10 starts
  1953-04 (window start), Shiller ends 2023-09 (window end). The
  1929-1936 trigger episode — the largest driver of the published
  $45,641 — is OUTSIDE this window.
- No new cache files were created. Japan falsification NOT re-run (no
  Nikkei series in the repo).

## Signals (DAILY — deviation from the library's month-end convention)

The trigger is a state machine on the S&P 500 (^GSPC) close vs its
reference high:

- OFF: reference high = expanding maximum close since the last exit.
  If close ≤ 0.80 × reference high → engage at level 2 (sleeves 10%);
  if close ≤ 0.60 × reference high → engage directly at level 3
  (sleeves 20%).
- ON: reference high frozen. If close falls to ≤ 0.60 × reference high
  while at level 2 → upgrade to level 3. If close ≥ reference high →
  exit (new high). If 7 years pass since engagement with no new high →
  exit; the reference high then resets to the highest close of the
  previous 12 months (252 sessions daily / 12 months monthly), per the
  article — this is the case that re-fired six days later in Japan.
- Quarterly top-up (corrected, post-F1 fix 2026-10-29): on the last
  trading day of Mar/Jun/Sep/Dec, while engaged, each sleeve is raised
  to its level target ONLY if it is below target; a sleeve above target
  is left untouched (never trimmed). The total increase is funded from
  SPY/IEF pro-rata from their current weights. If neither sleeve is
  below target, no trade is made. (The previous spec sentence "top both
  sleeves back to target" described the old, non-paper-faithful code
  and is superseded.)
- Engage/upgrade/exit set the portfolio to fixed target weights (see
  Modes). Between events the portfolio drifts — there is NO periodic
  rebalancing of the base.
- Execution: a target decided at close t executes at close t+1, so it
  first earns day t+2's return (lag=2, primary — the article's "trade at
  the next day's close", literally). lag=1 (next-open approximation) is
  reported as a sensitivity and changes results only slightly here
  (trig_nowd $18.20 vs $18.45).
- Spending (spend modes): at each month-end, withdraw (rate/12) ×
  starting value × CPI_t/CPI_0, where rate = 7% base, 5% while engaged
  at level 2, 4% while engaged at level 3. Deducted from total equity
  (pro-rata sale — the article sells overweight funds first, M1-style;
  the difference is second-order for portfolio value and is labelled).
  A payment is missed when equity < amount; once equity hits zero the
  mode is ruined and all remaining payments count as missed.

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Holdings |
|---|---|---|
| `trig_nowd` | Trigger on 54/36/5/5 base, no withdrawals (cleanest validation target) | SPY / IEF / TQQQ-or-synthetic-3x-QQQ / IJS |
| `trig_spend` | Trigger + Zack spending rule 7%→5%→4% inflation-adjusted, month-end withdrawals | SPY / IEF / TQQQ-or-synthetic-3x-QQQ / IJS |
| `base_nowd` | Same 54/36/5/5 base, NO trigger, no withdrawals | SPY / IEF / TQQQ-or-synthetic-3x-QQQ / IJS |
| `base_spend` | Same base, NO trigger, Zack spending rule | SPY / IEF / TQQQ-or-synthetic-3x-QQQ / IJS |
| `bench_6040` | 60/40 SPY/IEF benchmark, monthly-rebalanced, no trigger, no withdrawals | SPY / IEF |

### Per-mode parameters — all modes

| Parameter | Value | Source status |
|---|---|---|
| Base weights | 54% SPY / 36% IEF / 5% LEV / 5% SV | Article, simple base |
| Level-2 weights | 48% SPY / 32% IEF / 10% LEV / 10% SV | Article (-20% trigger) |
| Level-3 weights | 36% SPY / 24% IEF / 20% LEV / 20% SV | Article (-40% trigger) |
| Trigger levels | -20% / -40% vs reference high | Article |
| Exit | New S&P 500 high OR 7 years from engagement | Article |
| Post-7y reference | Highest close of previous 12 months | Article |
| Top-up | Quarterly (quarter-end), sleeves to target if below; never trim while on | Article |
| Spending rates | 7% / 5% / 4% of starting value/yr, inflation-adjusted | Article (Zack) |
| Withdrawal timing | Month-end | Article |
| Execution | Trade at next day's close (lag=2 primary; lag=1 sensitivity) | Article methodology note |
| Reference high (non-7y case) | Expanding max since last exit | INFERRED — article never states it explicitly; reproduces the article's episode dates |
| Bond leg | IEF daily; synthetic 10y CMT (duration 7.5) monthly | INFERRED — article says "US bonds", no duration |
| Base rebalancing | None (drift; only trigger events reset weights) | INFERRED — article specifies no periodic rebalance |
| 3x sleeve pre-2010 (daily) | Synthetic 3x QQQ − 2x ^IRX − 0.95%/yr | CONSTRUCTED, labelled SYNTHETIC |
| 3x sleeve (monthly) | 3x French BIG LoBM − 2x TB3MS, no expense ratio | CONSTRUCTED, labelled SYNTHETIC (article's own pre-1985 sleeve is the same idea on a growth-stock index) |

## Portfolio construction

Weights drift with returns between events; engage/upgrade/exit set the
fixed target weights above; quarterly top-ups raise below-target sleeves
to target and leave above-target sleeves untouched (funded pro-rata
from SPY/IEF). The 5% sleeves are
therefore 5% only right after a reset. Measured drift on the daily
window: the no-trigger base's LEV sleeve reached 68% of the portfolio by
2021-11-19 (TQQQ ~36x from Feb 2010); the trigger version's resets kept
it at 10% on the same date. Any promotion must carry this: the "5%
sleeve" language understates the realised leverage of the no-trigger
base by an order of magnitude over a long bull market.

## Validation (post-F1 fix, 2026-10-29)

### Daily modes, 2002-07-30 to 2026-10-28 (6,101 rows, lag=2, next-close fill)

| Mode | CAGR | Sharpe | MaxDD | MAR | $1 → |
|---|---|---|---|---|---|
| `trig_nowd` | 12.80% | 0.672 | -52.97% | 0.242 | $18.45 |
| `base_nowd` | 14.74% | 0.642 | -61.42% | 0.240 | $27.89 |
| `trig_spend` | 7.83%* | 0.672 | -57.15% | 0.137 | $6.20 |
| `base_spend` | 6.22%* | 0.642 | -63.67% | 0.098 | $4.31 |
| `bench_6040` | 8.51% | 0.827 | -32.17% | 0.265 | $7.22 |

\* CAGR for spend modes is net of withdrawals (equity path), Sharpe is on
gross daily returns. Both spend modes: 0 missed payments on this window.

Trigger episodes (daily): 2008-07-09→2013-03-28 (L3), 2020-03-12→
2020-08-18 (L2), 2022-06-13→2024-01-19 (L2). The 2008-2013 dates match
the article (20% sleeves in October 2008, new high March 2013).
lag=1 sensitivity: trig_nowd 12.73% / 0.666 / -52.83% / $18.20.

### Monthly reconstruction, 1953-04 to 2023-09 (validation harness only)

$1 → $4,187.96 with trigger (CAGR 12.57%, MaxDD -44.14%) vs $3,122.29
without (CAGR 12.11%, MaxDD -55.99%). Published (1928-2026): $45,641 vs
$9,891 — NOT matched (different window; the 1929 episode is excluded
here; see Known discrepancy below). Episodes: 1962-06→1963-09 (L2), 1970-05→1972-03 (L2),
1974-02→1980-07 (L3), 1987-11→1989-07 (L2), 2001-03→2007-05 (L3),
2008-09→2013-03 (L3), 2022-10→2023-09 (L2, open at panel end). The
1973-1980, 2001-2007 and 2008-2013 episodes match the article's shaded
bands (monthly engagement lags the daily one by a month at the 1973-74
boundary: Feb 1974 vs the article's 1973 start).

### Retirement test (30y, quarterly starts, $1M)

| Rule | Ours, with trigger (n=159, starts 1954-1993) | Ours, without | Published, with (n=276, 1928-1996) | Published, without |
|---|---|---|---|---|
| 4%/yr | 100.0% | 94.3% | 100% | 100% |
| 5%/yr | 98.1% | 73.0% | 93% | 84% |
| Zack 7%→5%→4% | 70.4% | 48.4% | 85% | 74% |

Direction matches the article on every row (trigger helps, by +5.7pp /
+25.1pp / +22.0pp). The 5% rate on this window (98.1%) now runs ABOVE
the published 93% and Zack's rule (70.4%) still runs below the
published 85% — both gaps are window-mix effects (159 starts,
1954-1993, vs 276 starts, 1928-1996) plus the 10y-CMT bond proxy
(duration 7.5, harsher than an aggregate fund in the 1970s
rising-rate era), not a claim of beating the paper.

### Monte Carlo (shuffled 5-yr blocks, 30y paths, 5% fixed, 200 paths, seed 42)

With trigger 95.0% vs without 88.5%. Published (Zack's MC): 78.8% vs
66.7%. Direction matches; levels are higher because shuffling destroys
the secular inflation-regime sequencing that kills retirements.

### Known discrepancy — headline NOT reproduced

Paper result (article, simple base, no withdrawals, 1928-2026):
$1 → $45,641 with trigger vs $9,891 without; retirement (276
thirty-year retirements, quarterly starts 1928-1996, $1M) 5%/yr 93%
vs 84%, Zack 85% vs 74%; Monte Carlo 78.8% vs 66.7%.
Post-F1-fix results in this build: daily 2002-2026 lag=2 trig_nowd
12.80%/0.672/-52.97%/$18.45 vs base_nowd 14.74%/0.642/-61.42%/$27.89;
trig_spend $6.20 vs base_spend $4.31 net, 0 missed. Monthly
1953-2023: $4,187.96 vs $3,122.29; retirement 5% 98.1% vs 73.0%,
Zack 70.4% vs 48.4%.
$45,641 is NOT matched, with causes in order: (i) window — no
1929-1936 episode in this harness, monthly starts 1953, daily starts
2002; (ii) daily-window LEV drift in the no-trigger control (5%
sleeve drifted to ~68% by Nov 2021) vs trigger resets near target,
so the daily win is drawdown not terminal wealth; (iii) IEF /
synthetic-TQQQ / synthetic-CMT proxies and pro-rata withdrawals;
(iv) monthly harness is an approximation, not the daily rule.
Direction matches on the monthly window; 5% retirement on this window
(98.1%) runs above published 93% and Zack (70.4%) below published
85% — both window-mix effects (159 starts 1954-1993 vs 276 starts
1928-1996), not a claim of beating the paper. Simple base only:
Hughes's 13-fund portfolio was NOT built.

### Published figures NOT re-tested here

- 1930-32 fall (-84% with trigger vs -70% without): window outside all
  repo data. Do NOT quote as this build's number.
- Japan 1990 falsification (3%/yr: 32% vs 77%): no Nikkei series in the
  repo.
- January 2000 retiree on the 13-fund portfolio ($1.44M on Hughes's
  data, $0 / 10 missed payments on corrected data): the 13-fund
  portfolio was deliberately NOT built (BestFolio declined to add it;
  3/4 of funds launched 2023).

## Overlap with the existing library

No existing strategy implements a drawdown-triggered leverage ratchet.
Nearest neighbours: Bamboo+ / Bamboo++ (mentioned in the article —
leverage after a 15% fall but only once momentum turns positive) is not
in the library as far as this build checked; `sandbox_strategy_cashtrigger.py`
is a cash trigger, not a leverage ratchet. The spending leg overlaps the
HAA weekly email's withdrawal mechanics only in the trivial sense that
both withdraw monthly.

## Promotion recommendation

Promotion package prepared for the parent's call (root copy, paper-map
row drafted, not committed). The build is faithful — including the
post-F1-fix per-sleeve top-up — and the validation is honest, but the
headline claim ($45,641 vs $9,891) cannot be reproduced from repo data
— the 1929 episode is unreachable — and on the only daily window
available the trigger loses on terminal wealth. What the build DOES
establish: the rule is implementable exactly as stated, its episode
dates reproduce, it cuts drawdown on both windows, and it improves
retirement success rates on the long monthly window by +25.1pp at 5%
and +22.0pp on Zack's rule. Promotion must carry the drift caveat
(the 5% sleeve becomes 68% by drift in the no-trigger base), the
window caveat, the known-discrepancy annotation above, and the
article's own corrections C1/C2. Scope flag for the parent: all 5
modes are kept as validated (trig_spend/base_spend are the
spending-leg case); whether promotion means the whole file or only
the spending modes is still an open parent decision — this package
does NOT trim modes on its own.
