"""Chain-linked fund splices for low-drawdown ``_ext`` modes (Nov 25, 2026).

A same-index older fund (e.g. VFITX) is chain-linked into the younger ETF
(e.g. IEF) at the ETF's first valid date: the spliced series uses the older
fund's returns before the seam and the ETF's returns from the seam onward,
so there is no jump at the seam and the overlap window (the original's
window) reproduces the original's figures to the digit.

Different-index pairs (e.g. PCRIX for DBC, VGTSX for VGK, VWEHX for HYG)
use the identical mechanics but are labeled PROXY in the mode
docstring / spec / paper-map row — never called a splice — with their
measured overlap cost disclosed (audit 2026-11-25 §3.2/§3.3). VGTSX is
never an ACWI substitute. No synthetic leverage, ever.

No expense-ratio adjustment is applied: the pre-seam leg is the older
fund's actual traded prices (net of its own expense ratio), and the
panel-measured overlap costs in audit §3.2 (same-index pairs within
0.30pp/yr) are the empirical divergence, not the expense-ratio gap —
e.g. VBMFX vs AGG measures −0.01pp/yr, far below the ~0.12pp ER gap,
so a synthetic drag would be unjustified. The seam date, both legs, and
the measured overlap cost are recorded per mode.

LBMA gold leg (Nov 25, 2026; the 11 held low-drawdown modes): the FRED
LBMA series was deleted in Jan 2022 and the LBMA portal needs an IBA
licence + MyLBMA sign-in, so the leg is Maulin's own supplied file —
``data/gold_lbma_daily.csv``, daily LBMA fixes 1968-04-01 → 2026-11-24
(14,796 rows, GoldPrice.com / Metals.dev, CC BY 4.0; see
``data/pull_gold_lbma.py`` for provenance and the manual refresh step).
The plan assumed FRED's *monthly-average* LBMA series; the supplied
file is *daily* fixes, so no monthly-average conversion is applied —
month-end levels are sampled directly from the daily fixes and the
returns-space splice at the GLD seam is unchanged. The spliced series
uses LBMA daily returns before GLD's first valid date (2004-11-18) and
GLD's own prices after, so it is bit-identical to GLD from the seam on.
Validation (Nov 25, 2026, against ``data/taa_prices.csv``): monthly
returns vs GC=F corr 0.978, month-end level corr 0.9998, monthly CAGR
10.40% vs GC=F 10.42% (−0.02pp); vs GLD monthly corr 0.979, monthly
CAGR 9.92% vs 9.51% (+0.41pp — exactly GLD's 0.40% expense ratio: the
pre-seam leg is gross spot, the post-seam leg is net of the fee; the
modes disclose this). Daily-return corr is lower (0.67 vs GLD, 0.77 vs
GC=F) — LBMA-fix timing vs the US close; it washes out at monthly
frequency, which is what the annual-rebalance lazy modes and the
monthly desert mode are driven by. Weekend rows in the file carry the
last fix forward and are ignored by the trading-day alignment.
"""

import os

import pandas as pd


def load_lbma_daily():
    """Daily LBMA gold fixes (USD/troy oz) as a Date-indexed Series.

    Source: ``data/gold_lbma_daily.csv`` — Maulin-supplied
    (goldprice.com gold-price-history, daily LBMA fixes + Metals.dev,
    CC BY 4.0), 1968-04-01 → 2026-11-24, 14,796 rows. The file is
    tracked in git; if it is missing the loader fails loudly naming
    the manual step (re-copy the supplied file — see
    ``data/pull_gold_lbma.py``), never silently substitutes another
    series. The file's own trailing ``# Source: ...`` comment line is
    skipped on read.
    """
    try:
        from data.ensure_cache import ensure_cache
    except ImportError:  # pragma: no cover - direct data/ execution context
        ensure_cache = None
    if ensure_cache is not None:
        path = ensure_cache("gold_lbma_daily.csv")
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, "..", "data", "gold_lbma_daily.csv")
    if not os.path.exists(path):
        raise ValueError(
            "gold_lbma_daily.csv is missing. Manual step: copy Maulin's "
            "supplied gold-price-history.csv (daily LBMA fixes from "
            "https://www.goldprice.com/gold-price-history) to "
            "data/gold_lbma_daily.csv — see data/pull_gold_lbma.py. "
            "No substitute series is used."
        )
    frame = pd.read_csv(path, comment="#", parse_dates=["date"])
    series = frame.set_index("date")["close_usd_per_troy_oz"].astype(float)
    series.name = "LBMA"
    series.index.name = "Date"
    return series.sort_index()


def splice_gold_lbma_to_gld(panel):
    """Chain-link LBMA daily-fix returns into the GLD column (returns space).

    Seam = GLD's first valid date, 2004-11-18 (audit §3.1 rule 2 +
    ``splice_series``). The LBMA series is aligned to the panel's own
    index first (last fix on-or-before each panel date, forward-filled —
    the GC=F ffill precedent); weekend forward-filled rows in the file
    never enter because the panel index carries no weekend rows after
    the mode's dropna trim. From the seam onward the column IS GLD's
    own prices (bit-identical to the original on the overlap); before
    the seam it is GLD's seam close walked backward with LBMA daily
    returns, so there is no jump at the seam. The pre-seam leg is gross
    spot (no GLD fee) — see the module docstring for the measured
    +0.41pp/yr vs GLD. Modes using this leg are named ``_ext_lbma``.
    """
    if "GLD" not in panel.columns:
        raise ValueError("LBMA->GLD splice needs a 'GLD' column in the panel")
    lbma = load_lbma_daily()
    panel = panel.copy()
    aligned = lbma.reindex(panel.index, method="ffill")
    if aligned.isna().any():
        first = aligned.first_valid_index()
        raise ValueError(
            "LBMA series starts after the panel: first LBMA fix "
            f"{lbma.index[0].date()}, first panel date with no fix "
            f"{panel.index[0].date()} (first valid {first})"
        )
    panel["GLD"] = splice_series(aligned, panel["GLD"])
    return panel


def splice_series(proxy, real):
    """Chain-link an older fund (``proxy``) into a younger ETF (``real``).

    Seam = the first valid date of ``real``. Ratio = real[seam] / the last
    valid proxy value at-or-before the seam. The spliced series is
    ``proxy * ratio`` before the seam and ``real`` from the seam onward,
    so the seam-day return is the proxy's own return (or 0.0 if the proxy
    is NaN exactly on the seam date — the anchor then being the last valid
    proxy value before the seam). Returns are preserved in both legs; only
    the level is rescaled. The result is named after ``real``.
    """
    proxy = proxy.astype(float)
    real = real.astype(float)
    valid_real = real.dropna()
    if len(valid_real) == 0:
        raise ValueError(f"splice_series: real series {real.name!r} has no valid values")
    seam = valid_real.index[0]
    prior = proxy.loc[:seam].dropna()
    if len(prior) == 0:
        raise ValueError(
            f"splice_series: proxy series {proxy.name!r} has no valid value at-or-before seam {seam.date()}"
        )
    anchor = float(prior.iloc[-1])
    ratio = float(valid_real.iloc[0] / anchor)
    spliced = proxy * ratio
    spliced.loc[seam:] = real.loc[seam:]
    spliced.name = real.name
    return spliced


def splice_panel(panel, splice_map):
    """Return a copy of ``panel`` with each ``real <- proxy`` pair in
    ``splice_map`` chain-linked under the real ticker's name; proxy columns
    are dropped. ``splice_map`` maps real ticker -> proxy ticker."""
    out = panel.copy()
    for real, proxy in splice_map.items():
        if real not in out.columns:
            raise KeyError(f"splice_panel: real ticker {real!r} not in panel")
        if proxy not in out.columns:
            raise KeyError(f"splice_panel: proxy ticker {proxy!r} not in panel")
        out[real] = splice_series(out[proxy], out[real])
    out = out.drop(columns=[p for p in splice_map.values() if p in out.columns])
    return out


def splice_and_scope(panel, splice_map, keep):
    """The ``_ext`` panel path: chain-link every pair in ``splice_map``,
    restrict to the mode's ``keep`` columns, then trim to the common valid
    period (``dropna(axis=0, how="any")`` — the default Algo contract, which
    also drops all-NaN market-holiday rows). A proxy column the mode itself
    holds (e.g. BAA's VGTSX canary, which also proxies VGK) is kept; other
    proxy columns are dropped after the splice."""
    out = panel.copy()
    for real, proxy in splice_map.items():
        if real not in out.columns:
            raise KeyError(f"splice_and_scope: real ticker {real!r} not in panel")
        if proxy not in out.columns:
            raise KeyError(f"splice_and_scope: proxy ticker {proxy!r} not in panel")
        out[real] = splice_series(out[proxy], out[real])
    drop = [p for p in splice_map.values() if p in out.columns and p not in keep]
    out = out.drop(columns=drop)
    keep = [c for c in keep if c in out.columns]
    out = out[keep]
    return out.dropna(axis=0, how="any")


def scope_like_runner(panel, universe, column_scope):
    """Replicate ``_prepare_panel_for_mode`` for a class that does NOT
    override ``prepare_panel`` (used by the originals path of an
    ``_ext``-aware override, so originals keep their exact panel).

    - ``universe`` None/empty: default ``dropna(axis=0, how="any")``.
    - ``column_scope`` True (PANEL_UNIVERSE / required_tickers() /
      ``universe`` attribute): restrict columns to the universe, then
      drop rows where any kept column is NaN.
    - ``column_scope`` False (``tickers`` attribute / instance tickers):
      keep all columns, drop rows where any universe column is NaN.
    """
    if not universe:
        return panel.dropna(axis=0, how="any")
    cols = [c for c in panel.columns if c in set(universe)]
    if column_scope:
        if cols:
            panel = panel[cols]
        return panel.dropna(axis=0, how="any")
    if cols:
        return panel.dropna(axis=0, how="any", subset=cols)
    return panel.dropna(axis=0, how="any")
