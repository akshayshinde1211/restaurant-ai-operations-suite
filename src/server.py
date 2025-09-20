from __future__ import annotations
import os
import subprocess
import sys
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(PROJECT_DIR, 'data')

app = FastAPI(title="Restaurant AI Ops API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _csv_path(name: str) -> str:
    p_data = os.path.join(DATA_DIR, name)
    p_root = os.path.join(PROJECT_DIR, name)
    return p_data if os.path.exists(p_data) else p_root


def _read_csv(name: str) -> pd.DataFrame:
    path = _csv_path(name)
    if not os.path.exists(path):
        raise FileNotFoundError(name)
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.read_csv(path, sep=';')


class CmdRequest(BaseModel):
    args: List[str]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/data/{filename}")
def get_csv(filename: str):
    try:
        df = _read_csv(filename)
        return {"columns": df.columns.tolist(), "rows": df.to_dict(orient="records")}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"{filename} not found")


@app.get("/list")
def list_known():
    files = [
        "Menu Data.csv",
        "Pricing Inputs.csv",
        "Competitor Prices.csv",
        "Competitor Prices Live.csv",
        "Customer Reviews.csv",
        "Sales History.csv",
        "Production Data.csv",
        "Waste Data.csv",
        "Sentiment Summary.csv",
        "Sentiment Per Dish Report.csv",
        "Demand Forecasts.csv",
        "Inventory Recommendations.csv",
        "Pricing Recommendations.csv",
        "Price Comparison Recommendations.csv",
        "Waste Summary.csv",
        "Waste Recommendations.csv",
    ]
    available = []
    for f in files:
        path = _csv_path(f)
        if os.path.exists(path):
            available.append({"file": f, "path": path, "size": os.path.getsize(path)})
    return {"files": available}


def _run(cmd: List[str]) -> str:
    proc = subprocess.run(cmd, cwd=PROJECT_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=proc.stdout)
    return proc.stdout


@app.post("/run/generate")
def run_generate(minimal: int = 500):
    out = _run([sys.executable, "generate_synthetic_data.py", "--minimal", str(minimal)])
    return {"output": out}


@app.post("/run/sentiment")
def run_sentiment():
    out = _run([sys.executable, "reviews_sentiment.py"])
    return {"output": out}


@app.post("/run/forecast")
def run_forecast(horizon: int = 6):
    out = _run([sys.executable, "demand_forecasting_model.py", "--horizon", str(horizon)])
    return {"output": out}


@app.post("/run/menu")
def run_menu():
    out = _run([sys.executable, "menu_optimization_model.py"])
    return {"output": out}


@app.post("/run/pricing")
def run_pricing():
    out = _run([sys.executable, "pricing_optimization_model.py"])
    return {"output": out}


@app.post("/run/compare")
def run_compare():
    out = _run([sys.executable, "price_comparison_model.py"])
    return {"output": out}


@app.post("/run/waste")
def run_waste():
    out = _run([sys.executable, "waste_optimization_model.py"])
    return {"output": out}


@app.post("/run/opspack")
def run_opspack():
    out = _run([sys.executable, "ops_pack_exporter.py"])
    return {"output": out}


# To run: uvicorn server:app --reload --port 8500
