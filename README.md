# INTX-IQ

[![OSF Preregistration](https://img.shields.io/badge/OSF%20Preregistration-10.17605%2FOSF.IO%2FCQ3N4-337AB7)](https://doi.org/10.17605/OSF.IO/CQ3N4)
[![Release](https://img.shields.io/badge/release-v0.2.0--phase1%20(Dhi%20Qar)-1f883d)](PROTOCOL_DEVIATIONS.md)
[![CI](https://github.com/zayed-Alatabi/INTX-IQ/actions/workflows/ci.yml/badge.svg)](https://github.com/zayed-Alatabi/INTX-IQ/actions/workflows/ci.yml)

**An Open, Scalable Environmental and Pediatric Neurotoxicity Data Registry and Living Systematic Evidence Map (Phase 1: Dhi Qar Governorate, Southern Iraq)**

INTX-IQ is an open-source, modular, scalable environmental and pediatric neurotoxicity data registry and living systematic evidence map designed to audit and harmonize peer-reviewed heavy metal, hydrocarbon (PAHs/TPH), and ambient air exposure studies across **Iraq** (Phase 1: **Dhi Qar Governorate**; deferred expansion to **Basra** in `v2.0` and the **Tigris–Euphrates basin** in `v3.0`) and **under-monitored regions globally**, using 100% offline deterministic unit auditing (`Python` / `Pint` / `Pandera`) and mandatory human-in-the-loop (HITL) visual table verification.

> **Current Repository Status — `v0.2.0-phase1` (Phase 1 Dhi Qar Audited Registry & HITL Pipeline, `2026-12-27`):**  
> Locked OSF preregistration: [https://doi.org/10.17605/OSF.IO/CQ3N4](https://doi.org/10.17605/OSF.IO/CQ3N4).  
> Of **31 Dhi Qar full-text studies assessed** in [`data/dq_registry.csv`](data/dq_registry.csv) (`0` pending review, `0` awaiting author reply after closing the correspondence window), strict analytical QA/QC and PRISMA 2020 screening reveal a severe local **"Toxic Evidence Desert"**: **28 studies (90.3%)** are definitively excluded (`22` QA/QC failure incl. `3` no author reply, `3` data/paper integrity failure, `3` out of scope), **2 studies (6.5%)** remain conditional with documented gaps in [`data/needs_review.csv`](data/needs_review.csv) (`INTX-DQ-017`, `INTX-DQ-019`), and only **1 study (3.2%, `INTX-DQ-010`, Grmasha et al., 2023)** currently holds fully HITL-verified rows in [`data/clean_data.csv`](data/clean_data.csv) (`2` clean rows). Zero automated or unverified rows are allowed into `data/clean_data.csv`. See [`PROTOCOL_DEVIATIONS.md`](PROTOCOL_DEVIATIONS.md) for all documented refinements (including **Protocol Amendment v1.1**).

---

## PRISMA 2020 Flow Diagram — Study-Level Screening (Phase 1: Dhi Qar)

Generated directly from the official **PRISMA 2020** flow-diagram tool (Haddaway et al., 2022) using [`data/prisma2020_official_upload.csv`](data/prisma2020_official_upload.csv). Vector version: [`figures/prisma_2020_dhiqar_phase1.svg`](figures/prisma_2020_dhiqar_phase1.svg).

![INTX-IQ Phase 1 Dhi Qar PRISMA 2020 Flow Diagram](figures/prisma_2020_dhiqar_phase1.png)

> **Unit of Counting Note:** The PRISMA 2020 diagram above tracks **bibliographic records and full-text studies** (`814` identified → `670` screened → `31` assessed → `28` definitively excluded, `2` conditional in `needs_review.csv`, `1` fully HITL-verified in `clean_data.csv`). Row-level concentration measurements are tracked separately in the deterministic audit table below to avoid conflating studies with measurement rows.

---

## Row-Level Deterministic Audit Reconciliation (Dhi Qar Only — `2026-12-27`)

| Level / Metric | Count | Authoritative File |
|---|---:|---|
| **Study-Level:** Full-text studies assessed (`PRISMA 2020`) | **31** (`28` excl. / `2` cond. / `1` verified) | [`data/dq_registry.csv`](data/dq_registry.csv), [`data/prisma_counts.json`](data/prisma_counts.json) |
| **Row-Level (Active Repo):** Exposure rows staged for `audit.py` | **128** | [`data/raw_extracted.csv`](data/raw_extracted.csv) (`64` visually audited + `64` water spot-check candidates) |
| **Row-Level (Verified):** HITL-verified clean rows (`human_verified == True`) | **2** | [`data/clean_data.csv`](data/clean_data.csv) (`INTX-DQ-010`: water `BaP`, sediment `Σ16 PAHs` — manual audit, separate from auto-text quarantine) |
| **Row-Level (Quarantined):** Needs-Review / HITL-pending rows | **126** | [`data/needs_review.csv`](data/needs_review.csv) (`INTX-DQ-002`, `008`, `010`, `017`, `019`, `029`; `human_verified == False`) |
| **Row-Level (PAH Quarantine):** Excluded automated PAH text-extraction rows | **4** | [`data/pahs_quarantine_2026.csv`](data/pahs_quarantine_2026.csv) |
| **Row-Level (Frozen v1 Audit):** Zero-based reconciliation of locked v1 dump | **750 = 64 + 493 + 193** | [`data/dhiqar_package_manifest.json`](data/dhiqar_package_manifest.json) (`64` Dhi Qar water candidates + `493` quarantined + `193` Basra rows deferred to `v2.0`) |
| **Verification:** Offline regression tests (`Python 3.12`) | **19 / 19 passing** | [`tests/test_audit.py`](tests/test_audit.py) |

---

## Project Scope & Reporting Standards

- **Scalable Living Registry Architecture:** Modular schema (`dataset_track` separation for `heavy_metals` vs `pahs_verified`), offline deterministic `Pint`/`Pandera` auditing pipeline, and FAIR metadata engineered to scale from **Dhi Qar** (`v1`) to **Basra** (`v2.0`), the **Tigris–Euphrates basin** (`v3.0`), and comparable under-monitored regions globally.
- **Phase 1 Pilot Target — Dhi Qar Governorate, Southern Iraq:** Covers Nasiriyah, Al-Rifa'i, Al-Gharraf Oil Field & River, Al-Shatrah, Suq Al-Shuyukh, Al-Chibayish, Al-Islah, and Al-Batha across water, sediment, soil, street dust, ambient air, dietary fish/plant, and human/pediatric biomonitoring matrices.
- **Reporting & Methodological Standards:**
  - **PRISMA 2020** with **Protocol Amendment v1.1** (dual-source identification combining manual local Iraqi journal harvesting with OpenAlex gap-discovery radar for journals missing OpenAlex abstracts).
  - **COSTER** (*Conduct of Systematic Reviews in Toxicology and Environmental Health Research*, Whaley et al., 2020, *Environment International*, [https://doi.org/10.1016/j.envint.2020.105926](https://doi.org/10.1016/j.envint.2020.105926)).
- **Adapted Quality Appraisal for Exposure-Only Studies:**
  - **SciRAP** for **environmental exposure studies** (`water`, `soil`, `sediment`, `dust`, `street_dust`, `air`, `fish_muscle`, `plant`), marking toxicity/outcome-only domains as **`Not Applicable`**.
  - **NTP OHAT** for **human and pediatric biomonitoring studies** (`blood`, `serum`, `urine`, `hair`), marking clinical outcome/confounding-adjustment domains as **`Not Applicable`** for descriptive concentration-only studies.
- **No Copyrighted PDFs or Private Links in Git:** Source PDFs, credentials (`.env`), scratch outputs (`scratch/`), and private cloud sync logs are strictly excluded via [`.gitignore`](.gitignore).

---

## Dual Licensing

INTX-IQ uses a standard open-science dual license:

- **Code, Pipelines & Tests (`scripts/`, `tests/`, `.github/`):** Licensed under the **MIT License** ([`LICENSE`](LICENSE)).
- **Harmonized Datasets, Screening Logs & Documentation (`data/`):** Licensed under the **Creative Commons Attribution 4.0 International License (CC-BY 4.0)** ([`LICENSE-DATA`](LICENSE-DATA)).

---

## AI-Assisted Screening vs. Mandatory Human-in-the-Loop (HITL) Verification

- **AI-Assisted Scope:** Automated APIs and open-weight reranking (`BAAI/bge-reranker-v2-m3`) assist strictly with bilingual bibliographic discovery, deduplication (`rapidfuzz`), metadata verification, and audit-flag triage — never with unverified numeric promotion.
- **Offline Determinism:** [`scripts/audit.py`](scripts/audit.py) makes **zero live network/HTTP calls**. Crossref retraction checks are isolated in the standalone manual CLI [`scripts/check_retractions.py`](scripts/check_retractions.py).
- **Mandatory HITL Hard Stop Gate:** No numeric concentration enters [`data/clean_data.csv`](data/clean_data.csv) with `verification_status == "Deterministic-Checks-Passed"` unless:
  1. A human reviewer has visually confirmed the value, unit, matrix, subtype, and sample size against the unmodified source PDF table (`human_verified == True`).
  2. Full provenance is recorded (`source_page` and `source_table`; `source_pdf_sha256` optional/nullable).
  3. The row passes all deterministic `Pint` dimensional-isolation checks, numeric bound checks, duplicate checks, and `Pandera` output schema validation in [`scripts/audit.py`](scripts/audit.py).
- **Row-Level Quarantine-by-Default:** Malformed cells (e.g., inline `"<0.5"` inside `raw_value`) quarantine only the offending row to [`data/needs_review.csv`](data/needs_review.csv) with structured reason codes without crashing the batch.
- **Missing Sample Size / Dispersion Override:** Rows missing `sample_size_n` or dispersion (`raw_sd` and range) quarantine by default (`MISSING_SAMPLE_SIZE_OR_DISPERSION`). Only when both `human_verified == True` and `dispersion_confirmed_absent_in_source == True` may the row pass with informational flag `DISPERSION_ABSENT_CONFIRMED_IN_SOURCE`.

---

## Toxicological Policy & Benchmark Applicability Guards

All deterministic threshold comparisons adhere to [`.agents/skills/dhiqar-standards/SKILL.md`](.agents/skills/dhiqar-standards/SKILL.md):

- **Strict Ban on Hazard Quotient (`HQ`) for Lead (`Pb`):** Lead has no safe biological threshold (no oral RfD). Every `Pb` row carries `risk_policy_note = "NO_HQ_FOR_PB_USE_EFSA_BMDL01_AND_LANPHEAR"` and never computes an HQ:
  - **EFSA BMDL01:** `0.50 µg/kg-bw/day` (developmental neurotoxicity)
  - **US CDC (2021) BLRV:** `3.5 µg/dL` — **applied strictly to `whole_blood` / `pediatric_whole_blood` only** (never `serum`/`plasma`; tagged `BENCHMARK_NOT_APPLICABLE_SERUM_LEAD`)
  - **US EPA (2024) Residential Soil Lead RSL:** `200 µg/g` dry weight (single-source) / `100 µg/g` (multi-source) — **applied strictly to `matrix == "soil"` with `weight_basis == "dry"` only** (never `wet` weight or `street_dust`/`dust`)
  - **WHO (2022) Drinking-Water Guideline:** `10 µg/L` — **applied strictly to potable `matrix_subtype` values** (`drinking_tap`, `drinking_ro`, `drinking_bottled`, `drinking_well`), never `surface_raw_river`, `groundwater_raw`, or `wastewater`
  - **Lanphear / Crump Population IQ Curves:** Population-level burden estimation only, with an explicit **ecological fallacy caveat** (never individual clinical diagnosis).
- **US EPA IRIS (2024–2025) & WHO Reference Benchmarks:**
  - **Inorganic Arsenic (`iAs`):** `RfD = 6e-5 mg/kg-day`, `CSF = 32 (mg/kg-day)^-1`
  - **Hexavalent Chromium (`Cr(VI)`):** `RfD = 9e-4 mg/kg-day`, `CSF = 0.27 (mg/kg-day)^-1`
  - **Benzo[a]pyrene (`BaP`):** `RfD = 3e-4 mg/kg-day`, `CSF = 1 (mg/kg-day)^-1`
  - **Manganese (`Mn`, non-dietary):** `RfD = 0.024 mg/kg-day`; WHO (2022) potable drinking water `80 µg/L`
  - **Cadmium (`Cd`):** `RfD = 5e-4 mg/kg-day` (water); WHO (2022) potable drinking water `3 µg/L`
  - **Nickel (`Ni`):** `RfD = 0.02 mg/kg-day`; WHO (2022) potable drinking water `70 µg/L`
  - **Ambient Air (WHO 2021):** `PM2.5` (`5`/`15 µg/m³`), `PM10` (`15`/`45 µg/m³`), `NO2` (`10`/`25 µg/m³`), `SO2` (`40 µg/m³` 24h) — matched strictly by `averaging_time`; volumetric air `ppm`/`ppb` raises `DimensionalityError`.
- **Censored `<LOD` Data Preservation (Helsel):** Preserved via `is_censored = True` and explicit `lod_value` (`standard_value = NaN`, independent `standard_lod`). Naive `0` or `LOD/2` substitution is strictly prohibited.

---

## Repository Structure & Verification

```text
.
├── .agents/skills/dhiqar-standards/SKILL.md   # Binding v2.0 methodological & toxicological standard
├── .github/workflows/ci.yml                   # Automated offline pytest + audit reproducibility CI (Python 3.12)
├── data/
│   ├── dq_registry.csv                        # 31-study Phase 1 Dhi Qar PRISMA screening & QA/QC registry
│   ├── raw_extracted.csv                      # 128 staged exposure rows (input to scripts/audit.py)
│   ├── clean_data.csv                         # Deterministic-Checks-Passed HITL-verified output (2 rows)
│   ├── needs_review.csv                       # Quarantined / HITL-pending rows with structured audit flags (126 rows)
│   ├── prisma_counts.json                     # Reconciled PRISMA 2020 & zero-based re-audit counts
│   ├── prisma2020_official_upload.csv         # Official PRISMA 2020 Shiny App input CSV
│   ├── dhiqar_candidates_summary.csv          # Summary ranges for 64 Dhi Qar water spot-check candidates
│   ├── dhiqar_package_manifest.json           # SHA-256 checksums & 750-row zero-based reconciliation manifest
│   └── pahs_quarantine_2026.csv               # 4 quarantined PAH text-extraction rows (excluded from synthesis)
├── figures/
│   ├── prisma_2020_dhiqar_phase1.png          # Official PRISMA 2020 study-level flow diagram (300 DPI PNG)
│   └── prisma_2020_dhiqar_phase1.svg          # Official PRISMA 2020 study-level flow diagram (vector SVG)
├── scripts/
│   ├── __init__.py
│   ├── audit.py                               # Offline deterministic Pint + Pandera auditing pipeline
│   ├── check_retractions.py                   # Standalone manual Crossref retraction check CLI
│   └── rename_dq_pdfs.py                      # Safe local PDF naming utility (PDFs remain gitignored)
├── tests/
│   └── test_audit.py                          # 19-test offline regression suite
├── CITATION.cff                               # Software citation metadata + OSF protocol reference
├── PROTOCOL_DEVIATIONS.md                     # Transparent deviations & Protocol Amendment v1.1 log
├── .zenodo.json                               # Zenodo FAIR archive metadata (MIT code / CC-BY-4.0 data)
├── LICENSE                                    # MIT License (code)
├── LICENSE-DATA                               # CC-BY 4.0 License (datasets)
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

If you use this auditing pipeline or Phase 1 Dhi Qar registry, please cite it using [`CITATION.cff`](CITATION.cff) or `.zenodo.json`. To cite the preregistered protocol, reference OSF DOI [`10.17605/OSF.IO/CQ3N4`](https://doi.org/10.17605/OSF.IO/CQ3N4).
