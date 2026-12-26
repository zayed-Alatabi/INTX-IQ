# Protocol Deviations Log — INTX-IQ

**Last Updated:** `2026-12-26`  
**Preregistered Protocol:** OSF Preregistration [`10.17605/OSF.IO/CQ3N4`](https://doi.org/10.17605/OSF.IO/CQ3N4)  
**Applies to:** `INTX-IQ` `v0.2.0-phase1` (Phase 1: Dhi Qar Governorate, Southern Iraq)

This log documents transparent, scientifically justified refinements made to the repository implementation relative to the locked OSF preregistration protocol.

---

## Deviation 1 — Separating Network Retraction Checks from `scripts/audit.py` (`2026-12-20`)

- **Change:** Created a standalone manual CLI utility ([`scripts/check_retractions.py`](scripts/check_retractions.py)) to query Crossref `update-to` / retraction metadata with explicit timeouts and graceful offline fallback, writing `data/retraction_check_report.csv`. `scripts/audit.py` remains 100% offline with zero HTTP/network calls.
- **Rationale:** Preserves strict offline determinism and reproducibility in `scripts/audit.py` and GitHub Actions CI. Retraction checks depend on external network availability and mutable upstream metadata and therefore must be executed as a separate, timestamped manual step.

## Deviation 2 — Human-Verified Override for Absent Dispersion Metrics (`dispersion_confirmed_absent_in_source`, `2026-12-20`)

- **Change:** Added boolean column `dispersion_confirmed_absent_in_source` (default `False`). Missing `sample_size_n` or missing dispersion (`raw_sd` and range) quarantines a row by default with `MISSING_SAMPLE_SIZE_OR_DISPERSION`. Only when **both** `human_verified == True` AND `dispersion_confirmed_absent_in_source == True` may the row proceed to `clean_data.csv`, carrying the explicit informational audit flag `DISPERSION_ABSENT_CONFIRMED_IN_SOURCE`.
- **Rationale:** Several peer-reviewed Iraqi local-journal studies legitimately omit standard deviation or sample size in published tables. Requiring explicit visual confirmation prevents silent acceptance of extraction omissions while avoiding permanent loss of otherwise auditable exposure records.

## Deviation 3 — Expanded Provenance, Toxicological Benchmark Guards & Matrix Refinements (`2026-12-20`)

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

## Deviation 4 — Protocol Amendment v1.1: Dual-Source PRISMA 2020 Identification & `dataset_track` Separation (`2026-12-24` / `2026-12-26`)

- **Change:**
  - Formalized dual-source PRISMA 2020 identification combining the locked 31-study local/regional + international Dhi Qar registry (`data/dq_registry.csv`) with a supplementary OpenAlex gap-discovery radar (`2017–2026`) ranked solely for human triage (`BAAI/bge-reranker-v2-m3`, zero automated PDF extraction), flagging Iraqi journals lacking OpenAlex abstracts (`abstract_missing_in_openalex = True`).
  - Added `dataset_track` (`heavy_metals` vs `pahs_verified`) to `data/raw_extracted.csv` (preserved automatically by `scripts/audit.py`) to keep heavy-metal records cleanly separated from PAH records.
  - Quarantined 4 unverified/foreign/unit-mismatched PAH text-fallback rows into `data/pahs_quarantine_2026.csv`.
- **Rationale:** Prevents silent loss of Iraqi local-journal publications missing indexed abstracts in global bibliographic databases, while maintaining strict separation between metal and hydrocarbon evidence tracks.

## Deviation 5 — Zero-Based Re-Audit & Geographic Separation of Basra Rows (`2026-12-26`)

- **Change:** Rejected an automated 750-row extraction draft after forensic auditing detected column shifts (`INTX-DQ-017` Tables 2/5/8), leaked reference/statistical rows (`MCL`, `MPC`, `LSD`, `Mean`, `Int. Soils*`), auto-inferred `weight_basis`/`raw_unit`, and foreign literature comparisons in automated PAH text parsing. Executed a zero-based reconciliation (`750 = 64` shift-free Dhi Qar water spot-check candidates + `493` quarantined + `193` Basra rows deferred to `v2.0`; checksums archived in `data/dhiqar_package_manifest.json`).
- **Rationale:** Enforces the HITL Hard-Stop gate and geographic purity of Phase 1 (Dhi Qar Governorate only) so that zero shifted, auto-inferred, or out-of-governorate values ever enter `data/clean_data.csv`.
