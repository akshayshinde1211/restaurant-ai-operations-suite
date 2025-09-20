#!/usr/bin/env python3
"""
One-time location partitioning utility (read-modify-write in place).

Purpose:
- Add a `location` column to existing base CSVs if missing, using a deterministic
  assignment across 25 locations (Location 1..Location 25).
- This lets the dashboard use the Location selector without generating new data.

Files processed when present (first found in ./data/ then project root):
- Sales History.csv  (expects columns: date, dish_name, sales/sales_volume)
- Production Data.csv (expects: date, dish_name, produced_qty)
- Waste Data.csv      (expects: date, dish_name, waste_qty)
- Customer Reviews.csv (expects: dish_name, customer_review)
- Competitor Prices Live.csv (optional, adds location for reference)

Defaults:
- Dry-run by default (prints planned changes). Use --apply to write changes.

Usage:
  python3 scripts/partition_by_location.py           # dry run (no writes)
  python3 scripts/partition_by_location.py --apply   # write in place
"""
from __future__ import annotations
import os
import argparse
import hashlib
import pandas as pd
from typing import Optional, List

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_DIR, 'data')
LOCATIONS = [f"Location {i}" for i in range(1, 26)]

TARGET_FILES = [
    'Sales History.csv',
    'Production Data.csv',
    'Waste Data.csv',
    'Customer Reviews.csv',
    'Competitor Prices Live.csv',
]


def resolve_path(name: str) -> Optional[str]:
    p1 = os.path.join(DATA_DIR, name)
    p2 = os.path.join(PROJECT_DIR, name)
    if os.path.exists(p1):
        return p1
    if os.path.exists(p2):
        return p2
    return None


def read_csv_any(path: str) -> pd.DataFrame:
    try:
        return pd.read_csv(path, sep=None, engine='python')
    except Exception:
        try:
            return pd.read_csv(path, sep=';')
        except Exception:
            return pd.read_csv(path)


def dish_hash_loc(dish: str, salt: str = "") -> str:
    s = f"{dish}|{salt}"
    h = hashlib.md5(s.encode('utf-8')).hexdigest()
    idx = int(h[:2], 16) % len(LOCATIONS)
    return LOCATIONS[idx]


def assign_location(df: pd.DataFrame) -> pd.DataFrame:
    if 'location' in df.columns:
        return df
    # Use dish and optional date/index for distribution
    if 'dish_name' in df.columns and 'date' in df.columns:
        df['location'] = df.apply(lambda r: dish_hash_loc(str(r['dish_name']), str(r['date'])), axis=1)
    elif 'dish_name' in df.columns:
        df['location'] = df['dish_name'].apply(lambda d: dish_hash_loc(str(d)))
    else:
        # Fallback: use row index
        df = df.copy()
        df['location'] = [LOCATIONS[i % len(LOCATIONS)] for i in range(len(df))]
    return df


def process_file(name: str, apply: bool) -> None:
    path = resolve_path(name)
    if not path:
        print(f"- {name}: not found, skipped")
        return
    df = read_csv_any(path)
    before_cols = list(df.columns)
    needs = 'location' not in df.columns
    if needs:
        df2 = assign_location(df)
        added = 'location' in df2.columns
        if not apply:
            print(f"DRY RUN: {name} would add 'location' column. Rows={len(df2)}")
        else:
            df2.to_csv(path, index=False)
            print(f"APPLIED: {name} updated in place with 'location' column. Rows={len(df2)} Path={path}")
    else:
        print(f"- {name}: already has 'location', no change. Path={path}")


def main():
    ap = argparse.ArgumentParser(description="One-time location partitioning utility")
    ap.add_argument('--apply', action='store_true', help='Write changes in place (default: dry run)')
    args = ap.parse_args()

    print("One-time location partitioning\n===============================")
    print(f"Project: {PROJECT_DIR}")
    print(f"Data dir: {DATA_DIR}")
    print(f"Mode: {'APPLY' if args.apply else 'DRY RUN'}\n")

    for name in TARGET_FILES:
        process_file(name, apply=args.apply)

    print("\nDone.")


if __name__ == '__main__':
    main()
