# Restaurant AI Operations Suite — Project Guide

This guide documents the final build of the Restaurant AI Operations Suite: architecture, setup, operations, data contracts, and troubleshooting.

---

## Submission Note

This project has been prepared and submitted through Vibecoding via Windsurf.

---

## 1. Architecture Overview

- **Frontend/UI**: Streamlit app (`src/app.py`)
  - Tabs: Performance, Pricing, Sentiment, Demand, Competitors, Waste
  - Read-only UI (no writes or data generation from the dashboard)
  - Single-location selector filters modules that include the `location` column
  - INR (₹) across KPIs with Indian number formatting for large values

- **Pipelines (CSV-in/CSV-out)**: `src/*.py`
  - `reviews_sentiment.py` → `Sentiment Scored Reviews.csv`, `Sentiment Summary.csv`, `Sentiment Per Dish Report.csv`
  - `demand_forecasting_model.py` → `Demand Forecasts.csv`, `Inventory Recommendations.csv`
  - `pricing_optimization_model.py` → `Pricing Recommendations.csv`
  - `price_comparison_model.py` → `Price Comparison Recommendations.csv`
  - `waste_optimization_model.py` → `Waste Summary.csv`, `Waste Recommendations.csv`
  - `menu_optimization_model.py` → prints recommendations (no images saved)

- **Ops Pack Exporter**: `src/ops_pack_exporter.py` → `Ops Pack.xlsx`

- **Orchestrator**: `src/run_all.py` (optional one-shot)

- **Utilities**:
  - `src/io_utils.py` — central path resolution using `ROOT_DIR`, `DATA_DIR`, `ASSETS_DIR`
  - `scripts/partition_by_location.py` — one-time in-place location column partitioning
  - `scripts/purge_irrelevant.py` — cleanup helper (optional)
  - `Application` — single-file launcher

- **Data & Assets**:
  - `data/` — CSV inputs/outputs consumed by the app and pipelines
  - `assets/` — images/branding (no auto-generated images at runtime)

---

## 2. Repository Structure

```
/ (project root)
  requirements.txt
  Dockerfile
  Application
  /config/
    docker-compose.yml
  /src/
    app.py
    io_utils.py
    run_all.py
    ops_pack_exporter.py
    demand_forecasting_model.py
    pricing_optimization_model.py
    price_comparison_model.py
    reviews_sentiment.py
    waste_optimization_model.py
    menu_optimization_model.py
    /pages/
      (no Logs page — removed)
  /scripts/
    generate_synthetic_data.py
    partition_by_location.py
    purge_irrelevant.py
  /assets/
    (branding & images)
  /data/
    (CSV inputs & outputs used by the app and pipelines)
  /docs/
    README.md
    PROJECT_GUIDE.md
  /tests/
    (optional tests)
```

---

## 3. Data Contracts (CSV Schemas)

Minimum columns expected by the app and pipelines:

- `Menu Data.csv`
  - `dish_name`, `price` (₹), optional: `rating`, `sales`

- `Sales History.csv`
  - `dish_name`, `date` (YYYY-MM-DD), `sales_volume`, `location` (recommended)

- `Production Data.csv`
  - `dish_name`, `date`, `produced_qty`, `location` (recommended)

- `Waste Data.csv`
  - `dish_name`, `date`, `waste_qty`, `location` (recommended)

- `Customer Reviews.csv`
  - `dish_name`, `customer_review`, optional: `rating`, `location`

- `Competitor Prices Live.csv`
  - Suggested: `dish_name`, `price`, `source`, `timestamp`, `location` (recommended)

- `Sentiment Summary.csv`
  - `dish_name`, `avg_compound`, `review_count`

- `Demand Forecasts.csv`
  - `dish_name`, `date` (YYYY-MM-DD), `forecast_sales`, optional: `location`

- `Inventory Recommendations.csv`
  - `dish_name`, `recent_avg_sales`, `next3_months_avg_forecast`, `change_percent`, `recommendation`, `reason`, optional: `location`

- `Price Comparison Recommendations.csv`
  - `dish_name`, `current_price`, `competitor_price_median`, `suggested_price`, `change_percent`

- `Pricing Recommendations.csv`
  - `dish_name`, `current_price`, `competitor_price`, `recommended_price`, `change_percent`

- `Waste Summary.csv`
  - `dish_name`, `avg_waste_rate`, `avg_daily_sales`, `avg_daily_produced`, `avg_daily_waste`

- `Waste Recommendations.csv`
  - `dish_name`, `suggested_actions`, `target_production_change`, `recommended_daily_batch_size`, `forecast_change_next3m_pct`

Note: When `location` is present, the app filters views by selected location; otherwise, the dataset is treated as global.

---

## 4. Setup & Launch

### Dependencies
```
pip install -r requirements.txt
```

### Start the dashboard (read-only)
```
# Preferred
./Application       # or: python3 Application

# Direct Streamlit
streamlit run src/app.py
```

### Optional operations
```
# Build Ops Pack.xlsx
./Application --export

# Run all pipelines and export
./Application --run-all

# One-time partitioning (add 'location' column to CSVs in-place)
./Application --partition          # dry-run
./Application --partition --apply  # apply changes
```

---

## 5. Docker & Compose

### Docker
```
docker build -t restaurant-ai-ops .
docker run --rm -p 8501:8501 \
  -v "$(pwd)/data:/app/data" \
  -v "$(pwd)/assets:/app/assets" \
  restaurant-ai-ops
# Open: http://localhost:8501
```

### Docker Compose
```
docker compose -f config/docker-compose.yml up --build
# Web UI: http://localhost:8501
# API:    http://localhost:8500/docs (if API is enabled in your compose)
```

---

## 6. Operations & Conventions

- The dashboard is read-only. It never writes files during normal interaction.
- All currency is shown in INR (₹) using Indian numbering (lakhs/crores) for large KPIs.
- The location selector filters any view that contains a `location` column.
- Visualization images are not written to disk; plots render inline.
- Use `scripts/purge_irrelevant.py` to cleanup leftover junk.
- Use `scripts/partition_by_location.py` to add `location` to legacy CSVs.

---

## 7. Troubleshooting

- **Blank/partial page**
  - Ensure dependencies are installed: `pip install -r requirements.txt`
  - Start with: `streamlit run src/app.py`
  - Check terminal logs for import or file-not-found issues

- **Data not showing**
  - Ensure CSVs are present under `data/`
  - Verify filenames exactly match those listed in Data Contracts
  - If using location filter, confirm CSVs include a `location` column

- **Docker issues**
  - Confirm Docker is running and ports are free (8501)
  - Bind-mount `data/` and `assets/` as shown

- **Compose issues**
  - Use the provided compose file: `config/docker-compose.yml`
  - Check container logs for port conflicts and missing files

---

## 8. Extensibility

- Add tests to `tests/` (pytest recommended) for pipeline functions and schema validations.
- Add new tabs/pages by extending `src/app.py` and placing additional Streamlit pages under `src/pages/`.
- Wire API endpoints (FastAPI) and integrate under Docker Compose.

---

## 9. Change Log (Final Build)

- Read-only mode enforced (no generation from UI)
- Location-aware filtering across modules; recompute waste KPIs in-memory for selected location
- Indian metrics (₹, Indian number grouping) and mobile-responsive UI
- Removed logs page and placeholder image generation
- Introduced `Application` launcher and repository reorganization under `src/`
- Cleanup utilities added under `scripts/`

---

## 10. Contact & Support

- For issues, capture the terminal output from `streamlit run src/app.py`
- Provide sample rows from the CSVs under `data/` if a pipeline fails

