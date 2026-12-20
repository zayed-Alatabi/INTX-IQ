# Protocol Deviations Log — INTX-IQ

**Date:** `2026-12-20`  
**Preregistered Protocol:** OSF Preregistration [`10.17605/OSF.IO/CQ3N4`](https://doi.org/10.17605/OSF.IO/CQ3N4)  
**Applies to:** `INTX-IQ` `v0.1.0-alpha` (Phase 1: Dhi Qar Governorate, Iraq — pre-extraction harness)

This log documents transparent, scientifically justified refinements made to the repository implementation relative to the locked OSF preregistration protocol. No extracted study data have been modified because `data/raw_extracted.csv` remains header-only at this stage.

---

## Deviation 1 — Separating Network Retraction Checks from `scripts/audit.py`

- **Change:** Created a standalone manual CLI utility ([`scripts/check_retractions.py`](scripts/check_retractions.py)) to query Crossref `update-to` / retraction metadata with explicit timeouts and graceful offline fallback, writing `data/retraction_check_report.csv`. `scripts/audit.py` remains 100% offline with zero HTTP/network calls.
- **Rationale:** Preserves strict offline determinism and reproducibility in `scripts/audit.py` and GitHub Actions CI. Retraction checks depend on external network availability and mutable upstream metadata and therefore must be executed as a separate, timestamped manual step.

## Deviation 2 — Human-Verified Override for Absent Dispersion Metrics (`dispersion_confirmed_absent_in_source`)

- **Change:** Added boolean column `dispersion_confirmed_absent_in_source` (default `False`). Missing `sample_size_n` or missing dispersion (`raw_sd` and range) quarantines a row by default with `MISSING_SAMPLE_SIZE_OR_DISPERSION`. Only when **both** `human_verified == True` AND `dispersion_confirmed_absent_in_source == True` may the row proceed to `clean_data.csv`, carrying the explicit informational audit flag `DISPERSION_ABSENT_CONFIRMED_IN_SOURCE`.
- **Rationale:** Several peer-reviewed Iraqi local-journal studies legitimately omit standard deviation or sample size in published tables. Requiring explicit visual confirmation prevents silent acceptance of extraction omissions while avoiding permanent loss of otherwise auditable exposure records.

## Deviation 3 — Expanded Provenance, Toxicological Benchmark Guards & Matrix Refinements

- **Change:**
  - Added preregistered schema fields: `analytical_method`, `age_group`, `season`, `proximity_to_oil_activity`, `averaging_time`, `quality_tool`, `quality_tier`, `source_pdf_sha256` (optional/nullable because identical articles downloaded from different repositories may differ in file hash; primary provenance remains `doi_or_url` + `source_page` + `source_table`), `verified_by`, and `verified_at`.
  - Added `hair` (`ug/g`, requiring `weight_basis`) and updated `urine` target unit from `ug/dL` to `ug/L`, with explicit creatinine-adjusted unit parsing (`ug/g_creatinine`) tagged as `CREATININE_ADJUSTED_UNIT`.
  - Implemented strict toxicological benchmark applicability guards so `exceedance_ratio` is set to `NaN` (with explicit `benchmark_status`) whenever a benchmark does not apply:
    - CDC BLRV (`3.5 µg/dL`) restricted to `whole_blood` / `pediatric_whole_blood` only (never `serum` or `plasma`).
    - US EPA 2024 residential soil lead RSL (`200 µg/g`) restricted to `matrix == "soil"` and `weight_basis == "dry"` (never `wet` weight and never `street_dust`/`dust`).
    - WHO 2021 air quality guidelines (`PM2.5`, `PM10`, `NO2`, `SO2`) matched strictly by `averaging_time` (`annual` vs `24h`) and mean metric.
    - WHO 2022 drinking-water guidelines restricted to potable `matrix_subtype` values (`drinking_tap`, `drinking_ro`, `drinking_bottled`, `drinking_well`), never `surface_raw_river`, `groundwater_raw`, or `wastewater`.
  - Renamed verification label from `"Formula-Verified"` to `"Deterministic-Checks-Passed"` to accurately reflect automated verification scope.
  - Added row-level quarantine-by-default isolation, offline DOI/URL regex checking, and offline duplicate/overlap flagging.
- **Rationale:** Eliminates false-positive exceedance ratios, prevents batch-level crashes from malformed cells, and aligns computational outputs strictly with toxicological validity.
