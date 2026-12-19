"""
Deterministic Pint + Pandera auditing pipeline for INTX-IQ
(Iraq NeuroToxicity Exposure Registry — Dhi Qar Governorate, Iraq).

Enforces dhiqar-standards v2.0:
  - HITL Hard Stop gate (human_verified == True, source_page, source_table)
  - Solid/tissue matrix mandatory weight_basis (dry vs wet)
  - Helsel left-censored <LOD preservation (no 0 or LOD/2 substitution)
  - Range (min_val <= raw_value <= max_val) and non-negative invariants
  - Matrix-aware Pint unit normalization & cross-matrix DimensionalityError guard
  - 1000x blood/serum Pb typo trap (> 150 ug/dL)
  - Authoritative WHO 2021/2022, US EPA 2024, US CDC 2021 exceedance ratios
  - Strict ban on Lead (Pb) Hazard Quotient (EFSA BMDL01 + Lanphear/Crump policy)

Outputs clean_data.csv and needs_review.csv ONLY when main() is executed.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pandera.pandas as pa
import pint

ureg = pint.UnitRegistry()

# ---------------------------------------------------------------------------
# Canonical Schema & Domain Constants
# ---------------------------------------------------------------------------

RAW_COLUMNS: list[str] = [
    "study_id",
    "year",
    "sampling_year",
    "is_baseline",
    "location",
    "matrix",
    "matrix_subtype",
    "weight_basis",
    "pollutant",
    "metric_type",
    "raw_value",
    "raw_unit",
    "is_censored",
    "lod_value",
    "min_val",
    "max_val",
    "raw_sd",
    "sample_size_n",
    "source_page",
    "source_table",
    "human_verified",
    "doi_or_url",
    "notes",
]

SOLID_MATRICES: frozenset[str] = frozenset(
    {"soil", "sediment", "dust", "street_dust", "tissue", "fish_muscle", "plant"}
)
FLUID_BIO_MATRICES: frozenset[str] = frozenset({"blood", "serum", "urine"})
BLOOD_MATRICES: frozenset[str] = frozenset({"blood", "serum"})
WATER_MATRICES: frozenset[str] = frozenset({"water"})
AIR_MATRICES: frozenset[str] = frozenset({"air"})

MATRIX_TARGET_UNITS: dict[str, str] = {
    "water": "ug/L",
    "soil": "ug/g",
    "sediment": "ug/g",
    "dust": "ug/g",
    "street_dust": "ug/g",
    "tissue": "ug/g",
    "fish_muscle": "ug/g",
    "plant": "ug/g",
    "blood": "ug/dL",
    "serum": "ug/dL",
    "urine": "ug/dL",
    "air": "ug/m3",
}

ALLOWED_WEIGHT_BASIS: frozenset[str] = frozenset(
    {"dry", "wet", "not_reported", "not_applicable"}
)

PB_RISK_POLICY_NOTE = "NO_HQ_FOR_PB_USE_EFSA_BMDL01_AND_LANPHEAR"

# Authoritative US EPA IRIS (2024-2025) & toxicological policy notes
POLLUTANT_RISK_NOTES: dict[str, str] = {
    "Pb": PB_RISK_POLICY_NOTE,
    "iAs": "US_EPA_IRIS_2025_RfD_6e-5_CSF_32",
    "As": "US_EPA_IRIS_2025_iAs_RfD_6e-5_CSF_32_VERIFY_SPECIATION",
    "Cr(VI)": "US_EPA_IRIS_2024_RfD_9e-4_CSF_0.27",
    "BaP": "US_EPA_IRIS_RfD_3e-4_CSF_1",
    "Mn": "US_EPA_IRIS_NON_DIETARY_RfD_0.024_WHO_2022_WATER_80_UG_L",
    "Cd": "US_EPA_IRIS_WATER_RfD_5e-4_WHO_2022_WATER_3_UG_L",
    "Ni": "US_EPA_IRIS_RfD_0.02_WHO_2022_WATER_70_UG_L",
    "PM2.5": "WHO_AQG_2021_ANNUAL_5_UG_M3",
}

# Authoritative reference benchmarks in canonical matrix standard units
# Key: (matrix_group, canonical_pollutant) -> (ref_standard, ref_limit)
REFERENCE_BENCHMARKS: dict[tuple[str, str], tuple[str, float]] = {
    # Water (ug/L) — WHO GDWQ 4th ed. incl. 1st & 2nd addenda (2022)
    ("water", "Pb"): ("WHO_GDWQ_2022", 10.0),
    ("water", "Cd"): ("WHO_GDWQ_2022", 3.0),
    ("water", "As"): ("WHO_GDWQ_2022", 10.0),
    ("water", "iAs"): ("WHO_GDWQ_2022", 10.0),
    ("water", "Hg"): ("WHO_GDWQ_2022", 6.0),
    ("water", "Cr"): ("WHO_GDWQ_2022", 50.0),
    ("water", "Cr(VI)"): ("WHO_GDWQ_2022", 50.0),
    ("water", "Mn"): ("WHO_GDWQ_2022", 80.0),
    ("water", "Ni"): ("WHO_GDWQ_2022", 70.0),
    ("water", "BaP"): ("WHO_GDWQ_2022", 0.7),
    ("water", "Benzene"): ("WHO_GDWQ_2022", 10.0),
    # Soil / street dust (ug/g) — US EPA Updated Residential Soil Lead Guidance (2024)
    ("soil", "Pb"): ("US_EPA_2024_SOIL_RSL_SINGLE", 200.0),
    # Blood / serum (ug/dL) — US CDC Blood Lead Reference Value (2021)
    ("blood", "Pb"): ("US_CDC_2021_BLRV", 3.5),
    # Air (ug/m3) — WHO Global Air Quality Guidelines (2021)
    ("air", "PM2.5"): ("WHO_AQG_2021_ANNUAL", 5.0),
    ("air", "PM10"): ("WHO_AQG_2021_ANNUAL", 15.0),
    ("air", "NO2"): ("WHO_AQG_2021_ANNUAL", 10.0),
    ("air", "SO2"): ("WHO_AQG_2021_24H", 40.0),
}

# 1,000x blood/serum Pb physiological plausibility trap (ug/dL)
BLOOD_PB_TYPO_THRESHOLD_UG_DL = 150.0


# ---------------------------------------------------------------------------
# Pandera Input & Output Schemas (nullable float & Int64 with coerce=True)
# ---------------------------------------------------------------------------

RAW_SCHEMA = pa.DataFrameSchema(
    columns={
        "study_id": pa.Column(str, coerce=True, nullable=False),
        "year": pa.Column("Int64", coerce=True, nullable=True),
        "sampling_year": pa.Column(str, coerce=True, nullable=True),
        "is_baseline": pa.Column(bool, coerce=True, nullable=False),
        "location": pa.Column(str, coerce=True, nullable=False),
        "matrix": pa.Column(str, coerce=True, nullable=False),
        "matrix_subtype": pa.Column(str, coerce=True, nullable=True),
        "weight_basis": pa.Column(str, coerce=True, nullable=True),
        "pollutant": pa.Column(str, coerce=True, nullable=False),
        "metric_type": pa.Column(str, coerce=True, nullable=True),
        "raw_value": pa.Column(float, coerce=True, nullable=True),
        "raw_unit": pa.Column(str, coerce=True, nullable=True),
        "is_censored": pa.Column(bool, coerce=True, nullable=False),
        "lod_value": pa.Column(float, coerce=True, nullable=True),
        "min_val": pa.Column(float, coerce=True, nullable=True),
        "max_val": pa.Column(float, coerce=True, nullable=True),
        "raw_sd": pa.Column(float, coerce=True, nullable=True),
        "sample_size_n": pa.Column("Int64", coerce=True, nullable=True),
        "source_page": pa.Column(str, coerce=True, nullable=True),
        "source_table": pa.Column(str, coerce=True, nullable=True),
        "human_verified": pa.Column(bool, coerce=True, nullable=False),
        "doi_or_url": pa.Column(str, coerce=True, nullable=True),
        "notes": pa.Column(str, coerce=True, nullable=True),
    },
    coerce=True,
    strict=False,
)

CLEAN_OUTPUT_SCHEMA = pa.DataFrameSchema(
    columns={
        "study_id": pa.Column(str, coerce=True, nullable=False),
        "year": pa.Column("Int64", coerce=True, nullable=True),
        "matrix": pa.Column(str, coerce=True, nullable=False),
        "pollutant": pa.Column(str, coerce=True, nullable=False),
        "raw_value": pa.Column(float, coerce=True, nullable=True),
        "is_censored": pa.Column(bool, coerce=True, nullable=False),
        "lod_value": pa.Column(float, coerce=True, nullable=True),
        "sample_size_n": pa.Column("Int64", coerce=True, nullable=True),
        "human_verified": pa.Column(
            bool, checks=pa.Check.equal_to(True), coerce=True, nullable=False
        ),
        "standard_value": pa.Column(float, coerce=True, nullable=True),
        "standard_lod": pa.Column(float, coerce=True, nullable=True),
        "standard_unit": pa.Column(str, coerce=True, nullable=False),
        "ref_limit": pa.Column(float, coerce=True, nullable=True),
        "exceedance_ratio": pa.Column(float, coerce=True, nullable=True),
        "verification_status": pa.Column(
            str,
            checks=pa.Check.equal_to("Formula-Verified"),
            coerce=True,
            nullable=False,
        ),
    },
    coerce=True,
    strict=False,
)


# ---------------------------------------------------------------------------
# Normalization & Helper Functions
# ---------------------------------------------------------------------------

def _is_missing_text(val: Any) -> bool:
    if val is None or pd.isna(val):
        return True
    text = str(val).strip()
    return text == "" or text.lower() in {"nan", "none", "<na>"}


def canonicalize_pollutant(pollutant: str) -> str:
    """Map common pollutant aliases to canonical keys."""
    p = str(pollutant).strip()
    aliases = {
        "pb": "Pb",
        "lead": "Pb",
        "cd": "Cd",
        "cadmium": "Cd",
        "hg": "Hg",
        "mercury": "Hg",
        "as": "As",
        "arsenic": "As",
        "ias": "iAs",
        "inorganic arsenic": "iAs",
        "mn": "Mn",
        "manganese": "Mn",
        "cr": "Cr",
        "chromium": "Cr",
        "cr(vi)": "Cr(VI)",
        "cr6": "Cr(VI)",
        "hexavalent chromium": "Cr(VI)",
        "ni": "Ni",
        "nickel": "Ni",
        "bap": "BaP",
        "benzo[a]pyrene": "BaP",
        "benzo(a)pyrene": "BaP",
        "benzene": "Benzene",
        "pm2.5": "PM2.5",
        "pm2_5": "PM2.5",
        "pm10": "PM10",
        "no2": "NO2",
        "so2": "SO2",
    }
    return aliases.get(p.lower(), p)


def _matrix_benchmark_group(matrix: str) -> str:
    m = matrix.strip().lower()
    if m in WATER_MATRICES:
        return "water"
    if m in {"soil", "dust", "street_dust"}:
        return "soil"
    if m in BLOOD_MATRICES:
        return "blood"
    if m in AIR_MATRICES:
        return "air"
    return m


def _prepare_pint_unit(raw_unit: str, matrix: str) -> str:
    """
    Prepare a matrix-aware Pint unit string.

    - Maps ppm/ppb per matrix convention (aqueous -> mg/L, ug/L; solid/tissue -> mg/kg, ug/kg).
    - Leaves air ppm/ppb unmapped so Pint raises DimensionalityError against ug/m3
      (gas volumetric ppm requires molecular weight and temperature/pressure).
    - Normalizes Greek mu (μ/µ) and cubic meter exponents (m3/m³) without hiding
      malformed units such as reversed slashes or dropped denominators.
    """
    u = str(raw_unit).strip()
    if not u:
        raise ValueError("Empty raw_unit")

    # Reject reversed slash typos explicitly rather than silently fixing
    if "\\" in u:
        raise ValueError(f"Malformed unit separator in '{raw_unit}'")

    # Standardize micro symbol and cubic meter notation
    u_clean = (
        u.replace("µ", "u")
        .replace("μ", "u")
        .replace("³", "**3")
        .replace("m3", "m**3")
        .replace("M3", "m**3")
        .strip()
    )

    u_lower = u_clean.lower().replace(" ", "")
    m = matrix.strip().lower()

    # Matrix-specific ppm / ppb interpretation
    if u_lower == "ppm":
        if m in WATER_MATRICES or m in FLUID_BIO_MATRICES:
            return "mg / L"
        if m in SOLID_MATRICES:
            return "mg / kg"
        # For air, keep dimensionless ppm -> Pint raises DimensionalityError vs ug/m**3
        return "ppm"
    if u_lower == "ppb":
        if m in WATER_MATRICES or m in FLUID_BIO_MATRICES:
            return "ug / L"
        if m in SOLID_MATRICES:
            return "ug / kg"
        return "ppb"

    # Normalize common lowercase liter/deciliter/milliliter typos (e.g., ug/l, mg/dl)
    parts = [p.strip() for p in u_clean.split("/")]
    if len(parts) == 2:
        num, den = parts
        den_map = {
            "l": "L",
            "dl": "dL",
            "ml": "mL",
            "kg": "kg",
            "g": "g",
            "m**3": "m**3",
        }
        den = den_map.get(den.lower(), den)
        return f"{num} / {den}"

    return u_clean


def normalize_unit(value: float, raw_unit: str, matrix: str) -> tuple[float, str]:
    """
    Convert a numeric value in `raw_unit` to the canonical standard unit for `matrix`
    using Pint. Raises `pint.DimensionalityError` on cross-matrix dimensional mismatches
    (e.g., soil with `ug/L` or water with `ug/g`), or `ValueError` / `pint.UndefinedUnitError`
    on invalid units/matrices.
    """
    m = str(matrix).strip().lower()
    if m not in MATRIX_TARGET_UNITS:
        raise ValueError(f"Unsupported matrix '{matrix}'")

    target_unit_label = MATRIX_TARGET_UNITS[m]
    target_pint = target_unit_label.replace("m3", "m**3")
    src_pint = _prepare_pint_unit(raw_unit, m)

    # pint.Quantity.to(...) natively raises pint.DimensionalityError on incompatible dimensions
    qty = ureg.Quantity(float(value), src_pint)
    converted = qty.to(target_pint)
    return float(converted.magnitude), target_unit_label


def _coerce_bool_series(series: pd.Series) -> pd.Series:
    """Safely convert string/bool columns (e.g. from CSV) to boolean."""
    def _parse(v: Any) -> bool:
        if isinstance(v, (bool, np.bool_)):
            return bool(v)
        if v is None or pd.isna(v):
            return False
        s = str(v).strip().lower()
        if s in {"true", "1", "yes", "y"}:
            return True
        if s in {"false", "0", "no", "n", ""}:
            return False
        raise ValueError(f"Invalid boolean value: {v!r}")

    return series.map(_parse).astype(bool)


# ---------------------------------------------------------------------------
# Core Auditing Engine
# ---------------------------------------------------------------------------

def audit_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Validate and audit a raw extracted DataFrame against dhiqar-standards v2.0.

    Returns:
        (clean_df, needs_review_df)
    """
    df = raw_df.copy()

    float_cols = {"raw_value", "lod_value", "min_val", "max_val", "raw_sd"}
    int_cols = {"year", "sample_size_n"}
    bool_cols = {"is_baseline", "is_censored", "human_verified"}

    # Ensure all canonical columns exist with dtype-safe null sentinels (pandas 3.x + Pandera)
    for col in RAW_COLUMNS:
        if col not in df.columns:
            if col in bool_cols:
                df[col] = False
            elif col in float_cols:
                df[col] = np.nan
            elif col in int_cols:
                df[col] = pd.Series(pd.NA, index=df.index, dtype="Int64")
            else:
                df[col] = pd.Series([None] * len(df), index=df.index, dtype="object")

    # Handle empty input gracefully while preserving output column schema
    extra_cols = [
        "standard_value",
        "standard_lod",
        "standard_unit",
        "ref_standard",
        "ref_limit",
        "exceedance_ratio",
        "risk_policy_note",
        "verification_status",
        "audit_flags",
    ]
    all_out_cols = list(dict.fromkeys(list(df.columns) + extra_cols))
    if df.empty:
        empty = pd.DataFrame(columns=all_out_cols)
        return empty.copy(), empty.copy()

    # Replace pd.NA with np.nan in nullable float columns so Pandera float64 coercion succeeds
    for fcol in float_cols:
        df[fcol] = df[fcol].map(lambda v: np.nan if pd.isna(v) else v)

    # Pre-coerce booleans safely before Pandera validation
    for bcol in bool_cols:
        df[bcol] = _coerce_bool_series(df[bcol])

    # Validate structural input schema via Pandera (nullable float & Int64 with coerce=True)
    df = RAW_SCHEMA.validate(df)

    clean_records: list[dict[str, Any]] = []
    review_records: list[dict[str, Any]] = []

    for _, row in df.iterrows():
        rec = row.to_dict()
        flags: list[str] = []

        matrix = str(rec["matrix"]).strip().lower()
        pollutant = canonicalize_pollutant(rec["pollutant"])
        rec["matrix"] = matrix
        rec["pollutant"] = pollutant

        # 1. HITL gate & source traceability
        if not bool(rec["human_verified"]):
            flags.append("UNVERIFIED_HITL")
        if _is_missing_text(rec.get("source_page")) or _is_missing_text(
            rec.get("source_table")
        ):
            flags.append("MISSING_SOURCE_TRACEABILITY")

        # 2. Solid / tissue matrix weight_basis check
        wb_raw = rec.get("weight_basis")
        wb = "" if _is_missing_text(wb_raw) else str(wb_raw).strip().lower()
        if matrix in SOLID_MATRICES:
            if wb not in {"dry", "wet"}:
                flags.append("MISSING_WEIGHT_BASIS")
        elif wb and wb not in ALLOWED_WEIGHT_BASIS:
            flags.append("INVALID_WEIGHT_BASIS")

        # 3. Censored <LOD vs uncensored numeric checks
        is_censored = bool(rec["is_censored"])
        raw_val = rec.get("raw_value")
        lod_val = rec.get("lod_value")
        min_val = rec.get("min_val")
        max_val = rec.get("max_val")

        has_raw = raw_val is not None and not pd.isna(raw_val)
        has_lod = lod_val is not None and not pd.isna(lod_val)
        has_min = min_val is not None and not pd.isna(min_val)
        has_max = max_val is not None and not pd.isna(max_val)

        if is_censored:
            if not has_lod or float(lod_val) <= 0.0:
                flags.append("CENSORED_WITHOUT_LOD")
        else:
            if not has_raw:
                flags.append("MISSING_RAW_VALUE")
            else:
                rv = float(raw_val)
                if rv < 0.0:
                    flags.append("NEGATIVE_VALUE")
                if has_min and (float(min_val) < 0.0 or rv < float(min_val)):
                    flags.append("RANGE_INVARIANT_VIOLATION")
                if has_max and (float(max_val) < 0.0 or rv > float(max_val)):
                    flags.append("RANGE_INVARIANT_VIOLATION")
                if has_min and has_max and float(min_val) > float(max_val):
                    flags.append("RANGE_INVARIANT_VIOLATION")

        # 4. Matrix-aware Pint unit normalization & cross-matrix DimensionalityError catch
        std_val: float = np.nan
        std_lod: float = np.nan
        std_unit: Any = MATRIX_TARGET_UNITS.get(matrix, pd.NA)
        raw_unit = rec.get("raw_unit")

        if _is_missing_text(raw_unit):
            flags.append("MISSING_UNIT")
        else:
            try:
                if is_censored:
                    # Preserve standard_value as NaN (Helsel: NO 0 or LOD/2 substitution)
                    std_val = np.nan
                    if has_lod and float(lod_val) > 0.0:
                        std_lod, std_unit = normalize_unit(
                            float(lod_val), str(raw_unit), matrix
                        )
                    else:
                        # Still test unit dimensionality even if LOD is missing
                        _, std_unit = normalize_unit(1.0, str(raw_unit), matrix)
                elif has_raw:
                    std_val, std_unit = normalize_unit(
                        float(raw_val), str(raw_unit), matrix
                    )
            except pint.DimensionalityError as exc:
                flags.append(f"DimensionalityError: {exc}")
            except (pint.UndefinedUnitError, ValueError) as exc:
                flags.append(f"UNIT_PARSE_ERROR: {exc}")

        # 5. 1000x Blood/Serum Pb physiological plausibility trap (> 150 ug/dL)
        if (
            not is_censored
            and not pd.isna(std_val)
            and matrix in BLOOD_MATRICES
            and pollutant == "Pb"
            and float(std_val) > BLOOD_PB_TYPO_THRESHOLD_UG_DL
        ):
            flags.append("SUSPECT_1000X_BLOOD_PB_TYPO")

        # 6. Toxicological risk policy & reference exceedance ratios
        risk_policy_note = POLLUTANT_RISK_NOTES.get(pollutant, "")
        bench_key = (_matrix_benchmark_group(matrix), pollutant)
        ref_standard: Any = pd.NA
        ref_limit: float = np.nan
        exceedance_ratio: float = np.nan

        if bench_key in REFERENCE_BENCHMARKS:
            ref_standard, ref_limit = REFERENCE_BENCHMARKS[bench_key]
            if not is_censored and not pd.isna(std_val) and ref_limit > 0:
                exceedance_ratio = round(float(std_val) / float(ref_limit), 6)

        # Deduplicate flags preserving order
        unique_flags = list(dict.fromkeys(flags))

        rec["standard_value"] = std_val
        rec["standard_lod"] = std_lod
        rec["standard_unit"] = std_unit
        rec["ref_standard"] = ref_standard
        rec["ref_limit"] = ref_limit
        rec["exceedance_ratio"] = exceedance_ratio
        rec["risk_policy_note"] = risk_policy_note
        rec["audit_flags"] = "; ".join(unique_flags)

        if unique_flags:
            rec["verification_status"] = "Needs-Review"
            review_records.append(rec)
        else:
            rec["verification_status"] = "Formula-Verified"
            clean_records.append(rec)

    clean_df = (
        pd.DataFrame(clean_records, columns=all_out_cols)
        if clean_records
        else pd.DataFrame(columns=all_out_cols)
    )
    needs_review_df = (
        pd.DataFrame(review_records, columns=all_out_cols)
        if review_records
        else pd.DataFrame(columns=all_out_cols)
    )

    if not clean_df.empty:
        clean_df = CLEAN_OUTPUT_SCHEMA.validate(clean_df)

    return clean_df, needs_review_df


# ---------------------------------------------------------------------------
# CLI Entrypoint (writes clean_data.csv & needs_review.csv ONLY when invoked)
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> tuple[Path, Path]:
    parser = argparse.ArgumentParser(
        description="Run INTX-IQ deterministic Pint/Pandera audit pipeline."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/raw_extracted.csv"),
        help="Path to raw_extracted.csv (default: data/raw_extracted.csv)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data"),
        help="Directory for clean_data.csv and needs_review.csv (default: data)",
    )
    args = parser.parse_args(argv)

    raw_df = pd.read_csv(args.input)
    clean_df, review_df = audit_dataframe(raw_df)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    clean_path = args.output_dir / "clean_data.csv"
    review_path = args.output_dir / "needs_review.csv"

    clean_df.to_csv(clean_path, index=False)
    review_df.to_csv(review_path, index=False)
    return clean_path, review_path


if __name__ == "__main__":
    main()
