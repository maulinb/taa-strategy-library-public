"""Tests for the current expanded French size/net-issues archive."""

import io
import zipfile

import numpy as np

from data.pull_french_softmax_monthly import parse_archive


def test_expanded_size_net_issues_selects_the_five_published_ni_quintiles():
    size_groups = ["SMALL", "ME2", "ME3", "ME4", "BIG"]
    ni_groups = ["NegNI", "ZeroNI", "LoNI", "NI2", "NI3", "NI4", "HiNI"]
    header = []
    for size in size_groups:
        for ni_group in ni_groups:
            prefix = size
            if size == "SMALL" and ni_group in {"NI2", "NI3", "NI4"}:
                prefix = "ME1"
            header.append(f"{prefix} {ni_group}")

    values = list(range(1, 36))
    csv_text = (
        "Average Value Weighted Returns -- Monthly\n,"
        + ",".join(header)
        + "\n196307,"
        + ",".join(map(str, values))
        + "\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("sample.csv", csv_text)

    result = parse_archive(
        buffer.getvalue(),
        n_portfolios=25,
        expected_start="196307",
        name="size_net_share_issues",
    )

    expected = []
    for start in (1, 8, 15, 22, 29):
        expected.extend(float(value) / 100.0 for value in range(start + 2, start + 7))
    assert result.shape == (1, 25)
    assert [column.split()[-1] for column in result.columns] == [
        ni_group
        for _ in size_groups
        for ni_group in ["LoNI", "NI2", "NI3", "NI4", "HiNI"]
    ]
    np.testing.assert_allclose(result.iloc[0].to_numpy(), expected)
