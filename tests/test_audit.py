"""Regression tests for INTX-IQ offline deterministic Pint/Pandera auditing pipeline."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pint
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.audit import (
    PB_RISK_POLICY_NOTE,
    VERIFIED_STATUS,
    audit_dataframe,
    normalize_unit,
)


def _base_row(**overrides) -> dict:
    row = {
        "study_id": "INTX-DQ-TEST-001",
        "year": 2026,
        "sampling_year": "2025",
        "is_baseline": False,
        "location": "Nasiriyah City",
        "matrix": "water",
        "matrix_subtype": "drinking_tap",
        "weight_basis": "not_applicable",
        "season": "winter",
        "averaging_time": "not_applicable",
        "age_group": "general",
        "proximity_to_oil_activity": "unspecified",
        "analytical_method": "ICP-MS",
        "pollutant": "Pb",
        "metric_type": "mean",
        "raw_value": 0.015,
        "raw_unit": "mg/L",
        "is_censored": False,
        "lod_value": None,
        "min_val": 0.010,
        "max_val": 0.020,
        "raw_sd": 0.002,
        "sample_size_n": 24,
        "dispersion_confirmed_absent_in_source": False,
        "quality_tool": "SciRAP",
        "quality_tier": "Tier-1",
        "source_page": "7",
        "source_table": "Table 7",
        "source_pdf_sha256": None,
        "human_verified": True,
        "verified_by": "Z.H.M.",
        "verified_at": "2026-12-20",
        "doi_or_url": "10.17582/journal.sja/2026/42.3.1197.1210",
        "notes": "Synthetic regression test row",
    }
    row.update(overrides)
    return row


# ---------------------------------------------------------------------------
# Core Original Regression Tests (updated to Deterministic-Checks-Passed)
# ---------------------------------------------------------------------------

def test_valid_water_pb_passes_and_flags_no_hq_for_pb():
    """Valid potable water Pb passes, converts mg/L -> ug/L, computes WHO 2022 ratio, and flags NO_HQ_FOR_PB."""
    df = pd.DataFrame([_base_row(raw_value=0.015, raw_unit="mg/L")])
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 1
    assert len(review_df) == 0

    row = clean_df.iloc[0]
    assert row["standard_unit"] == "ug/L"
    assert row["standard_value"] == pytest.approx(15.0)
    assert row["ref_standard"] == "WHO_GDWQ_2022"
    assert row["ref_limit"] == pytest.approx(10.0)
    assert row["exceedance_ratio"] == pytest.approx(1.5)
    assert row["benchmark_status"] == "APPLICABLE"
    assert row["risk_policy_note"] == PB_RISK_POLICY_NOTE
    assert "NO_HQ_FOR_PB" in row["risk_policy_note"]
    assert row["verification_status"] == VERIFIED_STATUS == "Deterministic-Checks-Passed"


def test_unverified_hitl_row_is_isolated():
    """Row with human_verified=False is quarantined in needs_review with UNVERIFIED_HITL."""
    df = pd.DataFrame([_base_row(human_verified=False)])
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 0
    assert len(review_df) == 1
    assert "UNVERIFIED_HITL" in review_df.iloc[0]["audit_flags"]
    assert review_df.iloc[0]["verification_status"] == "Needs-Review"


def test_cross_matrix_unit_mismatch_caught_as_dimensionality_error():
    """Soil reported in ug/L triggers Pint DimensionalityError and isolates the row."""
    with pytest.raises(pint.DimensionalityError):
        normalize_unit(25.0, "ug/L", "soil")

    df = pd.DataFrame(
        [
            _base_row(
                matrix="soil",
                matrix_subtype="residential_soil",
                weight_basis="dry",
                raw_value=25.0,
                raw_unit="ug/L",
                min_val=None,
                max_val=None,
            )
        ]
    )
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 0
    assert len(review_df) == 1
    assert "DimensionalityError" in review_df.iloc[0]["audit_flags"]


def test_blood_pb_10_mg_dl_caught_as_suspect_1000x_typo():
    """Blood Pb 10 mg/dL (= 10,000 ug/dL > 150 ug/dL) is quarantined as SUSPECT_1000X_BLOOD_PB_TYPO."""
    df = pd.DataFrame(
        [
            _base_row(
                matrix="blood",
                matrix_subtype="pediatric_whole_blood",
                weight_basis="not_applicable",
                pollutant="Pb",
                raw_value=10.0,
                raw_unit="mg/dL",
                min_val=8.0,
                max_val=12.0,
                quality_tool="NTP_OHAT",
            )
        ]
    )
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 0
    assert len(review_df) == 1
    row = review_df.iloc[0]
    assert row["standard_value"] == pytest.approx(10000.0)
    assert row["standard_unit"] == "ug/dL"
    assert "SUSPECT_1000X_BLOOD_PB_TYPO" in row["audit_flags"]
    assert row["risk_policy_note"] == PB_RISK_POLICY_NOTE


def test_censored_lod_preserved_with_standard_value_nan():
    """Censored <LOD row passes with standard_value preserved as NaN (no 0 or LOD/2 substitution)."""
    df = pd.DataFrame(
        [
            _base_row(
                pollutant="Cd",
                metric_type="censored_lod",
                raw_value=None,
                raw_unit="ug/L",
                is_censored=True,
                lod_value=0.5,
                min_val=None,
                max_val=None,
                raw_sd=None,
                sample_size_n=20,
            )
        ]
    )
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 1
    assert len(review_df) == 0
    row = clean_df.iloc[0]
    assert bool(row["is_censored"]) is True
    assert pd.isna(row["standard_value"])
    assert pd.isna(row["exceedance_ratio"])
    assert row["standard_lod"] == pytest.approx(0.5)
    assert row["standard_unit"] == "ug/L"
    assert row["verification_status"] == VERIFIED_STATUS


# ---------------------------------------------------------------------------
# Expanded Remediation Guardrail Tests (1–11)
# ---------------------------------------------------------------------------

def test_01_row_level_quarantine_isolation_no_batch_crash():
    """(1) Mixed valid + '<0.5' inline censor + malformed boolean isolates only bad rows without crashing."""
    df = pd.DataFrame(
        [
            _base_row(study_id="GOOD-1", pollutant="Pb", raw_value=0.008, min_val=0.005, max_val=0.010),
            _base_row(study_id="BAD-CENSOR", pollutant="Cd", raw_value="<0.5", min_val=None, max_val=None),
            _base_row(study_id="BAD-BOOL", pollutant="Ni", human_verified="maybe"),
        ]
    )
    clean_df, review_df = audit_dataframe(df)

    assert list(clean_df["study_id"]) == ["GOOD-1"]
    assert set(review_df["study_id"]) == {"BAD-CENSOR", "BAD-BOOL"}

    censor_flags = review_df.loc[review_df["study_id"] == "BAD-CENSOR", "audit_flags"].iloc[0]
    bool_flags = review_df.loc[review_df["study_id"] == "BAD-BOOL", "audit_flags"].iloc[0]
    assert "INLINE_CENSOR_STRING_IN_RAW_VALUE" in censor_flags
    assert "MALFORMED_BOOLEAN" in bool_flags


@pytest.mark.parametrize(
    "field,expected_flag",
    [
        ("study_id", "MISSING_STUDY_ID"),
        ("location", "MISSING_LOCATION"),
        ("source_page", "MISSING_SOURCE_TRACEABILITY"),
        ("source_table", "MISSING_SOURCE_TRACEABILITY"),
    ],
)
def test_02_empty_or_whitespace_required_text_quarantined(field, expected_flag):
    """(2) Empty or whitespace-only required text fields are quarantined."""
    df = pd.DataFrame([_base_row(**{field: "   "})])
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 0
    assert len(review_df) == 1
    assert expected_flag in review_df.iloc[0]["audit_flags"]


def test_03_numeric_bound_invariants_quarantined():
    """(3) raw_sd < 0, sample_size_n <= 0, raw_min > raw_max, and uncensored raw_value < lod_value quarantine."""
    df = pd.DataFrame(
        [
            _base_row(study_id="NEG-SD", raw_sd=-0.1),
            _base_row(study_id="ZERO-N", sample_size_n=0),
            _base_row(study_id="BAD-RANGE", min_val=0.05, max_val=0.01),
            _base_row(study_id="UNCENS-BELOW-LOD", raw_value=0.002, min_val=0.001, max_val=0.005, lod_value=0.005),
        ]
    )
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 0
    assert len(review_df) == 4
    flags_by_id = dict(zip(review_df["study_id"], review_df["audit_flags"]))
    assert "NEGATIVE_SD" in flags_by_id["NEG-SD"]
    assert "INVALID_SAMPLE_SIZE" in flags_by_id["ZERO-N"]
    assert "MIN_GREATER_THAN_MAX" in flags_by_id["BAD-RANGE"]
    assert "UNCENSORED_BELOW_LOD" in flags_by_id["UNCENS-BELOW-LOD"]


def test_04_missing_sample_size_or_dispersion_override():
    """(4) Missing n/SD quarantines by default; passes with explicit flag when confirmed absent in source."""
    df_default = pd.DataFrame(
        [_base_row(study_id="MISS-DEF", sample_size_n=None, raw_sd=None, min_val=None, max_val=None)]
    )
    clean_def, review_def = audit_dataframe(df_default)
    assert len(clean_def) == 0
    assert "MISSING_SAMPLE_SIZE_OR_DISPERSION" in review_def.iloc[0]["audit_flags"]

    df_confirmed = pd.DataFrame(
        [
            _base_row(
                study_id="MISS-CONF",
                sample_size_n=None,
                raw_sd=None,
                min_val=None,
                max_val=None,
                human_verified=True,
                dispersion_confirmed_absent_in_source=True,
            )
        ]
    )
    clean_conf, review_conf = audit_dataframe(df_confirmed)
    assert len(clean_conf) == 1
    assert len(review_conf) == 0
    assert "DISPERSION_ABSENT_CONFIRMED_IN_SOURCE" in clean_conf.iloc[0]["audit_flags"]
    assert clean_conf.iloc[0]["verification_status"] == VERIFIED_STATUS


def test_05_serum_vs_whole_blood_lead_cdc_blrv():
    """(5) Serum lead is NOT compared to CDC BLRV; whole_blood lead IS compared."""
    df = pd.DataFrame(
        [
            _base_row(
                study_id="SERUM-PB",
                matrix="serum",
                matrix_subtype="serum",
                age_group="pediatric",
                raw_value=7.0,
                raw_unit="ug/dL",
                min_val=5.0,
                max_val=9.0,
                quality_tool="NTP_OHAT",
            ),
            _base_row(
                study_id="WHOLE-PB",
                matrix="blood",
                matrix_subtype="whole_blood",
                age_group="pediatric",
                raw_value=7.0,
                raw_unit="ug/dL",
                min_val=5.0,
                max_val=9.0,
                quality_tool="NTP_OHAT",
            ),
        ]
    )
    clean_df, review_df = audit_dataframe(df)
    assert len(review_df) == 0
    assert len(clean_df) == 2

    serum = clean_df[clean_df["study_id"] == "SERUM-PB"].iloc[0]
    whole = clean_df[clean_df["study_id"] == "WHOLE-PB"].iloc[0]

    assert pd.isna(serum["exceedance_ratio"])
    assert pd.isna(serum["ref_limit"])
    assert serum["benchmark_status"] == "BENCHMARK_NOT_APPLICABLE_SERUM_LEAD"

    assert whole["ref_standard"] == "US_CDC_2021_BLRV"
    assert whole["ref_limit"] == pytest.approx(3.5)
    assert whole["exceedance_ratio"] == pytest.approx(2.0)
    assert whole["benchmark_status"] == "APPLICABLE"


def test_06_soil_wet_weight_and_missing_weight_basis():
    """(6) Wet-weight soil does NOT compute dry-soil RSL exceedance; missing weight_basis quarantines."""
    df = pd.DataFrame(
        [
            _base_row(
                study_id="SOIL-WET",
                matrix="soil",
                matrix_subtype="residential_soil",
                weight_basis="wet",
                raw_value=100.0,
                raw_unit="ug/g",
                min_val=80.0,
                max_val=120.0,
                doi_or_url="10.1000/soil-wet",
            ),
            _base_row(
                study_id="SOIL-DRY",
                matrix="soil",
                matrix_subtype="residential_soil",
                weight_basis="dry",
                raw_value=100.0,
                raw_unit="ug/g",
                min_val=80.0,
                max_val=120.0,
                doi_or_url="10.1000/soil-dry",
            ),
            _base_row(
                study_id="SOIL-NOBASIS",
                matrix="soil",
                matrix_subtype="residential_soil",
                weight_basis="not_reported",
                raw_value=100.0,
                raw_unit="ug/g",
                min_val=80.0,
                max_val=120.0,
                doi_or_url="10.1000/soil-nobasis",
            ),
        ]
    )
    clean_df, review_df = audit_dataframe(df)
    assert set(clean_df["study_id"]) == {"SOIL-WET", "SOIL-DRY"}
    assert list(review_df["study_id"]) == ["SOIL-NOBASIS"]
    assert "MISSING_WEIGHT_BASIS" in review_df.iloc[0]["audit_flags"]

    wet = clean_df[clean_df["study_id"] == "SOIL-WET"].iloc[0]
    dry = clean_df[clean_df["study_id"] == "SOIL-DRY"].iloc[0]
    assert pd.isna(wet["exceedance_ratio"])
    assert wet["benchmark_status"] == "BENCHMARK_NOT_APPLICABLE_WET_WEIGHT"
    assert dry["ref_standard"] == "US_EPA_2024_SOIL_RSL_SINGLE"
    assert dry["exceedance_ratio"] == pytest.approx(0.5)


def test_07_street_dust_and_dust_not_mapped_to_soil_rsl():
    """(7) street_dust and dust are NOT labeled US_EPA_2024_SOIL_RSL_SINGLE."""
    df = pd.DataFrame(
        [
            _base_row(
                study_id="STREET-DUST",
                matrix="street_dust",
                matrix_subtype="street_dust",
                weight_basis="dry",
                raw_value=250.0,
                raw_unit="mg/kg",
                min_val=200.0,
                max_val=300.0,
            ),
            _base_row(
                study_id="INDOOR-DUST",
                matrix="dust",
                matrix_subtype="indoor_dust",
                weight_basis="dry",
                raw_value=180.0,
                raw_unit="mg/kg",
                min_val=100.0,
                max_val=220.0,
            ),
        ]
    )
    clean_df, review_df = audit_dataframe(df)
    assert len(review_df) == 0
    assert len(clean_df) == 2

    for _, row in clean_df.iterrows():
        assert pd.isna(row["ref_standard"])
        assert pd.isna(row["exceedance_ratio"])
        assert row["benchmark_status"] == "BENCHMARK_NOT_APPLICABLE_DUST_VS_SOIL_RSL"


def test_08_air_averaging_time_and_ppm_rejection():
    """(8) Air PM2.5 respects annual vs 24h vs grab averaging times; air ppm is rejected."""
    df = pd.DataFrame(
        [
            _base_row(
                study_id="PM25-ANN",
                matrix="air",
                matrix_subtype="ambient",
                pollutant="PM2.5",
                averaging_time="annual",
                raw_value=25.0,
                raw_unit="ug/m3",
                min_val=15.0,
                max_val=35.0,
            ),
            _base_row(
                study_id="PM25-24H",
                matrix="air",
                matrix_subtype="ambient",
                pollutant="PM2.5",
                averaging_time="24h",
                raw_value=30.0,
                raw_unit="ug/m3",
                min_val=20.0,
                max_val=40.0,
            ),
            _base_row(
                study_id="PM25-GRAB",
                matrix="air",
                matrix_subtype="ambient",
                pollutant="PM2.5",
                averaging_time="grab",
                raw_value=40.0,
                raw_unit="ug/m3",
                min_val=20.0,
                max_val=60.0,
            ),
            _base_row(
                study_id="AIR-PPM",
                matrix="air",
                matrix_subtype="ambient",
                pollutant="NO2",
                averaging_time="24h",
                raw_value=0.05,
                raw_unit="ppm",
                min_val=0.01,
                max_val=0.1,
            ),
        ]
    )
    clean_df, review_df = audit_dataframe(df)
    assert set(clean_df["study_id"]) == {"PM25-ANN", "PM25-24H", "PM25-GRAB"}
    assert list(review_df["study_id"]) == ["AIR-PPM"]
    assert "DimensionalityError" in review_df.iloc[0]["audit_flags"]

    ann = clean_df[clean_df["study_id"] == "PM25-ANN"].iloc[0]
    h24 = clean_df[clean_df["study_id"] == "PM25-24H"].iloc[0]
    grab = clean_df[clean_df["study_id"] == "PM25-GRAB"].iloc[0]

    assert ann["ref_standard"] == "WHO_AQG_2021_ANNUAL"
    assert ann["exceedance_ratio"] == pytest.approx(5.0)
    assert h24["ref_standard"] == "WHO_AQG_2021_24H"
    assert h24["exceedance_ratio"] == pytest.approx(2.0)
    assert pd.isna(grab["exceedance_ratio"])
    assert grab["benchmark_status"] == "BENCHMARK_NOT_APPLICABLE_AVERAGING_TIME"


def test_09_water_potable_vs_non_potable_subtypes():
    """(9) Raw river/wastewater NOT compared to WHO drinking-water guideline; drinking_tap/drinking_ro ARE."""
    df = pd.DataFrame(
        [
            _base_row(study_id="W-RIVER", matrix_subtype="surface_raw_river", raw_value=20.0, raw_unit="ug/L", min_val=10.0, max_val=30.0),
            _base_row(study_id="W-WASTE", matrix_subtype="wastewater", raw_value=50.0, raw_unit="ug/L", min_val=20.0, max_val=80.0),
            _base_row(study_id="W-TAP", matrix_subtype="drinking_tap", raw_value=20.0, raw_unit="ug/L", min_val=10.0, max_val=30.0),
            _base_row(study_id="W-RO", matrix_subtype="drinking_ro", raw_value=5.0, raw_unit="ug/L", min_val=2.0, max_val=8.0),
        ]
    )
    clean_df, review_df = audit_dataframe(df)
    assert len(review_df) == 0
    assert len(clean_df) == 4

    for sid in ("W-RIVER", "W-WASTE"):
        r = clean_df[clean_df["study_id"] == sid].iloc[0]
        assert pd.isna(r["exceedance_ratio"])
        assert r["benchmark_status"] == "BENCHMARK_NOT_APPLICABLE_NON_POTABLE_WATER"

    tap = clean_df[clean_df["study_id"] == "W-TAP"].iloc[0]
    ro = clean_df[clean_df["study_id"] == "W-RO"].iloc[0]
    assert tap["exceedance_ratio"] == pytest.approx(2.0)
    assert ro["exceedance_ratio"] == pytest.approx(0.5)


def test_10_hair_and_urine_units_convert_cleanly():
    """(10) hair (ug/g) and urine (ug/L and ug/g_creatinine) convert cleanly without UNIT_PARSE_ERROR."""
    df = pd.DataFrame(
        [
            _base_row(
                study_id="HAIR-PB",
                matrix="hair",
                matrix_subtype="scalp_hair",
                weight_basis="dry",
                pollutant="Pb",
                raw_value=3.2,
                raw_unit="mg/kg",
                min_val=1.0,
                max_val=5.0,
                quality_tool="NTP_OHAT",
            ),
            _base_row(
                study_id="URINE-VOL",
                matrix="urine",
                matrix_subtype="spot_urine",
                weight_basis="not_applicable",
                pollutant="Cd",
                raw_value=0.002,
                raw_unit="mg/L",
                min_val=0.001,
                max_val=0.004,
                quality_tool="NTP_OHAT",
            ),
            _base_row(
                study_id="URINE-CR",
                matrix="urine",
                matrix_subtype="spot_urine",
                weight_basis="not_applicable",
                pollutant="Cd",
                raw_value=1.5,
                raw_unit="ug/g_creatinine",
                min_val=0.5,
                max_val=2.5,
                quality_tool="NTP_OHAT",
            ),
        ]
    )
    clean_df, review_df = audit_dataframe(df)
    assert len(review_df) == 0
    assert len(clean_df) == 3

    hair = clean_df[clean_df["study_id"] == "HAIR-PB"].iloc[0]
    u_vol = clean_df[clean_df["study_id"] == "URINE-VOL"].iloc[0]
    u_cr = clean_df[clean_df["study_id"] == "URINE-CR"].iloc[0]

    assert hair["standard_unit"] == "ug/g"
    assert hair["standard_value"] == pytest.approx(3.2)
    assert u_vol["standard_unit"] == "ug/L"
    assert u_vol["standard_value"] == pytest.approx(2.0)
    assert u_cr["standard_unit"] == "ug/g_creatinine"
    assert u_cr["standard_value"] == pytest.approx(1.5)
    assert u_cr["benchmark_status"] == "CREATININE_ADJUSTED_UNIT"


def test_11_offline_malformed_doi_and_duplicate_flagging():
    """(11) Malformed DOI flags INVALID_DOI_OR_URL and duplicate measurement rows flag POTENTIAL_DUPLICATE_OR_OVERLAP."""
    df = pd.DataFrame(
        [
            _base_row(study_id="BAD-DOI", doi_or_url="not-a-doi-or-url"),
            _base_row(study_id="DUP-1", pollutant="Ni", raw_value=0.02, min_val=0.01, max_val=0.03),
            _base_row(study_id="DUP-1", pollutant="Ni", raw_value=0.02, min_val=0.01, max_val=0.03),
        ]
    )
    clean_df, review_df = audit_dataframe(df)

    assert list(clean_df["study_id"]) == ["DUP-1"]
    assert set(review_df["study_id"]) == {"BAD-DOI", "DUP-1"}

    doi_flags = review_df.loc[review_df["study_id"] == "BAD-DOI", "audit_flags"].iloc[0]
    dup_flags = review_df.loc[review_df["study_id"] == "DUP-1", "audit_flags"].iloc[0]
    assert "INVALID_DOI_OR_URL" in doi_flags
    assert "POTENTIAL_DUPLICATE_OR_OVERLAP" in dup_flags
