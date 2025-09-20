# Restaurant AI Operations Suite

A complete, mobile-responsive application to optimize a 25-location restaurant chain using AI:
- Real-time dashboard for menu performance, margins, popularity
- AI pricing recommendations and competitor price monitoring
- Customer review sentiment analysis
- Seasonal demand forecasting
- Kitchen waste optimization with batch size guidance
- Single-location selector with in-memory filtering (read-only)
- Synthetic data generator (optional) to bootstrap demo data

## Quick Start

1) Install dependencies
```
pip install -r config/requirements.txt
```

2) (Optional) Generate demo data
```
python3 scripts/generate_synthetic_data.py --minimal 500
```

3) (Optional) Run all AI pipelines (one-shot)
```
python3 src/run_all.py
```

4) Launch the dashboard (read-only; no writes)
```
streamlit run src/app.py
```

Or use the single-file launcher (preferred):
```
./Application           # starts the dashboard
./Application --export  # builds Ops Pack.xlsx
./Application --run-all # runs all pipelines and export
./Application --docker  # build & run Docker image
./Application --compose # run docker compose stack
```
If needed, make it executable first:
```
chmod +x Application
```

## Project Overview

- `src/app.py`
  - Streamlit dashboard with tabs: Performance, Pricing, Sentiment, Demand, Competitors, Waste
  - Read-only UI: no data generation or writes on interaction
  - Single-location selector filters all modules that include a `location` column
  - Mobile-responsive layout

- Data generator (optional)
  - `scripts/generate_synthetic_data.py` produces:
    - `Menu Data.csv`
    - `Pricing Inputs.csv`
    - `Competitor Prices.csv`
    - `Competitor Prices Live.csv` (multi-source with timestamps)
    - `Customer Reviews.csv`
    - `Sales History.csv`
    - `Production Data.csv`
    - `Waste Data.csv`

- AI pipelines (CSV-in/CSV-out; all used by the dashboard)
  - `src/reviews_sentiment.py`
    - Loads reviews from `Customer Reviews.csv` (auto-detects schema & delimiter)
    - Outputs `Sentiment Scored Reviews.csv`, `Sentiment Summary.csv`, `Sentiment Per Dish Report.csv`
  - `src/demand_forecasting_model.py`
    - CLI: `--horizon` (months), `--sales-file` (optional)
    - Uses SARIMAX with robust fallbacks
    - Outputs `Demand Forecasts.csv`, `Inventory Recommendations.csv`
  - `src/menu_optimization_model.py`
    - Prints Keep/Remove and Pricing Opportunities; merges sentiment when available
    - Visualization files are disabled (dashboard covers all visuals)
  - `src/pricing_optimization_model.py`
    - Produces `Pricing Recommendations.csv` considering competitor and demand factors
  - `src/price_comparison_model.py`
    - Aggregates `Competitor Prices Live.csv` (median/mean/min/max per dish)
    - Outputs `Price Comparison Recommendations.csv`
  - `src/waste_optimization_model.py`
    - Joins `Sales History.csv`, `Production Data.csv`, `Waste Data.csv`
    - Integrates `Demand Forecasts.csv` to adjust actions
    - Outputs `Waste Summary.csv`, `Waste Recommendations.csv` (with daily batch sizes)

- Exporter
  - `src/ops_pack_exporter.py` creates `Ops Pack.xlsx` with all key outputs in one workbook

- Orchestrator
  - `src/run_all.py` executes the full pipeline and exports the Ops Pack

## Repository Structure

```
/ (project root)
  Application
  /config/
    requirements.txt
    Dockerfile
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
      Logs.py
  /scripts/
    generate_synthetic_data.py
    partition_by_location.py
    purge_irrelevant.py (cleanup helper; optional)
  /assets/
    (branding and images)
  /data/
    (CSV inputs & outputs used by the app and pipelines)
  /docs/
    README.md
  /tests/
    (optional tests)
```

## How the App Addresses the Problem Statement

- **Real-time dashboard**: `src/app.py` displays current KPIs and data freshness with a single-location selector; read-only UI.
- **AI recommendations**: Pricing (two models), menu changes, waste reduction, and inventory guidance are generated into CSVs.
- **Customer preferences**: `reviews_sentiment.py` analyzes feedback and integrates into menu insights.
- **Seasonal demand**: `demand_forecasting_model.py` forecasts per-dish and informs inventory.
- **Competitor monitoring**: `price_comparison_model.py` consumes `Competitor Prices Live.csv` and suggests market-aligned prices.
- **Waste optimization**: `waste_optimization_model.py` flags overproduction, suggests reductions and batch sizes, and uses forecasts.
- **Mobile-responsive**: Streamlit layout is responsive out of the box.
- **POS integration**: Replace CSVs with your POS exports. We can add SFTP/API fetchers to write CSVs into the project directory.

## Common Commands

- Generate ~500 rows of sales and fresh CSVs
```
python3 scripts/generate_synthetic_data.py --minimal 500
```

- Run each pipeline
```
python3 src/reviews_sentiment.py
python3 src/demand_forecasting_model.py --horizon 6
python3 src/menu_optimization_model.py
python3 src/pricing_optimization_model.py
python3 src/price_comparison_model.py
python3 src/waste_optimization_model.py
```

- Export Excel Ops Pack
```
python3 src/ops_pack_exporter.py
```

- Launch the dashboard
```
streamlit run src/app.py
```

## Container/Compose

- Build & run Docker
```
docker build -f config/Dockerfile -t restaurant-ai-ops .
docker run --rm -p 8501:8501 -v "$(pwd)/data:/app/data" -v "$(pwd)/assets:/app/assets" restaurant-ai-ops
```

- Docker Compose (UI + API)
```
docker compose -f config/docker-compose.yml up --build
# Web UI: http://localhost:8501
```

## Final Build Notes

- The app is read-only; it does not generate or modify data during UI interaction.
- Location selector filters any module that includes a `location` column.
- INR (₹) and Indian number grouping for KPIs.
- Visualization images are not saved to disk; charts render in the UI.
- Use `scripts/partition_by_location.py` once if your CSVs lack the `location` column.

## Screenshots

For a visual overview of the application's features and interface, see the comprehensive screenshots in our [Build Documentation](Build_Documentation.md#9-application-screenshots).

## Next Enhancements

- Watch mode to auto-run pipelines on CSV changes
- Source weighting & freshness scoring for competitor prices
- Ops Pack templating and charts inside Excel
- POS adapters (SFTP/API) to keep CSVs up-to-date
