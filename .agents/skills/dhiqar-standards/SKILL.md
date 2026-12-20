---
name: dhiqar-standards
description: "Binding v2.0 methodological, toxicological, unit-isolation, left-censored (<LOD), quality-appraisal (SciRAP/NTP OHAT), and HITL Hard-Stop auditing standard for INTX-IQ (Iraq NeuroToxicity Exposure Registry — Phase 1: Dhi Qar Governorate, southern Iraq)."
version: "2.0.0"
---

# Dhi Qar Environmental & Pediatric Neurotoxicity Data Standards (v2.0)

This skill is the binding protocol for screening, auditing, unit standardization, toxicological evaluation, and FAIR packaging in **INTX-IQ** (*Iraq NeuroToxicity Exposure Registry*, Phase 1: Dhi Qar Governorate, southern Iraq; OSF Preregistration [`10.17605/OSF.IO/CQ3N4`](https://doi.org/10.17605/OSF.IO/CQ3N4)).

---

## 1. Scope & Reporting Standards

- **Geographic Core (Phase 1 Pilot):** Primary field or biomonitoring measurements located inside **Dhi Qar Governorate, Iraq** (Nasiriyah, Al-Rifa'i, Al-Gharraf Oil Field & River, Al-Shatrah, Suq Al-Shuyukh, Al-Chibayish, Al-Nasr, Al-Batha), designed to scale to Basra, the Tigris–Euphrates basin, and under-monitored regions globally.
- **Evidence Framework:** Governed by **PRISMA 2020** (for systematic search/screening reporting upon dataset release) and **COSTER** (*Conduct of Systematic Reviews in Toxicology and Environmental Health Research*, Whaley et al., 2020, *Environment International*, [https://doi.org/10.1016/j.envint.2020.105926](https://doi.org/10.1016/j.envint.2020.105926)).
- **Target Pollutants:** `Pb`, `Cd`, `Hg`, `As` / `iAs`, `Mn`, `Cr` / `Cr(VI)`, `Ni`, `PAHs`, `BaP` (`Benzo[a]pyrene`), `Benzene`, `VOCs`, `TPH`, `PM2.5`, `PM10`, `NO2`, `SO2`.
- **Target Matrices & Canonical Subtypes:**
  - Aqueous: `water` (distinguish potable `drinking_tap`, `drinking_ro`, `drinking_bottled`, `drinking_well` vs non-potable `surface_raw_river`, `groundwater_raw`, `wastewater` in `matrix_subtype`).
  - Solid / Tissue: `soil`, `sediment`, `street_dust` / `dust`, `fish_muscle`, `plant`, `tissue`, `hair`.
  - Biological fluids: `blood` (`whole_blood` / `pediatric_whole_blood`), `serum`, `urine`.
  - Atmospheric: `air` (with mandatory `averaging_time`: `annual`, `24h`, `8h`, `grab`, `not_applicable`).
- **Required Preregistered Schema Fields:** `study_id`, `year`, `sampling_year`, `is_baseline`, `location`, `matrix`, `matrix_subtype`, `weight_basis`, `season`, `averaging_time`, `age_group`, `proximity_to_oil_activity`, `analytical_method`, `pollutant`, `metric_type`, `raw_value`, `raw_unit`, `is_censored`, `lod_value`, `min_val`, `max_val`, `raw_sd`, `sample_size_n`, `dispersion_confirmed_absent_in_source`, `quality_tool`, `quality_tier`, `source_page`, `source_table`, `source_pdf_sha256` (optional/nullable), `human_verified`, `verified_by`, `verified_at`, `doi_or_url`, `notes`.

---

## 2. Matrix Unit Isolation & Mandatory `weight_basis`

All unit conversions MUST execute deterministically offline in Python (`scripts/audit.py` using `Pint` + `Pandera`), never via manual or LLM arithmetic.

1. **Strict Matrix Unit Isolation (Catch Cross-Matrix `DimensionalityError`):**
   - `water` → **`ug/L`** (`1 mg/L = 1000 ug/L`; `1 ppm ≈ 1000 ug/L` and `1 ppb ≈ 1 ug/L` for dilute freshwater).
   - `soil`, `sediment`, `dust` / `street_dust`, `tissue` / `fish_muscle` / `plant`, **`hair`** → **`ug/g`** (`1 mg/kg = 1 ug/g = 1 ppm`; `1 ug/kg = 0.001 ug/g = 1 ppb`).
   - `blood`, `serum` → **`ug/dL`** (`1 mg/L = 100 ug/dL`; `1 ug/L = 0.1 ug/dL`; `1 mg/dL = 1000 ug/dL`).
   - **`urine`** → **`ug/L`** (creatinine-adjusted units such as `ug/g_creatinine` are converted to `ug/g_creatinine` without raising `UNIT_PARSE_ERROR` and tagged `CREATININE_ADJUSTED_UNIT`).
   - `air` → **`ug/m3`** (`1 mg/m3 = 1000 ug/m3`). Gas volumetric `ppm`/`ppb` in `air` MUST remain unmapped so `Pint` raises `DimensionalityError`.
   - **Dimensionality Guardrail:** Cross-matrix unit combinations (e.g., `soil` reported in `ug/L` or `water` reported in `ug/g`) MUST raise `DimensionalityError` and quarantine the row to `needs_review.csv`.
2. **Mandatory `weight_basis` Governance:**
   - Allowed enum values: **`{dry, wet, not_reported, not_applicable}`**.
   - Every solid/dry-basis matrix row (`soil`, `sediment`, `dust`, `street_dust`, `tissue`, `fish_muscle`, `plant`, `hair`) MUST specify `dry` or `wet`. If missing/invalid, flag **`MISSING_WEIGHT_BASIS`** and quarantine in `needs_review.csv`.
   - Never merge or convert `dry` and `wet` concentrations unless moisture content is explicitly reported by the source study.
   - Fluid/atmospheric matrices (`water`, `blood`, `serum`, `urine`, `air`) use `not_applicable`.

---

## 3. Censored `<LOD` / `<LOQ` Data Preservation (Helsel Protocol)

- **Strict Prohibition on Naive Substitution:** NEVER substitute `0`, `LOD/2`, or `LOD/sqrt(2)` for non-detect / left-censored values.
- **Required Representation:**
  - Set `is_censored = true` and populate explicit `lod_value` (with `raw_unit`).
  - Keep `standard_value = NaN` and store converted `standard_lod` independently for downstream censored methods (Kaplan–Meier, ROS, or MLE per Helsel).
  - Never place inline censor text such as `"<0.5"` inside `raw_value` (quarantined with `INLINE_CENSOR_STRING_IN_RAW_VALUE`).
  - If `is_censored == true` while `lod_value` is missing or non-positive, flag **`CENSORED_WITHOUT_LOD`** and route to `needs_review.csv`.

---

## 4. Toxicological Policy & Benchmark Applicability Guards (2021–2025)

**Legacy Trap Warning:** Reject outdated local citations such as old WHO manganese (`400 ug/L`) or old US EPA residential soil lead (`400 ug/g`).

### 4.1 Strict Ban on Lead (`Pb`) Hazard Quotient (`HQ`)

- **NO Hazard Quotient (`HQ`) for Lead (`Pb`):** Lead has **no safe biological threshold** (no oral Reference Dose, `RfD = None`). Every `Pb` row MUST attach `risk_policy_note = "NO_HQ_FOR_PB_USE_EFSA_BMDL01_AND_LANPHEAR"` and MUST NEVER compute an HQ.
- **Population IQ Modeling:** Use **Lanphear / Crump** log-linear population IQ loss curves strictly for population-level burden estimation, accompanied by an explicit **ecological fallacy caveat** (never clinical diagnosis of an individual child).

### 4.2 Strict Benchmark Applicability Guards (`exceedance_ratio = NaN` when non-applicable)

- **Blood vs. Serum Lead:** `US_CDC_2021_BLRV` (`3.5 ug/dL`) applies **ONLY** to `matrix == "blood"` with `matrix_subtype` in `{whole_blood, pediatric_whole_blood}`. `serum` or `plasma` lead is tagged **`BENCHMARK_NOT_APPLICABLE_SERUM_LEAD`**.
- **Soil Wet vs. Dry Weight:** `US_EPA_2024_SOIL_RSL_SINGLE` (`200 ug/g`) applies **ONLY** to `matrix == "soil"` with `weight_basis == "dry"`. `wet` weight soil is tagged **`BENCHMARK_NOT_APPLICABLE_WET_WEIGHT`**.
- **Soil vs. Street Dust / Dust:** `street_dust` and `dust` MUST NOT be compared to `US_EPA_2024_SOIL_RSL_SINGLE`; tag **`BENCHMARK_NOT_APPLICABLE_DUST_VS_SOIL_RSL`**.
- **Air Averaging Time:** WHO (2021) air guidelines apply **ONLY** when `averaging_time` matches (`annual` vs `24h`) and `metric_type` is not `max`/`maximum`/`peak`. Otherwise tag **`BENCHMARK_NOT_APPLICABLE_AVERAGING_TIME`**.
- **Water Matrix Subtype:** WHO (2022) drinking-water guidelines apply **ONLY** to potable `matrix_subtype` values (`drinking_tap`, `drinking_ro`, `drinking_bottled`, `drinking_well`). Non-potable water (`surface_raw_river`, `groundwater_raw`, `wastewater`) is tagged **`BENCHMARK_NOT_APPLICABLE_NON_POTABLE_WATER`**.

### 4.3 Authoritative US EPA IRIS (2024–2025) & WHO Reference Values

```yaml
toxicity_and_guidelines:
  Pb:
    hq_allowed: false
    risk_policy_note: "NO_HQ_FOR_PB_USE_EFSA_BMDL01_AND_LANPHEAR"
    efsa_bmdl01_ug_kg_day: 0.50
    cdc_2021_whole_blood_ug_dL: 3.5
    who_2021_blood_clinical_ug_dL: 5.0
    us_epa_2024_soil_dry_single_ug_g: 200.0
    us_epa_2024_soil_dry_multi_ug_g: 100.0
    who_2022_potable_water_ug_L: 10.0
  iAs:
    source: "US EPA IRIS (2025)"
    rfd_mg_kg_day: 6.0e-5
    csf_per_mg_kg_day: 32.0
    who_2022_potable_water_ug_L: 10.0
  Cr_VI:
    source: "US EPA IRIS (2024)"
    rfd_mg_kg_day: 9.0e-4
    csf_per_mg_kg_day: 0.27
    who_2022_potable_water_cr_total_ug_L: 50.0
  BaP:
    source: "US EPA IRIS"
    rfd_mg_kg_day: 3.0e-4
    csf_per_mg_kg_day: 1.0
    who_2022_potable_water_ug_L: 0.7
  Mn:
    source: "US EPA IRIS (non-dietary) & WHO GDWQ (2022)"
    rfd_non_dietary_mg_kg_day: 0.024
    who_2022_potable_water_ug_L: 80.0
  Cd:
    source: "US EPA IRIS (water) & WHO GDWQ (2022)"
    rfd_water_mg_kg_day: 5.0e-4
    who_2022_potable_water_ug_L: 3.0
  Ni:
    source: "US EPA IRIS & WHO GDWQ (2022)"
    rfd_mg_kg_day: 0.02
    who_2022_potable_water_ug_L: 70.0
  air_who_2021:
    PM2_5: { annual_ug_m3: 5.0, h24_ug_m3: 15.0 }
    PM10:  { annual_ug_m3: 15.0, h24_ug_m3: 45.0 }
    NO2:   { annual_ug_m3: 10.0, h24_ug_m3: 25.0 }
    SO2:   { h24_ug_m3: 40.0 }
```

---

## 5. Quality Appraisal Standards (Adapted for Exposure-Only Studies)

- **Environmental Exposure Studies** (`water`, `soil`, `sediment`, `dust`, `street_dust`, `air`, `fish_muscle`, `plant`): Appraise using **SciRAP** (*Science in Risk Assessment and Policy*) — scoring sampling, analytical method, QA/QC, and reporting reliability domains while marking toxicity/outcome-only domains as **`Not Applicable`**.
- **Human & Pediatric Biomonitoring Studies** (`blood`, `serum`, `urine`, `hair`): Appraise using **NTP OHAT** (*National Toxicology Program Office of Health Assessment and Translation*) — scoring exposure characterization, analytical reliability, recruitment/selection, and reporting domains while marking clinical outcome/confounding-adjustment domains as **`Not Applicable`** for descriptive concentration-only studies.

---

## 6. HITL Hard Stop Gate, Row-Level Quarantine & Sanity Traps

1. **Row-Level Quarantine-by-Default:** Malformed cells (e.g., inline `<0.5` in `raw_value`, malformed booleans, unparseable numbers) MUST quarantine only the offending row to `data/needs_review.csv` without crashing the batch. Passing rows receive `verification_status = "Deterministic-Checks-Passed"`.
2. **Mandatory HITL Verification (`UNVERIFIED_HITL`):** Every row entering `data/clean_data.csv` MUST have `human_verified == true` after visual inspection of the unmodified source PDF table.
3. **Mandatory Source Traceability (`MISSING_SOURCE_TRACEABILITY`):** Non-empty, non-whitespace `source_page` and `source_table` are mandatory. `source_pdf_sha256` is optional/nullable.
4. **Numeric Bounds & Invariants:** Enforce `raw_value >= 0`, `raw_sd >= 0` (`NEGATIVE_SD`), `sample_size_n > 0` (`INVALID_SAMPLE_SIZE`), `min_val <= raw_value <= max_val`, `min_val <= max_val` (`MIN_GREATER_THAN_MAX`), and uncensored `raw_value >= lod_value` (`UNCENSORED_BELOW_LOD`).
5. **Missing Sample Size / Dispersion (`MISSING_SAMPLE_SIZE_OR_DISPERSION`):** Quarantine unless both `human_verified == true` AND `dispersion_confirmed_absent_in_source == true`, in which case pass with informational flag `DISPERSION_ABSENT_CONFIRMED_IN_SOURCE`.
6. **Offline DOI/URL & Duplicate Checks:** Malformed non-empty `doi_or_url` flags `INVALID_DOI_OR_URL`; duplicate/overlapping measurement tuples flag `POTENTIAL_DUPLICATE_OR_OVERLAP`. Retraction checking is performed strictly via standalone [`scripts/check_retractions.py`](scripts/check_retractions.py).
7. **1,000× Blood Lead Typo Trap (`SUSPECT_1000X_BLOOD_PB_TYPO`):** Any `blood` or `serum` `Pb` value whose normalized concentration exceeds **`150 ug/dL`** MUST be quarantined in `data/needs_review.csv`. Never silently divide by 1,000 without original author verification.
