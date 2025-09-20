import os
from datetime import datetime
from typing import List, Tuple

import pandas as pd

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(PROJECT_DIR, 'data')

# Sheets to include: (sheet_name, csv_filename)
SHEETS: List[Tuple[str, str]] = [
    ("Pricing Recommendations", "Pricing Recommendations.csv"),
    ("Price Comparison", "Price Comparison Recommendations.csv"),
    ("Waste Recommendations", "Waste Recommendations.csv"),
    ("Waste Summary", "Waste Summary.csv"),
    ("Demand Forecasts", "Demand Forecasts.csv"),
    ("Inventory Recs", "Inventory Recommendations.csv"),
    ("Sentiment Summary", "Sentiment Summary.csv"),
    ("Sentiment Per Dish", "Sentiment Per Dish Report.csv"),
    ("Menu Data", "Menu Data.csv"),
    ("Competitor Prices Live", "Competitor Prices Live.csv"),
    ("Competitor Prices", "Competitor Prices.csv"),
    ("Sales History", "Sales History.csv"),
    ("Production Data", "Production Data.csv"),
    ("Waste Data", "Waste Data.csv"),
]


def safe_read_csv(path: str) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except Exception:
        try:
            return pd.read_csv(path, sep=';')
        except Exception:
            return pd.DataFrame()


def export_ops_pack(out_path: str = None) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if out_path is None:
        out_path = os.path.join(PROJECT_DIR, "Ops Pack.xlsx")
    # Write Excel
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        for sheet, csvname in SHEETS:
            # Prefer data/ subfolder if file exists there
            fp_data = os.path.join(DATA_DIR, csvname)
            fp_root = os.path.join(PROJECT_DIR, csvname)
            fp = fp_data if os.path.exists(fp_data) else fp_root
            if os.path.exists(fp):
                df = safe_read_csv(fp)
                # Limit extremely wide sheets for readability
                df.to_excel(writer, index=False, sheet_name=sheet)
            else:
                pd.DataFrame({"info": [f"{csvname} not found"]}).to_excel(writer, index=False, sheet_name=sheet)
        # Add a cover sheet
        cover = pd.DataFrame({
            "Application": ["Restaurant AI Ops"],
            "Generated At": [datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
            "Notes": ["Synthetic demo data. Replace CSVs with real exports/integrations."],
        })
        cover.to_excel(writer, index=False, sheet_name="Overview")
    return out_path


if __name__ == "__main__":
    path = export_ops_pack()
    print(f"✅ Ops Pack exported to {path}")
