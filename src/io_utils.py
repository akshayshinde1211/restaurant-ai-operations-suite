from __future__ import annotations
import os
from typing import Optional
import pandas as pd

# Resolve project root to be repo root even when this file is inside src/
_here = os.path.dirname(os.path.abspath(__file__))
_base = os.path.basename(_here)
ROOT_DIR = os.path.dirname(_here) if _base == 'src' else _here
DATA_DIR = os.path.join(ROOT_DIR, 'data')
ASSETS_DIR = os.path.join(ROOT_DIR, 'assets')

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(ASSETS_DIR, exist_ok=True)


def get_data_path(name: str) -> str:
    return os.path.join(DATA_DIR, name)


def get_assets_path(name: str) -> str:
    return os.path.join(ASSETS_DIR, name)


def resolve_read_path(name: str) -> str:
    p_data = os.path.join(DATA_DIR, name)
    p_root = os.path.join(ROOT_DIR, name)
    return p_data if os.path.exists(p_data) else p_root


def read_csv_any(path: str) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.read_csv(path, sep=';')


def read_csv_by_name(name: str) -> pd.DataFrame:
    return read_csv_any(resolve_read_path(name))


def write_csv(df: pd.DataFrame, name: str) -> str:
    path = get_data_path(name)
    df.to_csv(path, index=False)
    return path
