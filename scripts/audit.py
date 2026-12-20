"""
Deterministic, 100% offline Pint + Pandera auditing pipeline for INTX-IQ
(Iraq NeuroToxicity Exposure Registry — Phase 1: Dhi Qar Governorate, Iraq).

Enforces dhiqar-standards v2.0 and OSF Preregistration (10.17605/OSF.IO/CQ3N4):
  - Row-level quarantine-by-default (no single malformed row crashes a batch)
  - HITL Hard Stop gate (human_verified == True, source_page, source_table)
  - Solid/hair/tissue matrix mandatory weight_basis (dry vs wet)
  - Helsel left-censored <LOD preservation (no 0 or LOD/2 substitution)
  - Range, positivity, SD, sample-size, and uncensored <LOD invariants
  - Missing sample_size_n/dispersion quarantine unless confirmed absent in source
  - Offline DOI/URL format check and duplicate/overlap detection
  - Matrix-aware Pint unit normalization & cross-matrix DimensionalityError guard
  - Strict air ppm/ppb rejection (volumetric gas conversion forbidden without MW/T/P)
  - Creatinine-adjusted urine unit support (e.g., ug/g_creatinine)
  - 1000x blood/serum Pb typo trap (> 150 ug/dL)
  - Strict toxicological benchmark applicability guards:
      * Whole blood vs serum Pb (CDC BLRV applies to whole_blood ONLY)
      * Soil wet vs dry weight (EPA 2024 soil RSL applies to dry weight ONLY)
      * Soil vs street_dust/dust (no cross-application of soil RSL to dust)
      * Air averaging time (WHO 2021 annual vs 24h vs grab/8h/max)
      * Water matrix subtype (WHO 2022 GDWQ applies to potable water ONLY)
  - Strict ban on Lead (Pb) Hazard Quotient (EFSA BMDL01 + Lanphear/Crump policy)

Outputs clean_data.csv and needs_review.csv ONLY when main() is executed.
ZERO live network or HTTP calls occur inside this module.
"""

from __future__ import annotations

import argparse
import math
import re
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
    "season",
    "averaging_time",
    "age_group",
    "proximity_to_oil_activity",
    "analytical_method",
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
    "dispersion_confirmed_absent_in_source",
    "quality_tool",
    "quality_tier",
    "source_page",
    "source_table",
    "source_pdf_sha256",
    "human_verified",
    "verified_by",
    "verified_at",
    "doi_or_url",
    "notes",
]

SOLID_MATRICES: frozenset[str] = frozenset(
    {
        "soil",
        "sediment",
        "dust",
        "street_dust",
        "tissue",
        "fish_muscle",
        "plant",
        "hair",
    }
)
FLUID_BIO_MATRICES: frozenset[str] = frozenset({"blood", "serum", "urine"})
BLOOD_MATRICES: frozenset[str] = frozenset({"blood", "serum"})
WATER_MATRICES: frozenset[str] = frozenset({"water"})
AIR_MATRICES: frozenset[str] = frozenset({"air"})

POTABLE_WATER_SUBTYPES: frozenset[str] = frozenset(
    {"drinking_tap", "drinking_ro", "drinking_bottled", "drinking_well"}
)
WHOLE_BLOOD_SUBTYPES: frozenset[str] = frozenset(
    {"whole_blood", "pediatric_whole_blood"}
)

MATRIX_TARGET_UNITS: dict[str, str] = {
    "water": "ug/L",
    "soil": "ug/g",
    "sediment": "ug/g",
    "dust": "ug/g",
    "street_dust": "ug/g",
    "tissue": "ug/g",
    "fish_muscle": "ug/g",
    "plant": "ug/g",
    "hair": "ug/g",
    "blood": "ug/dL",
    "serum": "ug/dL",
    "urine": "ug/L",
    "air": "ug/m3",
}

ALLOWED_WEIGHT_BASIS: frozenset[str] = frozenset(
    {"dry", "wet", "not_reported", "not_applicable"}
)

ALLOWED_QUALITY_TOOLS: frozenset[str] = frozenset(
    {"SciRAP", "NTP_OHAT", "not_assessed"}
)

VERIFIED_STATUS = "Deterministic-Checks-Passed"
REVIEW_STATUS = "Needs-Review"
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
    "PM2.5": "WHO_AQG_2021_ANNUAL_5_24H_15_UG_M3",
}

# Water benchmarks (ug/L) — WHO GDWQ 4th ed. incl. 1st & 2nd addenda (2022)
# Applied ONLY to potable water subtypes.
WHO_WATER_BENCHMARKS: dict[str, tuple[str, float]] = {
    "Pb": ("WHO_GDWQ_2022", 10.0),
    "Cd": ("WHO_GDWQ_2022", 3.0),
    "As": ("WHO_GDWQ_2022", 10.0),
    "iAs": ("WHO_GDWQ_2022", 10.0),
    "Hg": ("WHO_GDWQ_2022", 6.0),
    "Cr": ("WHO_GDWQ_2022", 50.0),
    "Cr(VI)": ("WHO_GDWQ_2022", 50.0),
    "Mn": ("WHO_GDWQ_2022", 80.0),
    "Ni": ("WHO_GDWQ_2022", 70.0),
    "BaP": ("WHO_GDWQ_2022", 0.7),
    "Benzene": ("WHO_GDWQ_2022", 10.0),
}

# Air benchmarks (ug/m3) — WHO Global Air Quality Guidelines (2021)
# Key: (pollutant, averaging_time) -> (ref_standard, ref_limit)
WHO_AIR_BENCHMARKS: dict[tuple[str, str], tuple[str, float]] = {
    ("PM2.5", "annual"): ("WHO_AQG_2021_ANNUAL", 5.0),
    ("PM2.5", "24h"): ("WHO_AQG_2021_24H", 15.0),
    ("PM10", "annual"): ("WHO_AQG_2021_ANNUAL", 15.0),
    ("PM10", "24h"): ("WHO_AQG_2021_24H", 45.0),
    ("NO2", "annual"): ("WHO_AQG_2021_ANNUAL", 10.0),
    ("NO2", "24h"): ("WHO_AQG_2021_24H", 25.0),
    ("SO2", "24h"): ("WHO_AQG_2021_24H", 40.0),
}

# 1,000x blood/serum Pb physiological plausibility trap (ug/dL)
BLOOD_PB_TYPO_THRESHOLD_UG_DL = 150.0

# Offline DOI/URL validation patterns
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
_INLINE_CENSOR_RE = re.compile(
    r"^(?:[<>≤≥]=?\s*\d|nd\b|n\.d\.?\b|bdl\b|blq\b|below\s+lod|non[- ]?detect)",
    re.IGNORECASE,
)
_CREATININE_UNIT_RE = re.compile(
    r"^(ng|ug|mg|g)\s*/\s*(g|mg)\s*(?:_|\s+)?(?:creatinine|creat\.?|cr\.?)$",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Pandera Clean Output Schema (applied strictly to passing rows)
# ---------------------------------------------------------------------------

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
        "dispersion_confirmed_absent_in_source": pa.Column(
            bool, coerce=True, nullable=False
        ),
        "standard_value": pa.Column(float, coerce=True, nullable=True),
        "standard_lod": pa.Column(float, coerce=True, nullable=True),
        "standard_unit": pa.Column(str, coerce=True, nullable=False),
        "ref_limit": pa.Column(float, coerce=True, nullable=True),
        "exceedance_ratio": pa.Column(float, coerce=True, nullable=True),
        "verification_status": pa.Column(
            str,
            checks=pa.Check.equal_to(VERIFIED_STATUS),
            coerce=True,
            nullable=False,
        ),
    },
    coerce=True,
    strict=False,
)


# ---------------------------------------------------------------------------
# Parsing, Normalization & Helper Functions
# ---------------------------------------------------------------------------

def _is_missing_text(val: Any) -> bool:
    if val is None or pd.isna(val):
        return True
    text = str(val).strip()
    return text == "" or text.lower() in {"nan", "none", "<na>", "null"}


def _clean_text(val: Any) -> str:
    return "" if _is_missing_text(val) else str(val).strip()


def _parse_bool(val: Any, col_name: str) -> tuple[bool, str | None]:
    """Strictly parse a boolean cell without raising on malformed values."""
    if isinstance(val, (bool, np.bool_)):
        return bool(val), None
    if val is None or pd.isna(val):
        return False, None
    s = str(val).strip().lower()
    if s in {"true", "1", "yes", "y"}:
        return True, None
    if s in {"false", "0", "no", "n", ""}:
        return False, None
    return False, f"MALFORMED_BOOLEAN:{col_name}={val!r}"


def _parse_float(
    val: Any, col_name: str, *, detect_inline_censor: bool = False
) -> tuple[float, str | None]:
    """Safely parse a float cell; detect inline censor strings in raw_value."""
    if val is None or pd.isna(val):
        return np.nan, None
    if isinstance(val, (bool, np.bool_)):
        return np.nan, f"TYPE_COERCION_FAILED:{col_name}"
    if isinstance(val, (int, float, np.integer, np.floating)):
        fval = float(val)
        if not math.isfinite(fval):
            return np.nan, f"TYPE_COERCION_FAILED:{col_name}"
        return fval, None

    text = str(val).strip()
    if text == "" or text.lower() in {"nan", "none", "<na>", "null"}:
        return np.nan, None
    if detect_inline_censor and _INLINE_CENSOR_RE.match(text):
        return np.nan, "INLINE_CENSOR_STRING_IN_RAW_VALUE"

    num = pd.to_numeric(text, errors="coerce")
    if pd.isna(num) or not math.isfinite(float(num)):
        return np.nan, f"TYPE_COERCION_FAILED:{col_name}"
    return float(num), None


def _parse_int(val: Any, col_name: str) -> tuple[Any, str | None]:
    """Safely parse a nullable integer cell (Int64-compatible)."""
    if val is None or pd.isna(val):
        return pd.NA, None
    if isinstance(val, (bool, np.bool_)):
        return pd.NA, f"TYPE_COERCION_FAILED:{col_name}"
    if isinstance(val, (int, np.integer)):
        return int(val), None
    if isinstance(val, (float, np.floating)):
        if not math.isfinite(float(val)) or not float(val).is_integer():
            return pd.NA, f"TYPE_COERCION_FAILED:{col_name}"
        return int(float(val)), None

    text = str(val).strip()
    if text == "" or text.lower() in {"nan", "none", "<na>", "null"}:
        return pd.NA, None
    num = pd.to_numeric(text, errors="coerce")
    if pd.isna(num) or not math.isfinite(float(num)) or not float(num).is_integer():
        return pd.NA, f"TYPE_COERCION_FAILED:{col_name}"
    return int(float(num)), None


def _is_valid_doi_or_url(value: str) -> bool:
    s = value.strip()
    if s.lower().startswith("https://doi.org/") or s.lower().startswith("http://doi.org/"):
        doi_part = s.split("doi.org/", 1)[1].strip()
        return bool(_DOI_RE.match(doi_part))
    return bool(_DOI_RE.match(s) or _URL_RE.match(s))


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


def _prepare_pint_unit(raw_unit: str, matrix: str) -> str:
    """
    Prepare a matrix-aware Pint unit string.

    - Maps ppm/ppb per matrix convention (aqueous/fluid -> mg/L, ug/L; solid/hair/tissue -> mg/kg, ug/kg).
    - Leaves air ppm/ppb unmapped so Pint raises DimensionalityError against ug/m3
      (gas volumetric ppm requires molecular weight and temperature/pressure).
    - Normalizes Greek mu (μ/µ) and cubic meter exponents (m3/m³) without hiding
      malformed units such as reversed slashes or dropped denominators.
    """
    u = str(raw_unit).strip()
    if not u:
        raise ValueError("Empty raw_unit")

    if "\\" in u:
        raise ValueError(f"Malformed unit separator in '{raw_unit}'")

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

    if u_lower == "ppm":
        if m in WATER_MATRICES or m in FLUID_BIO_MATRICES:
            return "mg / L"
        if m in SOLID_MATRICES:
            return "mg / kg"
        return "ppm"
    if u_lower == "ppb":
        if m in WATER_MATRICES or m in FLUID_BIO_MATRICES:
            return "ug / L"
        if m in SOLID_MATRICES:
            return "ug / kg"
        return "ppb"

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
    using Pint.

    Special handling:
      - Urine creatinine-adjusted units (e.g., `ug/g_creatinine`, `mg/g creatinine`)
        are converted to canonical `ug/g_creatinine`.
    Raises `pint.DimensionalityError` on cross-matrix dimensional mismatches
    (e.g., soil with `ug/L`, water with `ug/g`, air with `ppm`), or
    `ValueError` / `pint.UndefinedUnitError` on invalid units/matrices.
    """
    m = str(matrix).strip().lower()
    if m not in MATRIX_TARGET_UNITS:
        raise ValueError(f"Unsupported matrix '{matrix}'")

    u_norm = str(raw_unit).strip().replace("µ", "u").replace("μ", "u")
    if m == "urine":
        cr_match = _CREATININE_UNIT_RE.match(u_norm)
        if cr_match:
            num_u, den_u = cr_match.group(1), cr_match.group(2)
            qty = ureg.Quantity(float(value), f"{num_u} / {den_u}")
            converted = qty.to("ug / g")
            return float(converted.magnitude), "ug/g_creatinine"

    target_unit_label = MATRIX_TARGET_UNITS[m]
    target_pint = target_unit_label.replace("m3", "m**3")
    src_pint = _prepare_pint_unit(raw_unit, m)

    qty = ureg.Quantity(float(value), src_pint)
    converted = qty.to(target_pint)
    return float(converted.magnitude), target_unit_label


def _evaluate_benchmark(
    *,
    matrix: str,
    matrix_subtype: str,
    weight_basis: str,
    averaging_time: str,
    metric_type: str,
    pollutant: str,
    std_val: float,
    std_unit: Any,
    is_censored: bool,
) -> tuple[Any, float, float, str]:
    """
    Apply strict toxicological benchmark applicability guards.

    Returns:
        (ref_standard, ref_limit, exceedance_ratio, benchmark_status)
    """
    ref_standard: Any = pd.NA
    ref_limit: float = np.nan
    exceedance_ratio: float = np.nan
    benchmark_status = ""

    subtype = matrix_subtype.strip().lower()
    wb = weight_basis.strip().lower()
    avg_t = averaging_time.strip().lower()
    mtype = metric_type.strip().lower()
    unit_str = "" if pd.isna(std_unit) else str(std_unit).strip()

    # Creatinine-adjusted urine units are not compared to volume benchmarks
    if matrix == "urine" and unit_str == "ug/g_creatinine":
        return pd.NA, np.nan, np.nan, "CREATININE_ADJUSTED_UNIT"

    # Blood vs serum / plasma Lead (CDC BLRV applies to whole blood ONLY)
    if matrix in BLOOD_MATRICES and pollutant == "Pb":
        is_serum_or_plasma = (
            matrix == "serum" or "serum" in subtype or "plasma" in subtype
        )
        if is_serum_or_plasma:
            return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_SERUM_LEAD"
        if subtype in WHOLE_BLOOD_SUBTYPES:
            ref_standard = "US_CDC_2021_BLRV"
            ref_limit = 3.5
            benchmark_status = "APPLICABLE"
        else:
            return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_BLOOD_SUBTYPE"

    # Street dust / dust must NEVER be compared to residential soil RSL
    elif matrix in {"dust", "street_dust"} and pollutant == "Pb":
        return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_DUST_VS_SOIL_RSL"

    # Residential soil Lead (US EPA 2024 dry weight ONLY)
    elif matrix == "soil" and pollutant == "Pb":
        if wb == "wet":
            return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_WET_WEIGHT"
        if wb == "dry":
            ref_standard = "US_EPA_2024_SOIL_RSL_SINGLE"
            ref_limit = 200.0
            benchmark_status = "APPLICABLE"
        else:
            return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_WEIGHT_BASIS"

    # Drinking water (WHO GDWQ 2022 potable subtypes ONLY)
    elif matrix in WATER_MATRICES and pollutant in WHO_WATER_BENCHMARKS:
        if subtype in POTABLE_WATER_SUBTYPES:
            ref_standard, ref_limit = WHO_WATER_BENCHMARKS[pollutant]
            benchmark_status = "APPLICABLE"
        else:
            return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_NON_POTABLE_WATER"

    # Ambient air (WHO AQG 2021 strictly matched by averaging_time & mean metric)
    elif matrix in AIR_MATRICES and pollutant in {"PM2.5", "PM10", "NO2", "SO2"}:
        if mtype in {"max", "maximum", "peak"}:
            return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_AVERAGING_TIME"
        if (pollutant, avg_t) in WHO_AIR_BENCHMARKS:
            ref_standard, ref_limit = WHO_AIR_BENCHMARKS[(pollutant, avg_t)]
            benchmark_status = "APPLICABLE"
        else:
            return pd.NA, np.nan, np.nan, "BENCHMARK_NOT_APPLICABLE_AVERAGING_TIME"

    if (
        benchmark_status == "APPLICABLE"
        and not is_censored
        and not pd.isna(std_val)
        and not pd.isna(ref_limit)
        and float(ref_limit) > 0
    ):
        exceedance_ratio = round(float(std_val) / float(ref_limit), 6)

    return ref_standard, ref_limit, exceedance_ratio, benchmark_status


def _normalize_dup_value(raw_val_parsed: float, raw_val_original: Any) -> str:
    if not pd.isna(raw_val_parsed):
        return f"{float(raw_val_parsed):.8g}"
    return _clean_text(raw_val_original).lower()


# ---------------------------------------------------------------------------
# Core Auditing Engine (Row-Level Quarantine-by-Default)
# ---------------------------------------------------------------------------

def audit_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Validate and audit a raw extracted DataFrame against dhiqar-standards v2.0.

    Every row is parsed and validated independently so malformed cells in one row
    NEVER crash the batch. Passing rows go to `clean_df` with
    `verification_status == "Deterministic-Checks-Passed"`; failing rows go to
    `needs_review_df` with structured reason codes in `audit_flags`.

    Returns:
        (clean_df, needs_review_df)
    """
    df = raw_df.copy()

    for col in RAW_COLUMNS:
        if col not in df.columns:
            df[col] = pd.Series([None] * len(df), index=df.index, dtype="object")

    extra_cols = [
        "standard_value",
        "standard_lod",
        "standard_unit",
        "ref_standard",
        "ref_limit",
        "exceedance_ratio",
        "benchmark_status",
        "risk_policy_note",
        "verification_status",
        "audit_flags",
    ]
    all_out_cols = list(dict.fromkeys(list(df.columns) + extra_cols))
    if df.empty:
        empty = pd.DataFrame(columns=all_out_cols)
        return empty.copy(), empty.copy()

    clean_records: list[dict[str, Any]] = []
    review_records: list[dict[str, Any]] = []

    seen_primary_keys: set[tuple[str, ...]] = set()
    seen_doi_keys: set[tuple[str, ...]] = set()

    for _, row in df.iterrows():
        rec: dict[str, Any] = row.to_dict()
        quarantine_flags: list[str] = []
        info_flags: list[str] = []

        # Default derived fields
        std_val: float = np.nan
        std_lod: float = np.nan
        std_unit: Any = pd.NA
        ref_standard: Any = pd.NA
        ref_limit: float = np.nan
        exceedance_ratio: float = np.nan
        benchmark_status = ""
        risk_policy_note = ""

        try:
            # 1. Strict boolean parsing (row-level, never crashes batch)
            is_baseline, err = _parse_bool(rec.get("is_baseline"), "is_baseline")
            if err:
                quarantine_flags.append(err)
            is_censored, err = _parse_bool(rec.get("is_censored"), "is_censored")
            if err:
                quarantine_flags.append(err)
            human_verified, err = _parse_bool(
                rec.get("human_verified"), "human_verified"
            )
            if err:
                quarantine_flags.append(err)
            disp_confirmed, err = _parse_bool(
                rec.get("dispersion_confirmed_absent_in_source"),
                "dispersion_confirmed_absent_in_source",
            )
            if err:
                quarantine_flags.append(err)

            rec["is_baseline"] = is_baseline
            rec["is_censored"] = is_censored
            rec["human_verified"] = human_verified
            rec["dispersion_confirmed_absent_in_source"] = disp_confirmed

            # 2. Required text field checks (reject empty/whitespace-only)
            study_id = _clean_text(rec.get("study_id"))
            location = _clean_text(rec.get("location"))
            matrix = _clean_text(rec.get("matrix")).lower()
            pollutant_raw = _clean_text(rec.get("pollutant"))
            pollutant = canonicalize_pollutant(pollutant_raw) if pollutant_raw else ""

            if not study_id:
                quarantine_flags.append("MISSING_STUDY_ID")
            if not location:
                quarantine_flags.append("MISSING_LOCATION")
            if not matrix:
                quarantine_flags.append("MISSING_MATRIX")
            if not pollutant:
                quarantine_flags.append("MISSING_POLLUTANT")

            rec["study_id"] = study_id
            rec["location"] = location
            rec["matrix"] = matrix
            rec["pollutant"] = pollutant

            # Optional normalized metadata text
            matrix_subtype = _clean_text(rec.get("matrix_subtype")).lower()
            season = _clean_text(rec.get("season")).lower()
            averaging_time = _clean_text(rec.get("averaging_time")).lower()
            metric_type = _clean_text(rec.get("metric_type")).lower()
            doi_or_url = _clean_text(rec.get("doi_or_url"))
            quality_tool = _clean_text(rec.get("quality_tool"))

            # 3. HITL gate & source traceability
            if not human_verified:
                quarantine_flags.append("UNVERIFIED_HITL")
            if _is_missing_text(rec.get("source_page")) or _is_missing_text(
                rec.get("source_table")
            ):
                quarantine_flags.append("MISSING_SOURCE_TRACEABILITY")

            # 4. Offline DOI/URL format validation (when provided)
            if doi_or_url and not _is_valid_doi_or_url(doi_or_url):
                quarantine_flags.append("INVALID_DOI_OR_URL")

            # 5. Optional quality_tool vocabulary check
            if quality_tool and quality_tool not in ALLOWED_QUALITY_TOOLS:
                quarantine_flags.append("INVALID_QUALITY_TOOL")

            # 6. Solid / hair / tissue matrix weight_basis check
            wb = _clean_text(rec.get("weight_basis")).lower()
            if matrix in SOLID_MATRICES:
                if wb not in {"dry", "wet"}:
                    quarantine_flags.append("MISSING_WEIGHT_BASIS")
            elif wb and wb not in ALLOWED_WEIGHT_BASIS:
                quarantine_flags.append("INVALID_WEIGHT_BASIS")

            # 7. Safe numeric parsing (row-level)
            year_val, err = _parse_int(rec.get("year"), "year")
            if err:
                quarantine_flags.append(err)
            sample_n, err = _parse_int(rec.get("sample_size_n"), "sample_size_n")
            if err:
                quarantine_flags.append(err)

            raw_val_orig = rec.get("raw_value")
            raw_val, err = _parse_float(
                raw_val_orig, "raw_value", detect_inline_censor=True
            )
            if err:
                quarantine_flags.append(err)
            lod_val, err = _parse_float(rec.get("lod_value"), "lod_value")
            if err:
                quarantine_flags.append(err)
            min_val, err = _parse_float(rec.get("min_val"), "min_val")
            if err:
                quarantine_flags.append(err)
            max_val, err = _parse_float(rec.get("max_val"), "max_val")
            if err:
                quarantine_flags.append(err)
            raw_sd, err = _parse_float(rec.get("raw_sd"), "raw_sd")
            if err:
                quarantine_flags.append(err)

            rec["year"] = year_val
            rec["sample_size_n"] = sample_n
            rec["raw_value"] = raw_val
            rec["lod_value"] = lod_val
            rec["min_val"] = min_val
            rec["max_val"] = max_val
            rec["raw_sd"] = raw_sd

            has_raw = not pd.isna(raw_val)
            has_lod = not pd.isna(lod_val)
            has_min = not pd.isna(min_val)
            has_max = not pd.isna(max_val)
            has_sd = not pd.isna(raw_sd)
            has_n = not pd.isna(sample_n)

            # 8. Numeric bound invariants
            if has_sd and float(raw_sd) < 0.0:
                quarantine_flags.append("NEGATIVE_SD")
            if has_n and int(sample_n) <= 0:
                quarantine_flags.append("INVALID_SAMPLE_SIZE")
            if has_min and has_max and float(min_val) > float(max_val):
                quarantine_flags.append("MIN_GREATER_THAN_MAX")
            if has_min and float(min_val) < 0.0:
                quarantine_flags.append("RANGE_INVARIANT_VIOLATION")
            if has_max and float(max_val) < 0.0:
                quarantine_flags.append("RANGE_INVARIANT_VIOLATION")

            # 9. Censored <LOD vs uncensored numeric checks
            if is_censored:
                if not has_lod or float(lod_val) <= 0.0:
                    quarantine_flags.append("CENSORED_WITHOUT_LOD")
            else:
                if not has_raw:
                    if "INLINE_CENSOR_STRING_IN_RAW_VALUE" not in quarantine_flags and (
                        "TYPE_COERCION_FAILED:raw_value" not in quarantine_flags
                    ):
                        quarantine_flags.append("MISSING_RAW_VALUE")
                else:
                    rv = float(raw_val)
                    if rv < 0.0:
                        quarantine_flags.append("NEGATIVE_VALUE")
                    if has_min and rv < float(min_val):
                        quarantine_flags.append("RANGE_INVARIANT_VIOLATION")
                    if has_max and rv > float(max_val):
                        quarantine_flags.append("RANGE_INVARIANT_VIOLATION")
                    if has_lod and rv < float(lod_val):
                        quarantine_flags.append("UNCENSORED_BELOW_LOD")

            # 10. Missing sample_size_n / dispersion check (with human-verified override)
            missing_n = not has_n
            missing_dispersion = (not is_censored) and (not has_sd) and not (has_min and has_max)
            if missing_n or missing_dispersion:
                if human_verified and disp_confirmed:
                    info_flags.append("DISPERSION_ABSENT_CONFIRMED_IN_SOURCE")
                else:
                    quarantine_flags.append("MISSING_SAMPLE_SIZE_OR_DISPERSION")

            # 11. Duplicate / potential overlapping-campaign detection (offline)
            val_sig = _normalize_dup_value(raw_val, raw_val_orig)
            if study_id and location and pollutant and matrix:
                primary_key = (
                    study_id.lower(),
                    location.lower(),
                    pollutant,
                    matrix,
                    matrix_subtype,
                    season,
                    val_sig,
                )
                doi_key = (
                    (
                        doi_or_url.lower(),
                        location.lower(),
                        pollutant,
                        matrix,
                        matrix_subtype,
                        season,
                        val_sig,
                    )
                    if doi_or_url
                    else ()
                )
                if primary_key in seen_primary_keys or (
                    doi_key and doi_key in seen_doi_keys
                ):
                    quarantine_flags.append("POTENTIAL_DUPLICATE_OR_OVERLAP")
                else:
                    seen_primary_keys.add(primary_key)
                    if doi_key:
                        seen_doi_keys.add(doi_key)

            # 12. Matrix-aware Pint unit normalization & DimensionalityError catch
            std_unit = MATRIX_TARGET_UNITS.get(matrix, pd.NA)
            raw_unit = rec.get("raw_unit")

            if _is_missing_text(raw_unit):
                quarantine_flags.append("MISSING_UNIT")
            elif matrix:
                try:
                    if is_censored:
                        # Helsel protocol: NEVER substitute 0 or LOD/2
                        std_val = np.nan
                        if has_lod and float(lod_val) > 0.0:
                            std_lod, std_unit = normalize_unit(
                                float(lod_val), str(raw_unit), matrix
                            )
                        else:
                            _, std_unit = normalize_unit(1.0, str(raw_unit), matrix)
                    elif has_raw:
                        std_val, std_unit = normalize_unit(
                            float(raw_val), str(raw_unit), matrix
                        )
                except pint.DimensionalityError as exc:
                    quarantine_flags.append(f"DimensionalityError: {exc}")
                except (pint.UndefinedUnitError, ValueError) as exc:
                    quarantine_flags.append(f"UNIT_PARSE_ERROR: {exc}")

            # 13. 1000x Blood/Serum Pb physiological plausibility trap (> 150 ug/dL)
            if (
                not is_censored
                and not pd.isna(std_val)
                and matrix in BLOOD_MATRICES
                and pollutant == "Pb"
                and float(std_val) > BLOOD_PB_TYPO_THRESHOLD_UG_DL
            ):
                quarantine_flags.append("SUSPECT_1000X_BLOOD_PB_TYPO")

            # 14. Toxicological risk policy & strict benchmark applicability guards
            risk_policy_note = POLLUTANT_RISK_NOTES.get(pollutant, "")
            ref_standard, ref_limit, exceedance_ratio, benchmark_status = (
                _evaluate_benchmark(
                    matrix=matrix,
                    matrix_subtype=matrix_subtype,
                    weight_basis=wb,
                    averaging_time=averaging_time,
                    metric_type=metric_type,
                    pollutant=pollutant,
                    std_val=std_val,
                    std_unit=std_unit,
                    is_censored=is_censored,
                )
            )

        except Exception as exc:  # pragma: no cover — defensive row-level isolation
            quarantine_flags.append(f"ROW_AUDIT_EXCEPTION: {type(exc).__name__}: {exc}")

        all_flags = list(dict.fromkeys(quarantine_flags + info_flags))

        rec["standard_value"] = std_val
        rec["standard_lod"] = std_lod
        rec["standard_unit"] = std_unit
        rec["ref_standard"] = ref_standard
        rec["ref_limit"] = ref_limit
        rec["exceedance_ratio"] = exceedance_ratio
        rec["benchmark_status"] = benchmark_status
        rec["risk_policy_note"] = risk_policy_note
        rec["audit_flags"] = "; ".join(all_flags)

        if quarantine_flags:
            rec["verification_status"] = REVIEW_STATUS
            review_records.append(rec)
        else:
            rec["verification_status"] = VERIFIED_STATUS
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
        description="Run INTX-IQ offline deterministic Pint/Pandera audit pipeline."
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

    # Read all cells as strings first so pandas never coerces/corrupts malformed rows
    raw_df = pd.read_csv(args.input, dtype=str, keep_default_na=False)
    clean_df, review_df = audit_dataframe(raw_df)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    clean_path = args.output_dir / "clean_data.csv"
    review_path = args.output_dir / "needs_review.csv"

    clean_df.to_csv(clean_path, index=False)
    review_df.to_csv(review_path, index=False)
    return clean_path, review_path


if __name__ == "__main__":
    main()
