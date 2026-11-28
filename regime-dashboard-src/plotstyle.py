"""Shared plot style for the regime dashboard."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

CRISES = [
    ("Dot-com", "2000-03-24", "2002-10-09"),
    ("GFC", "2007-10-09", "2009-03-09"),
    ("COVID", "2020-02-19", "2020-03-23"),
    ("2022 bear", "2022-01-03", "2022-10-12"),
]
BREAKERS = ["1997-10-27", "2020-03-09", "2020-03-12", "2020-03-16", "2020-03-18"]

REGIME_COLORS = {"risk-on": "#2ca02c", "neutral": "#7f7f7f", "caution": "#ff7f0e", "crisis": "#d62728"}
REGIME_ALPHA = {"risk-on": 0.10, "neutral": 0.06, "caution": 0.13, "crisis": 0.16}

plt.rcParams.update(
    {
        "figure.figsize": (12, 4.6),
        "figure.dpi": 110,
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.grid": True,
        "grid.alpha": 0.3,
        "grid.linestyle": "--",
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)


def shade(ax, label=False, breakers=False):
    for _i, (name, a, b) in enumerate(CRISES):
        ax.axvspan(pd.Timestamp(a), pd.Timestamp(b), color="red", alpha=0.07, zorder=0)
        if label:
            ax.text(pd.Timestamp(a), ax.get_ylim()[1], " " + name, fontsize=8, color="darkred", va="top", ha="left")
    if breakers:
        for d in BREAKERS:
            ax.axvline(pd.Timestamp(d), color="purple", ls=":", lw=1, alpha=0.7)


def fmt_date(ax):
    ax.xaxis.set_major_locator(mdates.YearLocator(5))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def annotate_current(ax, s, fmt="{:.2f}", pct=None):
    v = s.dropna()
    if len(v) == 0:
        return
    txt = f"now: {fmt.format(v.iloc[-1])}  ({v.index[-1].date()})"
    if pct is not None:
        p = pct.dropna()
        if len(p):
            txt += f"  |  hist pct: {p.iloc[-1] * 100:.0f}%"
    ax.text(
        0.99,
        0.95,
        txt,
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="0.7", alpha=0.9),
    )


def save(fig, path):
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
