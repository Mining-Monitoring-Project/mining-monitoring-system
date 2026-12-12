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

## Dependency management

Use `uv` for the Python environment and dependency lockfile:

```powershell
cd "<workspace>\mining-monitoring-system"
uv sync
uv run python scripts/check_beacons.py
```

Do not commit virtual environments, datasets, satellite rasters, model checkpoints or local credentials.

## Architecture boundaries

- `backend/` — FastAPI application and service boundaries
- `geospatial/` — acquisition, preprocessing, boundaries, tiling and validation
- `ai/` — dataset management, training, evaluation and inference
- `frontend/` — web or dashboard source and tests
- `data/` — staged, generated and reference data
- `notebooks/` — bounded exploratory experiments
- `configs/` — non-secret configuration templates
