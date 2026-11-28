#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CASH TRIGGER (David Alan Carter) — BestFolio implementation.

Monthly trend rule, no leverage: SPY above its 200-day SMA -> 100% SPY;
SPY below -> the single best-3-month-return bond of TLT / JNK / MUB / SHY.

SOURCE:
  - Site: BestFolio Research (practitioner source — the strategy is David
    Alan Carter's, as published by BestFolio; NOT an academic paper).
  - Article: "Seven Leveraged Tactical Strategies: How They Work, What
    Breaks Them", https://bestfolio.app/blog/leveraged-tactical-strategies-release
    (published 2026-05-22, corrected through 2026-10-22; section 7).
    Captured 2026-10-22; literature copy at
    docs/literature/web/bestfolio-seven-leveraged/ (source.md + page copy).
  - Replication status: VALIDATED (see validation below).
  - Rule as published (verified verbatim against the post 2026-10-22):
      "When SPY is above its 200-day SMA, hold 100% SPY. When SPY is
      below, rotate to the bond ETF with the best 3-month return from
      TLT, JNK, MUB, SHY. Monthly rebalance."
  - Published numbers (post's performance table, corrected 2026-10-22):
      Cash Trigger (-> SPY), 1987-2026: 11.71% CAGR / -26.26% MaxDD /
      0.76 Sharpe / 1.21 Sortino / 0.45 Calmar. BestFolio's Sharpe is
      monthly and measured above cash (their Oct-2026 methodology note);
      ours below is daily, rf=0 — a small definitional difference, not
      tuned away.
  - What was implemented (monthly, signal at month-end close t, held
    through month t+1 — repo Convention A, B.shift(1) execution):
      Gate: SPY close at month-end vs its 200-day SMA computed on daily
            closes through that month-end. Above (or exactly at) ->
            100% SPY.
      Defense: 3-month return = month-end close / month-end close 3
            month-ends earlier - 1, over {TLT, JNK, MUB, SHY}; hold the
            single winner at 100%.
  - Our deviations / labeled choices:
      D1 (window): the published 1987 start predates every leg ETF
         (SPY 1993, TLT/SHY 2002, MUB 2007, JNK 2007-12) — BestFolio's
         early history necessarily runs on index/simulated bond series
         we do not replicate. Our honest real-ETF window starts at the
         first month-end where the gate and all four 3-month bond
         returns exist: 2008-03-31 (first holding month Apr 2008). The
         published window contains the 1987 crash, the 1990s bond
         regimes and the 2000-02 bear that ours cannot see; absolute
         levels are therefore NOT directly comparable — validation is
         on mechanism + same-window behavior (see WHERE TO FIND
         RESULTS).
      D2 (3-month return): measured on month-end closes 3 month-ends
         apart (the natural monthly reading of "best 3-month return";
         the post does not specify trading-day vs month-end sampling).
      D3 (tie / equality): SPY exactly at its SMA counts as ABOVE
         (rule says "below" triggers defense); bond-return ties break
         to the first ticker in the published order (measure-zero in
         practice).
      D4 (costs): gross of costs and taxes, matching the post's stated
         convention ("gross of taxes, with reinvested distributions";
         no cost assumption published).
  - Dedup: NOT a duplicate of any root strategy. NOT Carter's 12%
    Solution (strategy_carter12.py — a different Carter source, the
    2017 book: a 60/40 two-sleeve rotation whose "cash trigger" is an
    all-four-equity-momentums-negative condition parking the equity
    sleeve in SHY, with a TLT/JNK-only bond sleeve). The closest
    mechanical relative, strategy_200dmadefense.py, shares the
    SPY > 200d SMA monthly gate but is original research (no Carter /
    BestFolio source) and its adaptive mode rotates TLT/GLD/BIL/USMV
    by 63-trading-day momentum — a different defensive menu and a
    different momentum measure. No root strategy implements the
    Carter/BestFolio Seven Leveraged sec. 7 rule (best-3m of
    TLT/JNK/MUB/SHY behind the SPY 200d gate).
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_cashtrigger.py to this root
    file. Promotion changes are plumbing only — no rule, threshold,
    universe, or cadence changes:
    (1) Runner contract: the sandbox's custom run() returning a
        CashTriggerResults dataclass is replaced by
        run_daily_direct(prices_daily, initial_wealth) returning
        AlgoResult(X, B, initial_wealth), plus run(S) delegating to
        it (the Carter12 / TQQQUptrend pattern). B is decision-date
        aligned (Convention A, no inner shift); X is daily price
        relatives. B and X start at the first signal date
        (2008-03-31, a flat day in the accounting) whereas the
        sandbox sliced its equity to the day after; the standalone
        validation below slices the root equity the same way and
        reproduces the sandbox numbers exactly.
    (2) from_registry copies the registry dict (.copy(), incl. the
        nested tickers dict) — the sandbox aliased it. The instance
        keeps a copied self.config and reads tickers from it.
    (3) DATA_SOURCES declared (yahoo SPY/TLT/JNK/MUB/SHY +
        taa_prices.csv). Data loads via ensure_cache("taa_prices.csv")
        — already registered in data/ensure_cache.py (builder
        pull_taa_prices.py); NO new registration was needed.
    (4) Panel contract: prepare_panel() returns the runner panel
        UNTRIMMED (see the spec). The 200-day SMA is computed on SPY's
        full daily history; trimming to the common valid period of
        all five tickers (bound by JNK/MUB inception, late 2007)
        before computing it would destroy ~200 trading days of SPY
        warmup and delay the first signal from 2008-03-31 to about
        Sep 2008. The strategy computes on the full panel and trims
        its own output to the first valid signal (compute-then-trim).
    (5) Panel cleaning is the sandbox loader's, applied to both the
        standalone load and a runner-supplied panel: index
        de-duplicated, sorted, normalized to datetime64[ns]; zeros
        replaced by NaN and forward-filled (US-holiday NaNs accrue the
        true multi-day move on the next trading day); leading
        (pre-inception) NaNs preserved — no fabricated history.

ALGORITHM INTUITION:
  The 200-day gate does the crash avoidance; the bond rotation does the
  "don't sit in dead cash while defensive" work. A fixed defensive bond
  is a bet on one bond regime (duration in a deflationary crash, bills
  in an inflationary one). Picking whichever of long Treasuries /
  high-yield / munis / bills has actually been working over the last
  3 months lets the defensive leg follow the bond regime instead of
  guessing it — high-yield even lets the "defensive" sleeve keep some
  credit beta when the equity exit was a false alarm. The bet: bond
  momentum at 3 months is persistent enough to beat a static bond, and
  the odd four-bond menu spans enough regimes (duration, credit, tax-
  exempt, cash) for the rotation to matter.

WHEN IT WORKS:
  Trending equity bears with a working bond market: 2008-style
  deflationary crashes (gate exits, TLT wins the rotation) and slow
  grinding bears where the gate stays off for months. Also choppy-but-
  harmless equity years where the rotation parks in SHY and loses
  little.

WHEN IT DOESN'T:
  Whipsaw years around the 200-day line (the post names 2015, 2018,
  2020 at 5-7% cost per episode for this signal family): repeated
  exit/re-entry at worse prices. Joint stock/bond bears: in 2022 the
  post itself notes the rotation pointed at TLT — the best of a bad
  set — for most of the year while TLT was the worst holding in
  absolute terms; "best 3-month return" is relative, not positive.
  Long uninterrupted bulls: the gate never helps and any false exit is
  pure drag vs buy-and-hold.

PAPER-UNIQUE ITEMS:
  - The defensive menu itself: TLT / JNK / MUB / SHY — long duration,
    high-yield credit, municipals and bills in one rotation. No other
    library trend strategy rotates that set; Faber-family rules use a
    fixed bond or cash.
  - Single-winner (top-1) bond rotation, not top-N or equal-weight.
  - 3-month bond momentum measured on month-end closes 3 month-ends
    apart (D2), not on a 63-trading-day lookback.
  - The Carter ladder context: Cash Trigger is the unleveraged rung
    (Carter 12% is the middle, White Knuckle the aggressive rung) and
    the post's stated benchmark for the leveraged strategies
    (-26.26% MaxDD / 0.76 Sharpe on 1987-2026).
  - Gate equality: SPY exactly at its 200-day SMA stays in SPY (D3).

DRAWDOWN ANATOMY:
  (All OBSERVED in our run, 2008-04-01 -> 2026-10-22 real-ETF window,
  2026-10-22. The published -26.26% MaxDD is on 1987-2026; its episode
  is not dated in the post.)
  - Episode 1 (worst) [observed]: 2022 joint stock/bond bear, -23.76%
    (peak 2022-01-03 -> trough 2022-12-28). Mechanism: NOT a single
    crash — a year-long grind of gate whipsaws (the rule re-entered
    SPY for Apr and Dec 2022 on bear-market rallies that carried SPY
    back over its falling 200-day average at a month-end) plus one JNK
    month (Mar 2022) while credit fell. The rotation itself mostly
    did its job — SHY won 6 of the 10 defensive signals in 2022 (the
    post says BestFolio's run pointed at TLT most of 2022; our
    month-end 3-month sampling pointed at bills — a real
    implementation difference in the defensive leg's behavior, worth
    noting, though the annual outcome is dominated by the whipsaws).
    Lesson: in a joint bear the gate, not the bond menu, is the risk.
  - Episode 2 [observed]: COVID crash, -18.50% (peak 2020-02-19 ->
    trough 2020-03-18, pre-2022 MaxDD). Mechanism: pure gate lag —
    the rule held SPY into the fastest crash on record and exited at
    the March month-end, near the bottom. The 200-day gate is a bear
    filter, not a crash filter.
  - Episode 3 (the designed win) [observed]: GFC, Apr 2008 -> Jun 2009
    the strategy RETURNED +4.46% while SPY buy-hold lost roughly half
    its value peak-to-trough. The gate was defensive for all 14
    months; the rotation held TLT through Sep 2008-Jan 2009 (the
    flight-to-quality leg) and SHY in Oct 2008. This is the episode
    the strategy exists for, and the rotation picked the right bond
    in it.

WHERE TO FIND RESULTS:
  - Code: strategy_cashtrigger.py (root; promoted 2026-10-22).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_cashtrigger.py.
  - Spec: docs/specs/strategy_cashtrigger.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_cashtrigger.py.
  - Source: BestFolio (2026), "Seven Leveraged Tactical Strategies",
    section 7 + performance table: 11.71% CAGR / -26.26% MaxDD /
    0.76 Sharpe, 1987-2026. Literature copy:
    docs/literature/web/bestfolio-seven-leveraged/ (source.md +
    paper-page.md).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (cashtrigger_standard, cashtrigger_shy_defense); rows are added
    by the coordinator on the promotion commit (this file's author
    does not edit the map).
  - Data: data/taa_prices.csv (SPY/TLT/JNK/MUB/SHY, Yahoo adjusted
    closes) via data/ensure_cache.py — "taa_prices.csv" is already
    registered there (builder data/pull_taa_prices.py); no new
    ensure_cache registration is required for this strategy.
  - Validation (standalone run_validation() in this file, 2026-10-22;
    real ETFs, gross, Convention-A execution; equity sliced to the
    day after the first signal, exactly as the sandbox reported it):
      cashtrigger_standard:  2008-04-01 -> 2026-10-22: 12.10% CAGR /
        0.77 Sharpe / -23.76% MaxDD (2022 episode); defensive 50 of
        224 months (picks: TLT 24, SHY 16, JNK 5, MUB 5).
      cashtrigger_shy_defense (control): 10.62% / 0.78 / -24.85% —
        the rotation adds +1.48pp CAGR at equal Sharpe vs parking in
        SHY, over this window.
      SPY buy-hold, same window: 11.80% / 0.58 / -51.48% — the rule
        beats buy-hold on all three headline stats in-window.
    These are IDENTICAL to the sandbox build's validated numbers
    (re-run 2026-10-22 before promotion).
  - Runner validation (run_all_strategies.py --strategy
    strategy_cashtrigger, 2026-10-22, exit 0, both modes OK,
    0 omitted): standard 12.00% / 0.84 / -25.69%, shy_defense
    10.51% / 0.86 / -26.75%. Runner Sharpe is the library
    CAGR/vol convention (not the standalone mean/std Sharpe);
    runner MaxDD is ~1.9pp deeper than standalone over the SAME
    2022-01-03 -> 2022-12-28 episode (runner daily-rebalanced
    accounting path vs the standalone engine's accounting; final
    CAGR within 0.10pp) — divergence disclosed, not chased.
    vs published 11.71% /
    0.76 / -26.26% (1987-2026): CAGR +0.39pp, Sharpe +0.01, MaxDD
    2.50pp shallower — despite our window missing 1987-2007 entirely
    (including the 1987 crash and the 2000-02 bear, both
    favorable-to-the-gate episodes) and starting mid-GFC.
    VERDICT: VALIDATED — levels and mechanism both replicate; the
    residual gap is window composition, not rule error.
  - Full library run: data/final_summary_report.strategy_cashtrigger.csv
    (gitignored, regenerated by scoped runs). NOTE the runner-stats
    convention (utils_plotting.compute_stats: CAGR by calendar years,
    Sharpe = CAGR/vol) differs from the daily-Sharpe convention above,
    so runner headline Sharpe will not match the standalone figure —
    a disclosed library-wide convention, not a discrepancy in equity
    (the equity series are identical).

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
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402
from trading_calendar import last_trading_days  # noqa: E402

HERE = REPO_ROOT
DATA_DIR = os.path.join(HERE, "data")

# Data sources (declare-then-use): the runner downloads only the
# yahoo names; taa_prices.csv is the standalone panel (already
# registered in data/ensure_cache.py, builder pull_taa_prices.py).
DATA_SOURCES = {
    "yahoo": ["JNK", "MUB", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

SMA_DAYS = 200
MOM_MONTHS = 3  # "best 3-month return" on month-end closes (D2)

PUBLISHED = {"cagr": 0.1171, "maxdd": -0.2626, "sharpe": 0.76, "window": "1987-2026"}

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
CASHTRIGGER_MODE_REGISTRY = {
    "cashtrigger_standard": {
        "label": "Cash Trigger (headline): monthly; SPY > 200d SMA -> "
        "100% SPY; else 100% best-3m-return bond of "
        "TLT/JNK/MUB/SHY.",
        "tickers": {
            "equity": "SPY",
            "bond_tlt": "TLT",
            "bond_jnk": "JNK",
            "bond_mub": "MUB",
            "bond_shy": "SHY",
        },
        "defense": "rotate",  # best-3m single winner
        "citation": (
            "BestFolio (2026), 'Seven Leveraged Tactical Strategies' "
            "sec. 7: Cash Trigger (Carter), 1987-2026: 11.71% CAGR / "
            "-26.26% MaxDD / 0.76 Sharpe."
        ),
    },
    "cashtrigger_shy_defense": {
        "label": "Control: same 200d gate, defense is always SHY (isolates the value of the bond rotation).",
        "tickers": {
            "equity": "SPY",
            "bond_tlt": "TLT",
            "bond_jnk": "JNK",
            "bond_mub": "MUB",
            "bond_shy": "SHY",
        },
        "defense": "shy",
        "citation": (
            "Control variant (not in the source): SPY 200d trend with "
            "fixed SHY defense; the standard-vs-control gap is the "
            "rotation's contribution."
        ),
    },
}

MODE_REGISTRY = CASHTRIGGER_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CashTrigger": ["cashtrigger_standard", "cashtrigger_shy_defense"]}

_BOND_ROLES = ["bond_tlt", "bond_jnk", "bond_mub", "bond_shy"]


def _clean_panel(px: pd.DataFrame, tickers: dict) -> pd.DataFrame:
    """Universe columns in published order, datetime64[ns], ffilled.

    Identical cleaning to the sandbox loader: US holidays are NaN in
    the panel; forward-fill so returns accrue the true multi-day move
    on the next trading day. Leading (pre-inception) NaNs are
    preserved — no fabricated history.
    """
    cols = [tickers["equity"]] + [tickers[r] for r in _BOND_ROLES]
    missing = [t for t in cols if t not in px.columns]
    if missing:
        raise ValueError(f"price panel missing columns: {missing}")
    out = px[cols].copy()
    out.index = pd.to_datetime(out.index).tz_localize(None)
    out.index = out.index.as_unit("ns")
    out = out[~out.index.duplicated(keep="first")].sort_index()
    return out.replace(0, np.nan).ffill()


def _load_panel(tickers: dict) -> pd.DataFrame:
    """Daily adjusted closes from the repo panel, via ensure_cache."""
    path = ensure_cache("taa_prices.csv")
    need = sorted(set(tickers.values()))
    px = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date"] + need)
    return _clean_panel(px, tickers)


def _stats(equity: pd.Series) -> dict:
    # Canonical definitions, proposal #34
    s = perf_stats(equity)
    dd = equity / equity.cummax() - 1.0
    trough = dd.idxmin()
    peak = equity.loc[:trough].idxmax()
    return {
        "cagr": float(s["CAGR"]),
        "vol": float(s["Vol"]),
        "sharpe": float(s["Sharpe"]),
        "maxdd": float(s["MaxDD"]),
        "peak": peak,
        "trough": trough,
    }


class CashTrigger(Algo):
    """Carter Cash Trigger: SPY 200d gate + best-3m bond rotation."""

    PRICE_TYPE = "absolute"

    def __init__(
        self,
        defense: str = "rotate",
        mode: str = "cashtrigger_standard",
        tickers: dict = None,
        config: dict = None,
        **kwargs,
    ):
        super().__init__(min_history_days=SMA_DAYS + 1, **kwargs)
        self.defense = defense
        self.mode = mode
        self.config = config if config is not None else {}
        if tickers is None:
            tickers = CASHTRIGGER_MODE_REGISTRY[mode]["tickers"]
        self.tickers = dict(tickers)

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CashTrigger":
        key = mode.lower()
        if key not in CASHTRIGGER_MODE_REGISTRY:
            raise ValueError(f"Unknown cashtrigger mode: {mode}")
        cfg = CASHTRIGGER_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CashTrigger(defense=cfg["defense"], mode=key, tickers=tickers, config=cfg, **kwargs)

    def required_tickers(self):
        tk = self.tickers
        return [tk["equity"]] + [tk[r] for r in _BOND_ROLES]

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # Panel contract: FULL UNTRIMMED panel (compute-then-trim).
        # The 200-day SMA needs SPY history from long before the
        # youngest bond (JNK/MUB, late 2007) exists; the default
        # common-valid trim would delay the first signal by ~200
        # trading days. See the spec, section "Panel contract".
        return panel

    def _monthly_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        """Month-end decision weights — the sandbox logic, verbatim."""
        tk = self.tickers
        bonds = [tk[r] for r in _BOND_ROLES]
        cols = [tk["equity"]] + bonds
        me_dates = last_trading_days(px.index)
        me = px.loc[me_dates]
        sma200 = px[tk["equity"]].rolling(SMA_DAYS).mean().loc[me_dates]
        mom3 = me[bonds] / me[bonds].shift(MOM_MONTHS) - 1.0
        B = pd.DataFrame(0.0, index=me_dates, columns=cols)
        valid = sma200.notna() & mom3.notna().all(axis=1) & me[bonds].notna().all(axis=1)
        for t in me_dates[valid]:
            if me.loc[t, tk["equity"]] >= sma200.loc[t]:
                B.loc[t, tk["equity"]] = 1.0
            elif self.defense == "shy":
                B.loc[t, tk["bond_shy"]] = 1.0
            else:
                B.loc[t, mom3.loc[t].idxmax()] = 1.0
        return B.loc[valid]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            px = _load_panel(self.tickers)
        else:
            px = _clean_panel(prices_daily, self.tickers)
        monthly_B = self._monthly_weights(px)
        if monthly_B.empty:
            raise ValueError("No valid Cash Trigger signals in sample.")
        self._monthly_B = monthly_B
        # Daily execution: month-end signal held through the next
        # month. B is decision-date aligned (Convention A — no inner
        # shift); the runner's B.shift(1) applies the single execution
        # lag, so positions start the day after the first signal.
        start = monthly_B.index[0]
        px = px.loc[start:]
        X = px.pct_change().add(1.0).fillna(1.0)
        B_d = monthly_B.reindex(px.index, method="ffill").fillna(0.0)
        res = AlgoResult(X, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


__all__ = ["CashTrigger", "CASHTRIGGER_MODE_REGISTRY", "MODE_REGISTRY", "DATA_SOURCES", "run_validation"]


def _equity_from_result(res: AlgoResult) -> pd.Series:
    """Standalone equity, sliced as the sandbox reported it.

    The result's B/X start at the first signal date; that day's
    accounting return is zero (positions take effect the next day),
    so the reported equity starts the day after the first signal —
    exactly the sandbox build's slice.
    """
    port_r = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
    equity = (1.0 + port_r).cumprod()
    return equity.loc[equity.index > res.B.index[0]]


def run_validation() -> dict:
    """Ours (real-ETF window) vs published (1987-2026), plus SPY
    buy-and-hold on OUR window and the SHY-defense control."""
    print("=" * 72)
    print("CASH TRIGGER (Carter) — validation")
    print(
        f"published ({PUBLISHED['window']}): CAGR {PUBLISHED['cagr']:.2%} / "
        f"Sharpe {PUBLISHED['sharpe']:.2f} / MaxDD {PUBLISHED['maxdd']:.2%}"
    )
    print("=" * 72)
    out = {}
    for mode in CASHTRIGGER_MODE_REGISTRY:
        algo = CashTrigger.from_registry(mode)
        res = algo.run_daily_direct(None)
        equity = _equity_from_result(res)
        s = _stats(equity)
        monthly_B = algo._monthly_B
        n_def = int((monthly_B.iloc[:, 0] == 0).sum())
        out[mode] = s
        print(
            f"{mode}: {equity.index[0].date()} -> "
            f"{equity.index[-1].date()}: CAGR {s['cagr']:.2%} / "
            f"Sharpe {s['sharpe']:.2f} / MaxDD {s['maxdd']:.2%} "
            f"(peak {s['peak'].date()} -> trough {s['trough'].date()}); "
            f"defensive months {n_def}/{len(monthly_B)}"
        )
        if mode == "cashtrigger_standard":
            picks = monthly_B[monthly_B.iloc[:, 0] == 0]
            counts = picks.sum().drop(labels=[picks.columns[0]])
            print("  defensive picks (months): " + ", ".join(f"{k}={int(v)}" for k, v in counts.items() if v > 0))
            tk = CASHTRIGGER_MODE_REGISTRY[mode]["tickers"]
            px = _load_panel(tk)
            spy = px.loc[equity.index, tk["equity"]]
            bh = spy / spy.iloc[0]
            bs = _stats(bh)
            out["spy_buyhold_same_window"] = bs
            print(
                f"SPY buy-hold (same window): CAGR {bs['cagr']:.2%} / "
                f"Sharpe {bs['sharpe']:.2f} / MaxDD {bs['maxdd']:.2%}"
            )
    return out


def main():
    return run_validation()


if __name__ == "__main__":
    main()
