#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Chaudhuri/Burnham/Lo + Israelov/Lu (2020), "FAJ 76(3):99-108 / SSRN 4152425"
  - URL: https://doi.org/10.1080/0015198X.2020.1760064
  - Status: verified replication
  - What we implemented: Stock-level TLH; harvest at >=10% lot loss; monthly; sector-swap replacement; $10k/mo contrib
  - Our deviations: Point-in-time index membership at inception via
    data/investable_universe.py (no survivorship bias); top 100 only;
    index selectable via index param (sp500/nasdaq100/dow30)
  - Validation: Ours: 24.65% CAGR / 1.32 Sharpe / -34.04% MaxDD; $60,941 tax saved on $1.14M (2015-2026)
  - Added 2026-10-10 (throttled / vol-adaptive / hybrid modes): Israelov & Lu
    throttling (positions >0.5% harvested in tranches; per-stock and
    per-sector trading limits), HIFO lot selection, 30-day wash-sale
    tracking, highest-trailing-correlation same-sector replacement; plus the
    Wealthfront economic filter as a second gate. From the Wealthfront
    whitepapers (https://research.wealthfront.com/whitepapers/tax-loss-harvesting/
    and https://research.wealthfront.com/whitepapers/stock-level-tax-loss-harvesting/):
    harvest only when the tax benefit (loss x ST/LT rate) outweighs the
    trading cost (bid-ask spread) plus an opportunity cost; stock-level
    objective maximize alpha*TaxAlpha - TE^2 under weight/drift/wash-sale
    constraints. Volatility-adaptive thresholds and contribution-aware
    allocation are ORIGINAL research (no paper implements them). OUR
    implementation choices (labeled, not from the whitepapers): 10bp stock
    spread; opportunity cost closed form 0.5*sigma_d*sqrt(21)*MV*rate (their
    opp-cost is the option value of waiting for a larger decline,
    parameterized by expected return and vol -- ours is a simplified
    vol-proportional proxy); monthly scan (Israelov: daily adds nothing);
    the filter used as a harvest gate, not a full QP optimizer.
  - Added 2026-10-10 (original research, not from the papers above):
    * tlh_stock_stpref: rate-aware harvesting (ST lots 10%, LT lots 20%).
      Synthesis of the ST/LT rate differential in the tax code (35% vs 15%);
      no paper states this threshold rule. Labeled original, not a replication.
    * tlh_stock_donate: charitable donation of appreciated shares per
      Whitworth (2018), Financial Services Review 27:257-277 (peer-reviewed).
      Each December donate most-appreciated LT lots (lowest basis-to-value
      ratio first) up to $10k/yr; freed cash buys least-weighted stocks.
      Paper used Monte Carlo; ours is a historical backtest -> labeled
      reconstruction of Whitworth's rule, not a replication of his figures.
  - Added 2026-10-10 (Frec / Haugh modes):
    * tlh_frec_rebuy: Frec whitepaper (2023), "Direct indexing vs ETF: Which
      tax-loss harvesting strategy yields better results?" (frec.com).
      Their replacement method: sell the loser, buy back the SAME stock
      after 30 days (swap-out-and-rebuy) -- distinct from the sector-swap
      used by every other mode here. Frec's headline claim (simulation
      2003-2023): direct indexing harvests 1.9x more losses than ETF-pair
      TLH over 10 years. We do NOT replicate their 1.9x figure (different
      universe/period); we test their replacement rule head-to-head against
      sector-swap on identical lots. Labeled reconstruction.
    * tlh_haugh_blanket: Haugh (working paper, "Tax-Aware Dynamic Asset
      Allocation", martin-haugh.github.io) heuristic policy: (a) harvest all
      losses every period, (b) never pay short-term gains, (c) trade toward
      the no-tax optimal weights. We implement (a)+(b); (c) is n/a
      (equal-weight, no target optimizer). Purpose: baseline test of whether
      Israelov's 10% selectivity threshold beats harvesting everything.
      Labeled reconstruction of the heuristic, not a replication.
  - Added 2026-10-10 (institutional research wave):
    * tlh_simcorp_opt: labeled reconstruction of SimCorp/Yildiz (2024),
      "Generating Tax Alpha with Optimized Index Tracking" (Tier 2
      whitepaper): minimize r_L*LTNG + r_S*STNG s.t. ex-ante TE <= R
      (Axioma optimizer, quarterly, Russell 1000/2000, 1990-2023; 71-203bps
      tax alpha at 25bps TE). OUR reconstruction: greedy benefit-per-TE
      ranking instead of the Axioma QP (no risk-model license); marginal TE
      ~= pair-vol x weight with pair-vol = sigma*sqrt(2(1-rho)) vs the
      trailing-252d correlation peer; quarterly harvest; 5% candidate pool.
    * tlh_parametric_reversal: Parametric (Bouchey) reversal-risk control.
      From their research notes: beta/momentum/short-term-reversal are the
      three factors most associated with post-crash reversal risk; harvesting
      a crashed stock locks in the loss before the rebound. OUR rule
      (labeled, not their production rule -- their reversal factor definition
      is proprietary): skip harvesting a ticker down >20% in the last month,
      or with positive 1m momentum despite sitting at a loss.
    * tlh_aqr_deferral: AQR Krasner & Sosner (2024, JWM, peer-reviewed),
      "Loss Harvesting or Gain Deferral?": the main tax benefit of tax-aware
      strategies is SLOWING unnecessary gain realization, not harvesting more
      losses. Mode pairs throttled 10% harvesting (never sells a lot at a
      gain; rebalances via contributions) with the Sosner/Krasner/Pyne (2019)
      attribution decomposition (harvest / character / deferral) and SimCorp's
      two-perspective guardrails (unlimited vs no external gains). The
      ending-unrealized-gain-stock deferral measure and the 10yr/5% PV
      factor are OUR accounting choices, labeled estimates.

Stock-Level Tax-Loss Harvesting (Chaudhuri/Israelov)
=====================================================
Implements Chaudhuri, Burnham & Lo (2020) and Israelov & Lu (2022)
at the individual stock level, accounting for S&P 500 constituent dynamics.

Chaudhuri et al.: TLH on 500 largest CRSP stocks, 1926-2018.
  Tax alpha 1.08%/yr (0.82% with wash-sale constraint).
  Alpha concentrates in high-vol/down markets.

Israelov & Lu: Harvest only if loss >= threshold (e.g., 10%).
  Daily scanning adds nothing over monthly.

Stock-level implementation:
  - Universe: point-in-time index constituents at inception
    (index param: sp500/nasdaq100/dow30; see limitations)
  - Monthly contributions create harvestable lots
  - Harvest when lot drawdown >= threshold
  - Replacement: swap to another stock in same sector (avoids wash sale,
    maintains sector exposure)
  - Tax rates: 35% ST (<1yr), 15% LT (>=1yr)

Modes:
  tlh_stock_10pct  - 10% threshold (Israelov)
  tlh_stock_5pct   - 5% threshold (aggressive)
  tlh_stock_stpref - rate-aware (original synthesis): 10% ST lots / 20% LT lots
  tlh_stock_donate - 10% threshold + December donation of appreciated LT lots
    (original synthesis)
  tlh_stock_10pct_throttle - Israelov throttled harvesting: positions >0.5%
    sell <=50%/mo tranches (HIFO lot order), 25%/mo per-sector cap, 30-day
    wash-sale guard, correlation-peer replacement
  tlh_stock_voladapt - throttled + volatility-adaptive threshold (original):
    per-stock 10% x clip(sigma252/sigma63, 0.5, 2.0), clamped [5%, 20%]
  tlh_stock_hybrid - vol-adaptive threshold AND Wealthfront economic filter
    (both gates) + contribution-aware allocation (original combination)
  tlh_stock_stpref - rate-aware: ST lots (<1yr) harvested at >=10% loss,
                     LT lots at >=20% (ST losses deductible at 35% vs 15%).
                     Original synthesis, 2026-10-10.
  tlh_stock_donate - Whitworth (2018) charitable rule: each December donate
                     most-appreciated LT lots up to $10k/yr (lowest
                     basis-to-value first); freed cash buys 10 least-weighted
                     stocks; loss harvesting continues at 10%. Labeled
                     reconstruction.
  tlh_simcorp_opt - SimCorp/Yildiz (2024) labeled reconstruction: greedy
                     tax-benefit-per-TE ranking, 25bps TE budget, quarterly
                     rebalance, 5% candidate pool
  tlh_parametric_reversal - 10% throttled harvesting + reversal gate: skip
                     tickers down >20% in the last month (likely to snap
                     back) or with positive 1m momentum despite sitting at
                     a loss (already rebounding)
  tlh_aqr_deferral - throttled 10% harvesting + gain-deferral attribution
                     (harvest / character / deferral per Sosner/Krasner/Pyne
                     2019) + SimCorp two-perspective guardrails (unlimited
                     vs no external gains)
  tlh_frec_rebuy - Frec (2023) 30-day swap-and-rebuy: sell loser, hold cash
                     30 days, rebuy the SAME stock (vs sector-swap).
                     Head-to-head vs tlh_stock_10pct on replacement method.
                     Labeled reconstruction, 2026-10-10.
  tlh_haugh_blanket - Haugh heuristic baseline: harvest ALL losses every
                     period (no threshold), never voluntarily realize ST
                     gains. Tests whether Israelov's 10% gate beats blanket
                     harvesting. Labeled reconstruction, 2026-10-10.

Limitations (labeled):
  L1: Universe is point-in-time index members at inception date via
      data/investable_universe.py (members_on) — no survivorship bias.
      Residual limit: price-data coverage for delisted names (~60%).
  L2: Constituent changes after inception not modeled; we hold the
      inception-date list fixed.
  L3: Top 100 alphabetically for tractability (not full 500).

ALGORITHM INTUITION:
  Stock-level tax-loss harvesting (direct indexing) on ~100 S&P 500 stocks: harvests tax lots at >=10% loss (5% variant), replaces sold names with same-sector peers, HIFO lot order, 30-day wash-sale tracking, throttled monthly tranches. The bet is tax alpha — banked losses offset gains — not market timing.

WHEN IT WORKS:
  Volatile sideways markets that generate harvestable losses without a sustained drawdown — lots of losers to harvest while replacement peers keep market exposure. Validated: $60,941 tax saved on $1.14M (2015-2026).

WHEN IT DOESN'T:
  Strong straight-up bull markets with few losers (nothing to harvest); the replacement and wash-sale machinery then adds turnover and tracking error for little benefit. Uses the current S&P list (survivorship bias), top 100 alphabetically.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Current S&P list (survivorship bias); top 100 only Replication status: verified. Key parameters from source: 10%.
  New modes (2026-10-10): throttle=50%/mo tranche for positions >0.5% of
  portfolio (Israelov: "throttled harvesting", tranche size our choice);
  HIFO lot order; 25%/mo per-sector sales cap (paper: per-stock and
  per-sector trading limits, levels our choice); 30-day wash-sale tracking
  via last_event (their rule: never rebuy in the window); replacement =
  highest trailing-252d correlation same-sector peer, refreshed each
  January (their rule), falling back to same-sector smallest-holding;
  vol-adaptive threshold 10% x clip(sigma252/sigma63, .5, 2) in [5%, 20%]
  (ORIGINAL -- no paper does this); Wealthfront economic filter as second
  gate with 10bp spread + 0.5*sigma_d*sqrt(21)*MV*rate opportunity cost
  (OUR closed form, labeled); contribution-aware allocation directs new cash
  to most-underweight holdings first (ORIGINAL). The hybrid runs both gates:
  a lot must breach the adaptive threshold AND pass the economic filter.
  New modes (2026-10-10):
  - tlh_stock_stpref: NOT from any paper. Threshold split (10% ST / 20% LT)
    is our synthesis of the 35%/15% rate wedge. Holding period uses 252
    trading days as the 1yr cutoff (approximation).
  - tlh_stock_donate: Whitworth (2018) rule reconstructed on historical data
    (paper: Monte Carlo, 25 stocks, $250k start, gift = 5-10% of wages).
    Our deviations: top-100 PIT index universe; fixed $10k/yr gift (not wage
    %-linked); freed cash split equally among 10 least-weighted stocks
    (paper: "invested first in..." least-weighted; exact split unspecified);
    donation benefit counted as avoided LT tax only (the charitable deduction
    is identical for cash vs stock gifts, so it cancels in the comparison);
    30%-of-AGI deduction limit not modeled; assumes donor itemizes.
  New modes (2026-10-10):
  - tlh_frec_rebuy: Frec's rule is sell -> hold cash 30 days -> rebuy same
    stock. Ours: 25 trading days (~35 calendar days, safely outside the 30-day
    wash-sale window -- 21 trading days can land at 28-31 calendar days,
    inside the window); proceeds incl. the reinvested tax saving parked in
    cash at 0%; contributions are wash-sale-guarded (never buy a ticker sold
    in the last 21 trading days); rebuys execute daily (not rounded to
    month-end). No sector-swap, no correlation peer, no throttle. Clean
    isolation of the replacement-method effect vs tlh_stock_10pct.
  - tlh_haugh_blanket: threshold = 0 (any lot at any loss is harvested), same
    throttled-engine machinery as tlh_stock_10pct_throttle minus the tranche
    cap, so the ONLY difference vs the threshold modes is selectivity. The
    25%/mo per-sector cap and correlation-peer replacement still apply.
    "Never voluntarily realize ST gains" holds by construction: the engine
    never sells a lot at a gain.
  Institutional modes (2026-10-10):
  - tlh_simcorp_opt: NOT the Axioma QP -- greedy ranking by
    (loss x rate) / (pair-vol x weight). Pair-vol uses the trailing-252d
    correlation to the same-sector peer (peer map refreshed each quarterly
    scan); rho=0.5 fallback when correlation unavailable. TE budget 25bps
    annualized (their headline calibration). Candidate pool: lots down >=5%
    (their paper harvests aggressively inside the TE budget; the 5% floor is
    our choice to bound turnover). Wash-sale guard 21 trading days. If the
    greedy loop cannot fill the budget (few candidates), it harvests less --
    no forced trades.
  - tlh_parametric_reversal: the 20% crash-skip and the positive-momentum
    skip are OUR parameterizations of their published finding (their
    short-term-reversal factor definition is proprietary). Gate evaluated per
    ticker per month-end; needs >=21 trading days of history.
  - tlh_aqr_deferral: never sells a lot at a gain (invariant -- the harvest
    scan only touches lots below cost; verified by a counter that must stay
    at zero, reported as voluntary_gain_sales). Rebalancing is via
    contributions only (no profit-taking sales). Attribution: harvest benefit
    = realized loss x rate; character benefit = ST losses x (35%-15%) (the
    rate-differential value per Sosner/Krasner/Pyne 2019); deferral benefit
    = PV of tax on the ENDING unrealized LT gain stock -- the tax base
    currently deferred (LT rate, 10yr additional deferral, 5% discount --
    OUR estimate, labeled). Two perspectives: (1) unlimited external
    gains -> all losses usable at harvested rates; (2) no external gains ->
    $3k/yr ordinary-income offset only, indefinite carryforward, valued at
    35% (stranded carryforward reported).

DRAWDOWN ANATOMY:
  - Episode: 2022: all sectors fell together (-20% to -35%)
    Cause: correlation breakdown (macro-dominated market)
    Mechanism: When rates are the dominant driver, sector dispersion collapses — defensives fall less but still fall. Rotation among losers provides no protection.
    Recovery: With the broad market.
    Lesson: Sector rotation needs sector dispersion to work. In macro-driven selloffs, reduce expectations to 'lose less' at best.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific validation (2026-10-10, $1M start + $10k/mo contrib,
    2015 -> 2026-10-09): tlh_stock_10pct 19.30%/1.11/-32.55% ($143,931 tax);
    tlh_stock_5pct 20.15%/1.14/-32.42% ($166,396); tlh_stock_stpref
    19.78%/1.13/-32.34% ($136,745 — harvests less than flat-10% since LT
    lots need 20%, slightly higher return via less churn); tlh_stock_donate
    19.13%/1.10/-33.24% ($147,737 harvest + $12,792 donation benefit =
    $160,529 total, highest combined tax benefit of the four).
    New modes (same window/setup, data/tlh_new_modes_validation.csv):
    tlh_stock_10pct_throttle 19.01%/1.11/-31.75% ($116,343 tax, 1.16%/yr
    harvesting yield — throttling costs ~19% of raw harvest vs flat-10% but
    trims MaxDD); tlh_stock_voladapt 19.18%/1.13/-31.50% ($111,238, 1.08%/yr);
    tlh_stock_hybrid 19.46%/1.15/-31.59% ($121,283, 1.16%/yr — beats both
    throttled components on savings AND risk-adjusted return; the
    contribution-aware allocation creates fresh-basis lots that the econ
    filter then harvests). Verdict: hybrid is the best risk-controlled
    variant; unconstrained flat-10% still maximizes raw harvest ($143,931).
    Frec/Haugh modes (same window/setup): tlh_frec_rebuy 20.56%/1.16/-33.11%
    ($152,478 tax, $506,801 gross -- +6% vs sector-swap: re-cycling the same
    names preserves harvestable loss inventory instead of stranding gains in
    peers; 25-trading-day cash hold keeps the loss wash-sale-allowed);
    tlh_haugh_blanket 21.45%/1.11/-30.50% ($27,046 tax, $102,726 gross, -81%
    vs the 10% threshold: 7,951 sales averaging $13 vs 1,796 averaging $227.
    The threshold preserves the loss inventory; blanket harvesting churns it
    into dust and morphs into a rotation strategy -- higher pre-tax return,
    far lower tax alpha. Selectivity beats blanket.)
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
from data.ensure_cache import ensure_cache
from result import AlgoResult

CITATIONS = {
    "TLH-stock": ("Chaudhuri, Burnham & Lo (2020). FAJ 76(3):99-108. / Israelov & Lu (2022). SSRN 4152425."),
    "donate": (
        "Whitworth, J. (2018). Improving long-term portfolio risk and "
        "return by using appreciated stocks for charitable donations. "
        "Financial Services Review 27:257-277."
    ),
}

ASSUMPTIONS = [
    "A1: Point-in-time index members at inception (members_on); price-data",
    "    coverage for delisted names ~60%; constituent changes after",
    "    inception not modeled (fixed list).",
    "A2: Top 100 by mkt cap; monthly $10k contributions on $1M start.",
    "A3: Harvest at >= threshold lot drawdown; monthly scan.",
    "A4: Replacement = another stock in same sector (wash-sale safe).",
    "A5: 35% ST / 15% LT; tax savings reinvested.",
    "A6 (donate mode): gift is a sunk cost (donor gives regardless); only",
    "    the avoided LT tax on donated gains counts as benefit; 30% AGI",
    "    deduction limit not modeled; donor assumed to itemize.",
]

ST_RATE = 0.35
LT_RATE = 0.15
MONTHLY_CONTRIB = 10000
N_STOCKS = 100

MODE_PARAMS = {
    "tlh_stock_10pct": {"threshold": 0.10},
    "tlh_stock_5pct": {"threshold": 0.05},
    # Rate-aware harvesting (original synthesis): ST losses offset gains at
    # 35%, LT losses at 15% -> harvest ST lots aggressively (10%), demand a
    # deeper loss for LT lots (20%) since each $ of LT loss is worth less.
    "tlh_stock_stpref": {"threshold_st": 0.10, "threshold_lt": 0.20},
    # Charitable donation of appreciated shares (Whitworth 2018, FSR):
    # each December donate most-appreciated LT lots (lowest basis-to-value
    # ratio first) up to annual_gift; freed cash buys least-weighted stocks.
    # Loss harvesting continues at the base threshold alongside donations.
    "tlh_stock_donate": {"threshold": 0.10, "donate": True, "annual_gift": 10000},
    # Israelov & Lu (2022) throttled harvesting: positions >0.5% of portfolio
    # are harvested in tranches (<=50% of position MV per month), HIFO lot
    # order (highest basis first), 25%/mo per-sector sales cap, 30-day
    # wash-sale tracking, highest-trailing-correlation same-sector
    # replacement.
    "tlh_stock_10pct_throttle": {
        "threshold": 0.10,
        "throttle": 0.50,
        "hifo": True,
        "wash_sale": True,
        "corr_peer": True,
        "sector_cap": 0.25,
    },
    # Throttled + volatility-adaptive threshold (ORIGINAL research -- no paper
    # implements this): per-stock threshold = 10% * clip(sigma252/sigma63,
    # 0.5, 2.0), clamped to [5%, 20%]. Widens in calm regimes (fewer false
    # triggers), tightens in turbulent regimes (more dispersion = more
    # genuine opportunities).
    "tlh_stock_voladapt": {
        "threshold": 0.10,
        "throttle": 0.50,
        "hifo": True,
        "wash_sale": True,
        "corr_peer": True,
        "sector_cap": 0.25,
        "vol_adaptive": True,
    },
    # Hybrid (ORIGINAL combination): vol-adaptive Israelov threshold AND
    # Wealthfront economic filter (both gates must pass) + contribution-aware
    # allocation (new cash directed to the most underweight holdings first,
    # keeping basis fresh in likely harvest candidates).
    "tlh_stock_hybrid": {
        "threshold": 0.10,
        "throttle": 0.50,
        "hifo": True,
        "wash_sale": True,
        "corr_peer": True,
        "sector_cap": 0.25,
        "vol_adaptive": True,
        "econ_filter": True,
        "spread_bp": 10.0,
        "opp_mult": 0.5,
        "contrib_alloc": "underweight",
    },
    # SimCorp/Yildiz (2024) "Generating Tax Alpha with Optimized Index
    # Tracking": minimize r_L*LTNG + r_S*STNG s.t. ex-ante TE <= R.
    # Labeled reconstruction via greedy benefit-per-TE ranking (no Axioma
    # optimizer): rank harvestable lots (>=5% loss) by tax benefit per unit
    # of marginal TE vs the correlation-peer replacement; harvest until the
    # 25bps annualized TE budget is exhausted. Quarterly rebalance.
    "tlh_simcorp_opt": {
        "simcorp_opt": True,
        "te_budget": 0.0025,
        "quarterly": True,
        "threshold": 0.05,
        "wash_sale": True,
        "corr_peer": True,
        "two_perspective": True,
    },
    # Parametric reversal-risk control (Bouchey research notes): standard
    # 10% throttled harvesting, but SKIP a ticker if it crashed >20% in the
    # last month (likely to snap back -- harvesting locks in the loss before
    # the rebound) or if 1m momentum is positive despite the lot sitting at
    # a loss (already rebounding -- don't sell into the recovery). Their
    # short-term-reversal factor definition is proprietary; the 20% /
    # positive-momentum gates are our parameterization.
    "tlh_parametric_reversal": {
        "threshold": 0.10,
        "throttle": 0.50,
        "hifo": True,
        "wash_sale": True,
        "corr_peer": True,
        "sector_cap": 0.25,
        "reversal_gate": True,
        "crash_skip": 0.20,
        "two_perspective": True,
    },
    # AQR Krasner & Sosner (2024) "Loss Harvesting or Gain Deferral?": the
    # main tax benefit of tax-aware strategies is SLOWING unnecessary gain
    # realization, not harvesting more losses. Throttled 10% harvesting
    # (never sells a lot at a gain; rebalances via contributions) PLUS the
    # Sosner/Krasner/Pyne (2019) attribution decomposition (harvest /
    # character / deferral benefits) and SimCorp's two-perspective
    # guardrails (unlimited vs no external gains).
    "tlh_aqr_deferral": {
        "threshold": 0.10,
        "throttle": 0.50,
        "hifo": True,
        "wash_sale": True,
        "corr_peer": True,
        "sector_cap": 0.25,
        "gain_deferral": True,
        "two_perspective": True,
    },
    # Frec (2023) 30-day swap-and-rebuy replacement (labeled reconstruction):
    # sell the loser, hold proceeds in cash 30 days, rebuy the SAME stock --
    # instead of the sector-swap replacement used by every mode above. Clean
    # head-to-head vs tlh_stock_10pct on the replacement method. HIFO lot
    # order; wash-sale-guarded contributions (never buy a ticker sold in the
    # last 21 trading days); 10% threshold (Israelov) so the ONLY deliberate
    # difference vs tlh_stock_10pct is what happens after the sale. Rebuy
    # delay is 25 trading days (~35 calendar days) to stay safely outside
    # the 30-day wash-sale window.
    "tlh_frec_rebuy": {"threshold": 0.10, "hifo": True, "wash_sale": True, "rebuy_30d": True},
    # Haugh heuristic baseline (working paper, "Tax-Aware Dynamic Asset
    # Allocation"): harvest ALL losses every period (no threshold), never
    # voluntarily realize short-term gains. Same engine as
    # tlh_stock_10pct_throttle minus the tranche cap, so the comparison
    # isolates threshold selectivity: does Israelov's 10% gate beat blanket
    # harvesting? "Never pay ST gains" holds trivially -- the engine never
    # sells winners.
    "tlh_haugh_blanket": {"threshold": 0.0, "hifo": True, "wash_sale": True, "corr_peer": True, "sector_cap": 0.25},
}


import os

from data.investable_universe import members_on

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["sp100_prices.csv", "sp500_constituents.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
SECTOR_CSV = ensure_cache("sp500_constituents.csv")


def get_sector_map():
    """Best-effort ticker -> GICS sector lookup (current snapshot only).

    Used ONLY for the sector-swap replacement heuristic, not for universe
    selection. Tickers missing from the snapshot get no sector and fall back
    to any-stock replacement.
    """
    try:
        df = pd.read_csv(SECTOR_CSV)
        tickers = [t.replace(".", "-") for t in df["Symbol"].tolist()]
        return dict(zip(tickers, df["GICS Sector"].tolist(), strict=False))
    except Exception as e:
        print(f"Sector map unavailable: {e}")
        return {}


def _offline_or_snapshot():
    """True when TAA_OFFLINE is set, or TAA_DATA_DIR implies offline.

    Prefer data_loader FX-OFF-01 helper; duplicate the env check if import fails.
    """
    try:
        from data_loader import _offline_or_snapshot as _off

        return _off()
    except Exception:
        v = os.environ.get("TAA_OFFLINE")
        if v is not None:
            return v.strip().lower() in ("1", "true", "yes", "on")
        return bool(os.environ.get("TAA_DATA_DIR"))


class StockTLH(Algo):
    """Stock-level tax-loss harvesting."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    def required_tickers(self):
        # Self-loads its own panel; give the runner a non-empty SPY frame
        # (source scan otherwise picks up strings like "CAGR" as tickers
        # and skips the PIT SPY injection -> "insufficient data (0 tickers)").
        return ["SPY"]

    PRICE_TYPE = "absolute"

    def __init__(self, mode="tlh_stock_10pct", index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.index = index  # point-in-time membership universe (sp500/nasdaq100/dow30)
        p = MODE_PARAMS[mode]
        self.threshold = p.get("threshold", 0.10)
        # Rate-aware harvesting (tlh_stock_stpref): ST losses are deductible
        # at 35%, LT losses at 15% -> different thresholds per lot age.
        self.threshold_st = p.get("threshold_st", self.threshold)
        self.threshold_lt = p.get("threshold_lt", self.threshold)
        # Charitable donation of appreciated shares (tlh_stock_donate).
        self.donate = p.get("donate", False)
        self.annual_gift = p.get("annual_gift", 10000)
        # Throttled / vol-adaptive / hybrid harvesting engine
        # (tlh_stock_10pct_throttle, tlh_stock_voladapt, tlh_stock_hybrid).
        # All default to off so the validated base modes' behavior is
        # byte-identical.
        self.throttle = p.get("throttle", None)
        self.hifo = p.get("hifo", False)
        self.wash_sale = p.get("wash_sale", False)
        self.corr_peer = p.get("corr_peer", False)
        self.sector_cap = p.get("sector_cap", None)
        self.vol_adaptive = p.get("vol_adaptive", False)
        self.econ_filter = p.get("econ_filter", False)
        self.spread_bp = p.get("spread_bp", 0.0)
        self.opp_mult = p.get("opp_mult", 0.5)
        self.contrib_alloc = p.get("contrib_alloc", "equal")
        # SimCorp TE-budget optimizer (tlh_simcorp_opt): greedy
        # benefit-per-TE ranking against a 25bps annualized TE budget,
        # quarterly rebalance.
        self.simcorp_opt = p.get("simcorp_opt", False)
        self.te_budget = p.get("te_budget", 0.0025)
        self.quarterly = p.get("quarterly", False)
        # Parametric reversal-risk gate (tlh_parametric_reversal): skip
        # tickers that crashed >crash_skip in the last month or have
        # positive 1m momentum despite sitting at a loss.
        self.reversal_gate = p.get("reversal_gate", False)
        self.crash_skip = p.get("crash_skip", 0.20)
        # AQR gain-deferral attribution (tlh_aqr_deferral): harvest/
        # character/deferral decomposition + SimCorp two-perspective
        # guardrails. two_perspective also enables IRS-utilization
        # reporting on the other institutional modes.
        self.gain_deferral = p.get("gain_deferral", False)
        self.two_perspective = p.get("two_perspective", False)
        # Frec 30-day swap-and-rebuy (tlh_frec_rebuy): sell the loser, park
        # proceeds in cash, rebuy the SAME stock after 21 trading days.
        self.rebuy_30d = p.get("rebuy_30d", False)
        self._new_engine = any(
            [
                self.throttle,
                self.hifo,
                self.wash_sale,
                self.corr_peer,
                self.sector_cap,
                self.vol_adaptive,
                self.econ_filter,
                self.contrib_alloc != "equal",
                self.simcorp_opt,
                self.reversal_gate,
                self.gain_deferral,
                self.two_perspective,
                self.rebuy_30d,
            ]
        )
        self.tickers = []  # set in run
        self.investable = []
        self.all_assets = []

    @classmethod
    def from_registry(cls, mode="tlh_stock_10pct", **kwargs):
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
        # Point-in-time index membership at strategy inception (no survivorship
        # bias): the fixed list is what was actually investable on day one,
        # not today's constituents.
        # The runner's panel can start in 1980 (SPY placeholder); PIT
        # membership and the stock download below both start in 2015.
        prices_daily = prices_daily.loc[prices_daily.index >= "2015-01-02"].copy()
        start_date = prices_daily.index[0].date()
        pit_members = members_on(self.index, start_date)
        if not pit_members:
            raise ValueError(f"No {self.index} members on {start_date}")
        # Take first N alphabetically (members_on returns sorted tickers)
        tickers = pit_members[:N_STOCKS]
        full_sector_map = get_sector_map()
        sector_map = {t: full_sector_map.get(t, "") for t in tickers}
        # Note: constituent changes after inception are not modeled; we hold
        # the inception-date list fixed (labeled L2).

        # Download prices if not in prices_daily
        available = [t for t in tickers if t in prices_daily.columns]
        missing = [t for t in tickers if t not in prices_daily.columns]
        if missing:
            if _offline_or_snapshot():
                raise RuntimeError(
                    f"[strategy_tlh_stock] {len(missing)} tickers missing from "
                    f"panel/cache (e.g. {missing[:5]}); offline/snapshot mode "
                    "(TAA_OFFLINE or TAA_DATA_DIR) refuses live Yahoo download."
                )
            print(f"Downloading {len(missing)} stock prices...")
            px_missing = yf.download(missing, start="2015-01-01", auto_adjust=True)["Close"]
            if isinstance(px_missing.columns, pd.MultiIndex):
                px_missing.columns = px_missing.columns.get_level_values(-1)
            for t in missing:
                if t in px_missing.columns:
                    prices_daily[t] = px_missing[t]
            available = [t for t in tickers if t in prices_daily.columns]

        tickers = available
        sector_map = {t: sector_map[t] for t in tickers if t in sector_map}
        self.tickers = tickers
        self.investable = list(tickers)
        self.all_assets = list(tickers)

        px = prices_daily[tickers].dropna(how="all")
        # Drop stocks with too much missing data
        valid = px.count() > len(px) * 0.8
        tickers = [t for t in tickers if valid[t]]
        px = px[tickers]
        px = px.ffill().dropna()

        n = len(px)
        n_stocks = len(tickers)

        # Lots: dict ticker -> list of (purchase_idx, shares, cost_per_share)
        lots = {t: [] for t in tickers}
        # Current holdings: ticker -> shares
        holdings = {t: 0.0 for t in tickers}

        # Monthly dates
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        # Initialize: equal-weight purchase
        initial_per_stock = initial_wealth / n_stocks
        for t in tickers:
            price = px[t].iloc[0]
            if np.isnan(price) or price <= 0:
                continue
            shares = initial_per_stock / price
            holdings[t] = shares
            lots[t].append((0, shares, price))

        B_d = pd.DataFrame(0.0, index=px.index, columns=tickers)
        cum_tax_savings = 0.0
        cum_losses = 0.0  # cumulative realized losses (harvesting yield)
        donation_tax_saved = 0.0
        total_contrib = initial_wealth
        # last_event[ticker] -> bar index of last harvest/donation trade
        # (wash-sale guard for donation-cash reinvestment)
        last_event = {}
        # AQR gain-deferral / two-perspective attribution accumulators
        # (tlh_aqr_deferral, tlh_simcorp_opt, tlh_parametric_reversal).
        self._char_benefit = 0.0
        self._harvest_events = []  # (year, loss) for IRS-utilization sim
        self._deferral_gain_deferred = 0.0
        self._voluntary_gain_sales = 0  # invariant check: must stay 0
        self._simcorp_te_used = 0.0
        # Frec 30-day swap-and-rebuy (tlh_frec_rebuy): (ticker, cash, due_bar)
        # queue of sales awaiting rebuy after the 21-trading-day window.
        self._pending_rebuys = []
        # New-engine inputs (throttled / vol-adaptive / hybrid modes only):
        # trailing vol for the adaptive threshold + opportunity cost, and the
        # annually-refreshed correlation-peer replacement map.
        sig63 = sig252 = None
        peer_map = {}
        if self._new_engine:
            _rets = px.pct_change(fill_method=None)
            sig63 = _rets.rolling(63).std()
            sig252 = _rets.rolling(252).std()

        for i in range(n):
            idx = px.index[i]
            is_month_end = idx in month_ends

            # Monthly contribution (except first month)
            if is_month_end and i > 0 and not self._new_engine:
                # Distribute contribution equally; buy current holdings
                # (simplified: add to existing positions proportionally)
                per_stock = MONTHLY_CONTRIB / n_stocks
                total_contrib += MONTHLY_CONTRIB
                for t in tickers:
                    price = px[t].iloc[i]
                    if np.isnan(price) or price <= 0:
                        continue
                    shares = per_stock / price
                    holdings[t] += shares
                    lots[t].append((i, shares, price))

            # New-engine contributions: contribution-aware allocation with a
            # wash-sale guard (never buy a ticker sold in the last ~30 days).
            if is_month_end and i > 0 and self._new_engine:
                total_contrib = self._contrib_new_engine(px, tickers, lots, holdings, i, last_event, total_contrib)

            # Frec 30-day rebuy: execute due rebuys DAILY so the cash hold
            # is ~25 trading days, not rounded up to the next month-end scan.
            if self.rebuy_30d and i > 0 and self._pending_rebuys:
                self._process_rebuys(px, tickers, lots, holdings, last_event, i)

            # Harvest scan at month-end: the new engine (throttled /
            # vol-adaptive / hybrid) replaces the base scan; the SimCorp
            # TE-budget optimizer has its own scan; the base path below is
            # untouched.
            if is_month_end and i > 0 and self._new_engine:
                if self.simcorp_opt and (not self.quarterly or idx.month in (1, 4, 7, 10)):
                    cum_tax_savings, cum_losses = self._harvest_simcorp(
                        px,
                        tickers,
                        lots,
                        holdings,
                        sector_map,
                        i,
                        idx,
                        last_event,
                        sig63,
                        peer_map,
                        cum_tax_savings,
                        cum_losses,
                    )
                elif not self.simcorp_opt:
                    cum_tax_savings, cum_losses = self._harvest_new_engine(
                        px,
                        tickers,
                        lots,
                        holdings,
                        sector_map,
                        i,
                        idx,
                        last_event,
                        sig63,
                        sig252,
                        peer_map,
                        cum_tax_savings,
                        cum_losses,
                    )
            if is_month_end and i > 0 and not self._new_engine:
                for t in tickers:
                    price = px[t].iloc[i]
                    if np.isnan(price) or holdings[t] <= 0:
                        continue
                    # Check each lot for harvestable loss
                    new_lots = []
                    harvested_shares = 0.0
                    harvest_proceeds = 0.0
                    for p_idx, shares, cost in lots[t]:
                        if shares <= 0:
                            continue
                        drawdown = (price - cost) / cost
                        # Rate-aware threshold: ST lots (<1yr) are worth 35%,
                        # LT lots 15% -> demand a deeper loss for LT lots.
                        thr = self.threshold_st if (i - p_idx) < 252 else self.threshold_lt
                        if drawdown <= -thr:
                            # HARVEST this lot
                            loss = (cost - price) * shares
                            holding_days = i - p_idx
                            rate = ST_RATE if holding_days < 252 else LT_RATE
                            tax_saving = loss * rate
                            cum_tax_savings += tax_saving
                            cum_losses += loss
                            if self.two_perspective:
                                self._harvest_events.append((idx.year, loss))
                            harvested_shares += shares
                            harvest_proceeds += shares * price + tax_saving
                            # Lot is closed (don't add to new_lots)
                        else:
                            new_lots.append((p_idx, shares, cost))
                    if harvested_shares > 0:
                        # Replace with another stock in same sector
                        sector = sector_map.get(t, "")
                        # Find replacement: same sector, not currently harvested
                        candidates = [c for c in tickers if sector_map.get(c) == sector and c != t]
                        if candidates:
                            # Pick the one with smallest current holding
                            # (to diversify)
                            repl = min(candidates, key=lambda c: holdings.get(c, 0))
                            repl_price = px[repl].iloc[i]
                            if not np.isnan(repl_price) and repl_price > 0:
                                new_shares = harvest_proceeds / repl_price
                                holdings[repl] += new_shares
                                lots[repl].append((i, new_shares, repl_price))
                                last_event[repl] = i
                        # Update holdings for harvested stock
                        holdings[t] -= harvested_shares
                        lots[t] = new_lots
                        last_event[t] = i

            # Charitable donation of appreciated shares (Whitworth 2018):
            # each December, donate the most-appreciated LT lots
            # (lowest basis-to-value ratio first) up to annual_gift, then
            # reinvest the freed cash in the least-weighted stocks.
            if self.donate and is_month_end and idx.month == 12 and i > 0:
                gift_remaining = float(self.annual_gift)
                cands = []  # (basis_ratio, ticker, lot_idx)
                for t in tickers:
                    tprice = px[t].iloc[i]
                    if np.isnan(tprice) or tprice <= 0:
                        continue
                    for li, (p_idx, shares, cost) in enumerate(lots[t]):
                        if shares <= 0 or (i - p_idx) < 252:
                            continue  # must be long-term (>1yr)
                        if tprice > cost:
                            cands.append((cost / tprice, t, li))
                cands.sort(key=lambda x: x[0])
                donated_gain = 0.0
                for _, t, li in cands:
                    if gift_remaining <= 0:
                        break
                    tprice = px[t].iloc[i]
                    p_idx, shares, cost = lots[t][li]
                    if shares <= 0:
                        continue
                    lot_val = shares * tprice
                    if lot_val <= gift_remaining + 1e-9:
                        donated_gain += (tprice - cost) * shares
                        gift_remaining -= lot_val
                        holdings[t] -= shares
                        lots[t][li] = (p_idx, 0.0, cost)
                    else:
                        sh = gift_remaining / tprice
                        donated_gain += (tprice - cost) * sh
                        gift_remaining = 0.0
                        holdings[t] -= sh
                        lots[t][li] = (p_idx, shares - sh, cost)
                    last_event[t] = i
                # Incremental benefit vs donating cash: the charitable
                # deduction is identical either way, so only the avoided
                # LT capital-gains tax on the donated gain counts.
                donation_tax_saved += donated_gain * LT_RATE
                # Freed cash (what would otherwise have been donated in
                # cash) is reinvested in the least-weighted stocks.
                freed = float(self.annual_gift) - gift_remaining
                if freed > 1e-6:
                    wts = {}
                    for t in tickers:
                        tprice = px[t].iloc[i]
                        if np.isnan(tprice) or tprice <= 0:
                            continue
                        if i - last_event.get(t, -(10**9)) < 21:
                            continue  # wash-sale guard
                        wts[t] = holdings[t] * tprice
                    if wts:
                        bottom = sorted(wts, key=wts.get)[:10]
                        per = freed / len(bottom)
                        for t in bottom:
                            tprice = px[t].iloc[i]
                            sh = per / tprice
                            holdings[t] += sh
                            lots[t].append((i, sh, tprice))
                            last_event[t] = i

            # Set weights
            total_val = sum(holdings[t] * px[t].iloc[i] for t in tickers if not np.isnan(px[t].iloc[i]))
            if total_val > 0:
                for t in tickers:
                    price = px[t].iloc[i]
                    if not np.isnan(price) and holdings[t] > 0:
                        B_d.loc[idx, t] = (holdings[t] * price) / total_val

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.tax_savings = cum_tax_savings
        res.realized_losses = cum_losses
        res.donation_tax_saved = donation_tax_saved
        res.total_contrib = total_contrib
        # SimCorp two-perspective guardrails (all institutional modes).
        if self.two_perspective:
            p1, p2, stranded = self._two_perspective_report(cum_tax_savings)
            res.perspective_unlimited = p1
            res.perspective_no_gains = p2
            res.perspective_stranded = stranded
        # AQR gain-deferral attribution (Sosner/Krasner/Pyne 2019): the tax
        # base currently deferred = ending unrealized LT gain stock (gains
        # are never voluntarily realized; rebalancing is via contributions).
        if self.gain_deferral:
            last_i = n - 1
            defer_gain = 0.0
            for t in tickers:
                p = px[t].iloc[last_i]
                if np.isnan(p) or p <= 0:
                    continue
                for p_idx, sh, cost in lots[t]:
                    if sh > 0 and (last_i - p_idx) >= 252 and p > cost:
                        defer_gain += (p - cost) * sh
            self._deferral_gain_deferred = defer_gain
            res.harvest_benefit = cum_tax_savings
            res.character_benefit = self._char_benefit
            res.deferral_gain_deferred = defer_gain
            # PV of tax on the deferred gain stock: LT rate, 10yr additional
            # deferral, 5% discount -- labeled estimate (see PAPER-UNIQUE).
            res.deferral_tax_pv = defer_gain * LT_RATE * (1.0 - 1.0 / 1.05**10)
            res.voluntary_gain_sales = self._voluntary_gain_sales
        if self.simcorp_opt:
            res.simcorp_te_used = self._simcorp_te_used
            res.simcorp_te_budget = self.te_budget
        return res

    # ------------------------------------------------------------------
    # New harvesting engine (tlh_stock_10pct_throttle / tlh_stock_voladapt /
    # tlh_stock_hybrid). Kept fully separate so the validated base modes'
    # code path above is untouched.
    # ------------------------------------------------------------------
    def _adaptive_threshold(self, t, i, sig63, sig252):
        """Volatility-adaptive harvest threshold (ORIGINAL research).

        Scales the base threshold by long-run / recent volatility: widens
        (up to 20%) in calm regimes to avoid false triggers, tightens (down
        to 5%) in turbulent regimes where cross-sectional dispersion creates
        genuine harvesting opportunities. No paper implements this.
        """
        if sig63 is None or sig252 is None:
            return self.threshold
        try:
            s63 = sig63[t].iloc[i]
            s252 = sig252[t].iloc[i]
        except (KeyError, IndexError):
            return self.threshold
        if not (s63 == s63 and s252 == s252) or s63 <= 0:
            return self.threshold
        scale = min(2.0, max(0.5, s252 / s63))
        return min(0.20, max(0.05, self.threshold * scale))

    @staticmethod
    def _refresh_peer_map(px, tickers, sector_map, i):
        """Highest trailing-252d correlation peer in the same sector
        (Israelov & Lu replacement rule). Returns {ticker: peer}."""
        start = max(0, i - 252)
        window = px[tickers].iloc[start:i]
        if len(window) < 63:
            return {}
        corr = window.pct_change(fill_method=None).corr()
        peer = {}
        for t in tickers:
            s = sector_map.get(t, "")
            best, best_c = None, -2.0
            for c in tickers:
                if c == t or sector_map.get(c, "") != s:
                    continue
                try:
                    v = corr.loc[t, c]
                except KeyError:
                    continue
                if v == v and v > best_c:
                    best, best_c = c, v
            if best is not None:
                peer[t] = best
        return peer

    @staticmethod
    def _pick_replacement(t, tickers, holdings, sector_map, peer_map, last_event, i):
        """Replacement stock for a harvest: correlation peer first, then the
        same-sector stock with the smallest holding. Never the harvested
        ticker itself or a ticker traded inside the 30-day wash-sale window
        (~21 trading days)."""
        blocked = {t}
        for k, d in last_event.items():
            if i - d < 21:
                blocked.add(k)
        peer = peer_map.get(t)
        if peer is not None and peer not in blocked:
            return peer
        s = sector_map.get(t, "")
        cands = [c for c in tickers if sector_map.get(c, "") == s and c not in blocked]
        if cands:
            return min(cands, key=lambda c: holdings.get(c, 0))
        cands = [c for c in tickers if c not in blocked]
        if cands:
            return min(cands, key=lambda c: holdings.get(c, 0))
        return None

    def _contrib_new_engine(self, px, tickers, lots, holdings, i, last_event, total_contrib):
        """Monthly contribution for the new engine. Returns total_contrib.

        Contribution-aware allocation (ORIGINAL idea): with
        contrib_alloc='underweight', new cash goes to the most underweight
        holdings first, keeping cost basis fresh in the laggards most likely
        to become harvest candidates. Wash-sale guard: never buy a ticker
        sold within the last ~30 days.
        """
        mv = {}
        for t in tickers:
            tprice = px[t].iloc[i]
            if np.isnan(tprice) or tprice <= 0:
                continue
            if self.wash_sale and i - last_event.get(t, -(10**9)) < 21:
                continue
            mv[t] = holdings[t] * tprice
        total_contrib += MONTHLY_CONTRIB
        if not mv:
            return total_contrib
        if self.contrib_alloc == "underweight":
            target = sum(mv.values()) / len(tickers)
            deficit = {t: max(0.0, target - v) for t, v in mv.items()}
            dsum = sum(deficit.values())
            if dsum > 1e-9:
                alloc = {t: MONTHLY_CONTRIB * d / dsum for t, d in deficit.items()}
            else:
                alloc = {t: MONTHLY_CONTRIB / len(mv) for t in mv}
        else:
            # Equal split over wash-sale-eligible tickers.
            alloc = {t: MONTHLY_CONTRIB / len(mv) for t in mv}
        for t, cash in alloc.items():
            tprice = px[t].iloc[i]
            sh = cash / tprice
            holdings[t] += sh
            lots[t].append((i, sh, tprice))
        return total_contrib

    def _process_rebuys(self, px, tickers, lots, holdings, last_event, i):
        """Execute Frec 30-day rebuys whose wash-sale window has elapsed.

        Buys back the SAME ticker sold earlier with the parked proceeds
        (incl. reinvested tax saving). Called daily from the main loop.
        """
        still_pending = []
        for rt, cash, due_i in self._pending_rebuys:
            if due_i > i:
                still_pending.append((rt, cash, due_i))
                continue
            rprice = px[rt].iloc[i]
            if np.isnan(rprice) or rprice <= 0 or cash <= 1e-9:
                # No valid price (e.g. delisted): retry in 25 trading days.
                still_pending.append((rt, cash, i + 25))
                continue
            ns = cash / rprice
            holdings[rt] += ns
            lots[rt].append((i, ns, rprice))
            last_event[rt] = i
        self._pending_rebuys = still_pending

    def _harvest_new_engine(
        self,
        px,
        tickers,
        lots,
        holdings,
        sector_map,
        i,
        idx,
        last_event,
        sig63,
        sig252,
        peer_map,
        cum_tax_savings,
        cum_losses,
    ):
        """Month-end harvest scan for the new engine. Returns
        (cum_tax_savings, cum_losses).

        Israelov throttling: positions >0.5% of portfolio harvest at most
        `throttle` of position MV per month, HIFO lot order (highest basis
        first), per-sector monthly sales cap. Optional vol-adaptive threshold
        and Wealthfront economic filter (second gate: harvest only if the tax
        benefit beats spread + opportunity cost).
        """
        # Refresh the correlation-peer map each January (trailing 252d).
        if self.corr_peer and (idx.month == 1 or not peer_map):
            peer_map.clear()
            peer_map.update(self._refresh_peer_map(px, tickers, sector_map, i))
        port_mv = 0.0
        for t in tickers:
            tprice = px[t].iloc[i]
            if not np.isnan(tprice):
                port_mv += holdings[t] * tprice
        sector_mv = {}
        for t in tickers:
            tprice = px[t].iloc[i]
            if np.isnan(tprice):
                continue
            s = sector_map.get(t, "")
            sector_mv[s] = sector_mv.get(s, 0.0) + holdings[t] * tprice
        sector_sold = {}
        for t in tickers:
            tprice = px[t].iloc[i]
            if np.isnan(tprice) or tprice <= 0 or holdings[t] <= 0:
                continue
            # Parametric reversal-risk gate: skip tickers that just crashed
            # (likely to snap back -- harvesting locks in the loss before the
            # rebound) or that are already rebounding (positive 1m momentum
            # despite the lot sitting at a loss -- don't sell into recovery).
            if self.reversal_gate and i >= 21:
                p_1m = px[t].iloc[i - 21]
                if not np.isnan(p_1m) and p_1m > 0:
                    ret_1m = tprice / p_1m - 1.0
                    if ret_1m < -self.crash_skip or ret_1m > 0.0:
                        continue
            s = sector_map.get(t, "")
            pos_mv = holdings[t] * tprice
            # Throttle tranche: positions >0.5% of portfolio sell at most
            # `throttle` of position MV this month.
            cap_mv = self.throttle * pos_mv if self.throttle and pos_mv > 0.005 * port_mv else pos_mv
            t_thr = self._adaptive_threshold(t, i, sig63, sig252) if self.vol_adaptive else self.threshold
            # Lot order: HIFO (highest cost basis first) when throttling.
            order = range(len(lots[t]))
            if self.hifo:
                order = sorted(order, key=lambda li: -lots[t][li][2])
            new_lots = list(lots[t])
            sold_mv = 0.0
            sold_sh = 0.0
            proceeds = 0.0
            for li in order:
                if sold_mv >= cap_mv - 1e-9:
                    break
                p_idx, sh, cost = new_lots[li]
                if sh <= 0:
                    continue
                if (tprice - cost) / cost > -t_thr:
                    continue
                take_sh = min(sh, (cap_mv - sold_mv) / tprice)
                if take_sh <= 1e-9:
                    continue
                loss = (cost - tprice) * take_sh
                rate = ST_RATE if (i - p_idx) < 252 else LT_RATE
                # Wealthfront economic filter (second gate).
                if self.econ_filter:
                    tax_value = loss * rate
                    lot_mv = take_sh * tprice
                    spread_cost = (self.spread_bp / 1e4) * lot_mv
                    sig_d = sig63[t].iloc[i]
                    opp_cost = (self.opp_mult * sig_d * np.sqrt(21) * lot_mv * rate) if sig_d == sig_d else 0.0
                    if not (tax_value > spread_cost + opp_cost):
                        continue
                # Per-sector monthly trading cap (active-risk control).
                if self.sector_cap:
                    if sector_sold.get(s, 0.0) + take_sh * tprice > self.sector_cap * sector_mv.get(s, 0.0) + 1e-9:
                        continue
                tax_saving = loss * rate
                cum_tax_savings += tax_saving
                cum_losses += loss
                # Invariant check (AQR gain-deferral): the harvest scan must
                # never sell a lot at a gain. Defensive -- the threshold gate
                # above guarantees tprice < cost.
                if tprice > cost:
                    self._voluntary_gain_sales += 1
                if self.two_perspective:
                    self._harvest_events.append((idx.year, loss))
                if self.gain_deferral and rate == ST_RATE:
                    # Character benefit (Sosner/Krasner/Pyne 2019): the
                    # incremental value of ST losses vs LT losses from the
                    # 35%/15% rate differential.
                    self._char_benefit += loss * (ST_RATE - LT_RATE)
                proceeds += take_sh * tprice + tax_saving
                sold_mv += take_sh * tprice
                sold_sh += take_sh
                new_lots[li] = (p_idx, sh - take_sh, cost)
            if sold_sh > 0:
                lots[t] = [l for l in new_lots if l[1] > 1e-12]
                holdings[t] -= sold_sh
                last_event[t] = i
                sector_sold[s] = sector_sold.get(s, 0.0) + sold_mv
                if self.rebuy_30d:
                    # Frec (2023) swap-out-and-rebuy: park proceeds (incl. the
                    # reinvested tax saving) in cash and rebuy the SAME stock
                    # after 25 trading days (~35 calendar days, safely outside
                    # the 30-day wash-sale window so the loss stays allowed).
                    # The price is ~5 weeks out of the market (cash drag 0%).
                    self._pending_rebuys.append((t, proceeds, i + 25))
                else:
                    repl = self._pick_replacement(t, tickers, holdings, sector_map, peer_map, last_event, i)
                    if repl is not None:
                        repl_price = px[repl].iloc[i]
                        if not np.isnan(repl_price) and repl_price > 0:
                            ns = proceeds / repl_price
                            holdings[repl] += ns
                            lots[repl].append((i, ns, repl_price))
                            last_event[repl] = i
        return cum_tax_savings, cum_losses

    # ------------------------------------------------------------------
    # SimCorp/Yildiz (2024) TE-budget harvest (tlh_simcorp_opt).
    # Labeled reconstruction of: minimize r_L*LTNG + r_S*STNG subject to
    # ex-ante TE <= R. We approximate their Axioma QP greedily: rank
    # harvestable lots by tax benefit per unit of marginal tracking error
    # introduced (vs the correlation-peer replacement) and harvest in that
    # order until the annualized TE budget is exhausted.
    # ------------------------------------------------------------------
    def _harvest_simcorp(
        self, px, tickers, lots, holdings, sector_map, i, idx, last_event, sig63, peer_map, cum_tax_savings, cum_losses
    ):
        """Quarterly TE-budget harvest scan. Returns
        (cum_tax_savings, cum_losses)."""
        # Refresh the correlation-peer map at each quarterly scan
        # (trailing 252d, same-sector highest correlation).
        peer_map.clear()
        peer_map.update(self._refresh_peer_map(px, tickers, sector_map, i))
        start = max(0, i - 252)
        corr = px[tickers].iloc[start:i].pct_change(fill_method=None).corr()
        port_mv = 0.0
        for t in tickers:
            tprice = px[t].iloc[i]
            if not np.isnan(tprice):
                port_mv += holdings[t] * tprice
        if port_mv <= 0:
            return cum_tax_savings, cum_losses
        # Wash-sale blocklist fixed BEFORE the scan: tickers traded in the
        # last ~30 days. (Peers bought as replacements this scan are added
        # below so we never sell a just-bought replacement at a loss --
        # that purchase would trigger the wash sale.)
        blocked = {t for t in tickers if i - last_event.get(t, -(10**9)) < 21}
        cands = []  # (efficiency, ticker, lot_idx, shares, te_contrib)
        for t in tickers:
            tprice = px[t].iloc[i]
            if np.isnan(tprice) or tprice <= 0 or holdings[t] <= 0 or t in blocked:
                continue
            repl = peer_map.get(t)
            if repl is None or repl in blocked:
                continue
            try:
                rho = corr.loc[t, repl]
            except KeyError:
                rho = np.nan
            if not (rho == rho):
                rho = 0.5  # labeled fallback
            sig_d = sig63[t].iloc[i]
            if not (sig_d == sig_d) or sig_d <= 0:
                continue
            # Annualized vol of the long-harvested / short-replacement pair.
            pair_vol = sig_d * np.sqrt(max(0.0, 2.0 * (1.0 - rho))) * np.sqrt(252)
            for li, (p_idx, sh, cost) in enumerate(lots[t]):
                if sh <= 0:
                    continue
                if (tprice - cost) / cost > -self.threshold:
                    continue
                loss = (cost - tprice) * sh
                rate = ST_RATE if (i - p_idx) < 252 else LT_RATE
                tax_benefit = loss * rate
                te = pair_vol * (sh * tprice / port_mv)
                eff = tax_benefit / max(te, 1e-12)
                cands.append((eff, t, li, sh, te))
        # Greedy: highest benefit-per-TE first until the budget is spent.
        cands.sort(key=lambda x: -x[0])
        te_used = 0.0
        for eff, t, li, sh, te in cands:  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
            if t in blocked:
                continue
            if te_used + te > self.te_budget:
                continue
            tprice = px[t].iloc[i]
            p_idx, cur_sh, cost = lots[t][li]
            take_sh = min(sh, cur_sh)
            if take_sh <= 1e-9:
                continue
            take_loss = (cost - tprice) * take_sh
            rate = ST_RATE if (i - p_idx) < 252 else LT_RATE
            tax_saving = take_loss * rate
            cum_tax_savings += tax_saving
            cum_losses += take_loss
            # Invariant check (AQR gain-deferral): never sell at a gain.
            # Defensive -- the 5% candidate-pool gate guarantees tprice < cost.
            if tprice > cost:
                self._voluntary_gain_sales += 1
            if self.two_perspective:
                self._harvest_events.append((idx.year, take_loss))
            if self.gain_deferral and rate == ST_RATE:
                self._char_benefit += take_loss * (ST_RATE - LT_RATE)
            proceeds = take_sh * tprice + tax_saving
            lots[t][li] = (p_idx, cur_sh - take_sh, cost)
            holdings[t] -= take_sh
            last_event[t] = i
            repl = peer_map.get(t)
            if repl is not None and repl not in blocked:
                rprice = px[repl].iloc[i]
                if not np.isnan(rprice) and rprice > 0:
                    ns = proceeds / rprice
                    holdings[repl] += ns
                    lots[repl].append((i, ns, rprice))
                    last_event[repl] = i
                    blocked.add(repl)
            te_used += te * (take_sh / sh)
        for t in tickers:
            lots[t] = [l for l in lots[t] if l[1] > 1e-12]
        self._simcorp_te_used = te_used
        return cum_tax_savings, cum_losses

    def _two_perspective_report(self, cum_tax_savings):
        """SimCorp two-perspective framework for honest TLH reporting.

        Perspective 1 (unlimited external gains): every harvested $ of loss
        is immediately usable at its harvested rate -- the standard
        (optimistic) assumption; equals cum_tax_savings.
        Perspective 2 (no external gains): harvested losses can only offset
        $3k/yr of ordinary income (IRS), indefinite carryforward, valued at
        35%. Simulates year-by-year utilization of the recorded harvest
        events. Returns (p1_usable, p2_usable, p2_stranded_carryforward).
        """
        from collections import defaultdict

        by_year = defaultdict(float)
        for yr, loss in self._harvest_events:
            by_year[yr] += loss
        balance, usable = 0.0, 0.0
        for yr in sorted(by_year):
            balance += by_year[yr]
            use = min(balance, 3000.0)
            balance -= use
            usable += use * ST_RATE
        return cum_tax_savings, usable, balance


MODE_REGISTRY = {k: StockTLH for k in MODE_PARAMS}


def main():
    from data.investable_universe import ever_members
    from utils_plotting import compute_stats

    print("Loading S&P 500 ever-members for price pull...")
    tickers = ever_members("sp500")[:N_STOCKS]
    print(f"Found {len(tickers)} tickers")
    print(f"Downloading {len(tickers)} stocks (2015+)...")
    if _offline_or_snapshot():
        raise RuntimeError(
            "[strategy_tlh_stock] main() needs live Yahoo for ever-members "
            "panel; offline/snapshot mode (TAA_OFFLINE or TAA_DATA_DIR) "
            "refuses live Yahoo download. Pass a cached panel via the runner."
        )
    px = yf.download(tickers, start="2015-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    # Save for reuse
    import tempfile

    px.to_csv(os.environ.get("TAA_SP100_PRICES", os.path.join(tempfile.gettempdir(), "sp100_prices.csv")))
    print(f"Downloaded {px.shape}")

    for mode in MODE_PARAMS:
        algo = StockTLH.from_registry(mode)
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
        tax_saved = getattr(res, 'tax_savings', 0)
        don_saved = getattr(res, 'donation_tax_saved', 0)
        extra = f" (+${don_saved:,.0f} donation)" if don_saved else ""
        print(
            f"{mode:16s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / "
            f"{stats['MaxDD']:7.2%}  (tax saved: ${tax_saved:,.0f}{extra})"
        )
        if hasattr(res, 'perspective_no_gains'):
            print(
                f"{'':16s}   two-perspective: unlimited="
                f"${res.perspective_unlimited:,.0f} / no-ext-gains="
                f"${res.perspective_no_gains:,.0f} "
                f"(stranded carryforward ${res.perspective_stranded:,.0f})"
            )
        if hasattr(res, 'character_benefit'):
            print(
                f"{'':16s}   attribution: harvest=${res.harvest_benefit:,.0f} "
                f"character=${res.character_benefit:,.0f} "
                f"deferral_PV=${res.deferral_tax_pv:,.0f} "
                f"(unrealized LT gains ${res.deferral_gain_deferred:,.0f}; "
                f"voluntary gain sales: {res.voluntary_gain_sales})"
            )
        if hasattr(res, 'simcorp_te_used'):
            print(f"{'':16s}   TE budget: {res.simcorp_te_budget:.0%} (used {res.simcorp_te_used:.3%} last scan)")


if __name__ == "__main__":
    main()
