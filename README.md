# INTX-IQ

[![OSF Preregistration](https://img.shields.io/badge/OSF%20Preregistration-10.17605%2FOSF.IO%2FCQ3N4-337AB7)](https://doi.org/10.17605/OSF.IO/CQ3N4)

**An Open, Scalable Environmental and Pediatric Neurotoxicity Data Registry and Living Systematic Evidence Map (Phase 1: Dhi Qar, Iraq)**

INTX-IQ is an open-source, modular, scalable environmental and pediatric neurotoxicity data registry and living systematic evidence map designed to harmonize peer-reviewed heavy metal, hydrocarbon (PAHs/TPH), and ambient air exposure studies across **Iraq** (expanding to **Basra** and the **Tigris–Euphrates basin**) and **under-monitored regions globally**, using deterministic unit auditing (`Python` / `Pint` / `Pandera`) and mandatory human-in-the-loop (HITL) table verification.

> **Preregistration Status — Hard Stop Officially Lifted (`DOI: 10.17605/OSF.IO/CQ3N4`):** The OSF preregistration protocol is locked at [https://doi.org/10.17605/OSF.IO/CQ3N4](https://doi.org/10.17605/OSF.IO/CQ3N4), officially lifting the pre-preregistration Hard Stop. Data extraction into `data/raw_extracted.csv` and audited release into `data/clean_data.csv` proceed strictly under the mandatory HITL visual verification gate (`human_verified == True` against unmodified source PDF tables).

---

## Project Scope

- **Scalable Living Registry Architecture:** Modular schema, deterministic `Pint`/`Pandera` auditing pipeline, and FAIR packaging engineered to scale across Iraqi governorates (expanding to **Basra** and the wider **Tigris–Euphrates basin**) and comparable **under-monitored regions globally**.
- **Phase 1 Pilot — Dhi Qar Governorate, Southern Iraq:** Explicitly designated as **Phase 1 Pilot** (Nasiriyah, Al-Rifa'i, Al-Gharraf Oil Field & River, Al-Shatrah, Suq Al-Shuyukh, Al-Chibayish, Al-Nasr, and Al-Batha), anchored on **16 Tier-1 auditable studies within an 88-study screened inventory** (PRISMA 2020 screening log, live DOI verification, and full-text audit flags across water, sediment, soil, street dust, ambient air, dietary fish/plant, and human/pediatric biomonitoring matrices).
- **Quality Appraisal Frameworks:** Environmental exposure studies are appraised using **SciRAP**; human and pediatric biomonitoring studies are appraised using **NTP OHAT**, alongside **PRISMA 2020** and **COSTER** reporting standards.
- **No Copyrighted PDFs in Git:** Original source PDFs are strictly excluded via `.gitignore` (`raw_pdfs/`, `*.pdf`).

---

## Dual Licensing

INTX-IQ uses a standard open-science dual license:

- **Code, Pipelines & Tests (`scripts/`, `tests/`, `.github/`):** Licensed under the **MIT License** ([`LICENSE`](LICENSE)).
- **Harmonized Datasets, Screening Logs & Documentation (`data/`):** Licensed under the **Creative Commons Attribution 4.0 International License (CC-BY 4.0)** ([`LICENSE-DATA`](LICENSE-DATA)).

---

## AI-Assisted Screening vs. Mandatory Human-in-the-Loop (HITL) Verification

- **AI-Assisted Scope:** Automated APIs and AI tooling assist strictly with bilingual bibliographic discovery (OpenAlex, PubMed, Crossref, IASJ, Iraqi MoHESR RMS), deduplication, metadata verification, audit-flag triage, and deterministic software/schema validation.
- **Mandatory HITL Hard Stop Gate:** No numeric concentration may enter `data/clean_data.csv` unless:
  1. A human reviewer has visually confirmed the value, unit, matrix, and sample size against the original unmodified PDF table (`human_verified == True`).
  2. Full provenance is recorded (`source_page` and `source_table`).
  3. The row passes all deterministic `Pint` dimensional-isolation checks and `Pandera` schema/sanity gates in [`scripts/audit.py`](scripts/audit.py).
- **Quarantine-by-Default:** Any unverified row, missing `weight_basis` on solid/tissue matrices, cross-matrix unit mismatch, `<LOD` row without `lod_value`, or suspected 1,000× blood-lead typo (`> 150 µg/dL`) is automatically routed to `data/needs_review.csv` rather than silently imputed or altered.

---

## Toxicological Policy

All deterministic threshold comparisons and risk-assessment guardrails adhere to the binding rules encoded in [`.agents/skills/dhiqar-standards/SKILL.md`](.agents/skills/dhiqar-standards/SKILL.md):

- **Strict Ban on Hazard Quotient (`HQ`) for Lead (`Pb`):** Because lead has no safe biological threshold (no oral RfD), INTX-IQ **prohibits** computing `HQ` for `Pb`. Instead, lead exposure is evaluated via:
  - **EFSA BMDL01:** `0.50 µg/kg-bw/day` (developmental neurotoxicity)
  - **US CDC (2021) Blood Lead Reference Value (BLRV):** `3.5 µg/dL` (pediatric blood)
  - **US EPA (2024) Residential Soil Lead RSL:** `200 µg/g` (single-source) / `100 µg/g` (multi-source)
  - **WHO (2022) Drinking-Water Guideline:** `10 µg/L`
  - **Lanphear / Crump Population IQ Dose–Response Curves:** Applied strictly for population-level burden estimation with an explicit **ecological fallacy caveat** (never for individual clinical diagnosis).
- **US EPA IRIS (2024–2025) & WHO Reference Benchmarks:**
  - **Inorganic Arsenic (`iAs`):** `RfD = 6e-5 mg/kg-day`, `CSF = 32 (mg/kg-day)^-1`
  - **Hexavalent Chromium (`Cr(VI)`):** `RfD = 9e-4 mg/kg-day`, `CSF = 0.27 (mg/kg-day)^-1`
  - **Benzo[a]pyrene (`BaP`):** `RfD = 3e-4 mg/kg-day`, `CSF = 1 (mg/kg-day)^-1`
  - **Manganese (`Mn`, non-dietary):** `RfD = 0.024 mg/kg-day`; WHO (2022) drinking water `80 µg/L`
  - **Cadmium (`Cd`):** `RfD = 5e-4 mg/kg-day` (water); WHO (2022) drinking water `3 µg/L`
  - **Nickel (`Ni`):** `RfD = 0.02 mg/kg-day`; WHO (2022) drinking water `70 µg/L`
  - **Fine Particulate Matter (`PM2.5`):** WHO (2021) annual guideline `5 µg/m3`
- **Censored `<LOD` Data Preservation (Helsel):** Left-censored non-detect measurements (`<LOD` / `<LOQ`) are preserved intact via `is_censored = True` and explicit `lod_value` (`standard_value = NaN`) for proper censored statistical methods (Kaplan–Meier / ROS / MLE). Naive substitution (`0` or `LOD/2`) is strictly prohibited.

---

## Repository Structure & Verification

```text
.
├── .agents/skills/dhiqar-standards/SKILL.md   # Binding v2.0 methodological & toxicological standard
├── .github/workflows/ci.yml                   # Automated pytest CI (Python 3.11)
├── data/
│   └── raw_extracted.csv                      # Canonical schema template (HITL-gated extraction; OSF DOI locked)
├── scripts/
│   ├── __init__.py
│   └── audit.py                               # Deterministic Pint + Pandera auditing pipeline
├── tests/
│   └── test_audit.py                          # Regression test suite
├── CITATION.cff                               # Citation metadata
├── .zenodo.json                               # Zenodo FAIR archive metadata
├── LICENSE                                    # MIT License (code)
├── LICENSE-DATA                               # CC-BY 4.0 License (data)
└── requirements.txt                           # Python dependencies
```

### Running the Regression Suite Locally

```bash
pip install -r requirements.txt
pytest -v
```

---

## Citation

If you use this auditing pipeline, protocol, or future harmonized dataset, please cite it using [`CITATION.cff`](CITATION.cff) or `.zenodo.json`.
