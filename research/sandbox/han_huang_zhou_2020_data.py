"""Fail-closed CRSP/Compustat/CCM adapter for Han, Huang & Zhou (SSRN 2624650).

This module does not download data or choose undocumented vendor conventions.
It accepts a locally supplied, checksummed author/WRDS export and requires the
source vintage, sample bounds, price adjustment, availability-date, CCM-link,
and delisting policies to be explicit in manifest.json.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from research.sandbox.han_huang_zhou_2020_anomalies_enhanced import (
    build_formation_price_panels,
    build_monthly_total_return_panel,
)

PAPER_ID = "SSRN 2624650"
PAPER_SAMPLE_START = pd.Timestamp("1963-07-01")
PAPER_SAMPLE_END = pd.Timestamp("2016-12-31")
ANNUAL_FUNDAMENTAL_COLUMNS = (
    "seq",
    "ceq",
    "at",
    "lt",
    "revt",
    "cogs",
    "xsga",
    "xint",
    "capx",
    "csho",
    "ajex",
    "act",
    "che",
    "lct",
    "dlc",
    "dltt",
    "mib",
    "pstk",
    "pstkl",
    "pstkrv",
    "itcb",
    "txdb",
)


def _required_text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"manifest requires non-empty {label}")
    return value.strip()


def _validate_manifest(manifest: object) -> dict:
    if not isinstance(manifest, dict):
        raise ValueError("manifest.json must contain a JSON object")
    if manifest.get("paper_id") != PAPER_ID:
        raise ValueError(f"manifest paper_id must be {PAPER_ID}")
    _required_text(manifest.get("source"), "source")
    _required_text(manifest.get("source_vintage"), "source_vintage")
    try:
        pd.Timestamp(_required_text(manifest.get("extracted_at"), "extracted_at"))
    except (TypeError, ValueError) as exc:
        raise ValueError("manifest extracted_at must be a valid timestamp") from exc
    if manifest.get("sample_start") != PAPER_SAMPLE_START.strftime("%Y-%m-%d"):
        raise ValueError("manifest sample_start must be 1963-07-01")
    if manifest.get("sample_end") != PAPER_SAMPLE_END.strftime("%Y-%m-%d"):
        raise ValueError("manifest sample_end must be 2016-12-31")

    sections = ("daily_prices", "monthly_crsp", "annual_fundamentals", "ccm_links", "delistings")
    for section_name in sections:
        section = manifest.get(section_name)
        if not isinstance(section, dict):
            raise ValueError(f"manifest requires {section_name} object")
        _required_text(section.get("file"), f"{section_name}.file")
        digest = _required_text(section.get("sha256"), f"{section_name}.sha256").lower()
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ValueError(f"{section_name}.sha256 must be a 64-character SHA-256 digest")

    daily = manifest["daily_prices"]
    if daily.get("price_field") != "split_adjusted_close":
        raise ValueError("daily_prices.price_field must identify split_adjusted_close")
    _required_text(daily.get("price_adjustment_note"), "daily_prices.price_adjustment_note")
    _required_text(
        manifest["annual_fundamentals"].get("availability_date_field"),
        "annual_fundamentals.availability_date_field",
    )
    if manifest["annual_fundamentals"].get("gross_profit_formula") != "revt - cogs":
        raise ValueError("annual_fundamentals.gross_profit_formula must be explicitly set to revt - cogs")

    links = manifest["ccm_links"]
    _required_text(links.get("link_date_field"), "ccm_links.link_date_field")
    for key in ("linkdt_inclusive", "linkenddt_inclusive"):
        if not isinstance(links.get(key), bool):
            raise ValueError(f"ccm_links.{key} must be an explicit boolean")
    for key in ("open_start_policy", "open_end_policy"):
        if links.get(key) not in {"unbounded", "exclude"}:
            raise ValueError(f"ccm_links.{key} must be unbounded or exclude")
    for key in ("accepted_linktypes", "accepted_linkprim"):
        values = links.get(key)
        if not isinstance(values, list) or not values:
            raise ValueError(f"ccm_links.{key} must be a non-empty explicit list")

    delistings = manifest["delistings"]
    _required_text(delistings.get("delist_date_field"), "delistings.delist_date_field")
    _required_text(delistings.get("delist_code_field"), "delistings.delist_code_field")
    if delistings.get("delisting_return_policy") != "compound_ret_dlret_when_both; otherwise_use_available_component":
        raise ValueError("delistings.delisting_return_policy must explicitly state the RET/DLRET combination rule")
    if delistings.get("cash_policy") != "delisting_month_total_return_then_cash_from_next_month":
        raise ValueError("delistings.cash_policy must explicitly state the delisting-to-cash convention")
    _required_text(delistings.get("cash_policy_status"), "delistings.cash_policy_status")
    return manifest


def _read_verified_csv(root: Path, section_name: str, section: dict, required: set[str]) -> pd.DataFrame:
    relative = Path(_required_text(section.get("file"), f"{section_name}.file"))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"{section_name}.file must be a relative path inside the bundle")
    path = (root / relative).resolve()
    if root not in path.parents or not path.is_file():
        raise ValueError(f"{section_name}.file does not resolve to a file inside the bundle")
    actual_digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual_digest != str(section["sha256"]).lower():
        raise ValueError(f"{section_name}.sha256 does not match {relative.as_posix()}")
    frame = pd.read_csv(
        path,
        dtype={"permno": "string", "lpermno": "string", "gvkey": "string"},
    )
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"{section_name} is missing required columns: {missing}")
    return frame


def _parse_dates(frame: pd.DataFrame, column: str, *, allow_missing: bool = False) -> pd.Series:
    if column not in frame:
        raise ValueError(f"required date column {column} is absent")
    raw = frame[column]
    parsed = pd.to_datetime(raw, errors="coerce")
    invalid = raw.notna() & parsed.isna()
    if invalid.any() or (not allow_missing and parsed.isna().any()):
        raise ValueError(f"{column} contains invalid or missing dates")
    return parsed


def link_compustat_to_crsp(
    annual_fundamentals: pd.DataFrame,
    ccm_links: pd.DataFrame,
    link_config: dict,
) -> pd.DataFrame:
    """Apply only the CCM link-date/type/primary rules declared in the manifest.

    Every annual record must resolve to exactly one accepted PERMNO. Unmatched
    and overlapping records fail closed rather than being silently dropped or
    resolved by an undocumented priority rule.
    """
    annual = annual_fundamentals.copy()
    links = ccm_links.copy()
    annual.columns = [str(column).strip().lower() for column in annual.columns]
    links.columns = [str(column).strip().lower() for column in links.columns]
    if "permno" in annual:
        raise ValueError("Compustat input must not arrive pre-linked with a permno column")
    annual_required = {"gvkey", "datadate"}
    link_required = {"gvkey", "lpermno", "linkdt", "linkenddt", "linktype", "linkprim"}
    missing_annual = sorted(annual_required.difference(annual.columns))
    missing_links = sorted(link_required.difference(links.columns))
    if missing_annual:
        raise ValueError(f"Compustat annual input missing columns: {missing_annual}")
    if missing_links:
        raise ValueError(f"CCM link input missing columns: {missing_links}")

    link_date_field = _required_text(link_config.get("link_date_field"), "ccm_links.link_date_field")
    if link_date_field not in annual:
        raise ValueError(f"CCM link date field {link_date_field} is absent from Compustat input")
    annual["gvkey"] = annual["gvkey"].astype("string").str.strip()
    links["gvkey"] = links["gvkey"].astype("string").str.strip()
    links["lpermno"] = links["lpermno"].astype("string").str.strip()
    if annual["gvkey"].isna().any() or links[["gvkey", "lpermno"]].isna().any().any():
        raise ValueError("Compustat GVKEY and CCM GVKEY/Lpermno identifiers cannot be missing")

    annual[link_date_field] = _parse_dates(annual, link_date_field)
    for column in ("linkdt", "linkenddt"):
        raw = links[column]
        parsed = pd.to_datetime(raw, errors="coerce")
        if (raw.notna() & parsed.isna()).any():
            raise ValueError(f"CCM {column} contains invalid dates")
        links[column] = parsed

    accepted_types = {str(value).strip() for value in link_config["accepted_linktypes"]}
    accepted_primaries = {str(value).strip() for value in link_config["accepted_linkprim"]}
    links["linktype"] = links["linktype"].astype("string").str.strip()
    links["linkprim"] = links["linkprim"].astype("string").str.strip()
    links = links.loc[links["linktype"].isin(accepted_types) & links["linkprim"].isin(accepted_primaries)].copy()
    if links.empty:
        raise ValueError("CCM link filters leave no accepted link rows")

    annual = annual.reset_index(drop=True).copy()
    annual["_row_id"] = range(len(annual))
    candidates = annual.merge(links, on="gvkey", how="left", suffixes=("", "_ccm"))
    link_date = candidates[link_date_field]
    start_present = candidates["linkdt"].notna()
    end_present = candidates["linkenddt"].notna()
    if link_config["open_start_policy"] == "unbounded":
        start_ok = ~start_present
    else:
        start_ok = pd.Series(False, index=candidates.index)
    if link_config["linkdt_inclusive"]:
        start_ok = start_ok | (start_present & (link_date >= candidates["linkdt"]))
    else:
        start_ok = start_ok | (start_present & (link_date > candidates["linkdt"]))
    if link_config["open_end_policy"] == "unbounded":
        end_ok = ~end_present
    else:
        end_ok = pd.Series(False, index=candidates.index)
    if link_config["linkenddt_inclusive"]:
        end_ok = end_ok | (end_present & (link_date <= candidates["linkenddt"]))
    else:
        end_ok = end_ok | (end_present & (link_date < candidates["linkenddt"]))

    valid = candidates.loc[start_ok & end_ok].copy()
    counts = valid.groupby("_row_id").size().reindex(range(len(annual)), fill_value=0)
    if (counts == 0).any():
        raise ValueError(f"CCM link history leaves {int((counts == 0).sum())} annual rows unmatched")
    if (counts > 1).any():
        raise ValueError(f"CCM link history has overlapping accepted links for {int((counts > 1).sum())} annual rows")
    linked = valid.sort_values("_row_id").drop(columns="_row_id")
    linked = linked.rename(columns={"lpermno": "permno"})
    linked["permno"] = linked["permno"].astype("string").str.strip()
    if linked["permno"].isna().any() or linked["permno"].eq("").any():
        raise ValueError("CCM link history produced an unmatched or blank PERMNO")
    return linked.reset_index(drop=True)


def paper_sample_months() -> pd.DatetimeIndex:
    """Return the exact July 1963–December 2016 monthly holding-period index."""
    return pd.date_range(
        PAPER_SAMPLE_START.to_period("M").to_timestamp("M"),
        PAPER_SAMPLE_END,
        freq="ME",
    )


def load_hhz_wrds_bundle(bundle_dir: str | Path) -> dict:
    """Load and validate a checksummed author/WRDS export; never download or impute."""
    root = Path(bundle_dir).expanduser().resolve()
    manifest_path = root / "manifest.json"
    if not root.is_dir() or not manifest_path.is_file():
        raise ValueError("bundle directory must contain manifest.json")
    try:
        manifest = _validate_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
    except json.JSONDecodeError as exc:
        raise ValueError("manifest.json is not valid JSON") from exc

    daily = _read_verified_csv(
        root,
        "daily_prices",
        manifest["daily_prices"],
        {"permno", "date", "split_adjusted_close"},
    )
    monthly = _read_verified_csv(
        root,
        "monthly_crsp",
        manifest["monthly_crsp"],
        {"permno", "date", "ret", "dlret", "prc", "shrout"},
    )
    availability_field = str(manifest["annual_fundamentals"]["availability_date_field"]).lower()
    annual_required = {"gvkey", "datadate", availability_field, *ANNUAL_FUNDAMENTAL_COLUMNS}
    annual = _read_verified_csv(
        root,
        "annual_fundamentals",
        manifest["annual_fundamentals"],
        annual_required,
    )
    links = _read_verified_csv(
        root,
        "ccm_links",
        manifest["ccm_links"],
        {"gvkey", "lpermno", "linkdt", "linkenddt", "linktype", "linkprim"},
    )
    delist_config = manifest["delistings"]
    delist_date_field = str(delist_config["delist_date_field"]).lower()
    delist_code_field = str(delist_config["delist_code_field"]).lower()
    delistings = _read_verified_csv(
        root,
        "delistings",
        delist_config,
        {"permno", delist_date_field, delist_code_field},
    )

    sample_months = paper_sample_months()
    daily["permno"] = daily["permno"].astype("string").str.strip()
    daily["date"] = _parse_dates(daily, "date")
    daily = daily.loc[daily["date"] <= PAPER_SAMPLE_END].copy()
    daily["split_adjusted_close"] = pd.to_numeric(daily["split_adjusted_close"], errors="coerce")
    if daily["permno"].isna().any() or daily["split_adjusted_close"].isna().any():
        raise ValueError("daily CRSP prices contain missing identifiers or prices")
    if (daily["split_adjusted_close"] <= 0).any():
        raise ValueError("split-adjusted daily closing prices must be positive")
    if daily.duplicated(["permno", "date"]).any():
        raise ValueError("daily CRSP input has duplicate PERMNO/date rows")
    daily_prices = daily.pivot(
        index="date",
        columns="permno",
        values="split_adjusted_close",
    ).sort_index()
    daily_prices.index.name = "Date"
    initial_signal_history = daily_prices.index[daily_prices.index <= sample_months[0]]
    if len(initial_signal_history) < 200:
        raise ValueError("daily CRSP panel needs at least 200 trading dates by the first sample month-end")
    if daily_prices.index.max().to_period("M") < PAPER_SAMPLE_END.to_period("M"):
        raise ValueError("daily CRSP panel does not reach December 2016")

    monthly["permno"] = monthly["permno"].astype("string").str.strip()
    monthly["date"] = _parse_dates(monthly, "date")
    monthly = monthly.loc[
        monthly["date"].dt.to_period("M") <= PAPER_SAMPLE_END.to_period("M")
    ].copy()
    for column in ("ret", "dlret", "prc", "shrout"):
        monthly[column] = pd.to_numeric(monthly[column], errors="coerce")
    monthly_returns = build_monthly_total_return_panel(monthly)
    pre_sample_months = monthly_returns.index[monthly_returns.index < sample_months[0]]
    if len(pre_sample_months) < 60:
        raise ValueError("monthly CRSP panel needs at least 60 pre-sample months for rolling CAPM alpha")
    warmup_start = pre_sample_months[-60]
    required_months = pd.date_range(warmup_start, sample_months[-1], freq="ME")
    observed_months = monthly_returns.index[
        (monthly_returns.index >= warmup_start) & (monthly_returns.index <= sample_months[-1])
    ]
    if not observed_months.equals(required_months):
        raise ValueError("monthly CRSP panel has missing calendar months in warm-up or paper sample")
    if not sample_months.isin(monthly_returns.index).all():
        raise ValueError("monthly CRSP panel does not cover the exact July 1963–December 2016 sample")

    annual["datadate"] = _parse_dates(annual, "datadate")
    annual[availability_field] = _parse_dates(annual, availability_field)
    annual["revt"] = pd.to_numeric(annual["revt"], errors="coerce")
    annual["cogs"] = pd.to_numeric(annual["cogs"], errors="coerce")
    annual["gp"] = annual["revt"] - annual["cogs"]
    annual = annual.loc[annual["datadate"].dt.year.between(1961, 2015)].copy()
    if annual.empty:
        raise ValueError("Compustat annual input has no 1961–2015 fiscal-year records")
    annual["available_date"] = annual[availability_field]
    linked_annual = link_compustat_to_crsp(annual, links, manifest["ccm_links"])
    december_market_equity, june_prices = build_formation_price_panels(monthly)

    delistings["permno"] = delistings["permno"].astype("string").str.strip()
    delistings["delisting_date"] = _parse_dates(delistings, delist_date_field)
    if delistings["permno"].isna().any() or delistings[delist_code_field].isna().any():
        raise ValueError("delisting status requires PERMNO and a non-missing delisting code")
    delistings = delistings.loc[delistings["delisting_date"] <= PAPER_SAMPLE_END].copy()
    delistings["delisting_month"] = delistings["delisting_date"].dt.to_period("M").dt.to_timestamp("M")
    if delistings.duplicated(["permno", "delisting_month"]).any():
        raise ValueError("delisting status has duplicate PERMNO/month events")

    for row in delistings.itertuples(index=False):
        permno = str(row.permno)
        event_date = pd.Timestamp(row.delisting_date)
        event_month = pd.Timestamp(row.delisting_month)
        if event_month not in monthly_returns.index or permno not in monthly_returns.columns:
            raise ValueError(f"delisting event for PERMNO {permno} lacks a monthly CRSP row")
        if not pd.notna(monthly_returns.at[event_month, permno]):
            raise ValueError(f"delisting event for PERMNO {permno} lacks a valid RET/DLRET total return")
        if ((daily["permno"] == permno) & (daily["date"] > event_date)).any():
            raise ValueError(f"daily CRSP prices continue after PERMNO {permno} delisting")
        monthly_after = monthly.loc[
            (monthly["permno"] == permno) & (monthly["date"].dt.to_period("M") > event_month.to_period("M"))
        ]
        if not monthly_after.empty:
            raise ValueError(f"monthly CRSP returns continue after PERMNO {permno} delisting")

    delisting_events = (
        delistings[["permno", "delisting_month", delist_code_field]]
        .rename(columns={delist_code_field: "dlstcd"})
        .reset_index(drop=True)
    )
    return {
        "daily_prices": daily_prices,
        "monthly_crsp": monthly,
        "monthly_returns": monthly_returns,
        "sample_monthly_returns": monthly_returns.reindex(sample_months),
        "december_market_equity": december_market_equity,
        "june_prices": june_prices,
        "annual_fundamentals": linked_annual,
        "delisting_events": delisting_events,
        "sample_months": sample_months,
        "manifest": manifest,
    }
