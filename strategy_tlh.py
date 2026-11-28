#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Chaudhuri, Burnham & Lo (2020, FAJ) + Israelov & Lu (2022, SSRN 4152425) tax-loss harvesting frameworks
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: TLH with drawdown triggers: harvest only if loss ≥ threshold; stock-level 5% threshold.
  - Our deviations: ETF/stock-level implementation of the papers' threshold algorithms.
  - Validation: Stock-level 5% threshold: $71,162 saved (2015-2026, $1M+$10k/mo; survivorship bias labeled)
  - Added 2026-10-10: tlh_carryaware mode (original synthesis, not from the
    papers above) — realistic IRS loss-utilization accounting with a
    carryforward cap that pauses harvesting; see PAPER-UNIQUE ITEMS.
  - Added 2026-10-10: tlh_wf_econ / tlh_wf_econ_10pct modes — Wealthfront-style
    economic filter. From their whitepapers
    (https://research.wealthfront.com/whitepapers/tax-loss-harvesting/ and
    https://research.wealthfront.com/whitepapers/stock-level-tax-loss-harvesting/):
    harvest only when the tax benefit (loss x ST/LT rate) outweighs the
    trading cost (bid-ask spread) plus an opportunity cost; substitute ETF
    held >= 30 days; daily lot evaluation. OUR implementation choices
    (labeled, not from the whitepapers): 2bp spread for these ETFs;
    opportunity cost closed form 0.5*sigma_d*sqrt(21)*MV*rate (their opp-cost
    is the option value of waiting for a larger decline, parameterized by
    expected return and volatility -- ours is a simplified vol-proportional
    proxy); monthly scan (Israelov: daily adds nothing over monthly); the
    filter used as a harvest gate, not a full portfolio optimizer.
  - Added 2026-10-10: tlh_etf_frec_compare -- Frec (2023) 30-day
    swap-out-and-rebuy applied at ETF level ("Direct indexing vs ETF: Which
    tax-loss harvesting strategy yields better results?", frec.com): sell the
    ETF sleeve, hold proceeds in cash 30 days, rebuy the SAME ETF -- instead
    of swapping to the correlated-but-not-identical alternate. Head-to-head
    vs tlh_10pct on the replacement method: does substitute-ETF tracking
    error cost more than 30 days out of the market? Labeled reconstruction.

Tax-Loss Harvesting with Drawdown Triggers
===========================================
Combines two published TLH frameworks:

1. Chaudhuri, Burnham & Lo (2020), Financial Analysts Journal 76(3):99-108.
   "An Empirical Evaluation of Tax-Loss-Harvesting Alpha."
   - TLH on 500 largest CRSP stocks, 1926-2018
   - Tax alpha 1.08%/yr before costs; 0.82%/yr with wash-sale constraint
   - Key finding: alpha concentrates in high-volatility/down markets
     (drawdowns are the harvestable regime)

2. Israelov & Lu (2022), SSRN 4152425.
   "Optimized Tax Loss Harvesting: A Simple Algorithm and Framework."
   - Threshold algorithm: harvest only if loss >= threshold
   - e.g., don't harvest monthly unless position down >= 10%
   - Daily scanning offers "virtually no advantage" over monthly

Implementation: ETF-pair harvesting (avoids wash sales by swapping to
a correlated-but-not-substantially-identical ETF).

Pairs:
  SPY <-> VV (S&P 500)
  QQQ <-> SCHG (large growth)
  IWM <-> SCHA (small cap)
  VEA <-> SCHF (developed ex-US)
  AGG <-> SCHZ (bonds)

Tax lots tracked with cost basis; harvest when lot drawdown >= threshold.
Tax alpha = realized_losses * tax_rate, reinvested.

Modes:
  tlh_5pct    - harvest at >= 5% lot drawdown (aggressive)
  tlh_10pct   - harvest at >= 10% lot drawdown (Israelov threshold)
  tlh_15pct   - harvest at >= 15% lot drawdown (conservative)
  tlh_carryaware - carryforward-aware (original synthesis, 2026-10-10): losses
    banked in a carryforward; each December offset up to $50k external gains
    + $3k ordinary income (IRS Topic 409), rest carried forward; harvesting
    pauses when carryforward >= 5yrs of usable capacity. Reports USABLE
    savings, not nominal loss x rate.
  tlh_wf_econ - Wealthfront economic filter only (no fixed threshold):
    harvest iff loss x rate > spread cost + opportunity cost; substitute
    held >= 30 days
  tlh_wf_econ_10pct - Israelov 10% threshold AND economic filter (both gates)
  tlh_etf_frec_compare - Frec 30-day rebuy at ETF level: sell, hold cash 30
    days, rebuy same ETF (vs pair-swap). Head-to-head vs tlh_10pct.

Assumptions:
  A1: ETF pairs are "not substantially identical" (avoids wash sale).
  A2: 35% short-term / 15% long-term rates (Chaudhuri); lots <1yr = ST.
  A3: Monthly scanning (Israelov: daily adds nothing).
  A4: Tax savings reinvested immediately.
  A5: No transaction costs (Chaudhuri reports both; we report pre-cost).
  A6 (tlh_carryaware): external gains assumed ST @35%; ordinary-income offset
    valued at 35% (simplification); gains budget/ordinary limit/carry cap are
    user-settable via constructor kwargs.

ALGORITHM INTUITION:
  ETF-pair tax-loss harvesting that banks losses into a carryforward balance: harvested losses offset up to $50k of external gains plus $3k of ordinary income each December (IRS Topic 409), with the remainder carried forward indefinitely. 10% threshold, 5x cap.

WHEN IT WORKS:
  Investors with regular external capital gains (fund distributions, property sales, RSU sales): the carryforward balance gets consumed every December and the harvested losses convert to real tax savings.

WHEN IT DOESN'T:
  Investors with no external gains: the carryforward balance grows forever and the 'tax alpha' is never realized — the backtest's harvested-loss total overstates the economic value. The $50k gains budget, 5x cap and 35% rate are our choices, not a paper's.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.
  tlh_carryaware (2026-10-10, original synthesis): NOT from any paper. The
  base modes assume every harvested $ of loss is immediately worth
  loss x rate; carryaware instead models IRS loss-utilization rules
  (offset gains, then $3k/yr ordinary income, indefinite carryforward) and
  pauses harvesting when the carryforward exceeds 5 years of usable capacity.
  The 5x cap and $50k default gains budget are our choices, not literature
  values — tune via constructor kwargs.
  Note: usable savings can EXCEED nominal loss x rate. Nominal values each
  harvested loss at its own ST/LT character (35%/15%); usable values losses
  against external ST gains at 35% (A6). Economically defensible — harvested
  losses are fungible against gains — but it is a modeling choice, labeled.
  tlh_wf_econ / tlh_wf_econ_10pct (2026-10-10): the filter CONCEPT (benefit
  vs spread + opportunity cost, >=30d substitute hold) is from Wealthfront's
  whitepapers; the NUMBERS are ours — 2bp spread, opp_cost =
  0.5*sigma_d*sqrt(21)*MV*rate, monthly scan. Their published opp-cost is
  the option value of waiting for a larger decline (expected return + vol
  parameters); ours is a simplified vol-proportional proxy. Not a full
  alpha*TaxAlpha - TE^2 optimizer.
  tlh_etf_frec_compare (2026-10-10): Frec's swap-out-and-rebuy applied to ETF
  sleeves. 25-trading-day cash hold at 0% (~35 calendar days, safely outside
  the 30-day wash-sale window; not rounded to month-end, rebuys execute
  daily); the sleeve's pair alternate is never touched. Weight
  normalization changed to divide by total portfolio value (sleeves + cash)
  so cash periods are not overstated -- byte-identical to before when cash
  is zero. ST/LT rate uses the existing holding-days simplification.

DRAWDOWN ANATOMY:
  N/A — infrastructure/analysis tooling, not an investable strategy.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific validation (2026-10-10, $1M start, no contributions,
    2011-07-14 -> 2026-10-09): tlh_5pct 12.75%/0.79/-30.78% ($43,127 tax);
    tlh_10pct 13.63%/0.82/-29.33% ($37,036); tlh_15pct 13.64%/0.83/-29.44%
    ($27,618); tlh_carryaware 13.70%/0.83/-29.05% ($36,721 usable =
    nominal; carryforward fully absorbed by the $50k/yr + $3k budget, so
    the cap never bound on this window — the mode's gate matters when
    losses are large relative to the gains budget).
    Wealthfront-filter modes (2026-10-10, $1M start, 2015-01-02 ->
    2026-10-09, data/tlh_new_modes_validation.csv): tlh_10pct
    13.07%/0.80/-28.23% ($3,650 tax, 0.10%/yr yield — diversified ETF
    sleeves rarely drop 10% below cost in this bull window);
    tlh_wf_econ 12.81%/0.79/-28.41% ($14,596, 0.25%/yr — the filter with no
    cost-benefit test); tlh_wf_econ_10pct identical to tlh_10pct (the filter
    never blocked a 10%-triggered harvest: 2bp spread + vol-proportional
    opp-cost are small vs $7k+ tax values).
    Frec mode (same window/setup): tlh_etf_frec_compare 13.59%/0.83/-29.20%
    ($29,918 tax, -19% vs pair-swap at the same 10% threshold: the pair-swap
    stays invested so every dip is harvestable; the rebuy mode's ~5-week
    cash hold misses continued declines, partly offset by dodging drawdown
    via the cash delay. At ETF level the substitute-ETF tracking error costs
    less than 30 days out of the market.)
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "IWM",
        "QQQ",
        "SCHA",
        "SCHF",
        "SCHG",
        "SCHZ",
        "SPY",
        "TLH",
        "VEA",
        "VV",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "TLH": (
        "Chaudhuri, Burnham & Lo (2020). An Empirical Evaluation of "
        "Tax-Loss-Harvesting Alpha. FAJ 76(3):99-108. / Israelov & Lu "
        "(2022). Optimized Tax Loss Harvesting. SSRN 4152425."
    ),
}

ASSUMPTIONS = [
    "A1: ETF pairs not 'substantially identical' (wash-sale safe).",
    "A2: 35% ST / 15% LT tax rates; <1yr holding = ST.",
    "A3: Monthly scan; tax savings reinvested.",
    "A4: Pre-cost; no bid/ask spread.",
]

# ETF pairs: (primary, alternate)
PAIRS = [
    ("SPY", "VV"),
    ("QQQ", "SCHG"),
    ("IWM", "SCHA"),
    ("VEA", "SCHF"),
    ("AGG", "SCHZ"),
]

ST_RATE = 0.35
LT_RATE = 0.15

MODE_PARAMS = {
    "tlh_5pct": {"threshold": 0.05},
    "tlh_10pct": {"threshold": 0.10},
    "tlh_15pct": {"threshold": 0.15},
    # Carryforward-aware harvesting (original synthesis, 2026-10-10): models
    # the real tax code instead of assuming immediate full use of losses.
    # Harvested losses go into a carryforward balance; each December they
    # offset up to annual_gain_budget of external gains + ordinary_limit
    # ($3k/yr vs ordinary income, IRS Topic 409), remainder carried forward.
    # Harvesting PAUSES when carryforward >= max_carry_mult years of usable
    # capacity (marginal value of more losses ~ 0). Usable savings (not
    # nominal loss x rate) are reinvested at year-end.
    "tlh_carryaware": {
        "threshold": 0.10,
        "carryaware": True,
        "annual_gain_budget": 50000,
        "ordinary_limit": 3000,
        "max_carry_mult": 5,
    },
    # Wealthfront-style economic filter (see SOURCE for the attribution
    # split): harvest only if the after-tax benefit exceeds the round-trip
    # spread cost plus the modeled opportunity cost of harvesting now vs
    # waiting. No fixed loss threshold -- the filter itself is the gate.
    # Substitute held >= 30 days (their rule).
    "tlh_wf_econ": {"threshold": 0.0, "econ_filter": True, "spread_bp": 2.0, "opp_mult": 0.5, "min_hold_days": 21},
    # Israelov 10% threshold AND Wealthfront economic filter (both gates).
    "tlh_wf_econ_10pct": {
        "threshold": 0.10,
        "econ_filter": True,
        "spread_bp": 2.0,
        "opp_mult": 0.5,
        "min_hold_days": 21,
    },
    # Frec (2023) 30-day swap-and-rebuy at ETF level (labeled
    # reconstruction): sell the ETF sleeve, hold proceeds in cash 30 days,
    # rebuy the SAME ETF -- instead of swapping to the correlated alternate.
    # Head-to-head vs tlh_10pct: does substitute-ETF tracking error cost
    # more than 30 days out of the market? 10% threshold (Israelov) so the
    # ONLY deliberate difference vs tlh_10pct is the replacement method.
    "tlh_etf_frec_compare": {"threshold": 0.10, "rebuy_30d": True},
}


class TaxLossHarvester(Algo):
    """Tax-loss harvesting with drawdown triggers (Chaudhuri/Israelov)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="tlh_10pct", **kwargs):
        p = MODE_PARAMS[mode]
        # Optional overrides (also settable per-mode in MODE_PARAMS)
        self.annual_gain_budget = kwargs.pop("annual_gain_budget", p.get("annual_gain_budget", 50000))
        self.ordinary_limit = kwargs.pop("ordinary_limit", p.get("ordinary_limit", 3000))
        self.max_carry_mult = kwargs.pop("max_carry_mult", p.get("max_carry_mult", 5))
        super().__init__(**kwargs)
        self.mode = mode
        self.threshold = p["threshold"]
        self.carryaware = p.get("carryaware", False)
        # Wealthfront economic filter (tlh_wf_econ* modes): harvest only if
        # tax_value > spread_cost + opportunity_cost.
        self.econ_filter = p.get("econ_filter", False)
        self.spread_bp = p.get("spread_bp", 0.0)
        self.opp_mult = p.get("opp_mult", 0.5)
        self.min_hold_days = p.get("min_hold_days", 0)
        # Frec 30-day swap-and-rebuy (tlh_etf_frec_compare): sell the sleeve,
        # park proceeds in cash, rebuy the SAME ETF after 25 trading days.
        self.rebuy_30d = p.get("rebuy_30d", False)
        # Flatten pairs
        self.tickers = []
        self.pair_map = {}  # etf -> alternate
        for a, b in PAIRS:
            self.tickers.extend([a, b])
            self.pair_map[a] = b
            self.pair_map[b] = a
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        # Equal-weight across 5 sleeves; each sleeve holds one ETF at a time
        self.sleeves = PAIRS  # list of (a, b)

    @classmethod
    def from_registry(cls, mode="tlh_10pct", **kwargs):
        return cls(mode=mode, **kwargs)

    def run(self, S, n_jobs=1, log_progress=True):
        """Standard runner interface: delegate to the custom daily
        lot-tracking engine (run_daily_direct). The base Algo.run() ->
        weights() -> step() framework is not used; the lot-level state
        machine needs the full daily loop."""
        if hasattr(S, "to_dataframe"):
            S = S.to_dataframe()
        return self.run_daily_direct(S)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        n = len(px)
        n_sleeves = len(self.sleeves)
        sleeve_wealth = initial_wealth / n_sleeves

        # Track per-sleeve: current ETF, lots [(purchase_idx, shares, cost_basis)]
        # Simplified: each sleeve holds a single lot (harvest replaces entire sleeve)
        sleeve_etf = [pair[0] for pair in self.sleeves]  # start with primary
        sleeve_cost = [np.nan] * n_sleeves  # cost basis per share
        sleeve_shares = [0.0] * n_sleeves
        # Frec 30-day rebuy (tlh_etf_frec_compare): parked cash per sleeve
        # and (sleeve_idx, due_bar) rebuy queue. Zero for all other modes.
        sleeve_cash = [0.0] * n_sleeves
        pending_rebuys = []

        # Initialize: buy at first valid date
        first_valid = px[self.tickers].dropna().index[0]
        start_i = px.index.get_loc(first_valid)

        # Lot-age + substitute-hold tracking for the economic-filter modes
        # (tlh_wf_econ*): bar index of each sleeve's current-lot purchase and
        # of its most recent harvest (their rule: hold substitute >= 30d).
        sleeve_buy_idx = [start_i] * n_sleeves
        sleeve_last_harvest = [-(10**9)] * n_sleeves
        # Trailing 63d daily vol per ETF (opportunity-cost input).
        vol63 = px[self.tickers].pct_change(fill_method=None).rolling(63).std()

        # Daily weights output
        B_d = pd.DataFrame(0.0, index=px.index, columns=self.tickers)

        # Portfolio value tracking
        port_val = np.ones(n) * initial_wealth
        # Tax alpha tracking: cumulative tax savings
        cum_tax_savings = 0.0
        # Cumulative realized losses (for harvesting yield = losses / value)
        cum_losses = 0.0
        # Carryforward-aware accounting (tlh_carryaware): harvested losses
        # accumulate here; only losses actually usable against the annual
        # gains budget + $3k ordinary-income limit count as savings.
        carryforward = 0.0
        usable_saved = 0.0
        nominal_saved = 0.0

        # Monthly scan dates
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        for i in range(n):
            if i < start_i:
                continue
            if i == start_i:
                # Initial purchase
                for s in range(n_sleeves):
                    etf = sleeve_etf[s]
                    price = px[etf].iloc[i]
                    if np.isnan(price):
                        continue
                    shares = sleeve_wealth / price
                    sleeve_shares[s] = shares
                    sleeve_cost[s] = price
                # Set weights
                for s in range(n_sleeves):
                    etf = sleeve_etf[s]
                    price = px[etf].iloc[i]
                    if not np.isnan(price) and sleeve_shares[s] > 0:
                        B_d.loc[px.index[i], etf] += (
                            (sleeve_shares[s] * price) / port_val[i - 1] if i > 0 else sleeve_wealth / initial_wealth
                        )
                continue

            # Frec 30-day rebuy (tlh_etf_frec_compare): execute due rebuys
            # daily so the cash hold is ~25 trading days, not rounded up to
            # the next month-end. Rebuys the SAME ETF sold earlier.
            if self.rebuy_30d and pending_rebuys:
                still_pending = []
                for rs, due_i in pending_rebuys:
                    if due_i > i:
                        still_pending.append((rs, due_i))
                        continue
                    etf = sleeve_etf[rs]
                    price = px[etf].iloc[i]
                    cash = sleeve_cash[rs]
                    if np.isnan(price) or price <= 0 or cash <= 1e-9:
                        still_pending.append((rs, i + 1))  # retry tomorrow
                        continue
                    sleeve_shares[rs] = cash / price
                    sleeve_cost[rs] = price
                    sleeve_buy_idx[rs] = i
                    sleeve_cash[rs] = 0.0
                pending_rebuys = still_pending

            # Check if month-end (harvest scan)
            is_month_end = px.index[i] in month_ends

            for s in range(n_sleeves):
                etf = sleeve_etf[s]
                if sleeve_shares[s] <= 0:
                    continue
                price = px[etf].iloc[i]
                prev_price = px[etf].iloc[i - 1]
                if np.isnan(price) or np.isnan(prev_price):
                    continue

                # Update sleeve value implicitly via port_val below

                if is_month_end:
                    cost = sleeve_cost[s]
                    if np.isnan(cost) or cost <= 0:
                        continue
                    if self.carryaware:
                        # Harvesting gate: if the carryforward already covers
                        # max_carry_mult years of usable capacity, an extra
                        # loss has ~zero marginal value -> skip the churn.
                        cap = self.max_carry_mult * (self.annual_gain_budget + self.ordinary_limit)
                        if carryforward >= cap:
                            continue
                    drawdown = (price - cost) / cost  # negative = loss
                    if drawdown <= -self.threshold:
                        # Wealthfront economic filter (second gate): harvest
                        # only if the after-tax benefit exceeds the
                        # round-trip spread cost plus the modeled opportunity
                        # cost of harvesting now rather than waiting.
                        if self.econ_filter:
                            # Their rule: hold the substitute >= 30 days.
                            if i - sleeve_last_harvest[s] < self.min_hold_days:
                                continue
                            lot_loss = (cost - price) * sleeve_shares[s]
                            if lot_loss <= 0:
                                continue
                            rate_f = ST_RATE if (i - sleeve_buy_idx[s]) < 252 else LT_RATE
                            tax_value = lot_loss * rate_f
                            sleeve_mv = sleeve_shares[s] * price
                            spread_cost = (self.spread_bp / 1e4) * sleeve_mv
                            sig_d = vol63[etf].iloc[i]
                            opp_cost = (
                                self.opp_mult * sig_d * np.sqrt(21) * sleeve_mv * rate_f if sig_d == sig_d else 0.0
                            )
                            if not (tax_value > spread_cost + opp_cost):
                                continue
                        # HARVEST: sell, realize loss, buy alternate
                        loss_per_share = cost - price
                        total_loss = loss_per_share * sleeve_shares[s]
                        cum_losses += total_loss
                        # Determine ST vs LT (holding period)
                        # Simplified: track purchase date; here we approximate
                        # by assuming lots are ST if harvested within 1yr of start
                        # (in practice, track each lot's purchase date)
                        holding_days = i - start_i  # simplified
                        rate = ST_RATE if holding_days < 252 else LT_RATE
                        if self.carryaware:
                            # Loss banked in carryforward; NO immediate
                            # proceeds boost (the saving isn't real until used)
                            carryforward += total_loss
                            nominal_saved += total_loss * rate
                            proceeds = sleeve_shares[s] * price
                        else:
                            tax_saving = total_loss * rate
                            cum_tax_savings += tax_saving
                            # Sell current, buy alternate with proceeds + tax saving
                            proceeds = sleeve_shares[s] * price + tax_saving
                        if self.rebuy_30d:
                            # Frec swap-out-and-rebuy: park proceeds (incl.
                            # the reinvested tax saving) in cash and rebuy
                            # the SAME ETF after 25 trading days (~35 calendar
                            # days, safely outside the 30-day wash-sale window
                            # so the loss stays allowed). The sleeve's pair
                            # alternate is never touched. The cost is ~5 weeks
                            # out of the market (cash drag at 0%).
                            sleeve_cash[s] = proceeds
                            sleeve_shares[s] = 0.0
                            sleeve_cost[s] = np.nan
                            sleeve_buy_idx[s] = i
                            pending_rebuys.append((s, i + 25))
                        else:
                            alt = self.pair_map[etf]
                            alt_price = px[alt].iloc[i]
                            if np.isnan(alt_price):
                                continue
                            new_shares = proceeds / alt_price
                            sleeve_etf[s] = alt
                            sleeve_shares[s] = new_shares
                            sleeve_cost[s] = alt_price
                            sleeve_buy_idx[s] = i
                            sleeve_last_harvest[s] = i

            # Year-end: apply carryforward against the annual gains budget
            # plus the $3k/yr ordinary-income limit (IRS Topic 409);
            # remainder carries forward indefinitely. Usable savings are
            # reinvested equally across sleeves (weighted-average cost).
            if self.carryaware and is_month_end and px.index[i].month == 12:
                use_g = min(carryforward, self.annual_gain_budget)
                use_o = min(carryforward - use_g, self.ordinary_limit)
                # Assumes external gains are ST and ordinary income is taxed
                # at 35% (simplification; labeled in ASSUMPTIONS).
                yr_saved = (use_g + use_o) * ST_RATE
                carryforward -= use_g + use_o
                usable_saved += yr_saved
                if yr_saved > 1e-9:
                    per = yr_saved / n_sleeves
                    for s in range(n_sleeves):
                        etf = sleeve_etf[s]
                        eprice = px[etf].iloc[i]
                        if sleeve_shares[s] > 0 and not np.isnan(eprice) and eprice > 0:
                            add = per / eprice
                            tot = sleeve_shares[s] + add
                            sleeve_cost[s] = (sleeve_shares[s] * sleeve_cost[s] + add * eprice) / tot
                            sleeve_shares[s] = tot

            # Compute portfolio value (sleeve market values + parked cash
            # for the Frec rebuy mode; cash earns 0%).
            # Actually, proceeds included tax_saving, so port_val is sleeve values
            sleeve_vals = 0.0
            for s in range(n_sleeves):
                etf = sleeve_etf[s]
                price = px[etf].iloc[i]
                if not np.isnan(price):
                    sleeve_vals += sleeve_shares[s] * price
            port_val[i] = sleeve_vals + sum(sleeve_cash)

            # Set weights proportional to TOTAL portfolio value (sleeves +
            # cash) so cash-held periods are not overstated. Identical to
            # before when sleeve_cash is all zero.
            tot_val = port_val[i]
            if tot_val > 0:
                for s in range(n_sleeves):
                    etf = sleeve_etf[s]
                    price = px[etf].iloc[i]
                    if not np.isnan(price) and sleeve_shares[s] > 0:
                        B_d.loc[px.index[i], etf] += (sleeve_shares[s] * price) / tot_val

        # Trim warmup
        B_d.iloc[:start_i] = 0.0

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        # Attach tax alpha info: carryaware reports USABLE savings (what the
        # tax code actually lets you use); nominal loss x rate kept separate.
        res.tax_savings = usable_saved if self.carryaware else cum_tax_savings
        res.realized_losses = cum_losses
        if self.carryaware:
            res.tax_savings_nominal = nominal_saved
            res.carryforward_end = carryforward
        return res


MODE_REGISTRY = {k: TaxLossHarvester for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "TaxLossHarvester": [
        "tlh_5pct",
        "tlh_10pct",
        "tlh_15pct",
        "tlh_carryaware",
        "tlh_wf_econ",
        "tlh_wf_econ_10pct",
        "tlh_etf_frec_compare",
    ],
}


def main():
    from utils_plotting import compute_stats

    tickers = []
    for a, b in PAIRS:
        tickers.extend([a, b])
    print("Downloading tickers...")
    px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = TaxLossHarvester.from_registry(mode)
        try:
            res = algo.run_daily_direct(px, initial_wealth=1e6)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        tax_alpha = getattr(res, 'tax_savings', 0)
        extra = ""
        if getattr(res, 'tax_savings_nominal', None) is not None:
            extra = f" (nominal ${res.tax_savings_nominal:,.0f}; carryforward end ${res.carryforward_end:,.0f})"
        print(
            f"{mode:16s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}  "
            f"(tax saved: ${tax_alpha:,.0f} on $1M){extra}"
        )


if __name__ == "__main__":
    main()
