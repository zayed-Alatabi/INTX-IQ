# INTX-IQ

**Iraq NeuroToxicity Exposure Registry — Dhi Qar Open Harmonized Dataset & Deterministic Auditing Pipeline**

Open-source, auditable environmental and pediatric neurotoxicity data registry harmonizing peer-reviewed heavy metal, hydrocarbon (PAHs/TPH), and ambient air exposure studies from **Dhi Qar Governorate, southern Iraq**, using deterministic unit auditing (`Python` / `Pint` / `Pandera`) and mandatory human-in-the-loop (HITL) table verification.

> **Current Status — Hard Stop Active:** `data/raw_extracted.csv` contains the canonical schema header only. No numeric study results are populated into `data/clean_data.csv` until OSF preregistration is complete and every extracted table cell passes visual HITL verification against the unmodified source PDF.

---

## Project Scope

- **Geographic Core:** Dhi Qar Governorate, southern Iraq (Nasiriyah, Al-Rifa'i, Al-Gharraf Oil Field & River, Al-Shatrah, Suq Al-Shuyukh, Al-Chibayish, Al-Nasr, and Al-Batha).
- **Evidence Inventory:** Built around **16 Tier-1 auditable Dhi Qar studies** prioritized within an **88-study screened inventory** (PRISMA 2020 screening log, live DOI verification, and full-text audit flags across water, sediment, soil, street dust, ambient air, dietary fish/plant, and human/pediatric biomonitoring matrices).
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
│   └── raw_extracted.csv                      # Canonical header-only template (pre-OSF Hard Stop)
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
