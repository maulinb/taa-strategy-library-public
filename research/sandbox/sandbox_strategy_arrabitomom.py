#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: Medium, @arrabitoster (practitioner source — labeled
    reconstruction, NOT an academic paper).
  - Article: "A Momentum Strategy on the S&P 500 Delivered 23% CAGR From
    2016 to 2026",
    https://medium.com/@arrabitoster/a-momentum-strategy-on-the-s-p-500-delivered-23-cagr-from-2016-to-2026-e33d2a6ded32
    (~2026-04-21; captured 2026-10-21).
  - What the source specifies (quoted):
      "the universe is a fixed set built from the 100 largest current S&P
      500 constituents, the signal is a standard 12-1 momentum measure,
      the portfolio is long-only, the selected names are held
      equal-weight, and the strategy is rebalanced quarterly."
      "From the first rebalance on 2016-01-04 to the last rebalance on
      2026-01-02 ... Starting from 100,000, the portfolio reached 817,685,
      corresponding to a 23% CAGR, a Sharpe ratio of 0.83, a Sortino ratio
      of 1.08, and a maximum drawdown of -35%."
    The article calls the headline "a strong gross result" that "remained
    interesting even after fixed commissions and a simplified tax drag" —
    so the 23% / 0.83 / 1.08 / -35% figures are GROSS.
  - What we implemented:
      Universe (baseline modes): the 100 largest S&P 500 constituents by
        market cap as of 2026-04-21 (the article's publication date),
        FIXED for the whole backtest — this is the author's construction
        and it bakes in survivorship bias (see caveat below). Built by
        data/build_arrabitomom_universe.py from data/membership/sp500.csv
        (membership as of 2026-04-21) x PIT shares outstanding
        (data/fundamentals_pit_q.csv, acceptedDate <= vintage) x adjusted
        close <= vintage (data/taa_prices.csv, Yahoo fallback for tickers
        missing from the union panel).
      Signal: standard 12-1 momentum = P(s-21)/P(s-252) - 1 in trading
        days, s = signal date (trading day before each quarterly
        rebalance). Names lacking the full 273-day window are skipped
        (no zero-filling, no backfill).
      Selection: top N by 12-1 momentum, long-only, equal weight.
        N IS NOT STATED in the article (labeled assumption A1): baseline
        N=10, sensitivity N in {5, 20}.
      Rebalance: first trading day of Jan/Apr/Jul/Oct, 2016-01-04 through
        2026-01-02 (41 rebalances). Signal computed on the prior trading
        day's close; Convention-A weights (runner applies the one-day
        lag; __main__ applies B.shift(1)). Positions drift between
        rebalances (buy-and-hold within the quarter), reset to equal
        weight at each rebalance. Gross of costs.
      PIT comparison mode (amom_pit_n10): at each quarterly signal date,
        universe = S&P 500 members as of that date
        (data/membership/sp500.csv), ranked by PIT market cap (latest
        PIT shares x close at the signal date), top 100 -> 12-1 momentum
        -> top 10 EW. Members lacking fundamentals coverage (mostly
        acquired/delisted names) are skipped in the mcap ranking
        (labeled). This is the repo's PIT convention; it quantifies
        how much of the baseline's return is the fixed-universe
        survivorship effect.
  - Our deviations / documented assumptions:
      D1 (N unstated): the article never says how many names are held
         ("the selected top-ranked assets"). Baseline N=10 is our
         assumption; N=5/20 bound the sensitivity. If the author held a
         different N, the comparison shifts — the sensitivity modes show
         how much.
      D2 (survivorship): the fixed-100 uses constituents as of 2026-04-21
         held back to 2016. Names that were in the S&P 500 in 2016 but
         left (acquired, demoted, bankrupt) are EXCLUDED; winners that
         entered later are INCLUDED for the whole window. This flatters
         the backtest and IS the author's method — labeled, not fixed.
         The amom_pit_n10 mode measures the effect.
      D3 (constituent vintage): "current" is reconstructed as of the
         article date (2026-04-21) from the repo's membership file, not
         the author's exact pull date. Membership churn between nearby
         dates is small relative to the top-100 cutoff ($116.1B).
      D4 (execution): the article says "rebalanced" on the stated dates
         without execution detail; we use signal-date weights applied at
         the next close (repo Convention-A).
      D5 (risk-free): Sharpe/Sortino computed on daily returns, rf=0,
         x sqrt(252). The article does not state its rf/frequency
         convention.
      D6 (prices): Yahoo adjusted (total-return) closes. The article does
         not say TR vs price.
  - Validation (measured 2026-10-21, gross, Convention-A timing,
    41 quarterly rebalances 2016-01-04->2026-01-02):
      amom_n10  (baseline, N=10): $100K->$1,540,264; 31.12% CAGR /
        Sharpe 1.10 / Sortino 1.39 / MaxDD -35.07%
      amom_n5:  44.98% / 1.26 / 1.67 / -37.59%
      amom_n20: 25.66% / 1.07 / 1.35 / -35.36%
      amom_pit_n10 (PIT members, PIT mcap top-100): $100K->$375,230;
        14.14% / 0.67 / 0.81 / -32.44%
      vs published (gross): $100K->$817,685; 23% / 0.83 / 1.08 / -35%.
    Diagnostic N-grid (not modes): N=25 -> 23.69%, N=30 -> 23.26%,
      N=50 -> 21.07% — the published 23% CAGR sits at N~25-30 in our
      replication; MaxDD is -35% across ALL N (exact match); Sharpe does
      not match under daily (1.05-1.10) or monthly (1.30-1.38)
      conventions vs published 0.83 (D5: author convention unknown).
    Headline finding: the fixed-universe survivorship contributes ~+17pp
      CAGR at N=10 (31.12% fixed vs 14.14% PIT) — most of the published
      23% is the author's fixed-current-constituent construction plus
      concentration, not the 12-1 signal alone.
    VERDICT: PARTIAL — character replicates (MaxDD exact at every N;
      smooth monotonic N-gradient; published CAGR matched at plausible
      N~25-30), but Sharpe does not match and N is unstated, so the
      baseline N=10 overshoots the headline. Keep in sandbox; promotion
      only with the survivorship caveat and the N-assumption labeled —
      Maulin's call.

ALGORITHM INTUITION:
  Classic cross-sectional momentum (Jegadeesh-Titman 12-1) on large caps:
  rank stocks by past-year return skipping the last month (to dodge the
  short-term reversal), buy the winners equal-weight, hold a quarter.
  The bet is momentum persistence — winners keep winning for a few
  months because information diffuses slowly and investors herd — and
  the quarterly rebalance is slow enough to let the effect play out but
  fast enough to drop names whose momentum breaks. Restricting to the
  100 largest S&P 500 names keeps it liquid and large-cap (no
  micro-cap lottery tickets driving the return).

WHEN IT WORKS:
  Trending markets with persistent leadership: a cohort of large-cap
  winners keeps outperforming for quarters at a time (e.g. the
  2016-2021 mega-cap growth run). Works when momentum isn't whipsawed
  by sharp factor reversals — steady trends, low cross-sectional
  volatility.

WHEN IT DOESN'T:
  Momentum crashes: sharp reversals where last year's winners become
  this quarter's losers (Mar 2020, 2022). The 12-1 signal with quarterly
  holding is slow to exit — it holds broken winners for up to a
  quarter. Also fails in choppy, leadership-less markets where no
  cohort persists (the ranking is noise, turnover is wasted). [inferred]

PAPER-UNIQUE ITEMS:
  - Practitioner blog post, not a paper — the "paper-unique" items are
    the article's construction choices: the FIXED 100-largest-current-
    constituent universe (survivorship baked in by design), quarterly
    (not monthly) rebalancing, and the 2016-2026 window.
  - Distinct from the library's momentum stock strategies
    (strategy_stockmom.py et al.): those use PIT membership and monthly
    rebalancing; this replicates the article's fixed-universe +
    quarterly discipline literally, and adds the PIT mode only as a
    labeled comparison.
  - N is genuinely unstated in the source — the N-sensitivity grid is
    part of the deliverable, not an afterthought.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 COVID crash. Published MaxDD -35%. Momentum
    crashes concentrate here: the 12-1 winners into Feb 2020 (growth/
    momentum cohort) broke violently; quarterly holding meant riding
    them down before the April rebalance could rotate. [inferred from
    strategy type + published -35%]
  - Episode: 2022 bear market. Winners-to-losers rotation (energy up,
    growth down): the 12-1 ranking chases the old leadership into the
    drawdown, then pays turnover to rotate. [inferred from strategy type]
  - Lesson: the drawdown is the momentum-crash signature — the signal
    is slow by construction (12-month lookback, quarterly hold), so
    regime breaks are always ridden before they are exited. [inferred]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_arrabitomom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: @arrabitoster (2026), Medium: $100K -> $817,685, 23% CAGR /
    Sharpe 0.83 / Sortino 1.08 / MaxDD -35%, 2016-01-04 -> 2026-01-02,
    gross.
  - Data: data/arrabitomom_fixed100.csv + data/arrabitomom_prices.parquet
    (builder data/build_arrabitomom_universe.py; both registered in
    data/ensure_cache.py). PIT mode additionally reads
    data/membership/sp500.csv, data/taa_prices.csv,
    data/sp500_ohlcv.parquet, data/fundamentals_pit_q.csv.
  - Literature: docs/literature/web/arrabitoster-sp500-momentum/
    (source.md + paper-page.md; PDF best-effort).
  - Validation run: see __main__ output below (run
    `python3 research/sandbox/sandbox_strategy_arrabitomom.py` from the
    repo root).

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
from dataclasses import dataclass

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

# ---------------------------------------------------------------------------
# MODE REGISTRY
# ---------------------------------------------------------------------------
AMOM_MODE_REGISTRY = {
    "amom_n10": {
        "label": "arrabitoster 12-1 momentum, FIXED top-100 universe "
        "(author's construction; survivorship labeled), top-10 EW, "
        "quarterly rebalance 2016-01-04->2026-01-02. N=10 is a "
        "LABELED ASSUMPTION (article does not state N).",
        "tickers": {"universe": "fixed-100: data/arrabitomom_fixed100.csv (vintage 2026-04-21)"},
        "top_n": 10,
        "pit": False,
        "citation": (
            "@arrabitoster (2026), Medium: $100K->$817,685, 23% CAGR / "
            "Sharpe 0.83 / Sortino 1.08 / MaxDD -35%, 2016-01-04->2026-01-02."
        ),
    },
    "amom_n5": {
        "label": "arrabitoster 12-1 momentum, fixed top-100 universe, top-5 EW, quarterly (N sensitivity).",
        "tickers": {"universe": "fixed-100: data/arrabitomom_fixed100.csv (vintage 2026-04-21)"},
        "top_n": 5,
        "pit": False,
        "citation": "N-sensitivity variant of amom_n10.",
    },
    "amom_n20": {
        "label": "arrabitoster 12-1 momentum, fixed top-100 universe, top-20 EW, quarterly (N sensitivity).",
        "tickers": {"universe": "fixed-100: data/arrabitomom_fixed100.csv (vintage 2026-04-21)"},
        "top_n": 20,
        "pit": False,
        "citation": "N-sensitivity variant of amom_n10.",
    },
    "amom_pit_n10": {
        "label": "PIT comparison: S&P 500 members as of each rebalance date, "
        "top-100 by PIT market cap, 12-1 momentum top-10 EW, "
        "quarterly. Quantifies the fixed-universe survivorship "
        "effect in amom_n10.",
        "tickers": {
            "universe": "PIT members: data/membership/sp500.csv; prices: data/taa_prices.csv + data/sp500_ohlcv.parquet"
        },
        "top_n": 10,
        "pit": True,
        "citation": ("PIT-membership comparison mode (repo PIT convention); not the author's construction."),
    },
}

MODE_REGISTRY = AMOM_MODE_REGISTRY

FIRST_REBAL = "2016-01-04"
LAST_REBAL = "2026-01-02"
MOM_SKIP = 21  # skip most recent month (trading days)
MOM_LOOKBACK = 252  # 12-month lookback (trading days)


@dataclass
class ArrabitoMomResults:
    B: pd.DataFrame  # DAILY post-decision weights (Convention-A: B[t]
    # earns t+1; drifted between quarterly rebalances)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    picks: dict  # rebalance signal date -> list of selected tickers


def _load_fixed_universe():
    """Fixed-100 tickers + their daily price panel (own caches)."""
    uni_path = ensure_cache("arrabitomom_fixed100.csv")
    px_path = ensure_cache("arrabitomom_prices.parquet")
    uni = pd.read_csv(uni_path, comment="#")
    tickers = uni["ticker"].tolist()
    if len(tickers) != 100:
        raise RuntimeError(
            f"[arrabitomom] expected 100 tickers in {uni_path}, found "
            f"{len(tickers)}. Manual step: rebuild with "
            "python3 data/build_arrabitomom_universe.py --force"
        )
    px = pd.read_parquet(px_path)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    missing = [t for t in tickers if t not in px.columns]
    if missing:
        raise RuntimeError(
            f"[arrabitomom] {len(missing)} fixed-100 tickers missing from "
            f"{px_path}: {missing[:10]}. Manual step: rebuild with "
            "python3 data/build_arrabitomom_universe.py --force"
        )
    return tickers, px[tickers]


def _load_pit_panel():
    """PIT price panel: taa_prices.csv (1980+) overlaid with
    sp500_ohlcv.parquet fills for tickers missing from the union.

    Returns (px, members_df). Datetime keys normalized to
    datetime64[ns] on both sides (repo convention).
    """
    taa_path = ensure_cache("taa_prices.csv")
    pit_path = ensure_cache("sp500_pit_prices.parquet")
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    pit = pd.read_parquet(pit_path)
    pit.index = pd.to_datetime(pit.index).tz_localize(None)
    pit.index = pit.index.as_unit("ns")
    pit = pit[~pit.index.duplicated(keep="first")].sort_index()
    # Fill tickers absent from the union (e.g. single-letter names).
    fill_cols = [c for c in pit.columns if c not in px.columns]
    if fill_cols:
        px = px.join(pit[fill_cols], how="outer")
        px = px.sort_index()
    # Trading-day calendar only: the union panel keeps weekend rows for
    # 24/7 series (crypto), which would corrupt quarterly scheduling and
    # trading-day signal arithmetic.
    px = px[px.index.dayofweek < 5]
    mem = pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
    return px, mem


def _pit_shares_panel(signal_dates: pd.DatetimeIndex) -> pd.DataFrame:
    """PIT shares-outstanding panel (symbol x signal date).

    Latest income-statement weightedAverageShsOutDil with
    acceptedDate <= signal date (no lookahead). Built with merge_asof
    per symbol; BOTH sides normalized to datetime64[ns].
    """
    fund = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "fundamentals_pit_q.csv"),
        usecols=["symbol", "stmt", "acceptedDate", "weightedAverageShsOutDil"],
    )
    fund = fund[fund["stmt"] == "income-statement"].dropna(subset=["weightedAverageShsOutDil"])
    fund["acceptedDate"] = pd.to_datetime(fund["acceptedDate"]).dt.as_unit("ns")
    fund = fund.sort_values(["symbol", "acceptedDate"])
    sig = pd.DataFrame({"s": pd.to_datetime(signal_dates).as_unit("ns")})
    sig = sig.sort_values("s")
    out = {}
    for sym, g in fund.groupby("symbol", sort=False):
        m = pd.merge_asof(
            sig,
            g[["acceptedDate", "weightedAverageShsOutDil"]],
            left_on="s",
            right_on="acceptedDate",
            direction="backward",
        )
        out[sym] = m["weightedAverageShsOutDil"].to_numpy()
    panel = pd.DataFrame(out, index=signal_dates)
    return panel


def _rebalance_dates(px_index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Quarterly rebalance schedule matching the author's stated dates.

    First rebalance 2016-01-04 through last 2026-01-02 (the author's
    window endpoints); in between, the first trading day on/after each
    Jan/Apr/Jul/Oct quarter start. Fails loudly if an endpoint is absent
    from the panel (never silently shifts the window).
    """
    sched = [pd.Timestamp("2016-01-04")]
    sched += list(pd.date_range("2016-04-01", "2025-10-01", freq="QS"))
    sched.append(pd.Timestamp("2026-01-02"))
    dates = []
    for q in sched:
        d = px_index[px_index >= q]
        if len(d) == 0:
            raise RuntimeError(
                f"[arrabitomom] no trading day on/after {q.date()} in the "
                "price panel. Manual step: check the panel's date range, "
                "then re-run."
            )
        dates.append(d[0])
    out = pd.DatetimeIndex(dates)
    if out[0] != pd.Timestamp("2016-01-04") or out[-1] != pd.Timestamp("2026-01-02"):
        raise RuntimeError(
            f"[arrabitomom] window endpoints moved: {out[0].date()} / "
            f"{out[-1].date()} (expected 2016-01-04 / 2026-01-02)."
        )
    return out


def _signal_dates(px_index: pd.DatetimeIndex):
    """(rebalance_dates, signal_dates): signal = trading day before each
    quarterly rebalance, with enough history for the 12-1 window."""
    rebs = _rebalance_dates(px_index)
    sig_pos = px_index.get_indexer(rebs) - 1
    ok = sig_pos >= MOM_LOOKBACK + 1
    return rebs[ok], px_index[sig_pos[ok]]


def _momentum_picks(px: pd.DataFrame, signal_date: pd.Timestamp, candidates: list, top_n: int) -> list:
    """Top-N 12-1 momentum names as of signal_date (PIT: data through s)."""
    if signal_date not in px.index:
        return []
    loc = px.index.get_loc(signal_date)
    if loc < MOM_LOOKBACK + 1:
        return []
    p_now = px.iloc[loc - MOM_SKIP][candidates]
    p_then = px.iloc[loc - MOM_LOOKBACK][candidates]
    mom = (p_now / p_then - 1.0).dropna()
    mom = mom[np.isfinite(mom)]
    return mom.sort_values(ascending=False).head(top_n).index.tolist()


class ArrabitoMom(Algo):
    """@arrabitoster (2026) S&P 500 12-1 momentum, quarterly, long-only."""

    def __init__(self, top_n: int = 10, pit: bool = False, mode: str = "amom_n10", **kwargs):
        super().__init__(min_history_days=MOM_LOOKBACK + MOM_SKIP + 5, **kwargs)
        self.top_n = top_n
        self.pit = pit
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ArrabitoMom":
        key = mode.lower()
        if key not in AMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown arrabitomom mode: {mode}")
        cfg = AMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return ArrabitoMom(top_n=cfg["top_n"], pit=cfg["pit"], mode=key, **kwargs)

    def _run_fixed(self, cfg) -> ArrabitoMomResults:
        tickers, px = _load_fixed_universe()
        return self._run_core(px, lambda s: tickers, cfg)

    def _run_pit(self, cfg) -> ArrabitoMomResults:
        px, mem = _load_pit_panel()
        _, sig_dates = _signal_dates(px.index)
        shares_panel = _pit_shares_panel(sig_dates)

        def _candidates(s):
            m = mem[(mem["date_added"] <= s) & (mem["date_removed"].isna() | (mem["date_removed"] > s))]
            members = [t for t in m["ticker"].unique() if t in px.columns and t in shares_panel.columns]
            if not members:
                return []
            # PIT mcap ranking needs fundamentals coverage; members without
            # it (mostly acquired/delisted names) are skipped (labeled).
            sh = shares_panel.loc[s, members].dropna()
            if sh.empty:
                return []
            mcap = sh * px.loc[s, sh.index]
            return mcap.sort_values(ascending=False).head(100).index.tolist()

        return self._run_core(px, _candidates, cfg)

    def _run_core(self, px, candidates_fn, cfg) -> ArrabitoMomResults:
        # fill_method=None: no forward-fill across NaN gaps (leading NaNs
        # are IPO gaps; padded returns would fabricate history).
        rets = px.pct_change(fill_method=None)
        rebs, sig_dates = _signal_dates(px.index)
        first_sig = sig_dates[0]
        daily_idx = px.index[px.index >= first_sig]

        cols = px.columns
        n = self.top_n
        sig_set = set(sig_dates)
        picks = {}
        # Drift between rebalances (buy-and-hold within the quarter);
        # reset to EW top-N at each quarterly signal. B is the DAILY
        # post-decision weight series (Convention-A: B[t] earns t+1), so
        # B.shift(1) x rets reproduces the equity exactly.
        cur = pd.Series(0.0, index=cols)
        B_rows = []
        for t in daily_idx:
            r_t = rets.loc[t].fillna(0.0)
            rp = float((cur * r_t).sum())
            denom = 1.0 + rp
            cur = cur * (1.0 + r_t) / denom if denom > 1e-12 else pd.Series(0.0, index=cols)
            if t in sig_set:
                cands = candidates_fn(t)
                sel = _momentum_picks(px, t, cands, n)
                picks[str(t.date())] = sel
                cur = pd.Series(0.0, index=cols)
                if sel:
                    cur[sel] = 1.0 / len(sel)
            B_rows.append(cur.copy())
        B = pd.DataFrame(B_rows, index=daily_idx, columns=cols)

        port_ret = (B.shift(1) * rets.loc[daily_idx]).sum(axis=1).fillna(0.0)
        equity = (1.0 + port_ret).cumprod()
        return ArrabitoMomResults(B=B, X=(1.0 + rets.fillna(0.0)), equity=equity, picks=picks)

    def run(self, price_df: pd.DataFrame = None) -> ArrabitoMomResults:
        cfg = AMOM_MODE_REGISTRY[self.mode]
        if cfg["pit"]:
            return self._run_pit(cfg)
        return self._run_fixed(cfg)


__all__ = ["ArrabitoMom", "AMOM_MODE_REGISTRY", "ArrabitoMomResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series, freq: int = 252):
        eq = eq.dropna()
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
        r = eq.pct_change().dropna()
        vol = r.std()
        sharpe = float(r.mean() / vol * np.sqrt(freq)) if vol > 0 else 0.0
        dd = r[r < 0]
        downside = dd.std()
        sortino = float(r.mean() / downside * np.sqrt(freq)) if downside > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, sortino, maxdd

    for _mode in AMOM_MODE_REGISTRY:
        _res = ArrabitoMom.from_registry(_mode).run()
        _win = _res.equity.loc[FIRST_REBAL:LAST_REBAL]
        _c, _sh, _so, _dd = _stats(_win)
        _mult = float(_win.iloc[-1] / _win.iloc[0])
        _n_reb = len(_res.picks)
        print(
            f"{_mode}: window {FIRST_REBAL}->{LAST_REBAL}: "
            f"${100000:,.0f}->${100000 * _mult:,.0f} CAGR={_c:.2%} "
            f"Sharpe={_sh:.2f} Sortino={_so:.2f} MaxDD={_dd:.2%} "
            f"(rebalances={_n_reb})"
        )
    print("published (gross): $100K->$817,685, 23% CAGR / Sharpe 0.83 / Sortino 1.08 / MaxDD -35%")
