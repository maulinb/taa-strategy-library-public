import numpy as np
import pandas as pd

from research.sandbox.prepare_zhou_ssrn1656460_size_proxy import (
    PAPER_SIZE_RANK_TO_FRENCH_COLUMN,
    build_size_decile_proxy,
)


def test_french_size_proxy_maps_largest_to_rank_one_and_smallest_to_rank_ten():
    idx = pd.bdate_range("1963-07-01", "2009-12-31")
    french_columns = list(PAPER_SIZE_RANK_TO_FRENCH_COLUMN.values())
    size = pd.DataFrame(
        {column: np.full(len(idx), (len(french_columns) - i) / 1000.0) for i, column in enumerate(french_columns)},
        index=idx,
    )
    ff5 = pd.DataFrame(
        {
            "Mkt-RF": 0.0001,
            "SMB": 0.0002,
            "HML": -0.0001,
            "RF": 0.00001,
        },
        index=idx,
    )
    mom = pd.DataFrame({"Mom": 0.0003}, index=idx)

    panel = build_size_decile_proxy(size, ff5, mom)
    assert panel.index[0] == pd.Timestamp("1963-07-01")
    assert panel.index[-1] == pd.Timestamp("2009-12-31")
    # PAPER rank 1 maps to French Hi 10, the last value in the input order.
    assert panel["DECILE_1"].iloc[1] > panel["DECILE_10"].iloc[1]
    assert np.isclose(panel["RF"].iloc[1], 100.0 * (1.00001 ** 2))
    assert np.isclose(panel["Mkt-RF"].iloc[-1], 0.0001)
    assert np.isclose(panel["Mom"].iloc[-1], 0.0003)


def test_size_proxy_rejects_missing_required_decile_column():
    idx = pd.bdate_range("1963-07-01", "2009-12-31")
    size = pd.DataFrame({"Lo 10": 0.1}, index=idx)
    ff5 = pd.DataFrame(
        {"Mkt-RF": 0.0, "SMB": 0.0, "HML": 0.0, "RF": 0.0}, index=idx
    )
    mom = pd.DataFrame({"Mom": 0.0}, index=idx)
    try:
        build_size_decile_proxy(size, ff5, mom)
    except ValueError as exc:
        assert "Missing size columns" in str(exc)
    else:
        raise AssertionError("Expected missing size-decile columns to fail loudly.")
