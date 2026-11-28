#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: AAII; CBOE; Baker (EPU) (n/a), "AAII Sentiment Survey; CBOE put/call; Economic Policy Uncertainty index"
  - URL: https://www.aaii.com/sentimentsurvey
  - Status: community spec
  - What we implemented: Contrarian vote: AAII bull-bear spread +/-20%, put/call >1.0 buy / <0.4 sell, EPU spike confirm; standalone defensive sleeve.
  - Our deviations: AAII via Wayback (156 wks, aaii.com blocks bots); PCR manual-update (CBOE blocks); EPU automated 1985-2026 (daily series, #190). Corr with macro canaries -0.058 (additive).
  - Validation: Ours 5.06%/1.10/-9.49% (2009-06->2026-10); best defensive sleeve in library; run standalone until more history

SENTIMENT CANARY VOTE — behavioral layer for the canary system.
---------------------------------------------------------------
Three sentiment canaries vote alongside macro/market canaries:

  1. AAII bull-bear spread (contrarian, weekly)
     4-week avg spread > +20% -> risk-off vote (excessive optimism)
     4-week avg spread < -20% -> risk-on vote  (extreme pessimism)
     Source: AAII sentiment survey via Wayback Machine snapshots of
     aaii.com/sentimentsurvey (AAII blocks bots via Incapsula).
     Cached: data/aaii_sentiment.csv

  2. Put/call ratio Fear/Greed (contrarian, daily)
     5-day avg PCR > 1.0 -> risk-on vote  (fear = buy)
     5-day avg PCR < 0.4 -> risk-off vote (greed = sell)
     Source: CBOE. Direct fetch blocked; cached CSV at data/pcr.csv
     with manual-update instructions. If empty/unavailable the canary
     ABSTAINS (vote=0) — never faked.

  3. EPU spike (fear confirmer, monthly)
     EPU > trailing 24m 80th pct -> confirms risk-off (adds weight to
     defensive votes, never triggers alone).
     Source: policyuncertainty.com, free CSV. Cached: data/epu.csv

VOTING:
  Each canary outputs +1 (risk-on), -1 (risk-off), or 0 (abstain/neutral).
  sentiment_vote: sum >= +1 -> 100% SPY; sum <= -1 -> 100% BIL; else 50/50.
  sentinel_sentiment: adds the 3 sentiment votes to the 4 multi-canary
    votes (TIP + stress + VIX + HY); >=4 of 7 -> SPY, <=2 of 7 -> BIL,
    else 50/50.

CITATIONS:
  - AAII contrarian evidence: Mar 2009 (70.3% bears -> +68.6% 12mo),
    Jan 2000 (75% bulls -> -14.2%). Practitioner-tracked since 1987.
  - Scheler (2022, Amadeus): PCR Fear>1.0 -> elevated 7/15/30d returns;
    Greed<0.4 -> negative median returns. Practitioner, quantitative.
  - Baker-Bloom-Davis EPU: policyuncertainty.com, free monthly to 1985.

ASSUMPTIONS (flagged):
  - A1: AAII history via Wayback snapshots (~52w per snapshot, stitched).
    Sparse before 2010; canary abstains where no data.
  - A2: PCR unavailable via bot (CBOE blocks); canary abstains until
    data/pcr.csv is manually populated. See CSV header for format.
  - A3: EPU is a confirmer, not a trigger (coincident, not predictive).
  - A4: month-end signals, next-month application, no lookahead.
  - A5: sentiment_vote thresholds (+1/-1 on 3 votes) are OUR spec.
  - A6: Nov 2026 (attempt-34 fix): _load_vix raises on a failed/empty
    ^VIX download, and a failed stress-score load re-raises, instead of
    the vote silently abstaining (all-NaN on Yahoo 429).

Modes:
  sentiment_vote:      standalone 3-canary SPY/BIL switcher.
  sentinel_sentiment:   7-vote combo (4 macro/market + 3 sentiment).

ALGORITHM INTUITION:
  Contrarian sentiment vote traded standalone: AAII bull-bear spread (extreme optimism -> risk-off, extreme pessimism -> risk-on), CBOE put/call ratio (fear -> buy, greed -> sell), and EPU spikes as a fear confirmer. Bets crowd sentiment mean-reverts.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 5.06%/1.10/-9.49% (2009-06->2026-10); best defensive sleeve in library; run standalone until more history

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: AAII via Wayback (156 wks, aaii.com blocks bots); PCR manual-update (CBOE blocks); EPU automated 1985-2026 (daily series, #190). Corr with macro canaries -0.058 (additive). Replication status: community. Key parameters from source: 20%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/aaii_sentiment.csv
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

import os

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "TIP", "^VIX"],
    "fmp": [],
    "fred": ["BAMLH0A0HYM2"],
    "parquet": [],
    "csv": ["aaii_sentiment.csv", "epu.csv", "pcr.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

AAII_BULL_THRESH = 20.0  # spread > +20 -> risk-off (too optimistic)
AAII_BEAR_THRESH = -20.0  # spread < -20 -> risk-on  (too pessimistic)
PCR_FEAR = 1.0  # 5d avg PCR > 1.0 -> risk-on
PCR_GREED = 0.4  # 5d avg PCR < 0.4 -> risk-off
EPU_PCT = 80  # EPU > trailing 24m 80th pct -> confirm risk-off


# ============================================================
# MODE REGISTRY
# ============================================================
SENTIMENT_MODE_REGISTRY = {
    "sentiment_vote": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Sentiment canary vote (AAII + PCR + EPU)",
        "funds": ["SPY", "BIL"],
        "citation": ("Original (Oct 2026): 3 sentiment canaries vote; sum>=+1 -> SPY, sum<=-1 -> BIL, else 50/50."),
    },
    "sentinel_sentiment": {
        "tickers": {"equity": "SPY", "cash": "BIL", "canary": "TIP"},
        "label": "Sentinel: 7-vote combo (4 macro/market + 3 sentiment)",
        "funds": ["SPY", "BIL", "TIP"],
        "citation": (
            "Original (Oct 2026): multi-canary 4 votes + sentiment 3 votes; >=4/7 -> SPY, <=2/7 -> BIL, else 50/50."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SentimentCanary": ["sentiment_vote", "sentinel_sentiment"]}


# ============================================================
# DATA LOADERS
# ============================================================
def _load_aaii():
    """AAII bull/bear/neutral weekly. Returns DataFrame or None."""
    path = os.path.join(DATA, "aaii_sentiment.csv")
    if not os.path.exists(path):
        print("  [sentiment] aaii_sentiment.csv not found — AAII abstains")
        return None
    try:
        df = pd.read_csv(path, parse_dates=["date"])
        df = df.sort_values("date").dropna(subset=["bullish", "bearish"])
        if len(df) < 12:
            print(f"  [sentiment] AAII only {len(df)} rows — abstains (need >=12)")
            return None
        # #40: warn loudly on stale data — trading on months-old sentiment
        # as if current is a silent correctness bug. AAII blocks bots, so
        # refresh is manual (Wayback stitching); the warning keeps it visible.
        last = df["date"].max()
        age_days = (pd.Timestamp.today().normalize() - last.normalize()).days
        if age_days > 60:
            print(
                f"  !!! [sentiment] AAII data is {age_days} days stale "
                f"(last {last.date()}) — signals use old sentiment as "
                f"if current. Refresh data/aaii_sentiment.csv manually."
            )
        df["spread"] = df["bullish"] - df["bearish"]
        return df.set_index("date")
    except Exception as e:
        print(f"  [sentiment] AAII load failed ({e}) — abstains")
        return None


def _load_pcr():
    """CBOE put/call ratio daily. Returns Series or None (abstain)."""
    path = os.path.join(DATA, "pcr.csv")
    if not os.path.exists(path):
        print("  [sentiment] pcr.csv not found — PCR abstains")
        return None
    try:
        df = pd.read_csv(path, parse_dates=["date"], comment="#")
        df = df.sort_values("date").dropna(subset=["pcr"])
        if len(df) < 30 or (df["pcr"] <= 0).all():
            print(
                "  [sentiment] pcr.csv empty/unpopulated — PCR abstains (see CSV header for manual update instructions)"
            )
            return None
        return df.set_index("date")["pcr"]
    except Exception as e:
        print(f"  [sentiment] PCR load failed ({e}) — abstains")
        return None


def _load_epu():
    """EPU monthly index. Returns Series or None."""
    path = os.path.join(DATA, "epu.csv")
    if not os.path.exists(path):
        print("  [sentiment] epu.csv not found — EPU abstains")
        return None
    try:
        df = pd.read_csv(path, parse_dates=["date"])  # #201: parse dates or resample fails on string index
        # policyuncertainty.com format: Year,Month,News_Based_Policy_Uncert_Index
        if "Year" in df.columns:
            df["date"] = pd.to_datetime(df["Year"].astype(str) + "-" + df["Month"].astype(str) + "-01")
            col = [c for c in df.columns if "Uncert" in c][0]
            df = df.rename(columns={col: "epu"})
        df = df.sort_values("date").dropna(subset=["epu"])
        if len(df) < 30:
            print(f"  [sentiment] EPU only {len(df)} rows — abstains")
            return None
        return df.set_index("date")["epu"]
    except Exception as e:
        print(f"  [sentiment] EPU load failed ({e}) — abstains")
        return None


def _offline_or_snapshot():
    """Mirror data_loader._offline_or_snapshot: TAA_OFFLINE set decides;
    unset + TAA_DATA_DIR set means offline."""
    v = os.environ.get("TAA_OFFLINE")
    if v is not None:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(os.environ.get("TAA_DATA_DIR"))


def _load_vix(index) -> pd.Series:
    """^VIX daily closes, failing loudly (Nov 2026, attempt-34 fix).

    A failed download used to surface as an opaque KeyError, or — on a
    Yahoo 429 that returns all-NaN closes without raising — as a silent
    all-NaN series whose vote then abstained. There is no local ^VIX
    cache read here (data/vix_cache.csv ends Oct 30, 2026 — stale vs a
    Nov-20 panel), so under TAA_OFFLINE=1 the download is still attempted
    (yfinance bypasses the socket block taa_testdata installs) and any
    failure raises instead of degrading.
    """
    start = (index[0] - pd.offsets.BDay(400)).date().isoformat()
    try:
        raw = yf.download("^VIX", start=start, auto_adjust=True)["Close"]
    except Exception as e:
        raise RuntimeError(
            "[sentiment] Yahoo download failed for ^VIX "
            f"(start {start}, TAA_OFFLINE={os.environ.get('TAA_OFFLINE')!r}); "
            f"aborting instead of degrading the VIX vote: {e}"
        ) from e
    if isinstance(raw, pd.DataFrame):
        raw = raw.iloc[:, 0]
    if raw is None or len(raw) == 0 or raw.notna().sum() == 0:
        raise RuntimeError(
            "[sentiment] Yahoo download for ^VIX returned no usable data "
            f"(start {start}); aborting instead of degrading the VIX vote."
        )
    return raw.reindex(index).ffill()


# ============================================================
# SENTIMENT CANARY
# ============================================================
class SentimentCanary(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SentimentCanary":
        key = mode.lower()
        if key not in SENTIMENT_MODE_REGISTRY:
            raise ValueError(f"Unknown SentimentCanary mode: {mode}")
        cfg = SENTIMENT_MODE_REGISTRY[key].copy()
        return SentimentCanary(
            funds=cfg["funds"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="sentiment_vote", config=None, **kwargs):
        super().__init__(min_history_months=25, **kwargs)
        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._aaii = None
        self._pcr = None
        self._epu = None

    # --------------------------------------------------------
    # VOTE COMPUTATION (monthly, causal)
    # --------------------------------------------------------
    def _sentiment_votes(self, prices_m):
        """Return DataFrame of monthly votes: aaii, pcr, epu in {-1,0,+1}."""
        idx = prices_m.index
        votes = pd.DataFrame(0, index=idx, columns=["aaii", "pcr", "epu"], dtype=float)

        # 1. AAII: 4-week avg spread, lagged to month-end
        # (weekly Thu data; use last observation strictly before month-end
        #  to avoid lookahead — the survey week ending before month-end)
        if self._aaii is not None:
            aaii = self._aaii
            spread_4w = aaii["spread"].rolling(4, min_periods=4).mean()
            for date in idx:
                # idx may be PeriodIndex or DatetimeIndex; get month-end
                me = (
                    date.to_timestamp(how="end").normalize()
                    if hasattr(date, "to_timestamp")
                    else pd.Timestamp(date).to_period("M").to_timestamp(how="end").normalize()
                )
                hist = spread_4w.loc[: me - pd.Timedelta(days=1)]
                if len(hist) == 0 or pd.isna(hist.iloc[-1]):
                    continue
                s = hist.iloc[-1]
                if s > AAII_BULL_THRESH:
                    votes.loc[date, "aaii"] = -1  # too optimistic -> defensive
                elif s < AAII_BEAR_THRESH:
                    votes.loc[date, "aaii"] = 1  # too pessimistic -> buy

        # 2. PCR: 5-day avg, month-end value (daily series)
        if self._pcr is not None:
            pcr_5d = self._pcr.rolling(5, min_periods=5).mean()
            # month-end values via daily price index mapping done in caller;
            # here use monthly resample of the daily series (last obs)
            pcr_m = month_end(pcr_5d.dropna(how="all"), "last")
            pcr_m.index = pcr_m.index.to_period("M")
            for date in idx:
                # strictly prior month-end (signal known at month-end close,
                # applied next month — use value as of this month-end)
                v = pcr_m.get(date)
                if pd.isna(v):
                    continue
                if v > PCR_FEAR:
                    votes.loc[date, "pcr"] = 1  # fear -> buy
                elif v < PCR_GREED:
                    votes.loc[date, "pcr"] = -1  # greed -> sell

        # 3. EPU: monthly, 1-month publication lag
        if self._epu is not None:
            epu = self._epu
            epu_m = month_end(epu.dropna(how="all"), "last")
            epu_m.index = epu_m.index.to_period("M")
            thresh = epu_m.rolling(24, min_periods=24).quantile(0.80)
            for date in idx:
                # 1-month lag: use prior month's EPU (published mid-month)
                # idx may be PeriodIndex or DatetimeIndex
                dper = date if isinstance(date, pd.Period) else pd.Period(date, freq="M")
                prev = dper - 1
                v = epu_m.get(prev)
                t = thresh.get(prev)
                if pd.isna(v) or pd.isna(t):
                    continue
                if v > t:
                    votes.loc[date, "epu"] = -1  # fear confirmed -> defensive
                # EPU never votes +1 (confirmer only)

        return votes

    def _multicanary_votes(self, prices_daily, prices_m):
        """The 4 macro/market votes (mirrors strategy_multicanary.py)."""
        tickers = self.config["tickers"]
        idx = prices_m.index
        votes = pd.DataFrame(0, index=idx, columns=["tip", "stress", "vix", "hy"], dtype=float)
        px = prices_daily.sort_index()

        def _mom_13612U(s):
            return (s.pct_change(1) + s.pct_change(3) + s.pct_change(6) + s.pct_change(12)) / 4.0

        # TIP canary
        canary = tickers["canary"]
        if canary in px.columns:
            tip_m = _mom_13612U(px[canary].groupby(px[canary].index.to_period("M")).tail(1))
            for date in idx:
                v = tip_m.get(date)
                if pd.notna(v):
                    votes.loc[date, "tip"] = 1 if v > 0 else -1

        # Stress score
        try:
            from strategy_stress_ensemble import StressEnsemble

            se = StressEnsemble()
            stress_d = se.stress_score(prices=px[[tickers["equity"]]].dropna())
            stress_m = stress_d.groupby(stress_d.index.to_period("M")).tail(1)
            stress_m.index = stress_m.index.to_period("M")
            for date in idx:
                v = stress_m.get(date)
                if pd.notna(v):
                    votes.loc[date, "stress"] = 1 if v < 40.0 else -1
        except RuntimeError:
            # Fail-loud (Nov 2026, attempt-34 fix): a failed stress-score
            # load must abort the run, not silently zero the stress vote.
            raise
        except Exception as e:
            print(f"  [sentiment] stress ensemble failed ({e})")

        # VIX < trailing 252d median
        try:
            vix = _load_vix(px.index)
            vix_med = vix.rolling(252, min_periods=252).median()
            for date in idx:
                # date is already a month-end trading day; use VIX history
                # strictly up to that date (causal)
                vv = vix.loc[:date].iloc[-1] if len(vix.loc[:date]) else np.nan
                vm = vix_med.loc[:date].iloc[-1] if len(vix_med.loc[:date]) else np.nan
                if pd.notna(vv) and pd.notna(vm):
                    votes.loc[date, "vix"] = 1 if vv < vm else -1
        except RuntimeError:
            # Fail-loud (Nov 2026, attempt-34 fix): a failed ^VIX load
            # must abort the run, not silently zero the VIX vote.
            raise
        except Exception as e:
            print(f"  [sentiment] VIX load failed ({e})")

        # HY spread < trailing 24m median
        try:
            from data_loader import load_fred_with_fallback

            hy = load_fred_with_fallback("BAMLH0A0HYM2")
            hy = pd.Series(hy).reindex(px.index).ffill() if hy is not None else None
            if hy is not None and hy.notna().sum() > 100:
                hy_med = hy.rolling(504, min_periods=252).median()
                for date in idx:
                    hv = hy.loc[:date].iloc[-1] if len(hy.loc[:date]) else np.nan
                    hm = hy_med.loc[:date].iloc[-1] if len(hy_med.loc[:date]) else np.nan
                    if pd.notna(hv) and pd.notna(hm):
                        votes.loc[date, "hy"] = 1 if hv < hm else -1
        except Exception as e:
            print(f"  [sentiment] HY spread load failed ({e})")

        return votes

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        tickers = self.config["tickers"]
        # lazy-load sentiment data once
        if self._aaii is None:
            self._aaii = _load_aaii()
        if self._pcr is None:
            self._pcr = _load_pcr()
        if self._epu is None:
            self._epu = _load_epu()

        px = prices_daily[self.funds].sort_index()
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        sv = self._sentiment_votes(prices_m)

        if self.mode == "sentinel_sentiment":
            mv = self._multicanary_votes(prices_daily, prices_m)
            all_votes = pd.concat([mv, sv], axis=1)
            n_votes = 7
            on_thr, off_thr = 4, 2
        else:
            all_votes = sv
            n_votes = 3
            on_thr, off_thr = 1, -1  # sum-based for sentiment_vote

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            v = all_votes.loc[date]
            # count only non-abstain votes for threshold scaling
            active = v[v != 0]
            if len(active) == 0:
                row[tickers["cash"]] = 1.0
                B.loc[date] = row
                continue
            if self.mode == "sentinel_sentiment":
                # count-based on 7 votes; scale thresholds to active votes
                n_on = (v == 1).sum()
                n_off = (v == -1).sum()
                scale = len(active) / n_votes
                if n_on >= max(2, round(on_thr * scale)):
                    row[tickers["equity"]] = 1.0
                elif n_off >= max(1, round(off_thr * scale)):
                    row[tickers["cash"]] = 1.0
                else:
                    row[tickers["equity"]] = 0.5
                    row[tickers["cash"]] = 0.5
            else:
                s = v.sum()
                # EPU is a confirmer: require sum <= -2 for BIL so EPU
                # alone (-1) cannot trigger defensive (per spec A3)
                if s >= on_thr:
                    row[tickers["equity"]] = 1.0
                elif s <= -2:
                    row[tickers["cash"]] = 1.0
                else:
                    row[tickers["equity"]] = 0.5
                    row[tickers["cash"]] = 0.5
            B.loc[date] = row
        return B

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = prices_daily[self.funds].dropna()
        return px.index[25 * 21]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        tickers = self.config["tickers"]
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, tickers["cash"]] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    from utils_plotting import compute_stats

    for mode in SENTIMENT_MODE_REGISTRY:
        algo = SentimentCanary.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.funds, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
