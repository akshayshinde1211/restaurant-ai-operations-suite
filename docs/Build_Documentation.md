# Restaurant AI Operations Suite
## Technical Build Documentation

**Project**: Restaurant AI Operations Suite  
**Version**: 1.0  
**Date**: September 2025  
**Status**: Production Ready

---

## 1) Problem Statement (Business Context)

A multi-location restaurant chain (25 outlets) loses approximately $150K annually due to:
- No real-time visibility into dish-level profitability and popularity.
- Inability to optimize pricing using competitor and demand signals.
- Lack of sentiment understanding from customer reviews.
- No forward-looking view of seasonal demand.
- Waste from overproduction and underperforming menu items.

The goal was to build a production-ready application to:
- Provide a real-time, mobile-responsive dashboard for performance and profitability.
- Offer AI recommendations for menu changes and pricing adjustments.
- Integrate customer review sentiment analysis.
- Forecast seasonal demand and guide inventory.
- Monitor competitor prices.
- Suggest kitchen waste optimization actions.

---

## 2) Solution Overview

The Restaurant AI Operations Suite is a production-ready Streamlit application featuring:
- Real-time CSV data processing with location-filtered analytics
- AI-powered recommendations for pricing, menu optimization, demand forecasting, and waste reduction
- Comprehensive dashboard with performance metrics and KPIs
- INR (₹) currency formatting with Indian number standards
- Containerized deployment architecture
- Read-only operational model ensuring data integrity

---

## 3) Architecture

```mermaid
flowchart TD
    subgraph Data[Data Sources (CSV)]
      A[Menu Data.csv]
      B[Sales History.csv]
      C[Customer Reviews.csv]
      D[Competitor Prices Live.csv]
      E[Production Data.csv]
      F[Waste Data.csv]
    end

    subgraph Pipelines[AI Pipelines (src/*.py)]
      P1[reviews_sentiment.py\nSentiment Summary]
      P2[demand_forecasting_model.py\nForecasts/Inventory]
      P3[pricing_optimization_model.py\nPricing Recs]
      P4[price_comparison_model.py\nMarket Alignment]
      P5[waste_optimization_model.py\nWaste KPIs/Recs]
      P6[menu_optimization_model.py\nMenu Insights]
    end

    subgraph App[Streamlit App (src/app.py)]
      UI1[Performance]
      UI2[Pricing]
      UI3[Sentiment]
      UI4[Demand]
      UI5[Competitors]
      UI6[Waste]
    end

    subgraph Export[Ops Pack]
      X[ops_pack_exporter.py -> Ops Pack.xlsx]
    end

    A & B & C & D & E & F --> Pipelines
    Pipelines -->|CSV Outputs| App
    Pipelines --> X
```

**Architecture Principles:**
- Read-only user interface with no runtime data modifications
- Modular I/O system with centralized directory management
- Location-aware filtering across all analytical modules
- Decoupled pipeline architecture for independent execution

---

## 4) Technology Stack

**Frontend & Visualization:**
- Streamlit for web application framework
- Plotly for interactive data visualizations

**Data Processing:**
- Pandas for data manipulation and analysis
- NumPy for numerical computations
- OpenPyXL for Excel file operations

**Machine Learning & AI:**
- Scikit-learn for machine learning algorithms
- Statsmodels for statistical analysis and forecasting
- NLTK for natural language processing and sentiment analysis

**Runtime & Deployment:**
- Python 3.11 runtime environment
- Docker containerization with multi-stage builds
- Docker Compose for orchestrated deployment

---

## 5) Key Features & Capabilities

**Multi-Location Analytics:**
- Scalable architecture supporting 25+ restaurant locations
- Unified location selector for cross-location comparative analysis
- Location-aware data filtering across all analytical modules

**Localized User Experience:**
- Native INR currency formatting with Indian number standards (lakhs/crores)
- Executive-ready dashboard with professional data presentation
- Mobile-responsive design for multi-device accessibility

**Performance Optimization:**
- In-memory data processing for real-time KPI computation
- Read-only operational model ensuring data consistency
- Deterministic behavior with no runtime file modifications

**Enterprise Architecture:**
- Modular codebase with clear separation of concerns
- Containerized deployment for consistent environments
- One-click application launcher for simplified operations

---

## 6) Functional Modules

**Performance Analytics Dashboard:**
- Real-time KPI monitoring with revenue, profit margins, and popularity metrics
- Top-performing dishes analysis with sales volume and gross profit rankings
- Day-of-week trend analysis for operational planning
- Interactive visualizations with drill-down capabilities

**AI-Powered Pricing Optimization:**
- Dynamic pricing recommendations based on market analysis
- Competitor price monitoring with alignment statistics
- Percentage change calculations with business rationale
- Market positioning analysis (Above/At/Below median pricing)

**Customer Sentiment Analysis:**
- Natural language processing of customer reviews
- Aggregate sentiment scoring per dish
- Sample feedback analysis with sentiment classification
- Integration with menu optimization recommendations

**Demand Forecasting & Inventory Management:**
- Seasonal demand prediction using SARIMAX modeling
- Per-dish time series forecasting with confidence intervals
- Inventory recommendations based on predicted demand
- Three-month forward-looking projections

**Waste Optimization System:**
- Kitchen waste KPI tracking and analysis
- Production batch size recommendations
- Location-aware waste computation and reporting
- Targeted action plans for waste reduction

---

## 7) Data Schema Specifications

**Input Data Sources:**
- **Menu Data**: `dish_name`, `price` (₹), `rating`, `sales`
- **Sales History**: `dish_name`, `date` (YYYY-MM-DD), `sales_volume`, `location`
- **Production Data**: `dish_name`, `date`, `produced_qty`, `location`
- **Waste Data**: `dish_name`, `date`, `waste_qty`, `location`
- **Customer Reviews**: `dish_name`, `customer_review`, `rating`, `location`
- **Competitor Prices Live**: `dish_name`, `price`, `source`, `timestamp`, `location`

**Generated Analytics Outputs:**
- **Sentiment Summary**: `dish_name`, `avg_compound`, `review_count`
- **Demand Forecasts**: `dish_name`, `date`, `forecast_sales`, `location`
- **Inventory Recommendations**: `dish_name`, `recent_avg_sales`, `next3_months_avg_forecast`, `change_percent`, `recommendation`, `reason`, `location`
- **Price Comparison Recommendations**: `dish_name`, `current_price`, `competitor_price_median`, `suggested_price`, `change_percent`
- **Waste Summary**: `dish_name`, `avg_waste_rate`, `avg_daily_sales`, `avg_daily_produced`, `avg_daily_waste`
- **Waste Recommendations**: `dish_name`, `suggested_actions`, `target_production_change`, `recommended_daily_batch_size`, `forecast_change_next3m_pct`

---

## 8) Deployment Architecture

**Local Development Environment:**
```bash
pip install -r config/requirements.txt
./Application
```

**Docker Containerization:**
```bash
docker build -f config/Dockerfile -t restaurant-ai-ops .
docker run --rm -p 8501:8501 -v "$(pwd)/data:/app/data" -v "$(pwd)/assets:/app/assets" restaurant-ai-ops
```

**Production Deployment:**
```bash
docker compose -f config/docker-compose.yml up --build
```

**Operational Characteristics:**
- Zero-write operational model with in-memory computations
- External data and asset volume mapping for persistent storage
- Stateless application design for horizontal scalability
- Health monitoring through integrated logging system

---

## 9) System Interface Documentation

The application interface demonstrates comprehensive functionality across multiple analytical domains:

### Dashboard Overview
<div align="center">

![Dashboard Overview](images/screenshots/01_dashboard_overview.png)

</div>

*Primary interface featuring location-aware navigation and modular tab architecture*

---

### Performance Analytics Tab
<div align="center">

![Performance Analytics](images/screenshots/02_performance_analytics.png)

</div>

*Comprehensive performance analytics with real-time KPIs, revenue tracking, and interactive trend visualizations*

---

### Pricing Recommendations Tab
<div align="center">

![Pricing Recommendations](images/screenshots/03_pricing_recommendations.png)

</div>

*Dynamic pricing optimization module with AI-generated recommendations and market analysis*

---

### Customer Sentiment Analysis Tab
<div align="center">

![Sentiment Analysis](images/screenshots/04_sentiment_analysis.png)

</div>

*Natural language processing interface for customer sentiment analysis and feedback classification*

---

### Demand Forecasting Tab
<div align="center">

![Demand Forecasting](images/screenshots/05_demand_forecasting.png)

</div>

*Advanced forecasting module with SARIMAX modeling and inventory optimization algorithms*

---

### Competitor Analysis Tab
<div align="center">

![Competitor Analysis](images/screenshots/06_competitor_analysis.png)

</div>

*Competitive intelligence dashboard with real-time market positioning and price alignment metrics*

---

### Waste Optimization Tab
<div align="center">

![Waste Optimization](images/screenshots/07_waste_optimization.png)

</div>

*Waste management system with production optimization and batch size recommendations*

---

### Waste Optimization Details
<div align="center">

![Waste Details](images/screenshots/08_waste_details.png)

</div>

*Advanced waste analytics with predictive modeling and operational guidance*

---

### System Logs Page
<div align="center">

![System Logs](images/screenshots/09_system_logs.png)

</div>

*Integrated logging system for pipeline monitoring and operational transparency*

---

### Mobile Responsive Design
<div align="center">

![Mobile Responsive](images/screenshots/10_mobile_responsive.png)

</div>

*Cross-platform responsive design optimized for multi-device accessibility*

### Technical Implementation Features

**Core System Capabilities:**
- Location-aware data filtering with unified selector interface
- Native INR currency formatting with Indian numerical standards
- Interactive Plotly visualizations with advanced user controls
- Comprehensive KPI dashboard with real-time metric computation
- AI-generated recommendations with quantified business impact
- Live data integration with timestamp-based freshness indicators
- Responsive design architecture for cross-device compatibility
- Integrated system monitoring with pipeline execution tracking
- Modular navigation architecture across analytical domains

---

## 10) System Specifications & Future Enhancements

**Current Implementation Scope:**
- Manual data refresh cycle for CSV input processing
- UI-focused architecture with streamlined operational model
- Modular testing framework ready for expansion

**Enhancement Roadmap:**
- Continuous integration pipeline with automated testing and container security scanning
- Comparative analytics dashboard for multi-location performance benchmarking
- Enhanced Excel reporting with embedded visualization components
- Real-time data streaming capabilities for live operational monitoring

---

## 11) Project Summary

The Restaurant AI Operations Suite represents a comprehensive solution for multi-location restaurant chain optimization, delivering real-time analytics, AI-powered recommendations, and operational intelligence through a production-ready web application. The system successfully addresses critical business challenges including pricing optimization, waste reduction, demand forecasting, and customer sentiment analysis while maintaining enterprise-grade performance and scalability standards.
