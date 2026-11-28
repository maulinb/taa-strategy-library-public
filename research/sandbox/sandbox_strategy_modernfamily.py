"""MarketGauge Modern Family — market-phase engine (LABELED RECONSTRUCTION).

====================================================================
1. SOURCE
====================================================================
Vendor framework: Michele "Mish" Schneider (Chief Strategist,
MarketGauge.com) — the "Economic Modern Family" of sector ETFs read
through MarketGauge's six market phases. Sources captured
2026-11-24 in docs/literature/web/marketgauge/ (source.md +
paper-page.md):

  * Family membership — MarketGauge, "The Economic Modern Family:
    How You Can Stay On The Right Side of The Market"
    (marketgauge.com/resources/the-modern-family-...): "a combination
    of one market index and 5 varying sectors and groups" — IWM
    (Russell 2000, "Grandpa"), XRT (Retail, "Grandma"), KRE (Regional
    Banks, "Prodigal Son"), IYT (Transportation, "Tran"), IBB
    (Biotechnology, "Big Brother"), SMH (Semiconductors, "Sister");
    "Cousin Crypto" (Bitcoin) named the newest member. SPY/DIA/QQQ
    are NOT members — they are the major indices the family is read
    against. ITB (in some third-party lists) is NOT on MarketGauge's
    family page and is excluded.
  * Phase definitions — MarketGauge Glossary of Terms, "Market
    Phases" (marketgauge.com/glossary-of-terms/): the ONLY exhaustive
    published definition set; six phases from the 50 DMA vs 200 DMA
    stack and price vs each average (quoted verbatim in the capture).
  * Naming variant — Better System Trader's exposition of Mish's
    podcast teaching names the same six configurations Bullish /
    Caution / Distribution / Bearish / Warning / Recovery (BST
    "Caution" = glossary "Warning"; BST "Warning" = glossary
    "Recovery"; BST "Recovery" = glossary "Accumulation"). We use
    the GLOSSARY names — MarketGauge's own published glossary.

Replication status: LABELED RECONSTRUCTION (the Vermeulen class).
What is published and implemented literally: the six members and
the six positional phase definitions. What is NOT published
anywhere we could find: any slope threshold (the glossary preamble
and tutorials use slope language narratively — "stacked and
sloped", "50 DMA starting to flatten" — with no window or number),
any confirmation/persistence rule (the "fake phase change" is
discussed qualitatively), any aggregation rule across members, any
phase->position mapping, any rebalance frequency, and any track
record for a phase-driven model. Everything downstream of the
per-member phase is OUR mechanization (section 4), pre-registered
before grading. Verdict: PARTIAL by construction — HOLD, do not
promote. Nothing here is an exact replication claim.

Validation: no published figures exist to match, so validation is
descriptive only (phase distribution, agreement with the 2008 /
2020 / 2022 regimes, mode grades vs SPY buy-and-hold) — see
hidden_files/modernfamily_build_2026-11-24.md.

====================================================================
2. ALGORITHM INTUITION
====================================================================
The bet: the market's health is better read from a small family of
economically distinct sectors (small caps, the consumer, regional
banks, transports, speculative biotech, semiconductors) than from
the cap-weighted index itself — "a family that trades together
tends to stay together", and the family gauges "how aggressive or
not to be on the long or short side". Each member's phase locates
it in the market cycle from three facts only: is the 50 DMA above
the 200 DMA, and is price above each average. Averaging the family
turns six noisy sector reads into one exposure dial: full exposure
when the family is bullish, stepped down as members roll through
warning/distribution, zero when the family is bearish. The second
mode holds the family itself — equal-weight every member that is
not in a bearish phase — instead of renting the signal to SPY.

====================================================================
3. WHEN IT WORKS / WHEN IT DOESN'T
====================================================================
Works (observed, grading window 2007-05-30 -> 2026-11-19): slow
bears. The aggregate score was already <= 0.25 on the first trading
day of 2008 (the family rolled down through late 2007), averaged
0.33 over the GFC slide and 0.32 through the 2022 bear (first
<= 0.25 on 2022-01-21) — so mf_phase_spy lost -20.1% in CY2008 and
-7.1% in CY2022 against SPY's -36.2% / -18.6%.
Doesn't: fast crashes and V-bottoms. A 50/200-DMA phase engine is
structurally late both ways: the family was still constructive
(aggregate 0.78) in the month before the Feb-Mar 2020 crash and
first hit <= 0.25 only on 2020-03-09, two weeks in; and
mf_family_eq — whose only exit is a member's own bearish phase —
took the crash almost tick-for-tick with SPY (-34.2% vs -33.7%).
Range-bound years (2011, 2015-16) churn the dial without trend
payoff: mf_phase_spy lost -2.0% in CY2011 while SPY made +0.9%,
and daily evaluation costs real turnover (12.5x/yr one-way for
mf_phase_spy, 10.2x/yr for mf_family_eq — reported, not hidden).

====================================================================
4. PAPER-UNIQUE ITEMS
====================================================================
Published (implemented literally):
  - Universe: the six Modern Family ETFs (IWM, XRT, KRE, IYT, IBB,
    SMH). Cousin Crypto excluded — a named member on the current
    page, but it has no price history before 2014 and no leg in
    these modes; noted as a deviation forced by data, not a choice
    about the framework.
  - Phase rule (glossary, positional; s50 = 50 DMA, s200 = 200 DMA):
      s50 > s200, price > s50            -> bullish
      s50 > s200, price < s50, > s200    -> warning
      s50 > s200, price < s200           -> distribution
      s50 < s200, price < s50            -> bearish
      s50 < s200, price > s50, < s200    -> recovery
      s50 < s200, price > s200           -> accumulation
    DMAs are SMAs of adjusted closes (the glossary's SMA definition).
OUR mechanizations (NOT published; fixed before grading, not tuned):
  - Slopes ignored: the glossary's per-phase definitions carry no
    slope test and no published slope threshold exists.
  - Strict inequalities as published ("over"/"under"); an exact tie
    (price == DMA, or 50 DMA == 200 DMA) falls to the lower cell.
  - Phase scores: bullish 1.00, accumulation 0.75, recovery 0.75,
    warning 0.50, distribution 0.25, bearish 0.00.
  - Aggregate phase = equal-weight mean of member scores over the
    members with a computable phase that day; a day is tradable
    only once >= 4 of 6 members are computable.
  - Evaluation daily (Mish's read is a daily read; no rebalance
    frequency is published), next-close execution, gross (no cost),
    consistent with the Vermeulen sandbox convention.
  - mf_phase_spy: SPY weight = aggregate score, remainder BIL.
  - mf_family_eq: members not in a bearish phase are held at equal
    weight (1 / count of non-bearish members); the bearish members'
    share and any all-bearish day go to BIL.
  - Warmup: no phase until a member has 200 sessions of history
    (no weights before the data exists — no zero-filling).

====================================================================
5. DRAWDOWN ANATOMY
====================================================================
(Figures from the 2026-11-24 grading run; see the build report.)
- GFC, Jun 2007 -> Mar 2009: mf_phase_spy's MaxDD episode,
  -29.40% peak-to-trough against SPY buy-and-hold's -55.19% over
  the full window — the dial (aggregate mean 0.33 across the slide,
  at zero at the lows) halved the damage but did not dodge it: the
  mode starts 2007-05-30, weeks before the peak, at full family
  confidence. mf_family_eq's MaxDD is the same crisis and far
  worse: -48.76% (Jul 2007 -> Nov 2008) — members are held until
  individually bearish, and renormalized equal weight concentrates
  into the last non-bearish survivors as the family breaks down.
- COVID crash, Feb 19 -> Mar 23, 2020: mf_phase_spy -12.4% vs SPY
  -33.7% (the dial collapsed mid-crash, first <= 0.25 on Mar 9);
  mf_family_eq -34.2% — no protection at all, the bearish-phase
  exit is slower than a 5-week crash.
- 2022 bear (calendar year): mf_phase_spy -7.1% vs SPY -18.6% —
  the slow-grind anatomy the engine is built for; mf_family_eq
  -27.1%, worse than SPY, because warning/distribution members are
  still held at full equal weight.

====================================================================
6. WHERE TO FIND RESULTS
====================================================================
Build report (phase distribution, regime agreement, grades):
  goals/full-strategy-library-run-and-ranked-results/hidden_files/
  modernfamily_build_2026-11-24.md
Spec: docs/specs/strategy_modernfamily.md. Tests:
  research/sandbox/test_modernfamily.py. Sources:
  docs/literature/web/marketgauge/. Member cache + builder:
  research/sandbox/data/modernfamily_members_daily.csv,
  research/sandbox/pull_modernfamily_members.py.

====================================================================
7. MAINTENANCE NOTE FOR AI AGENTS
====================================================================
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

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402,F401

_HERE = os.path.dirname(os.path.abspath(__file__))
MEMBER_CACHE = os.path.join(_HERE, "data", "modernfamily_members_daily.csv")
MEMBER_BUILDER = "research/sandbox/pull_modernfamily_members.py"

# The published Economic Modern Family (MarketGauge's own page) with
# the role each member plays. SPY/DIA/QQQ are not members; ITB is
# not on the family page; Cousin Crypto is excluded (no pre-2014
# history, no leg in these modes — see docstring section 4).
FAMILY = {
    "IWM": "Grandpa — Russell 2000 small caps (the one index)",
    "XRT": "Grandma — Retail (consumer spending)",
    "KRE": "Prodigal Son — Regional Banks (financial-system health)",
    "IYT": "Tran — Transportation (supply vs demand)",
    "IBB": "Big Brother — Biotechnology (speculative money flow)",
    "SMH": "Sister — Semiconductors (innovation / tech trend)",
}
FAMILY_TICKERS = list(FAMILY)
# Members carried by data/taa_prices.csv vs the sandbox cache.
PANEL_MEMBERS = ["IWM", "XRT", "IYT", "SMH"]
CACHE_MEMBERS = ["KRE", "IBB"]

PHASES = ("bullish", "accumulation", "recovery", "warning", "distribution", "bearish")
# OUR phase->exposure scores (pre-registered; see docstring section 4).
PHASE_SCORE = {
    "bullish": 1.00,
    "accumulation": 0.75,
    "recovery": 0.75,
    "warning": 0.50,
    "distribution": 0.25,
    "bearish": 0.00,
}
MIN_MEMBERS = 4  # tradable once >= 4 of 6 members have a phase
COST = 0.0  # gross, matching the vendor-framework sandbox convention
LAST_CLOSE = "2026-11-19"  # Nov 20 rows are partial intraday bars.


def _load_member_cache() -> pd.DataFrame:
    if not os.path.exists(MEMBER_CACHE) or os.path.getsize(MEMBER_CACHE) == 0:
        raise RuntimeError(
            f"Modern Family member cache missing: {MEMBER_CACHE}. "
            f"Build it with {MEMBER_BUILDER} (Yahoo adjusted closes for KRE/IBB, "
            "the two family members absent from data/taa_prices.csv)."
        )
    df = pd.read_csv(MEMBER_CACHE, index_col=0, parse_dates=True).sort_index()
    return df[CACHE_MEMBERS]


def _load_panel() -> pd.DataFrame:
    """Adjusted closes for the family + SPY + BIL, on the repo panel
    calendar, truncated to the last settled close. Panel convention
    (as in sandbox_strategy_vermeulen.py): the panel index carries
    weekend/holiday rows where every ticker is NaN — those rows are
    dropped and the rest forward-filled, otherwise any rolling mean
    is NaN everywhere. KRE/IBB come from the sandbox cache, reindexed
    onto the same calendar (leading NaNs preserved: no member trades
    or phases before its own history exists)."""
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    ).sort_index()
    keep = PANEL_MEMBERS + ["SPY", "BIL"]
    px = px[keep].loc[:LAST_CLOSE]
    cache = _load_member_cache().loc[:LAST_CLOSE]
    px = px.join(cache, how="left")
    px = px.dropna(how="all").ffill()
    return px[FAMILY_TICKERS + ["SPY", "BIL"]]


def compute_phases(prices: pd.DataFrame) -> pd.DataFrame:
    """Per-member MarketGauge phase (glossary definitions, positional)
    for each family ticker in `prices`. Returns an object DataFrame of
    phase names, NaN until a member has a full 200-session SMA."""
    out = pd.DataFrame(index=prices.index)
    for t in FAMILY_TICKERS:
        if t not in prices.columns:
            continue
        px = prices[t]
        s50 = px.rolling(50).mean()
        s200 = px.rolling(200).mean()
        stack = s50 > s200
        a50 = px > s50
        a200 = px > s200
        phase = np.select(
            [
                stack & a50,
                stack & ~a50 & a200,
                stack & ~a200,
                ~stack & ~a50,
                ~stack & a50 & ~a200,
                ~stack & a200,
            ],
            ["bullish", "warning", "distribution", "bearish", "recovery", "accumulation"],
            default="",
        )
        phase = pd.Series(phase, index=prices.index, dtype=object)
        phase[s200.isna() | px.isna()] = np.nan
        phase[phase == ""] = np.nan
        out[t] = phase
    return out


def phase_scores(phases: pd.DataFrame) -> pd.DataFrame:
    """Phase names -> exposure scores (NaN where no phase)."""
    return pd.DataFrame({t: phases[t].map(PHASE_SCORE) for t in phases.columns}, index=phases.index).astype(float)


def aggregate_score(scores: pd.DataFrame) -> pd.Series:
    """Equal-weight mean of member scores; NaN until >= MIN_MEMBERS
    members have a computable phase."""
    n = scores.notna().sum(axis=1)
    agg = scores.mean(axis=1)
    agg[n < MIN_MEMBERS] = np.nan
    return agg


MODERNFAMILY_MODE_REGISTRY = {
    "mf_phase_spy": {
        "label": "Modern Family aggregate phase dial on SPY (rest BIL), daily",
        "citation": (
            "MarketGauge Modern Family (IWM/XRT/KRE/IYT/IBB/SMH) phases per the "
            "MarketGauge glossary; aggregation + phase->exposure mapping are OUR "
            "mechanization — no mapping is published. LABELED RECONSTRUCTION."
        ),
    },
    "mf_family_eq": {
        "label": "Modern Family equal-weight: members in non-bearish phases (rest BIL), daily",
        "citation": (
            "Same phase engine; holds the family itself, equal-weight across "
            "members not in a bearish phase. OUR mechanization of the family's "
            "'trades together' read. LABELED RECONSTRUCTION."
        ),
    },
}

MODE_REGISTRY = MODERNFAMILY_MODE_REGISTRY


@dataclass
class ModernFamilyResults:
    B: pd.DataFrame  # executed daily weights (decided t, applied t+1)
    X: pd.DataFrame  # gross returns of the traded columns
    equity: pd.Series
    phases: pd.DataFrame  # per-member phase names over the traded window
    agg_score: pd.Series  # aggregate family score over the traded window


class ModernFamily(Algo):
    """MarketGauge Modern Family phase engine (labeled reconstruction)."""

    def __init__(self, mode: str = "mf_phase_spy", **kwargs):
        super().__init__(min_history_days=200, **kwargs)
        if mode not in MODERNFAMILY_MODE_REGISTRY:
            raise ValueError(f"Unknown ModernFamily mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ModernFamily":
        key = mode if mode in MODERNFAMILY_MODE_REGISTRY else mode.lower()
        kwargs.pop("mode", None)
        return ModernFamily(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> ModernFamilyResults:
        prices = _load_panel().replace(0, np.nan)
        phases = compute_phases(prices)
        scores = phase_scores(phases)
        agg = aggregate_score(scores)

        if self.mode == "mf_phase_spy":
            cols = ["SPY", "BIL"]
            w = pd.DataFrame(0.0, index=prices.index, columns=cols)
            w["SPY"] = agg
            w["BIL"] = 1.0 - agg
        else:  # mf_family_eq
            cols = FAMILY_TICKERS + ["BIL"]
            nonbear = phases.notna() & (phases != "bearish")
            cnt = nonbear.sum(axis=1)
            w = pd.DataFrame(0.0, index=prices.index, columns=cols)
            for t in FAMILY_TICKERS:
                w[t] = np.where(cnt > 0, nonbear[t] / cnt.where(cnt > 0), 0.0)
            w["BIL"] = 1.0 - w[FAMILY_TICKERS].sum(axis=1)

        # Tradable from the first day the aggregate exists and BIL has
        # a price; no zero-filling through the warmup.
        valid = agg.notna() & prices["BIL"].notna()
        start = valid[valid].index.min()
        w = w.loc[start:]
        w = w[w.abs().sum(axis=1) > 1e-12]

        px = prices.loc[w.index, cols]
        Xg = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Next-close execution: weights decided at t apply from t+1.
        Be = w.shift(1).fillna(0.0)
        port = (Be * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return ModernFamilyResults(
            B=Be,
            X=Xg,
            equity=equity,
            phases=phases.loc[w.index],
            agg_score=agg.loc[w.index],
        )


if __name__ == "__main__":
    from taa_common.metrics import perf_stats

    for _mode in MODERNFAMILY_MODE_REGISTRY:
        _res = ModernFamily.from_registry(_mode).run()
        _st = perf_stats(_res.equity)
        print(
            f"{_mode}: {_res.equity.index.min().date()} -> {_res.equity.index.max().date()} "
            f"CAGR {_st['CAGR'] * 100:.2f}% Sharpe {_st['Sharpe']:.2f} MaxDD {_st['MaxDD'] * 100:.2f}%"
        )
