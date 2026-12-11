# Mining Monitoring System

A Python project for monitoring mining activity in the SSML Tarkwa area using geospatial data, satellite analysis, and AI-assisted detection.

## Project structure

- `backend/` — API, application setup, and backend services
- `ai/` — model development, training, evaluation, and inference
- `geospatial/` — satellite processing, lease analysis, preprocessing, and change detection
- `data/` — raw, processed, debug, and labelled datasets
- `notebooks/` — exploratory and reporting notebooks
- `frontend/` — web or dashboard implementation
- `tests/` — automated tests
- `scripts/` — operational and utility scripts
- `docs/` — project documentation

## Existing dependencies

The project uses Python dependencies declared in `pyproject.toml`, including GeoPandas, Pandas, Shapely, and Playwright.

## Running existing scripts

```powershell
python geospatial/preprocessing/ssml_tarkwa.py
python scripts/check_beacons.py
```
