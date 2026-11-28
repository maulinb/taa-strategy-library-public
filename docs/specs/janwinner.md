# JANWINNER (BestFolio "Last year's best funds, bought every January") — Builder-Grade Spec

**File:** `research/sandbox/sandbox_strategy_janwinner.py` (class `JanWinner`)
Source: BestFolio blog, "Last year's best funds, bought every January: a
member's momentum rule, tested", published 2026-10-22, updated 2026-10-23.
https://bestfolio.app/blog/last-years-best-funds-momentum-rule
Labeled reconstruction: the source publishes the complete rule and headline
numbers for three fund groups; the US-sectors group is replicated exactly
(the 9 original SPDR sectors), the countries group is a labeled
reconstruction (fund list not published), and the Fidelity group is
data-blocked (mutual funds, not in repo). The source's own verdict is an
honest negative — and it replicates on our data.

## Panel contract

PIT_MANAGED_UNIVERSE. The strategy ignores the runner's panel and loads its
own data: `data/sector_etf_prices_11.parquet` (sectors group),
`data/country_etf_panel.parquet` (countries group, `Adj Close` level), and
`data/taa_prices.csv` (VFISX Treasury leg). No panel trimming is applied by
the runner (the PIT-managed exemption), because the strategy manages its own
universe and warmup.

## Universe

- US sectors (exact): the 9 original SPDR Select Sector ETFs — XLB, XLE,
  XLF, XLI, XLK, XLP, XLU, XLV, XLY — from
  `data/sector_etf_prices_11.parquet` (adjusted closes, from 1998-12-22).
  XLC (2018) and XLRE (2015) are excluded: in 2000 there were only these 9.
- Countries (labeled reconstruction, D2): 12 ex-US country ETFs with data
  from 1998-01-02 (EWA, EWC, EWG, EWH, EWI, EWJ, EWL, EWN, EWP, EWQ, EWS,
  EWU) plus SPY as the US leg = 13 funds, from
  `data/country_etf_panel.parquet` (`Adj Close`). The 1996 iShares vintage
  set has 14 ex-US funds (also EWD Sweden, EWW Mexico); EWD is dropped as
  the arbitrary 14th. BestFolio's exact 13th fund is unidentified.
- Treasury leg (D3): VFISX (Vanguard Short-Term Treasury, from 1991-10-28
  in `data/taa_prices.csv`) stands in for VGSH/VSGBX — same fund family
  and economics. BIL (2007) and SHY (2002) do not cover the 1998/2000
  starts.
- Fidelity group (D4): NOT BUILT — the 7 Fidelity Select sector mutual
  funds are not in the repo.
- Prices are adjusted closes, used as the total-return proxy (dividends
  reinvested, as published). Datetime keys normalized to datetime64[ns].

## Signals (annual — first trading day of January)

1. **Ranking.** On the first trading day of January of year Y, rank the
   group's funds on last year's total return:
   `ret = P(last trading day of Y-1) / P(last trading day of Y-2) - 1`.
   Funds missing either year-end price are excluded. For the countries
   group in January 1999 only: the panel starts 1998-01-02, so the
   1998-01-02 close stands in for the 1997 year-end (one trading day of
   difference; D5). The proxy applies only when the panel starts within
   January of year Y-1, so the sectors group cannot trade in January
   1999 (panel starts 1998-12-22) and first trades January 2000, as
   published.
2. **Entry.** Buy the top N (N = 1, 2, or 3) equally weighted, with 50% of
   total portfolio value; the other 50% stays in VFISX. Entry at the
   first-trading-day close; that close is the stop reference ("January
   price").
3. **Stop.** Each subsequent close, if a held fund closes at or below
   65% of its January price, sell it at the NEXT close; proceeds go to
   the VFISX sleeve until January. The stop is not checked on the entry
   day. A pending stop is superseded by the next January rebalance.
4. **January reset (default).** Every January both sleeves go back to
   50/50. **Refill variant** (`janwinner_sectors_top2_refill`): winners
   are never trimmed — if the risky sleeve is above 50%, it stays; the
   Treasury leg only refills the risky sleeve up to 50% when it has
   fallen below.
5. **Costs.** 10 bps on the risky-half value at each January rebalance
   and 10 bps on each stop-sale's proceeds (D6).

## Modes (8)

| Mode | Group | Top N | Stop | Reset |
|---|---|---|---|---|
| janwinner_sectors_top2 | sectors | 2 | yes | 50/50 |
| janwinner_sectors_top1 | sectors | 1 | yes | 50/50 |
| janwinner_sectors_top3 | sectors | 3 | yes | 50/50 |
| janwinner_sectors_top2_nostop | sectors | 2 | no | 50/50 |
| janwinner_sectors_top2_refill | sectors | 2 | yes | refill-only |
| janwinner_countries_top2 | countries | 2 | yes | 50/50 |
| janwinner_countries_top1 | countries | 1 | yes | 50/50 |
| janwinner_countries_top3 | countries | 3 | yes | 50/50 |

## Validation (run 2026-10-25)

Published vs ours (top-2 + stop, reset 50/50):

| Group | Published CAGR / MaxDD | Ours CAGR / MaxDD | Verdict |
|---|---|---|---|
| US sectors (2000→) | 5.8% / -30.2% | 5.32% / -30.19% (5.45% from first trade) | MaxDD exact; CAGR -0.35 pp |
| Countries (1998→) | 4.0% / -30.4% | 4.01% / -29.44% (first trade Jan 1999) | CAGR exact to 0.01 pp |
| Sectors top-1 / top-3 | 5.0–6.0% range | 6.02% / 4.77% | top-3 just below range |
| Countries top-1 / top-3 | 3.1–4.3% range | 4.11% / 3.81% | inside range |
| Stop cost (sectors) | 0.2–0.5 pp/yr | 0.15 pp/yr (5.47% no-stop vs 5.32%) | direction ✓ |
| Refill (sectors) | 7.2% / -38.8% (peak risky 90.6%) | 5.73% / -36.00% (peak 73.9%) | direction ✓, magnitude partial |
| Sectors SPY-half / EW-all | 5.9% / -26.9% ; 6.1% / -26.1% | 5.72% / -26.95% ; 5.97% / -26.12% | ✓ |
| Countries SPY-half / EW-all | 6.4% / -26.9% ; 5.9% / -30.5% | 6.08% / -26.95% ; 5.18% / -31.15% | close (window/group diffs) |

Winner persistence (ours): best sector fund beat the group average the next
year 11/26 years (published 10/26), mean excess +2.22 pp/yr (published 0.0
— count matches, mean differs; flagged, not tuned). Countries: 13/26, mean
-0.49 pp/yr (published 9/28, -6.0 pp/yr — direction agrees; group is a
labeled reconstruction).

**Verdict: the source's honest negative REPLICATES.** The momentum sleeve
trails both plain versions in both groups (sectors 5.32% vs 5.72% SPY-half /
5.97% EW-all; countries 4.01% vs 6.08% / 5.18%) and falls further. HOLD —
documented negative; do not promote as a return engine without Maulin's
explicit direction.

## Execution / warmup

- Daily sleeve simulation (not month-end): January ranking uses year-end
  closes; the stop is checked on daily closes. The first January trade
  needs two year-ends of data (sectors: Jan 2000; countries: Jan 1999 via
  the D5 proxy). Before the first trade the portfolio is 100% VFISX.
- `run()` returns `JanWinnerResults` with `B` (daily weights: funds +
  VFISX + CASH 0), `X` (1 + daily returns), `equity`, `stops` (fund,
  trigger date, sale date, proceeds), `jan_trades`.
- Standalone: `python3 research/sandbox/sandbox_strategy_janwinner.py`
  prints all 8 modes plus the four benchmarks (SPY-half and EW-all per
  group, same 50% Treasury reset).
