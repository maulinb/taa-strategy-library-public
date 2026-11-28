#!/usr/bin/env python3
"""Faithful reimplementation of FinRL's StockPortfolioEnv (Liu et al., 2020).

Reference: "FinRL: A Deep Reinforcement Learning Library for Automated Stock
Trading in Quantitative Finance," NeurIPS 2020 Deep RL Workshop
(arXiv:2011.09607). The original library (AI4Finance-LLC/FinRL-Library,
gym-based) has since drifted to FinRL-X; this env reimplements the
portfolio-allocation use case against stable gymnasium + stable-baselines3,
documenting every deviation.

MDP (faithful to the paper, Sec. 3.2.1):
  State  s_t: balance, close prices, holdings, MACD, RSI (+ CCI, ADX, as in
           the original StockPortfolioEnv code).
  Action a_t: continuous vector in [0,1]^n -> portfolio weights on the
           simplex (residual = cash). Paper's env was share-based; the
           portfolio-allocation use case is weight-based (this is the
           documented variant used in their DJIA experiment).
  Reward r_t: change in portfolio value minus transaction costs
           (paper: r = v' - v; we use return-normalized r = (v'-v)/v for
           scale-invariant learning -- documented deviation).
           Extensions (Oct 2026, backward-compatible; defaults = original):
           - turnover_penalty: extra reward penalty λ_to * turnover * cost_pct
             so the agent explicitly learns that trading costs money.
           - reward_mode "dsharpe": differential Sharpe ratio (Moody &
             Saffell 2001) instead of raw returns -- risk-aware reward.
           - reward_mode "dsortino": differential Sortino ratio (same
             structure as dsharpe, second moment over downside returns
             only, target=0) -- risk-aware reward, penalizes downside
             volatility only.
           - drawdown_penalty: λ_dd * (peak - V)/peak subtracted each step.
           - turbulence_mode: "halve" (original), "off", "cooldown"
             (engage after 2 consecutive breaches, stay defensive
             `turbulence_cooldown` steps -- hysteresis against over-firing),
             "vix_cool" (same hysteresis, but the `turbulence` series is a
             weekly VIX level and `turbulence_threshold` a VIX level -- an
             observable, model-free crisis gauge instead of Mahalanobis
             turbulence), or "dd_cool" (portfolio-drawdown-triggered: engage
             when (peak - V)/peak > `dd_trigger`, stay defensive
             `turbulence_cooldown` steps; ignores `turbulence`).

Trading constraints (paper Sec. 4.4):
  - Transaction cost: per-share-percentage style; we charge cost_pct (default
    0.001 = 10 bps, the tutorial's value) on traded notional.
  - Turbulence index (paper Eq. 1): if turbulence_t > threshold, buying is
    halted and exposure is halved each day (the tutorial "sells gradually";
    we implement halving toward cash).

No-lookahead contract: every feature in s_t is computed from data with
timestamp <= t (pandas ewm/rolling are causal; indicators need a warmup
period before the first tradable date, handled by the caller).
"""

import gymnasium as gym
import numpy as np
import pandas as pd
from gymnasium import spaces


# --------------------------------------------------------------------------
# Technical indicators (all causal: values at t use data <= t only)
# --------------------------------------------------------------------------
def _rsi(close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    d = close.diff()
    up = d.clip(lower=0.0)
    dn = -d.clip(upper=0.0)
    # Wilder smoothing
    au = up.ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean()
    ad = dn.ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean()
    rs = au / ad.replace(0.0, np.nan)
    return 100.0 - 100.0 / (1.0 + rs)


def _macd(close: pd.DataFrame, fast: int = 12, slow: int = 26) -> pd.DataFrame:
    return close.ewm(span=fast, adjust=False).mean() - close.ewm(span=slow, adjust=False).mean()


def _cci(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, n: int = 20) -> pd.DataFrame:
    tp = (high + low + close) / 3.0
    sma = tp.rolling(n, min_periods=n).mean()
    md = (tp - sma).abs().rolling(n, min_periods=n).mean()
    return (tp - sma) / (0.015 * md.replace(0.0, np.nan))


def _adx(high: pd.DataFrame, low: pd.DataFrame, close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    up = high.diff()
    dn = -low.diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0)
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = pd.concat(
        [(high - low), (high - close.shift(1)).abs(), (low - close.shift(1)).abs()],
        axis=1,
    ).max(axis=1)
    atr = tr.ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean()
    # NOTE: explicit axis=0 -- DataFrame/Series "/" would broadcast the
    # Series index against columns and silently produce garbage shape.
    plus_di = 100.0 * plus_dm.ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean().div(
        atr.replace(0.0, np.nan), axis=0
    )
    minus_di = 100.0 * minus_dm.ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean().div(
        atr.replace(0.0, np.nan), axis=0
    )
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)
    return dx.ewm(alpha=1.0 / n, min_periods=n, adjust=False).mean()


def add_indicators(ohlcv: dict) -> dict:
    """ohlcv: dict of DataFrames {open, high, low, close, volume}; returns dict with macd/rsi/cci/adx."""
    c, h, l = ohlcv["close"], ohlcv["high"], ohlcv["low"]
    return {
        "macd": _macd(c),
        "rsi": _rsi(c),
        "cci": _cci(h, l, c),
        "adx": _adx(h, l, c),
    }


def turbulence_index(prices: pd.DataFrame) -> pd.Series:
    """Paper Eq. 1: (y_t - mu)' Sigma^{-1} (y_t - mu), mu/Sigma from history.

    Takes prices; output is indexed EXACTLY like prices (first value 0.0),
    so callers can align it positionally with the env's date index.
    mu/Sigma use data strictly before t: no lookahead.
    """
    returns = prices.pct_change()
    mu = returns.expanding(min_periods=60).mean()
    out = pd.Series(0.0, index=prices.index)
    for t in prices.index[1:]:
        y = returns.loc[t].values
        m = mu.loc[t].values
        win = returns.loc[:t].iloc[:-1]  # strictly before t
        win = win.dropna()
        if len(win) < 60 or np.isnan(y).any() or np.isnan(m).any():
            continue
        cov = np.cov(win.values, rowvar=False) + 1e-6 * np.eye(win.shape[1])
        try:
            d = y - m
            out[t] = float(d @ np.linalg.solve(cov, d))
        except np.linalg.LinAlgError:
            pass
    return out


class FinRLPortfolioEnv(gym.Env):
    """Weight-based portfolio env in the style of FinRL's StockPortfolioEnv."""

    metadata = {"render_modes": []}

    def __init__(
        self,
        ohlcv: dict,
        cost_pct: float = 0.001,
        initial_balance: float = 1_000_000.0,
        turbulence: pd.Series | None = None,
        turbulence_threshold: float | None = None,
        max_episode_steps: int | None = None,
        # --- Oct 2026 extensions (defaults reproduce original behavior) ---
        turnover_penalty: float = 0.0,
        reward_mode: str = "return",  # "return" | "dsharpe" | "dsortino"
        dsharpe_eta: float = 0.05,
        drawdown_penalty: float = 0.0,
        turbulence_mode: str = "halve",  # "halve"|"off"|"cooldown"|"vix_cool"|"dd_cool"
        turbulence_cooldown: int = 4,
        dd_trigger: float = 0.08,  # portfolio-dd gate trigger for "dd_cool"
    ):
        super().__init__()
        self.close = ohlcv["close"]
        self.tickers = list(self.close.columns)
        self.n = len(self.tickers)
        self.cost_pct = cost_pct
        self.initial_balance = initial_balance
        self.dates = self.close.index
        self.T = len(self.dates)

        ind = add_indicators(ohlcv)
        # Normalized state features (all causal)
        self._f_price = self.close
        self._f_macd = ind["macd"]
        self._f_rsi = ind["rsi"]
        self._f_cci = ind["cci"]
        self._f_adx = ind["adx"]
        self.turbulence = turbulence
        self.turbulence_threshold = turbulence_threshold
        self.max_episode_steps = max_episode_steps or self.T - 1
        self.turnover_penalty = turnover_penalty
        self.reward_mode = reward_mode
        self.dsharpe_eta = dsharpe_eta
        self.drawdown_penalty = drawdown_penalty
        self.turbulence_mode = turbulence_mode
        self.turbulence_cooldown = turbulence_cooldown
        self.dd_trigger = dd_trigger

        # Action: continuous vector in [0,1]^n -> weights (residual = cash)
        self.action_space = spaces.Box(low=0.0, high=1.0, shape=(self.n,), dtype=np.float32)
        # State: [balance_frac, price/price0 (n), holdings_frac (n),
        #         macd/price (n), rsi/100 (n), cci/200 clip (n), adx/100 (n)]
        dim = 1 + 6 * self.n
        self.observation_space = spaces.Box(low=-np.inf, high=np.inf, shape=(dim,), dtype=np.float32)

    # -- helpers -----------------------------------------------------------
    def _get_state(self, t: int) -> np.ndarray:
        i = self._step_idx
        px = self._f_price.iloc[i].values.astype(float)
        px0 = self._f_price.iloc[0].values.astype(float)
        macd = (self._f_macd.iloc[i] / self._f_price.iloc[i]).values.astype(float)
        rsi = (self._f_rsi.iloc[i] / 100.0).values.astype(float)
        cci = np.clip((self._f_cci.iloc[i] / 200.0).values.astype(float), -1.5, 1.5)
        adx = (self._f_adx.iloc[i] / 100.0).values.astype(float)
        parts = [
            np.array([self.balance / self.initial_balance], dtype=float),
            np.nan_to_num(px / px0, nan=1.0, posinf=2.0, neginf=0.0),
            np.nan_to_num(self.holdings_frac, nan=0.0),
            np.nan_to_num(macd, nan=0.0, posinf=1.0, neginf=-1.0),
            np.nan_to_num(rsi, nan=0.5),
            np.nan_to_num(cci, nan=0.0),
            np.nan_to_num(adx, nan=0.25),
        ]
        return np.concatenate(parts).astype(np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self._step_idx = 0
        self.balance = self.initial_balance  # total portfolio value V
        self.weights = np.zeros(self.n)  # stock weights; residual = cash
        self.holdings_frac = np.zeros(self.n)
        self._t = 0
        # reward-shaping state (extensions)
        self._dsr_A = 0.0
        self._dsr_B = 0.0
        self._dso_A = 0.0
        self._dso_C = 0.0
        self._peak = self.initial_balance
        self._turb_streak = 0
        self._turb_cool = 0
        return self._get_state(0), {}

    def _gate_target(self, target_w: np.ndarray) -> np.ndarray:
        """Apply the turbulence gate per turbulence_mode."""
        if self.turbulence_mode == "off":
            return target_w
        if self.turbulence_mode == "dd_cool":
            # Portfolio-drawdown trigger: engage when the running drawdown
            # exceeds dd_trigger; stay defensive turbulence_cooldown steps.
            # Uses only the agent's own portfolio state (no market series).
            dd = (self._peak - self.balance) / self._peak if self._peak > 0 else 0.0
            if dd > self.dd_trigger and self._turb_cool == 0:
                self._turb_cool = self.turbulence_cooldown
            if self._turb_cool > 0:
                self._turb_cool -= 1
                return self.weights * 0.5
            return target_w
        breached = (
            self.turbulence is not None
            and self.turbulence_threshold is not None
            and self.turbulence.iloc[self._step_idx] > self.turbulence_threshold
        )
        if self.turbulence_mode == "halve":
            return self.weights * 0.5 if breached else target_w
        # cooldown / vix_cool: engage after 2 consecutive breaches, then stay
        # defensive for turbulence_cooldown steps (hysteresis). vix_cool uses
        # the identical logic on a weekly-VIX series instead of Mahalanobis
        # turbulence.
        if self.turbulence_mode not in ("cooldown", "vix_cool"):
            return target_w
        if breached:
            self._turb_streak += 1
        else:
            self._turb_streak = 0
        if self._turb_streak >= 2 and self._turb_cool == 0:
            self._turb_cool = self.turbulence_cooldown
        if self._turb_cool > 0:
            self._turb_cool -= 1
            return self.weights * 0.5
        return target_w

    def _shape_reward(self, R: float, turnover: float, V_next: float) -> float:
        """Reward with optional turnover / drawdown / Sharpe shaping."""
        penalty = self.turnover_penalty * turnover * self.cost_pct
        self._peak = max(self._peak, V_next)
        dd = (self._peak - V_next) / self._peak  # >= 0
        dd_pen = self.drawdown_penalty * dd
        if self.reward_mode == "dsharpe":
            # Differential Sharpe ratio (Moody & Saffell 2001):
            # D_t = (B_{t-1} dA - 1/2 A_{t-1} dB) / (B_{t-1} - A_{t-1}^2)^{3/2}
            eta = self.dsharpe_eta
            A, B = self._dsr_A, self._dsr_B
            dA, dB = R - A, R * R - B
            denom = (B - A * A) ** 1.5
            dsr = (B * dA - 0.5 * A * dB) / denom if denom > 1e-8 else 0.0
            self._dsr_A = A + eta * dA
            self._dsr_B = B + eta * dB
            return float(np.clip(dsr, -1.0, 1.0)) - penalty - dd_pen
        if self.reward_mode == "dsortino":
            # Differential Sortino ratio (target=0): same structure as
            # dsharpe, but the second moment C tracks downside returns
            # only, so upside volatility is not penalized.
            eta = self.dsharpe_eta
            A, C = self._dso_A, self._dso_C
            dwn = min(R, 0.0)
            dA, dC = R - A, dwn * dwn - C
            denom = max(C - A * A, 0.0) ** 1.5
            dso = (C * dA - 0.5 * A * dC) / denom if denom > 1e-8 else 0.0
            self._dso_A = A + eta * dA
            self._dso_C = C + eta * dC
            return float(np.clip(dso, -1.0, 1.0)) - penalty - dd_pen
        return R - penalty - dd_pen

    def step(self, action):
        a = np.asarray(action, dtype=float).clip(0.0, 1.0)
        s = a.sum()
        # simplex weights (fully invested); cash appears only via the
        # turbulence gate below, which scales exposure toward zero
        target_w = a / s if s > 1e-12 else np.zeros(self.n)

        # Turbulence gate (per turbulence_mode)
        target_w = self._gate_target(target_w)

        V = self.balance
        # drifted weights from market move are applied in _advance; here use
        # pre-trade weights for turnover
        turnover = np.abs(target_w - self.weights).sum()
        cost = turnover * V * self.cost_pct
        V_post = V - cost
        self.weights = target_w

        # market move to next close
        i, j = self._step_idx, self._step_idx + 1
        px_i = self._f_price.iloc[i].values.astype(float)
        px_j = self._f_price.iloc[j].values.astype(float)
        rets = np.nan_to_num(px_j / px_i - 1.0, nan=0.0, posinf=0.0, neginf=-1.0)
        port_ret = float(np.dot(self.weights, rets))  # cash earns 0
        V_next = V_post * (1.0 + port_ret)

        R = (V_next - V) / V  # return incl. cost drag (paper: v'-v; we normalize)
        reward = self._shape_reward(R, turnover, V_next)
        self.balance = V_next
        # update drifted holdings fractions for the state
        w_drift = self.weights * (1.0 + rets)
        tot = w_drift.sum() + (1.0 - self.weights.sum())
        self.holdings_frac = w_drift / tot if tot > 0 else w_drift
        self.weights = w_drift / tot if tot > 0 else w_drift

        self._step_idx = j
        self._t += 1
        terminated = False
        truncated = self._t >= self.max_episode_steps or j >= self.T - 1
        info = {
            "portfolio_value": V_next,
            "turnover": turnover,
            "cost": cost,
            # decision date + chosen target weights (pre-drift); the caller
            # applies signal->t+1 execution when backtesting honestly
            "date": self.dates[i],
            "target_w": target_w.copy(),
        }
        return self._get_state(j), reward, terminated, truncated, info


def run_policy(env: FinRLPortfolioEnv, model, record_from=None) -> pd.DataFrame:
    """Roll a trained SB3 model through the env; return weight schedule.

    record_from: optional date -- rows before it are executed (for indicator
    warmup / state continuity) but not recorded. The caller must ensure the
    env's date range starts before record_from.
    """
    obs, _ = env.reset()
    rows = []
    done = False
    rec_from = pd.Timestamp(record_from) if record_from is not None else None
    while not done:
        action, _ = model.predict(obs, deterministic=True)
        obs, rew, term, trunc, info = env.step(action)
        done = term or trunc
        if rec_from is None or pd.Timestamp(info["date"]) >= rec_from:
            rows.append({"date": info["date"], **{t: w for t, w in zip(env.tickers, info["target_w"], strict=False)}})
    w = pd.DataFrame(rows).set_index("date").sort_index()
    # drop any accidental duplicate dates, keep last
    return w[~w.index.duplicated(keep="last")]
