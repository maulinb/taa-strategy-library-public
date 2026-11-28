#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a public-data size-decile robustness proxy for Han, Yang & Zhou (2013).

The paper's primary portfolios are equal-weighted NYSE/Amex volatility deciles
and require CRSP data. This builder does NOT fabricate those portfolios. It
reconstructs the paper's separate robustness experiment using Ken French's
daily value-weighted size deciles, which the paper itself uses as an approximate
volatility proxy. The cumulative total-return index is also only a proxy for
the paper's portfolio price signal because the French daily file does not
supply a separate ex-dividend price index.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
OUTPUT = ROOT / "research" / "sandbox" / "data" / "ssrn_1656460_size_proxy.csv"
SAMPLE_START = pd.Timestamp("1963-07-01")
SAMPLE_END = pd.Timestamp("2009-12-31")

# The French file sorts size from smallest (Lo 10) to largest (Hi 10).
# Han, Yang & Zhou's size-robustness table ranks largest first, smallest last.
PAPER_SIZE_RANK_TO_FRENCH_COLUMN = {
    1: "Hi 10",
    2: "Dec 9",
    3: "Dec 8",
    4: "Dec 7",
    5: "Dec 6",
    6: "Dec 5",
    7: "Dec 4",
    8: "Dec 3",
    9: "Dec 2",
    10: "Lo 10",
}


def build_size_decile_proxy(
    size_returns_percent: pd.DataFrame,
    ff5_daily: pd.DataFrame,
    momentum_daily: pd.DataFrame,
    sample_start: pd.Timestamp = SAMPLE_START,
    sample_end: pd.Timestamp = SAMPLE_END,
) -> pd.DataFrame:
    """Build ten total-return index proxies and aligned daily factor returns."""
    size = size_returns_percent.copy().sort_index()
    ff5 = ff5_daily.copy().sort_index()
    mom = momentum_daily.copy().sort_index()
    for frame in (size, ff5, mom):
        frame.index = pd.to_datetime(frame.index)
        if frame.index.has_duplicates:
            raise ValueError("Input daily data contain duplicate dates.")
    missing_size = [
        column for column in PAPER_SIZE_RANK_TO_FRENCH_COLUMN.values()
        if column not in size.columns
    ]
    required_factors = ["Mkt-RF", "SMB", "HML", "RF"]
    missing_factors = [column for column in required_factors if column not in ff5.columns]
    if missing_size or missing_factors or "Mom" not in mom.columns:
        raise ValueError(
            f"Missing size columns={missing_size}, FF5 columns={missing_factors}, "
            f"Mom present={'Mom' in mom.columns}"
        )

    size = size.loc[:, list(PAPER_SIZE_RANK_TO_FRENCH_COLUMN.values())]
    # Ken French size portfolio files are in percentage units; FF factors are
    # already decimal returns. Sentinels are converted to missing explicitly.
    size = size.replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    ff5 = ff5.loc[:, required_factors].replace([-99.99, -999.0, -99.9], np.nan)
    mom = mom.loc[:, ["Mom"]].replace([-99.99, -999.0, -99.9], np.nan)

    expected_dates = ff5.index[
        (ff5.index >= sample_start) & (ff5.index <= sample_end)
    ]
    missing_size_dates = expected_dates.difference(size.index)
    missing_momentum_dates = expected_dates.difference(mom.index)
    if len(missing_size_dates) or len(missing_momentum_dates):
        raise ValueError(
            "French daily source calendars do not align: "
            f"missing size dates={missing_size_dates[:5].tolist()}, "
            f"missing momentum dates={missing_momentum_dates[:5].tolist()}"
        )
    common = expected_dates
    if common.empty:
        raise ValueError("No overlap between French size, FF5, and momentum daily panels.")
    returns = size.reindex(common)
    factors = pd.concat(
        [ff5.reindex(common), mom.reindex(common)],
        axis=1,
    )
    aligned = pd.concat([returns, factors], axis=1)
    if aligned.empty:
        raise ValueError("Aligned French size/factor panel is empty.")
    missing_counts = aligned.isna().sum()
    if missing_counts.any():
        missing = missing_counts.loc[missing_counts.gt(0)].to_dict()
        raise ValueError(
            "French size/factor proxy contains missing daily observations; "
            f"refusing to silently skip dates: {missing}"
        )
    if aligned.index[0] > sample_start:
        raise ValueError(
            f"French size proxy starts {aligned.index[0].date()}, after required "
            f"sample start {sample_start.date()}."
        )
    if aligned.index[-1] < sample_end:
        raise ValueError(
            f"French size proxy ends {aligned.index[-1].date()}, before required "
            f"sample end {sample_end.date()}."
        )

    result = pd.DataFrame(index=aligned.index)
    for rank, french_column in PAPER_SIZE_RANK_TO_FRENCH_COLUMN.items():
        daily_total_return = aligned[french_column]
        if daily_total_return.le(-1.0).any():
            raise ValueError(f"{french_column} contains a return <= -100%.")
        result[f"DECILE_{rank}"] = 100.0 * (1.0 + daily_total_return).cumprod()
    result["RF"] = 100.0 * (1.0 + aligned["RF"]).cumprod()
    for column in ["Mkt-RF", "SMB", "HML", "Mom"]:
        result[column] = aligned[column]
    result.index.name = "Date"
    return result


def load_french_caches() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Ensure and load the existing Ken French daily caches; no duplicate fetch code."""
    from data.ensure_cache import ensure_cache

    size_path = ensure_cache("french_tsmom_size_vw_daily.parquet")
    ff5_path = ensure_cache("french_ff5_daily.parquet")
    mom_path = ensure_cache("french_mom_daily.parquet")
    return (
        pd.read_parquet(size_path),
        pd.read_parquet(ff5_path),
        pd.read_parquet(mom_path),
    )


def main() -> None:
    size, ff5, mom = load_french_caches()
    panel = build_size_decile_proxy(size, ff5, mom)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_csv(OUTPUT, index_label="Date", float_format="%.12g")
    print(
        f"Wrote {OUTPUT}: {panel.shape}, "
        f"{panel.index[0].date()} -> {panel.index[-1].date()}"
    )
    print(
        "IMPORTANT: this is the paper's value-weighted size-decile robustness proxy, "
        "not its primary equal-weighted NYSE/Amex volatility-decile sample. "
        "The signal index is reconstructed from total returns."
    )


if __name__ == "__main__":
    main()
