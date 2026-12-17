# Supplier Risk Analytics - End-to-End BI Engineering Demo

```
raw CSVs -> 01 EDA -> 02 Star schema + master dataset -> 03 Power BI -> 04 Tableau (.twb)
                                                                           |
                       06 React UI <- 06 FastAPI <- 05 Python .twb metadata extractor
```

| Step | Folder | Deliverable | Verified how |
|---|---|---|---|
| 1 EDA | `01_eda/` | `EDA_Report.md`, 7 charts, `eda_findings.json` | numbers computed in `eda.py` |
| 2 Star schema | `02_star_schema/` | 18 tables in `data/`, `schema.json`, `STAR_SCHEMA.md` (ERD), `validation_report.md` | 44 automated PK/FK/reconciliation checks |
| 2b Master dataset | `02_star_schema/` | `master_dataset.csv/.xlsx` (500 x 39) + data dictionary | reconciled to sources |
| 5 Extractor | `05_metadata_extractor/` | `extract_twb_metadata.py`, `metadata.json` | 4 pytest tests (generated, legacy joins, custom SQL, .twbx, XXE) |
| 6 App | `06_app/` | FastAPI (`backend/`) + React/Vite (`frontend/`) | 6 API tests, 10 UI tests, production build, live smoke test |

## Quick start
```bash
./run_pipeline.sh /path/to/csvs                  # rebuild everything
cd 06_app/backend  && uvicorn app.main:app --port 8000     # API + Swagger at /docs
cd 06_app/frontend && npm install && npm run dev           # UI at http://localhost:5173
```
Re-pointing Tableau: `python 04_tableau/build_twb.py --data-dir "D:/your/path/02_star_schema/data"`.

## Key design decisions
1. **Five source datasets, three analytical ones.** defect, ESG, geopolitical, lead-time and on-time-delivery are modelled; country-risk, supplier-risk and benchmarks are merged into the master dataset.
2. **Galaxy schema, not one star.** Only supplier-risk, ESG and geopolitical share keys (ticker, country, year). The other three have no joinable key, so they are separate stars.
3. **Canonical `dim_country`.** 306 raw labels (English + German) -> 181 countries with ISO3; raw labels preserved in `dim_country_alias`.
4. **Single source of truth.** `schema.json` drives the ERD, Power Query, relationship spec and Tableau workbook.
5. **Tableau relationships must be acyclic**, so the galaxy is split into per-star data sources and ESG->date is omitted inside Tableau.

## Data issues found (details in EDA report)
- 215 suppliers (43%) have `Geopolitical_Risk_Index = 5.86` purely because their country label has no 2021 row; all are recoverable via harmonised names (`Geo_WRI_2021_Harmonised` in the master).
- `Risk_Level='High'` (2 suppliers) and `Is_High_Risk=1` (24) use different thresholds (0.70 vs 0.60).
- `Reached.on.Time_Y.N` semantics are ambiguous; supplier `OnTime_Rate` treats 1 as on-time. **Confirm with the data owner.**
- `lead_time_variability.csv` is order volume/revenue, not a lead-time measure.
- Corrupted label `Korea Republic of 4.59` in the geopolitical file.

## Known limitations
- `.pbix` cannot be authored outside Power BI Desktop; follow `03_powerbi/PowerBI_Build_Guide.md`.
- The `.twb` was generated to Tableau's documented XML structure but has not been opened in Tableau Desktop. If Desktop objects, recreate relationships from `04_tableau/tableau_relationships.csv`; the extractor works on any `.twb`/`.twbx`.
- Location lat/lon and customer segments in the dimensions are added attributes (approximate), not source data.
- Continent comes from `country_converter` (UN scheme; e.g. Cyprus = Asia).
