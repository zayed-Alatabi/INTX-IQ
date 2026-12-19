---
name: dhiqar-standards
description: Binding v2.0 methodological, toxicological, unit-isolation, left-censored (<LOD), quality-appraisal (SciRAP/NTP OHAT), and HITL Hard-Stop auditing standard for INTX-IQ (Iraq NeuroToxicity Exposure Registry — Dhi Qar Governorate, southern Iraq).
version: "2.0.0"
---

# Dhi Qar Environmental & Pediatric Neurotoxicity Data Standards (v2.0)

This skill is the binding protocol for screening, auditing, unit standardization, toxicological evaluation, and FAIR packaging in **INTX-IQ** (*Iraq NeuroToxicity Exposure Registry*, Dhi Qar Governorate, southern Iraq).

---

## 1. Scope & Study Inventory

- **Geographic Core:** Primary field or biomonitoring measurements located inside **Dhi Qar Governorate, Iraq** (Nasiriyah, Al-Rifa'i, Al-Gharraf Oil Field & River, Al-Shatrah, Suq Al-Shuyukh, Al-Chibayish, Al-Nasr, Al-Batha).
- **Evidence Framework:** Designed around **16 Tier-1 auditable Dhi Qar studies** prioritized within an **88-study screened inventory** governed by **PRISMA 2020** and **COSTER**.
- **Target Pollutants:** `Pb`, `Cd`, `Hg`, `As` / `iAs`, `Mn`, `Cr` / `Cr(VI)`, `Ni`, `PAHs`, `BaP` (`Benzo[a]pyrene`), `Benzene`, `VOCs`, `TPH`, `PM2.5`, `PM10`, `NO2`, `SO2`.
- **Target Matrices:**
  - Aqueous: `water` (distinguish `drinking_tap`, `bottled`, `surface_raw_river`, `groundwater`, `wastewater` in `matrix_subtype`).
  - Solid / Tissue: `soil`, `sediment`, `street_dust` / `dust`, `fish_muscle`, `plant`, `tissue`.
  - Biological fluids: `blood`, `serum`, `urine`, `hair`.
  - Atmospheric: `air`.

---

## 2. Matrix Unit Isolation & Mandatory `weight_basis`

All unit conversions MUST execute deterministically in Python (`scripts/audit.py` using `Pint` + `Pandera`), never via manual or LLM arithmetic.

1. **Strict Matrix Unit Isolation (Catch Cross-Matrix `DimensionalityError`):**
   - `water` → **`ug/L`** (`1 mg/L = 1000 ug/L`; `1 ppm ≈ 1000 ug/L` and `1 ppb ≈ 1 ug/L` for dilute freshwater; document salinity/TDS for brackish marsh water).
   - `soil`, `sediment`, `dust` / `street_dust`, `tissue` / `fish_muscle` / `plant` → **`ug/g`** (`1 mg/kg = 1 ug/g = 1 ppm`; `1 ug/kg = 0.001 ug/g = 1 ppb`).
   - `blood`, `serum` → **`ug/dL`** (`1 mg/L = 100 ug/dL`; `1 ug/L = 0.1 ug/dL`; `1 mg/dL = 1000 ug/dL`).
   - `air` → **`ug/m3`** (`1 mg/m3 = 1000 ug/m3`).
   - **Dimensionality Guardrail:** Cross-matrix unit combinations (e.g., `soil` reported in `ug/L` or `water` reported in `ug/g`) MUST raise a `DimensionalityError` and quarantine the row to `needs_review.csv`.
2. **Mandatory `weight_basis` Governance:**
   - Allowed enum values: **`{dry, wet, not_reported, not_applicable}`**.
   - Every solid or tissue matrix row (`soil`, `sediment`, `dust`, `street_dust`, `tissue`, `fish_muscle`, `plant`) MUST specify `dry` or `wet`. If `not_reported` (or missing/invalid), flag **`MISSING_WEIGHT_BASIS`** and route to `needs_review.csv`.
   - Never merge or convert `dry` and `wet` concentrations unless moisture content is explicitly reported by the source study.
   - Fluid/atmospheric matrices (`water`, `blood`, `serum`, `urine`, `air`) use `not_applicable`.

---

## 3. Censored `<LOD` / `<LOQ` Data Preservation (Helsel Protocol)

- **Strict Prohibition on Naive Substitution:** NEVER substitute `0`, `LOD/2`, or `LOD/sqrt(2)` for non-detect / left-censored values.
- **Required Representation:**
  - Set `is_censored = true` and populate explicit `lod_value` (with `raw_unit`).
  - Keep `standard_value = NaN` (preserved intact for downstream censored methods such as Kaplan–Meier, ROS, or MLE per Helsel).
  - If `is_censored == true` while `lod_value` is missing or non-positive, flag **`CENSORED_WITHOUT_LOD`** and route to `needs_review.csv`.

---

## 4. Toxicological Policy & Authoritative Benchmarks (2021–2025)

**Legacy Trap Warning:** Reject outdated local citations such as old WHO manganese (`400 ug/L`) or old US EPA residential soil lead (`400 ug/g`).

### 4.1 Strict Ban on Lead (`Pb`) Hazard Quotient (`HQ`)

- **NO Hazard Quotient (`HQ`) for Lead (`Pb`):** Lead has **no safe biological threshold** (no oral Reference Dose, `RfD = None`). Any deterministic audit row for `Pb` MUST attach `risk_policy_note = "NO_HQ_FOR_PB_USE_EFSA_BMDL01_AND_LANPHEAR"` and MUST NEVER compute an HQ.
- **Approved Lead Evaluation Benchmarks:**
  - **EFSA BMDL01 (Developmental Neurotoxicity):** `0.50 ug/kg-bw/day` (for Margin of Exposure, MoE).
  - **US CDC (2021) Blood Lead Reference Value (BLRV):** `3.5 ug/dL` (pediatric blood; WHO 2021 clinical management trigger `5.0 ug/dL`).
  - **US EPA (2024) Residential Soil Lead RSL:** `200 ug/g` (single-source) / `100 ug/g` (multi-source co-exposure).
  - **WHO (2022) Drinking-Water Guideline:** `10 ug/L` (provisional; no safe level exists).
  - **Population IQ Modeling:** Use **Lanphear / Crump** log-linear population IQ loss curves strictly for population-level burden estimation, accompanied by an explicit **ecological fallacy caveat** (environmental/population associations never constitute clinical diagnosis of an individual child).

### 4.2 Authoritative US EPA IRIS (2024–2025) & WHO Reference Values

```yaml
toxicity_and_guidelines:
  Pb:
    hq_allowed: false
    risk_policy_note: "NO_HQ_FOR_PB_USE_EFSA_BMDL01_AND_LANPHEAR"
    efsa_bmdl01_ug_kg_day: 0.50
    cdc_2021_blood_ug_dL: 3.5
    who_2021_blood_clinical_ug_dL: 5.0
    us_epa_2024_soil_single_ug_g: 200.0
    us_epa_2024_soil_multi_ug_g: 100.0
    who_2022_water_ug_L: 10.0
    population_iq_model: "Lanphear/Crump (population-level only; ecological fallacy caveat)"
  iAs:
    source: "US EPA IRIS (2025)"
    rfd_mg_kg_day: 6.0e-5
    csf_per_mg_kg_day: 32.0
    who_2022_water_ug_L: 10.0
  Cr_VI:
    source: "US EPA IRIS (2024)"
    rfd_mg_kg_day: 9.0e-4
    csf_per_mg_kg_day: 0.27
    who_2022_water_cr_total_ug_L: 50.0
  BaP:
    source: "US EPA IRIS"
    rfd_mg_kg_day: 3.0e-4
    csf_per_mg_kg_day: 1.0
    who_2022_water_ug_L: 0.7
  Mn:
    source: "US EPA IRIS (non-dietary) & WHO GDWQ (2022)"
    rfd_non_dietary_mg_kg_day: 0.024
    who_2022_water_ug_L: 80.0
  Cd:
    source: "US EPA IRIS (water) & WHO GDWQ (2022)"
    rfd_water_mg_kg_day: 5.0e-4
    who_2022_water_ug_L: 3.0
  Ni:
    source: "US EPA IRIS & WHO GDWQ (2022)"
    rfd_mg_kg_day: 0.02
    who_2022_water_ug_L: 70.0
  PM2_5:
    source: "WHO Global Air Quality Guidelines (2021)"
    who_2021_annual_ug_m3: 5.0
    who_2021_24h_ug_m3: 15.0
```

---

## 5. Quality Appraisal Standards

- **Environmental Exposure Studies** (`water`, `soil`, `sediment`, `dust`, `air`, `fish`, `plant`): Appraise methodological reliability and relevance using **SciRAP** (*Science in Risk Assessment and Policy*).
- **Human & Pediatric Biomonitoring Studies** (`blood`, `serum`, `urine`, `hair`): Appraise risk of bias and confidence in the body of evidence using **NTP OHAT** (*National Toxicology Program Office of Health Assessment and Translation*).

---

## 6. HITL Hard Stop Gate & Sanity Traps

1. **Mandatory HITL Verification (`UNVERIFIED_HITL`):** Every row entering `data/clean_data.csv` MUST have `human_verified == true` after visual inspection of the unmodified source PDF table.
2. **Mandatory Source Traceability (`MISSING_SOURCE_TRACEABILITY`):** Every row MUST record non-empty `source_page` and `source_table`.
3. **Range & Positivity Checks:** For uncensored values, enforce `raw_value >= 0` and `min_val <= raw_value <= max_val` (whenever `min_val` / `max_val` are present).
4. **1,000× Blood Lead Typo Trap (`SUSPECT_1000X_BLOOD_PB_TYPO`):** Any `blood` or `serum` `Pb` value whose normalized concentration exceeds **`150 ug/dL`** (commonly caused by source papers misprinting `mg/dL` instead of `ug/dL`) MUST be flagged `SUSPECT_1000X_BLOOD_PB_TYPO` and quarantined in `data/needs_review.csv`. Never silently divide by 1,000 without original author verification.
5. **Pre-OSF Hard Stop:** Do NOT populate `data/clean_data.csv` or commit source `.pdf` files until OSF preregistration is locked and visual HITL verification is completed.
