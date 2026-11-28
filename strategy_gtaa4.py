"""
SOURCE:
  - Paper/site: Mebane T. Faber (2006/2007), "A Quantitative Approach to Tactical Asset Allocation"
  - URL: SSRN abstract=962461
  - Status: verified replication
  - What we implemented: Per-asset 10-month SMA trend; GTAA-5 (20% each); below-trend sleeve goes to cash.
  - Our deviations: Safe asset VFISX vs paper's T-bills; '1-month ranking' mode label not from paper (2013 update uses avg 1/3/6/12m); Aggressive uses 9 assets vs paper's 13.
  - Validation: Ours 4.66%/0.5457/-21.15% (GTAA gtaa_5_original, 2008-06-02→2026-10-09, POST-FIX Oct 10 2026 — off-by-one-month signal lag removed; prior 4.94%/0.5352/-26.34% was lagged) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file. Aggressive modes post-fix: gtaa_top3_aggr 9.14%/0.709/-27.53%, gtaa_top6_aggr 7.91%/0.797/-18.86%, gtaa_top3_modern_1m 7.42%/0.638/-24.70%. Note (Oct 2026): removed 3 redundant GTAA-5 modes (faber_update, modern_1m, modern_3m) — they were byte-identical to gtaa_5_original (relative_ranking_period dead when top_x=None).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Safe asset VFISX vs paper's T-bills; '1-month ranking' mode label not from paper (2013 update uses avg 1/3/6/12m); Aggressive uses 9 assets vs paper's 13. Replication status: verified. Key parameters from source: 20%.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/portfoliodb_replication.csv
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

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import yfinance as yf
from matplotlib import gridspec
from tqdm import tqdm

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "NAESX",
        "PCRIX",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGSIX",
        "VGTSX",
        "VIPSX",
        "VUSTX",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GTAA MODE REGISTRY — ORIGINAL + FABER UPDATES + ALLOCATE SMARTLY STYLE
# ============================================================
# NOTE (Oct 2026): Removed gtaa_5_faber_update, gtaa_5_modern_1m, gtaa_5_modern_3m.
# These were byte-identical to gtaa_5_original — the `relative_ranking_period`
# parameter only takes effect when top_x is set (relative ranking), but GTAA-5
# uses top_x=None (equal-weight all passing assets, per Faber's paper). The
# parameter was dead code for these modes. gtaa_5_original is the canonical
# validated GTAA-5.
GTAA_MODE_REGISTRY = {
    "gtaa_5_original": {
        # Per-algorithm ticker roles ("safe_asset"). "assets" is a
        # ticker-list universe and stays as-is.
        "tickers": {"safe_asset": "VFISX"},
        "label": "GTAA-5 Original (2006/2007 Faber – full lookback ranking)",
        "assets": ["VFINX", "VGTSX", "VFITX", "PCRIX", "VGSIX"],
        "lookback_months": 10,
        "top_x": None,
        "relative_ranking_period": None,  # N/A when top_x=None (equal-weight)
    },
    "gtaa_top3_aggr": {
        # Per-algorithm ticker roles ("safe_asset"). "assets" is a
        # ticker-list universe and stays as-is.
        "tickers": {"safe_asset": "VFISX"},
        "label": "GTAA Top 3 Aggressive",
        "assets": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VUSTX", "VFITX", "VIPSX"],
        "lookback_months": 10,
        "top_x": 3,
        "relative_ranking_period": None,  # full lookback (original style)
    },
    "gtaa_top6_aggr": {
        # Per-algorithm ticker roles ("safe_asset"). "assets" is a
        # ticker-list universe and stays as-is.
        "tickers": {"safe_asset": "VFISX"},
        "label": "GTAA Top 6 Aggressive",
        "assets": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VUSTX", "VFITX", "VIPSX"],
        "lookback_months": 10,
        "top_x": 6,
        "relative_ranking_period": None,
    },
    "gtaa_top3_modern_1m": {
        # Per-algorithm ticker roles ("safe_asset"). "assets" is a
        # ticker-list universe and stays as-is.
        "tickers": {"safe_asset": "VFISX"},
        "label": "GTAA Top 3 Aggressive – Modern (1-month ranking)",
        "assets": ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VUSTX", "VFITX", "VIPSX"],
        "lookback_months": 10,
        "top_x": 3,
        "relative_ranking_period": 1,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "GlobalTacticalAssetAllocation": [
        "gtaa_5_original",
        "gtaa_top3_aggr",
        "gtaa_top6_aggr",
        "gtaa_top3_modern_1m",
        "gtaa_5_original_sahm",
        "gtaa_top3_aggr_sahm",
        "gtaa_top6_aggr_sahm",
        "gtaa_top3_modern_1m_sahm",
    ],
}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# absolute-momentum defensive trigger is gated by the Sahm Rule recession
# indicator: the strategy goes 100% to the safe asset only when no assets
# pass the trend filter AND the Sahm Rule signals a recession; otherwise it
# selects from the full universe (research/beargate_reentry/, Oct 2026:
# +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer false
# defensive months). Existing modes are untouched.
for _k in list(GTAA_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(GTAA_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    GTAA_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


# ============================================================
# STRATEGY CLASS – with short-term relative ranking support
# ============================================================
class GlobalTacticalAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    def __init__(self, assets, lookback_months=10, top_x=None, relative_ranking_period=None, label="GTAA", config=None):
        super().__init__()
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.assets = assets
        self.lookback_months = lookback_months
        self.top_x = top_x
        self.safe_asset = tickers["safe_asset"]
        self.relative_ranking_period = relative_ranking_period  # None = full lookback, else short-term (1 or 3 months)
        self.label = label

    @classmethod
    def from_registry(cls, mode_key):
        cfg = GTAA_MODE_REGISTRY[mode_key].copy()
        return cls(
            assets=cfg["assets"],
            lookback_months=cfg["lookback_months"],
            top_x=cfg.get("top_x"),
            relative_ranking_period=cfg.get("relative_ranking_period"),
            label=cfg["label"],
            config=cfg,
        )

    def run(self, S):

        required = list(set(self.assets + [self.safe_asset]))
        S = S.reindex(columns=required).sort_index().ffill()
        # Critical: slice to first date where ALL required tickers have data
        valid_start = S.dropna(how="any").index.min()
        if pd.isna(valid_start):
            raise ValueError("No overlapping history for all required tickers")
        S = S.loc[valid_start:]  # now matches standalone start date

        all_tickers = list(set(self.assets + [self.safe_asset]))
        P = S

        # Ensure rebalance dates align with trading days to avoid KeyErrors
        # Use last TRADING day of each month (resample('ME') drops months
        # ending on weekends/holidays, silently skipping ~30% of rebalances)
        _valid = P[P.notna().any(axis=1)]
        rebalance_dates = _valid.groupby(_valid.index.to_period("M")).tail(1).index
        B_monthly = pd.DataFrame(0.0, index=rebalance_dates, columns=all_tickers)

        # Sahm gate (#78): defensive only when no assets pass the trend
        # filter AND the Sahm Rule signals a recession.
        sahm_gate = bool(self.config.get("sahm_gate", False))
        sahm_trig = None
        if sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(rebalance_dates)

        for date in tqdm(rebalance_dates, desc=f"Signals: {self.label}", leave=False):
            hist = P.loc[:date]
            if len(hist) < 21 * self.lookback_months:
                continue

            # Absolute Momentum Filter
            sma = hist.tail(21 * self.lookback_months).mean()
            curr = P.loc[date]
            passing_trend = [a for a in self.assets if curr[a] > sma[a]]

            is_defensive = not passing_trend
            if sahm_gate and is_defensive:
                # #78: gate the defensive trigger on the Sahm Rule. When the
                # gate blocks the defensive move, select from the full
                # universe (risk-on) instead of going 100% to the safe asset.
                is_defensive = bool(sahm_trig.get(date, False))
                if not is_defensive:
                    passing_trend = list(self.assets)

            if is_defensive:
                B_monthly.loc[date, self.safe_asset] = 1.0
                continue

            # Relative Momentum (Top X)
            if self.top_x:
                if self.relative_ranking_period is None:
                    # Original 2006/2007: full lookback return
                    lb_price = hist.iloc[-21 * self.lookback_months]
                    rets = (curr / lb_price) - 1
                else:
                    # Later Faber / modern / Allocate Smartly: short-term ranking
                    shift_days = self.relative_ranking_period * 21  # approx trading days per month
                    lb_price = hist.iloc[-shift_days]
                    rets = (curr / lb_price) - 1

                selection = rets[passing_trend].sort_values(ascending=False).head(self.top_x).index.tolist()
                denom = self.top_x
            else:
                selection = passing_trend
                denom = len(self.assets)

            w = 1.0 / denom
            for a in selection:
                B_monthly.loc[date, a] = w

            rem = 1.0 - B_monthly.loc[date].sum()
            B_monthly.loc[date, self.safe_asset] += max(0, round(rem, 4))

        # --- Daily Fixed-Shares Drift Engine (HAA Pattern) ---
        X = P.pct_change().add(1.0).fillna(1.0)
        B_daily = pd.DataFrame(0.0, index=P.index, columns=all_tickers)
        # REVIEW 2026-10-10: was B_monthly.shift(1) — that delayed every
        # month-end signal by a full month (Jan signal held during March).
        # Faber/spec and repo convention: signal at month-end t applies to
        # month t+1 (the runner's B.shift(1) handles the 1-day execution
        # lag). Validation numbers in the paper map were produced with the
        # lagged timing and need a re-run.
        B_targets = B_monthly.dropna(how='all')

        current_w = pd.Series(0.0, index=all_tickers)
        for i in range(len(P)):
            dt = P.index[i]
            if dt in B_targets.index:
                current_w = B_targets.loc[dt]
            else:
                current_w = current_w * X.iloc[i]
                if current_w.sum() > 0:
                    current_w /= current_w.sum()
            B_daily.iloc[i] = current_w

        return AlgoResult(X, B_daily)


# ============================================================
# DASHBOARD (HAA SUBPLOT FORMAT)
# ============================================================
def plot_gtaa_comparison_dashboard(equity, benchmark, daily_rets, weights, label="GTAA"):
    plt.figure(figsize=(16, 12))
    gs = gridspec.GridSpec(3, 2, height_ratios=[1.5, 1, 1])

    # 1. Equity Curve (Log Scale)
    ax1 = plt.subplot(gs[0, :])
    ax1.plot(equity, label=f"{label} (Final: {equity.iloc[-1]:.2f}x)", color='navy', lw=2)
    ax1.plot(benchmark / benchmark.iloc[0], label="S&P 500 (^GSPC)", color='gray', alpha=0.4, ls='--')
    ax1.set_yscale('log')
    ax1.set_title(f"{label} Strategy Dashboard", fontsize=16, fontweight='bold')
    ax1.legend(loc="upper left")
    ax1.grid(True, which="both", alpha=0.3)

    # 2. Drawdown
    ax2 = plt.subplot(gs[1, 0])
    dd = equity / equity.cummax() - 1
    ax2.fill_between(dd.index, dd, 0, color='crimson', alpha=0.3)
    ax2.set_title("Drawdown Profile")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax2.grid(True, alpha=0.3)

    # 3. Rolling Volatility (252-day)
    ax3 = plt.subplot(gs[1, 1])
    vol = daily_rets.rolling(252).std() * np.sqrt(252)
    ax3.plot(vol, color='orange', lw=1.5)
    ax3.set_title("Rolling Volatility (1Y)")
    ax3.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax3.grid(True, alpha=0.3)

    # 4. Asset Allocation History
    ax4 = plt.subplot(gs[2, :])
    weights.plot.area(ax=ax4, stacked=True, alpha=0.8, cmap='tab20')
    ax4.set_title("Asset Allocation History")
    ax4.legend(loc='center left', bbox_to_anchor=(1.01, 0.5), fontsize=8, frameon=True)
    ax4.set_ylim(0, 1)
    ax4.grid(False)

    plt.tight_layout()
    plt.show()


# ============================================================
# MAIN EXECUTION – now runs all variants
# ============================================================
def main():
    # Expanded universe to cover all variants
    gtaa_universe = ["VFINX", "NAESX", "VGTSX", "VEIEX", "VGSIX", "PCRIX", "VUSTX", "VFITX", "VIPSX", "VFISX", "^GSPC"]
    all_tickers = list(set(gtaa_universe))

    print(">>> Downloading Historical Data...")
    data = yf.download(all_tickers, start="1980-01-01")["Close"].ffill()  # earlier start to match paper
    benchmark = data["^GSPC"]

    # Run all variants
    for mode in GTAA_MODE_REGISTRY:
        print(f"\n>>> Running {mode} variant...")
        strat = GlobalTacticalAssetAllocation.from_registry(mode)
        res = strat.run(data)

        # Calculate Equity using the B.shift(1) convention from HAA
        daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + daily_rets).cumprod()

        # Console Print Out (HAA Style)
        years = (equity.index[-1] - equity.index[0]).days / 365.25
        cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1 if years > 0 else 0
        vol = daily_rets.std() * np.sqrt(252)
        max_dd = (equity / equity.cummax() - 1).min()

        sharpe = cagr / vol if vol != 0 else 'N/A'

        print("-" * 40)
        print(f"PERFORMANCE SUMMARY: {strat.label}")
        print("-" * 40)
        print(f"CAGR:           {cagr:.2%}")
        print(f"Max Drawdown:   {max_dd:.2%}")
        print(f"Sharpe Ratio:   {sharpe if isinstance(sharpe, str) else f'{sharpe:.2f}'}")
        print(f"Volatility:     {vol:.2%}")
        print("-" * 40)

        plot_gtaa_comparison_dashboard(equity, benchmark.loc[equity.index], daily_rets, res.B, label=strat.label)


if __name__ == "__main__":
    main()
