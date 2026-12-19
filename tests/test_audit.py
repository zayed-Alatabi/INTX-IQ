"""Regression tests for INTX-IQ deterministic Pint/Pandera auditing pipeline."""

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
        "source_page": "7",
        "source_table": "Table 7",
        "human_verified": True,
        "doi_or_url": "10.17582/journal.sja/2026/42.3.1197.1210",
        "notes": "Synthetic regression test row",
    }
    row.update(overrides)
    return row


def test_valid_water_pb_passes_and_flags_no_hq_for_pb():
    """(1) Valid water Pb passes, converts mg/L -> ug/L, computes WHO 2022 ratio, and flags NO_HQ_FOR_PB."""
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
    assert row["risk_policy_note"] == PB_RISK_POLICY_NOTE
    assert "NO_HQ_FOR_PB" in row["risk_policy_note"]
    assert row["verification_status"] == "Formula-Verified"


def test_unverified_hitl_row_is_isolated():
    """(2) Row with human_verified=False is quarantined in needs_review with UNVERIFIED_HITL."""
    df = pd.DataFrame([_base_row(human_verified=False)])
    clean_df, review_df = audit_dataframe(df)

    assert len(clean_df) == 0
    assert len(review_df) == 1
    assert "UNVERIFIED_HITL" in review_df.iloc[0]["audit_flags"]
    assert review_df.iloc[0]["verification_status"] == "Needs-Review"


def test_cross_matrix_unit_mismatch_caught_as_dimensionality_error():
    """(3) Soil reported in ug/L triggers Pint DimensionalityError and isolates the row."""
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
    """(4) Blood Pb 10 mg/dL (= 10,000 ug/dL > 150 ug/dL) is quarantined as SUSPECT_1000X_BLOOD_PB_TYPO."""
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
    """(5) Censored <LOD row passes with standard_value preserved as NaN (no 0 or LOD/2 substitution)."""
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
                sample_size_n=None,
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
    assert row["verification_status"] == "Formula-Verified"
