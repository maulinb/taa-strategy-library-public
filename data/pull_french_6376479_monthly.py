#!/usr/bin/env python3
"""Build the 18 monthly value-weighted French portfolio datasets in SSRN 6376479."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from data.pull_french_softmax_monthly import atomic_parquet, fetch, parse_archive

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
HERE = Path(__file__).resolve().parent

# Dataset order is the exact order of Table 1 in Zakamulin (2026), SSRN 6376479.
# Archive first months are the French library's actual monthly data starts;
# all panels are later aligned to the paper's common July 1963 start.
DATASETS = {
    "size_beme": ("french_6376479_size_beme_25_vw_monthly.parquet", "25_Portfolios_5x5_CSV.zip", 25, "192607"),
    "size_accruals": ("french_6376479_size_accruals_25_vw_monthly.parquet", "25_Portfolios_ME_AC_5x5_CSV.zip", 25, "196307"),
    "size_beta": ("french_6376479_size_beta_25_vw_monthly.parquet", "25_Portfolios_ME_BETA_5x5_CSV.zip", 25, "196307"),
    "size_investment": ("french_6376479_size_investment_25_vw_monthly.parquet", "25_Portfolios_ME_INV_5x5_CSV.zip", 25, "196307"),
    "size_net_share_issues": ("french_6376479_size_ni_25_vw_monthly.parquet", "25_Portfolios_ME_NI_5x5_CSV.zip", 25, "196307"),
    "size_op": ("french_6376479_size_op_25_vw_monthly.parquet", "25_Portfolios_ME_OP_5x5_CSV.zip", 25, "196307"),
    "size_short_reversal": ("french_6376479_size_strev_25_vw_monthly.parquet", "25_Portfolios_ME_Prior_1_0_CSV.zip", 25, "192602"),
    "size_momentum": ("french_6376479_size_mom_25_vw_monthly.parquet", "25_Portfolios_ME_Prior_12_2_CSV.zip", 25, "192701"),
    "size_long_reversal": ("french_6376479_size_ltrev_25_vw_monthly.parquet", "25_Portfolios_ME_Prior_60_13_CSV.zip", 25, "193101"),
    "size_residual_variance": ("french_6376479_size_resvar_25_vw_monthly.parquet", "25_Portfolios_ME_RESVAR_5x5_CSV.zip", 25, "196307"),
    "size_variance": ("french_6376479_size_var_25_vw_monthly.parquet", "25_Portfolios_ME_VAR_5x5_CSV.zip", 25, "196307"),
    "op_investment": ("french_6376479_op_inv_25_vw_monthly.parquet", "25_Portfolios_OP_INV_5x5_CSV.zip", 25, "196307"),
    "beme_op": ("french_6376479_beme_op_25_vw_monthly.parquet", "25_Portfolios_BEME_OP_5x5_CSV.zip", 25, "196307"),
    "beme_investment": ("french_6376479_beme_inv_25_vw_monthly.parquet", "25_Portfolios_BEME_INV_5x5_CSV.zip", 25, "196307"),
    "industry": ("french_6376479_industry_30_vw_monthly.parquet", "30_Industry_Portfolios_CSV.zip", 30, "192607"),
    "size_beme_investment": ("french_6376479_size_beme_inv_32_vw_monthly.parquet", "32_Portfolios_ME_BEME_INV_2x4x4_CSV.zip", 32, "196307"),
    "size_beme_op": ("french_6376479_size_beme_op_32_vw_monthly.parquet", "32_Portfolios_ME_BEME_OP_2x4x4_CSV.zip", 32, "196307"),
    "size_op_investment": ("french_6376479_size_op_inv_32_vw_monthly.parquet", "32_Portfolios_ME_OP_INV_2x4x4_CSV.zip", 32, "196307"),
}


def main() -> None:
    created = reused = 0
    for key, (filename, archive_name, n_portfolios, first_month) in DATASETS.items():
        path = HERE / filename
        if path.exists() and path.stat().st_size:
            try:
                cached = pd.read_parquet(path)
                if cached.shape[1] == n_portfolios and len(cached):
                    print(
                        f"REUSE {key}: {cached.shape} "
                        f"{cached.index.min().date()}..{cached.index.max().date()}"
                    )
                    reused += 1
                    continue
            except Exception as exc:
                print(f"REFRESH {key}: unreadable cache: {exc}")
        print(f"FETCH {key}: {archive_name}", flush=True)
        panel = parse_archive(
            fetch(BASE + archive_name),
            n_portfolios=n_portfolios,
            expected_start=first_month,
            name=key,
        )
        atomic_parquet(panel, path)
        print(
            f"WRITE {key}: {panel.shape} "
            f"{panel.index.min().date()}..{panel.index.max().date()}",
            flush=True,
        )
        created += 1
    print(f"READY: reused={reused}, downloaded={created}, total={len(DATASETS)}")


if __name__ == "__main__":
    main()
