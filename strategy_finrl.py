#!/usr/bin/env python3
"""Deep reinforcement learning portfolio allocation (FinRL recreation + adaptation).

SOURCE:
  Paper: Liu et al., "FinRL: A Deep Reinforcement Learning Library for
  Automated Stock Trading in Quantitative Finance," Deep RL Workshop,
  NeurIPS 2020 (arXiv:2011.09607). Replication status: labeled
  reconstruction -- the original FinRL-Library (gym-based) has drifted to
  FinRL-X, so the market env was reimplemented from the paper's Sec. 3.2
  against gymnasium + stable-baselines3 (see data/finrl_portfolio_env.py
  for the deviation log). What was implemented: the paper's portfolio
  allocation use case (Table 2) -- DJIA constituents, daily steps, state =
  balance/prices/holdings/MACD/RSI/CCI/ADX, continuous simplex weights,
  reward = portfolio-value change minus costs, turbulence gate (Eq. 1).
  Paper's claim: TD3/DDPG Sharpe ~1.0-1.4 beats DJIA buy-hold (0.48) and
  min-variance (0.44) over 2019-01-01 -> 2020-09-23. Our reproduction
  (AlgoResult path, with the strategy's declared costs; re-measured
  Nov 19, 2026 after the #211 double-lag fix — see the TIMING note in
  the class docstring):
  Phase 1 (paper Table 2 window, DJ29, 10bps): PPO 5.48%/0.41/-13.7%
    (88x/yr turnover) -- DOES NOT REPLICATE the paper's TD3
    21.40%/1.38/-11.52%. Pre-fix on the same path: 7.66%/0.53/-14.7%.
    (The training run's own recorded metrics, data/finrl_phase1_
    metrics.csv, are 1.86%/0.19/-13.7% — a different accounting path
    that charges turnover on the held weights, not the strategy's
    AlgoResult figures. An independent re-run of that backtest on the
    current parquet gives 3.27%/0.28/-13.7%. Do not mix the paths.)
    SAC/TD3 training was started but killed:
    100k-step off-policy runs exceeded 45 min each on CPU without
    finishing; PPO (the most stable of the three) already failed
    decisively, so the replication verdict does not hinge on them.
    Baselines same window: ^DJI 8.21%/0.42/-37.1%; min-var 5.31%/0.34/-30.5%.
  Phase 2 (walk-forward, 10 ETFs weekly, 2019->2026, 2bps): drl_ppo_wf
    11.41%/0.83/-28.7% (12x/yr) beats mom_top3 (8.70%/0.72) and haa_simple
    (7.25%/0.54), but NOT bench_6040 (10.13%/0.92/-20.8%) on Sharpe; ties
    bench_ew (10.45%/0.85). Pre-fix on the same path: 8.59%/0.65/-29.9%.
    (Training run's own recorded metrics: 11.91%/0.86/-28.7%.)
    Single seed. Full tables in WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  A neural policy maps market state (prices + momentum/oscillator
  features) to portfolio weights, trained by trial-and-error to maximize
  cumulative reward. The bet: nonlinear state -> allocation mappings
  exist that static rules (momentum sorts, mean-variance) miss, and an
  agent can learn regime-dependent exposure (e.g., de-risk when the
  turbulence index spikes) without hand-coded thresholds.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works when the training regime resembles the test regime and the reward
  signal is dense -- trending markets with persistent cross-sectional
  dispersion. Fails when regimes shift (the policy is a smoothed,
  lagged function of its training data), when costs dominate (daily
  rebalancing at 10bps), and around unprecedented shocks (COVID crash
  was inside the paper's own test window). Our prior: tutor-student RL
  underperformed rule-based tutors by 27-41% Sharpe on fair tests
  (strategy_tutor_student.py) -- DRL starts guilty until proven innocent.

PAPER-UNIQUE ITEMS:
  - State includes MACD/RSI (+CCI/ADX per the original env code); the
    paper's text names only MACD/RSI.
  - Turbulence index gate (Eq. 1): halt buying / halve exposure when
    turbulence exceeds the 90th percentile of training turbulence.
  - Paper's action space was share-based; we use the weight-based
    portfolio-allocation variant (continuous simplex), which is what
    their Table 2 experiment actually ran.
  - Paper's reward r = v'-v ($ change); we use return-normalized
    r = (v'-v)/v for scale-invariant learning (documented deviation).
  - Cost 0.1% (paper/tutorial); our Phase 2 uses 2bps (repo convention).
  - Train window for Table 2 is unstated in the paper; we use
    2016-01-01 -> 2018-12-31 (documented assumption).

DRAWDOWN ANATOMY:
  (Observed.)
  - Phase 1 test window contains the COVID crash (Feb-Mar 2020): DJIA
    buy-hold MaxDD -37.1% (our ^DJI measurement; paper reported -37.0%).
    The turbulence gate is the mechanism that can limit this -- it
    breached on 87/436 test days (20%), halving exposure each breach day.
    Lesson: the gate, not the learned allocation, may do most defensive
    work; it also drags returns in choppy-but-rising markets.
  - Phase 2 (2019->2026 walk-forward): DRL MaxDD -28.7% vs 60/40 -20.8%.
    The DRL's growth tilt (QQQ/IWM) amplified the 2022 drawdown vs the
    bond-cushioned benchmarks. Lesson: the policy learns return-chasing
    tilts, not drawdown avoidance; its edge is offensive, not defensive.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search strategy_finrl).
  - Runner note: fee twins (2026-11-20, Maulin's direction) — each phase
    ships twice: the plain mode is GROSS and the `<mode>_net` twin charges
    the declared cost (Nov 19, 2026 trial on the pre-#237 runner, which
    ignored res.fee: phase-1 gross 15.23%/0.94/-13.10%, phase-2 gross
    11.76%/1.71/-28.53%; the phase-2 Sharpe there is on the runner's
    pre-#236 sqrt(12) annualization of a weekly series — the
    weekly-annualized Sharpe is 0.83). The SOURCE figures above are the
    AlgoResult path with costs; the `_net` twins' runner figures match
    that path, and the plain modes' runner figures are the gross ones.
  - Phase 1 (paper recreation): data/finrl_phase1_metrics.csv --
    PPO/SAC/TD3 vs DJIA buy-hold vs min-variance, 2019-01-01 -> 2020-09-23.
  - Phase 2 (walk-forward): data/finrl_phase2_metrics.csv -- PPO vs
    mom_top3 / haa_simple / 60-40 / equal-weight, 2019 -> 2026.
  - Weight schedules: data/finrl_phase1_weights_{ppo,sac,td3}.parquet,
    data/finrl_phase2_weights_ppo.parquet.
  - Trained policies: data/finrl_models/ (gitignored; retrain via
    data/train_finrl_phase{1,2}.py with ~/workspace/finrl_venv).
  - Env: data/finrl_portfolio_env.py.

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

import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AAPL",
        "AXP",
        "BA",
        "CAT",
        "CSCO",
        "CVX",
        "DBC",
        "DIS",
        "EEM",
        "EFA",
        "GLD",
        "GS",
        "HD",
        "IBM",
        "IEF",
        "INTC",
        "IWM",
        "JNJ",
        "JPM",
        "KO",
        "MCD",
        "MMM",
        "MRK",
        "MSFT",
        "NKE",
        "PFE",
        "PG",
        "QQQ",
        "RTX",
        "SPY",
        "TLT",
        "TRV",
        "UNH",
        "V",
        "VNQ",
        "VZ",
        "WBA",
        "WMT",
        "XOM",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [
        ".parquet",
        "dow30_ohlcv.parquet",
        "finrl_etf_weekly_close.parquet",
        "finrl_phase2_weights_ppo.parquet",
    ],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

MODE_REGISTRY = {
    # Phase 1: paper recreation (DJ29, daily, 2019-01-01 -> 2020-09-23)
    "finrl_ppo_dj": {"agent": "ppo", "phase": 1},
    # NOTE: finrl_sac_dj and finrl_td3_dj removed 2026-10-11 — SAC/TD3 training
    # was killed (100k-step runs exceeded 45min on CPU); weight files were never
    # generated and cannot be recovered without retraining.
    # Phase 2: walk-forward adaptation (10 ETFs, weekly, 2019 -> 2026)
    "finrl_ppo_etf": {"agent": "ppo", "phase": 2},
}

# Fee twins (2026-11-20, Track 5, Maulin's direction): every fee-charging
# mode ships as `<mode>_net` with the phase's declared cost applied
# (10bps phase-1, 2bps phase-2); the plain mode is gross (res.fee = 0).
# The twin shares the base spec exactly — only `net_of_fee` / `base_mode`
# differ — so the rule is identical and only the cost accounting changes.
# __init__ normalizes to base_mode.
for _m in list(MODE_REGISTRY):
    MODE_REGISTRY[_m + "_net"] = dict(MODE_REGISTRY[_m], net_of_fee=True, base_mode=_m)

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FinRLAlgo": ["finrl_ppo_dj", "finrl_ppo_etf", "finrl_ppo_dj_net", "finrl_ppo_etf_net"]}

PHASE1_TICKERS = [
    'AAPL',
    'AXP',
    'BA',
    'CAT',
    'CSCO',
    'CVX',
    'DIS',
    'GS',
    'HD',
    'IBM',
    'INTC',
    'JNJ',
    'JPM',
    'KO',
    'MCD',
    'MMM',
    'MRK',
    'MSFT',
    'NKE',
    'PFE',
    'PG',
    'RTX',
    'TRV',
    'UNH',
    'V',
    'VZ',
    'WBA',
    'WMT',
    'XOM',
]
PHASE2_TICKERS = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]


class FinRLAlgo(Algo):
    """Wraps pre-trained FinRL policies as an Algo.

    Training is expensive and lives in data/train_finrl_phase{1,2}.py;
    this class loads the resulting weight schedules and presents them
    through the standard run() -> AlgoResult interface. Weights are the
    policy's chosen targets at date t; the training env's step() applies
    those targets immediately and they earn the market move from t to
    t+1, so the schedules are passed through UNSHIFTED as Convention-A
    B (B[t] = weights earning the t->t+1 return). #211 fixed a double
    execution lag here: a w.shift(1) written under the pre-#102
    contemporaneous-B convention made weights chosen at t earn from t+2
    (2 days phase-1, 2 weeks phase-2 weekly).
    """

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "finrl_ppo_etf", **kwargs):
        super().__init__(**kwargs)
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown FinRL mode: {mode}")
        entry = MODE_REGISTRY[key]
        self.net_of_fee = bool(entry.get("net_of_fee", False))
        # Fee twins (2026-11-20): `<mode>_net` charges the phase's declared
        # cost (10bps phase-1, 2bps phase-2); the plain mode is gross.
        # The engine keys off self.spec (phase/agent), so normalize the
        # mode to base and point spec at the base entry.
        self.mode = entry.get("base_mode", key)
        self.spec = MODE_REGISTRY[self.mode]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FinRLAlgo":
        return FinRLAlgo(mode=mode, **kwargs)

    def _load(self):
        spec = self.spec
        if spec["phase"] == 1:
            wp = os.path.join(DATA, f"finrl_phase1_weights_{spec['agent']}.parquet")
            if not os.path.exists(wp):
                raise FileNotFoundError(f"{wp} missing -- run data/train_finrl_phase1.py first")
            w = pd.read_parquet(wp)
            px = pd.read_parquet(os.path.join(DATA, "dow30_ohlcv.parquet"))
            close = px["Close"][PHASE1_TICKERS].loc[w.index[0] : w.index[-1]]
            fee = 0.001
        else:
            wp = os.path.join(DATA, "finrl_phase2_weights_ppo.parquet")
            if not os.path.exists(wp):
                raise FileNotFoundError(f"{wp} missing -- run data/train_finrl_phase2.py first")
            w = pd.read_parquet(wp)
            close = pd.read_parquet(os.path.join(DATA, "finrl_etf_weekly_close.parquet"))
            close = close[PHASE2_TICKERS].loc[w.index[0] : w.index[-1]]
            fee = 0.0002
        # Fee twins (2026-11-20): only `<mode>_net` charges the phase's
        # declared cost; the plain mode is gross (fee 0).
        if not self.net_of_fee:
            fee = 0.0
        # align: weights chosen at t earn returns from t+1 (Convention A:
        # B[t] is decided at close t; AlgoResult applies the single shift)
        w = w.reindex(close.index).ffill().fillna(0.0)
        # guard: weight schedule must only contain known tickers
        w = w[[c for c in w.columns if c in close.columns]]
        # #211: NO shift here. The training env (data/finrl_portfolio_env.py::
        # step) applies target weights at decision date t and has them earn
        # the t -> t+1 move, which is exactly Convention-A B semantics
        # (B[t] = weights earning the t->t+1 return). A w.shift(1) written
        # under the pre-#102 contemporaneous-B convention made t's targets
        # earn from t+2 -- a second day (phase-1) / week (phase-2) of lag.
        # (The training scripts' own honest backtest applies the same single
        # shift OUTSIDE AlgoResult; the strategy must not repeat it, since
        # AlgoResult._recalculate already applies B.shift(1).)
        B = w
        # never emit weights before the first valid signal date
        first = w.ne(0).any(axis=1)
        first = first[first].index.min()
        B.loc[:first] = 0.0
        X = close[w.columns].pct_change().add(1.0)
        X.iloc[0] = 1.0
        return X, B, fee

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        X, B, fee = self._load()
        res = AlgoResult(X, B, initial_wealth=1.0)
        res.fee = fee
        res.mode = self.mode
        return res

    def plot(self, label=None):
        import matplotlib.pyplot as plt

        res = self.run()
        eq = res.equity
        # start plot at first valid (non-flat) equity point
        nz = eq[eq != eq.iloc[0]]
        start = nz.index.min() if len(nz) else eq.index.min()
        eq = eq.loc[start:]
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.plot(eq.index, eq.values, label=label or self.mode)
        ax.set_yscale("log")
        ax.set_title(f"FinRL — {self.mode}")
        ax.legend()
        fig.tight_layout()
        return fig


if __name__ == "__main__":
    for mode in MODE_REGISTRY:
        try:
            algo = FinRLAlgo.from_registry(mode)
            res = algo.run()
            eq = res.equity
            print(f"{mode}: {eq.index[0].date()} -> {eq.index[-1].date()}, final={eq.iloc[-1]:.4f}")
        except FileNotFoundError as e:
            print(f"{mode}: PENDING -- {e}")
