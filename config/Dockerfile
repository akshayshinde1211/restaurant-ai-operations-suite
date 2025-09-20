# Production-ready Dockerfile for Restaurant AI Ops
# Build: docker build -t restaurant-ai-ops .
# Run:   docker run --rm -p 8501:8501 -v $(pwd)/data:/app/data -v $(pwd)/assets:/app/assets restaurant-ai-ops

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps for building some wheels
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirement list and install
COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy source
COPY . /app

# Ensure data and assets directories exist (mounted by default)
RUN mkdir -p /app/data /app/assets

# Expose Streamlit default port
EXPOSE 8501

# Set Streamlit to headless mode
ENV STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# Default command: run the Streamlit dashboard
CMD ["streamlit", "run", "src/app.py"]
