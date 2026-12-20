# INTX-IQ

[![OSF Preregistration](https://img.shields.io/badge/OSF%20Preregistration-10.17605%2FOSF.IO%2FCQ3N4-337AB7)](https://doi.org/10.17605/OSF.IO/CQ3N4)
[![Release](https://img.shields.io/badge/status-v0.1.0--alpha%20(pre--extraction)-amber)](PROTOCOL_DEVIATIONS.md)

**An Open, Scalable Environmental and Pediatric Neurotoxicity Data Registry and Living Systematic Evidence Map (Phase 1: Dhi Qar, Iraq)**

INTX-IQ is an open-source, modular, scalable environmental and pediatric neurotoxicity data registry and living systematic evidence map designed to harmonize peer-reviewed heavy metal, hydrocarbon (PAHs/TPH), and ambient air exposure studies across **Iraq** (expanding to **Basra** and the **Tigris–Euphrates basin**) and **under-monitored regions globally**, using offline deterministic unit auditing (`Python` / `Pint` / `Pandera`) and mandatory human-in-the-loop (HITL) table verification.

> **Current Repository Status — `v0.1.0-alpha` (Pre-Extraction Deterministic Audit Harness):**  
> The OSF preregistration protocol is locked at [https://doi.org/10.17605/OSF.IO/CQ3N4](https://doi.org/10.17605/OSF.IO/CQ3N4). At this release, the repository ships the **schema template (`data/raw_extracted.csv`, currently header-only)**, the **100% offline deterministic auditing pipeline (`scripts/audit.py`)**, the **separate manual Crossref retraction utility (`scripts/check_retractions.py`)**, and the **automated regression test suite (`tests/test_audit.py`)**. No extracted numeric study rows, PRISMA screening logs, or harmonized datasets are committed in this repository yet; all data release entries must pass mandatory HITL visual verification (`human_verified == True` against unmodified source PDF tables). See [`PROTOCOL_DEVIATIONS.md`](PROTOCOL_DEVIATIONS.md) for documented refinements relative to the locked OSF protocol.

---

## Project Scope & Reporting Standards

- **Scalable Living Registry Architecture:** Modular schema, offline deterministic `Pint`/`Pandera` auditing pipeline, and FAIR metadata engineered to scale across Iraqi governorates (expanding to **Basra** and the wider **Tigris–Euphrates basin**) and comparable **under-monitored regions globally**.
- **Phase 1 Pilot Target — Dhi Qar Governorate, Southern Iraq:** Targeted geographic scope includes Nasiriyah, Al-Rifa'i, Al-Gharraf Oil Field & River, Al-Shatrah, Suq Al-Shuyukh, Al-Chibayish, Al-Nasr, and Al-Batha across water, sediment, soil, street dust, ambient air, dietary fish/plant, and human/pediatric biomonitoring matrices. (Screening logs and extracted inventories are maintained outside Git until HITL verification and archival release.)
- **Reporting & Methodological Standards:**
  - **PRISMA 2020** for transparent systematic search and screening reporting (planned for dataset release).
  - **COSTER** (*Conduct of Systematic Reviews in Toxicology and Environmental Health Research*, Whaley et al., 2020, *Environment International*, [https://doi.org/10.1016/j.envint.2020.105926](https://doi.org/10.1016/j.envint.2020.105926)) for structured environmental health evidence synthesis.
- **Adapted Quality Appraisal for Exposure-Only Studies:**
  - **SciRAP** (*Science in Risk Assessment and Policy*) is used for **environmental exposure studies** (`water`, `soil`, `sediment`, `dust`, `street_dust`, `air`, `fish_muscle`, `plant`), scoring sampling, analytical method, QA/QC, and reporting reliability domains while marking toxicity/outcome-only domains as **`Not Applicable`**.
  - **NTP OHAT** (*National Toxicology Program Office of Health Assessment and Translation*) is used for **human and pediatric biomonitoring studies** (`blood`, `serum`, `urine`, `hair`), scoring exposure characterization, analytical reliability, recruitment/selection, and reporting domains while marking clinical outcome/confounding-adjustment domains as **`Not Applicable`** for descriptive concentration-only studies.
- **No Copyrighted PDFs in Git:** Original source PDFs are strictly excluded via `.gitignore` (`raw_pdfs/`, `*.pdf`).

---

## Dual Licensing

INTX-IQ uses a standard open-science dual license:

- **Code, Pipelines & Tests (`scripts/`, `tests/`, `.github/`):** Licensed under the **MIT License** ([`LICENSE`](LICENSE)).
- **Harmonized Datasets, Screening Logs & Documentation (`data/`):** Once released, licensed under the **Creative Commons Attribution 4.0 International License (CC-BY 4.0)** ([`LICENSE-DATA`](LICENSE-DATA)).

---

## AI-Assisted Screening vs. Mandatory Human-in-the-Loop (HITL) Verification

- **AI-Assisted Scope:** Automated APIs and AI tooling assist only with bilingual bibliographic discovery, deduplication, metadata checking, audit-flag triage, and deterministic software/schema validation.
- **Offline Determinism:** [`scripts/audit.py`](scripts/audit.py) makes **zero live network/HTTP calls**. Retraction and update checks against Crossref are intentionally isolated in the manual CLI utility [`scripts/check_retractions.py`](scripts/check_retractions.py), which handles timeouts and offline environments gracefully.
- **Mandatory HITL Hard Stop Gate:** No numeric concentration may enter `data/clean_data.csv` with `verification_status == "Deterministic-Checks-Passed"` unless:
  1. A human reviewer has visually confirmed the value, unit, matrix, subtype, and sample size against the original unmodified PDF table (`human_verified == True`).
  2. Full provenance is recorded (`source_page` and `source_table`; `source_pdf_sha256` is optional/nullable because identical articles from different repositories may differ in file hash).
  3. The row passes all row-level deterministic `Pint` dimensional-isolation checks, numeric bound checks, duplicate checks, and `Pandera` output schema validation in [`scripts/audit.py`](scripts/audit.py).
- **Row-Level Quarantine-by-Default:** Each row is parsed and validated independently so a single malformed cell (such as `"<0.5"` inside `raw_value` or a malformed boolean) NEVER crashes a batch. Failing rows are routed individually to `data/needs_review.csv` with structured reason codes, while valid rows proceed to `data/clean_data.csv`.
- **Missing Sample Size / Dispersion Override:** Rows missing `sample_size_n` or dispersion (`raw_sd` and range) quarantine by default (`MISSING_SAMPLE_SIZE_OR_DISPERSION`). Only when both `human_verified == True` and `dispersion_confirmed_absent_in_source == True` may the row pass into `clean_data.csv` with the explicit audit flag `DISPERSION_ABSENT_CONFIRMED_IN_SOURCE`.

---

## Toxicological Policy & Benchmark Applicability Guards

All deterministic threshold comparisons and risk-assessment guardrails adhere to [`.agents/skills/dhiqar-standards/SKILL.md`](.agents/skills/dhiqar-standards/SKILL.md):

- **Strict Ban on Hazard Quotient (`HQ`) for Lead (`Pb`):** Because lead has no safe biological threshold (no oral RfD), INTX-IQ **prohibits** computing `HQ` for `Pb`. Instead, lead exposure is evaluated via:
  - **EFSA BMDL01:** `0.50 µg/kg-bw/day` (developmental neurotoxicity)
  - **US CDC (2021) Blood Lead Reference Value (BLRV):** `3.5 µg/dL` — **applied strictly to `whole_blood` / `pediatric_whole_blood` only** (never `serum` or `plasma`; tagged `BENCHMARK_NOT_APPLICABLE_SERUM_LEAD`)
  - **US EPA (2024) Residential Soil Lead RSL:** `200 µg/g` dry weight (single-source) / `100 µg/g` (multi-source) — **applied strictly to `matrix == "soil"` with `weight_basis == "dry"` only** (never `wet` weight and never `street_dust`/`dust`)
  - **WHO (2022) Drinking-Water Guideline:** `10 µg/L` — **applied strictly to potable `matrix_subtype` values** (`drinking_tap`, `drinking_ro`, `drinking_bottled`, `drinking_well`), never `surface_raw_river`, `groundwater_raw`, or `wastewater`
  - **Lanphear / Crump Population IQ Dose–Response Curves:** Applied strictly for population-level burden estimation with an explicit **ecological fallacy caveat** (never for individual clinical diagnosis).
- **US EPA IRIS (2024–2025) & WHO Reference Benchmarks:**
  - **Inorganic Arsenic (`iAs`):** `RfD = 6e-5 mg/kg-day`, `CSF = 32 (mg/kg-day)^-1`
  - **Hexavalent Chromium (`Cr(VI)`):** `RfD = 9e-4 mg/kg-day`, `CSF = 0.27 (mg/kg-day)^-1`
  - **Benzo[a]pyrene (`BaP`):** `RfD = 3e-4 mg/kg-day`, `CSF = 1 (mg/kg-day)^-1`
  - **Manganese (`Mn`, non-dietary):** `RfD = 0.024 mg/kg-day`; WHO (2022) potable drinking water `80 µg/L`
  - **Cadmium (`Cd`):** `RfD = 5e-4 mg/kg-day` (water); WHO (2022) potable drinking water `3 µg/L`
  - **Nickel (`Ni`):** `RfD = 0.02 mg/kg-day`; WHO (2022) potable drinking water `70 µg/L`
  - **Ambient Air (WHO 2021):** `PM2.5` (`5 µg/m³` annual / `15 µg/m³` 24h), `PM10` (`15 µg/m³` annual / `45 µg/m³` 24h), `NO2` (`10 µg/m³` annual / `25 µg/m³` 24h), `SO2` (`40 µg/m³` 24h) — matched strictly by `averaging_time` and mean metric. Air `ppm`/`ppb` is rejected (`DimensionalityError`).
- **Matrix-Specific Biomonitoring Units:**
  - `hair` → `ug/g` (requires `weight_basis` `dry` or `wet`)
  - `urine` → `ug/L` (creatinine-adjusted units such as `ug/g_creatinine` are preserved cleanly and tagged `CREATININE_ADJUSTED_UNIT`)
- **Censored `<LOD` Data Preservation (Helsel):** Left-censored non-detect measurements (`<LOD` / `<LOQ`) are preserved intact via `is_censored = True` and explicit `lod_value` (`standard_value = NaN`, independent `standard_lod`) for proper censored statistical methods (Kaplan–Meier / ROS / MLE). Naive substitution (`0` or `LOD/2`) is strictly prohibited.

---

## Repository Structure & Verification

```text
.
├── .agents/skills/dhiqar-standards/SKILL.md   # Binding v2.0 methodological & toxicological standard
├── .github/workflows/ci.yml                   # Automated offline pytest CI (Python 3.12)
├── data/
│   └── raw_extracted.csv                      # Canonical header-only schema template (pre-extraction)
├── scripts/
│   ├── __init__.py
│   ├── audit.py                               # Offline deterministic Pint + Pandera auditing pipeline
│   └── check_retractions.py                   # Standalone manual Crossref retraction check CLI
├── tests/
│   └── test_audit.py                          # Expanded regression test suite
├── CITATION.cff                               # Software citation metadata + OSF protocol reference
├── PROTOCOL_DEVIATIONS.md                     # Transparent deviations log vs OSF preregistration
├── .zenodo.json                               # Zenodo FAIR software archive metadata (dual-license note)
├── LICENSE                                    # MIT License (code)
├── LICENSE-DATA                               # CC-BY 4.0 License (future datasets)
└── requirements.txt                           # Pinned Python dependencies
```

### Running the Offline Audit & Test Suite

```bash
pip install -r requirements.txt
pytest -v
python scripts/audit.py --input data/raw_extracted.csv --output-dir data
```

### Running the Standalone Retraction Checker (Manual / Networked)

```bash
python scripts/check_retractions.py --input data/raw_extracted.csv --output data/retraction_check_report.csv
```

---

## Citation

If you use this auditing pipeline, please cite it using [`CITATION.cff`](CITATION.cff) or `.zenodo.json`. To cite the preregistered protocol, reference OSF DOI [`10.17605/OSF.IO/CQ3N4`](https://doi.org/10.17605/OSF.IO/CQ3N4).
