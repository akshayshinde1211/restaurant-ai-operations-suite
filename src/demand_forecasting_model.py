"""
Demand Forecasting AI Model
===========================

Model: "Demand Forecasting"
Inputs: historical sales per dish (date, dish_name, sales)
Goal: Predict future demand for each dish based on seasonality and trend.
Outputs:
- Demand Forecasts.csv (per-dish monthly forecasts for next 6 months)
- Inventory Recommendations.csv (actionable guidance per dish)

Supported input files (auto-detected):
- Historical Sales.csv (preferred)
- POS Sales.csv
- Sales History.csv
Schema variations handled automatically:
- date: date | order_date | txn_date
- dish_name: dish_name | item_name | menu_item | product_name
- sales: sales | quantity | units | qty
"""

from __future__ import annotations
import os
from typing import Optional, Tuple, Dict, List
import argparse
import pandas as pd
import numpy as np
from io_utils import resolve_read_path, read_csv_any, write_csv

# Time-series
from statsmodels.tsa.statespace.sarimax import SARIMAX
import warnings
warnings.filterwarnings('ignore')

DEFAULT_SALES_FILES: List[str] = [
    'Historical Sales.csv',
    'POS Sales.csv',
    'Sales History.csv',
]


def _read_csv_any(path: str) -> pd.DataFrame:
    try:
        return pd.read_csv(path, sep=None, engine='python')
    except Exception:
        try:
            return pd.read_csv(path, sep=';')
        except Exception:
            return pd.read_csv(path)


def _load_sales(path: Optional[str] = None) -> Optional[pd.DataFrame]:
    candidates: List[str] = []
    if path:
        candidates.append(path)
    for p in DEFAULT_SALES_FILES:
        if p not in candidates:
            candidates.append(p)

    chosen = None
    for p in candidates:
        rp = resolve_read_path(p)
        if os.path.exists(rp):
            chosen = rp
            break
    if not chosen:
        return None

    df = _read_csv_any(chosen)
    # Log file metadata
    try:
        mtime = os.path.getmtime(chosen)
        from datetime import datetime
        ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
        print(f"📥 Loaded {chosen} with {len(df)} rows (last modified: {ts})")
    except Exception:
        print(f"📥 Loaded {chosen} with {len(df)} rows")

    # Normalize columns
    cols = {c.lower().strip(): c for c in df.columns}
    date_col = cols.get('date') or cols.get('order_date') or cols.get('txn_date') or cols.get('sales_date')
    dish_col = cols.get('dish_name') or cols.get('item_name') or cols.get('menu_item') or cols.get('product_name')
    sales_col = (
        cols.get('sales')
        or cols.get('sales_volume')
        or cols.get('quantity')
        or cols.get('units')
        or cols.get('qty_sold')
        or cols.get('qty')
    )
    if not date_col or not dish_col or not sales_col:
        raise ValueError(
            "Historical sales CSV must include columns mappable to: date/order_date, dish_name/item_name, and sales/sales_volume/quantity/units/qty[_sold]"
        )

    # Optional location passthrough
    loc_col = cols.get('location') if 'location' in cols else None
    base = {
        'date': pd.to_datetime(df[date_col], errors='coerce'),
        'dish_name': df[dish_col].astype(str),
        'sales': pd.to_numeric(df[sales_col], errors='coerce')
    }
    if loc_col:
        base['location'] = df[loc_col].astype(str)
    df_norm = pd.DataFrame(base)
    df_norm = df_norm.dropna(subset=['date', 'dish_name', 'sales'])
    return df_norm


def _monthly_aggregate(sales_df: pd.DataFrame) -> pd.DataFrame:
    # Ensure monthly period end
    sales_df['year_month'] = sales_df['date'].dt.to_period('M').dt.to_timestamp('M')
    group_cols = ['dish_name', 'year_month']
    if 'location' in sales_df.columns:
        group_cols = ['dish_name', 'location', 'year_month']
    monthly = sales_df.groupby(group_cols, as_index=False)['sales'].sum()
    monthly = monthly.sort_values(group_cols)
    return monthly


def _ensure_complete_months(series: pd.Series, full_index: pd.DatetimeIndex) -> pd.Series:
    s = series.copy()
    s = s.reindex(full_index)
    # Fill missing months with zero demand (or forward fill? choose zero to be conservative)
    return s.fillna(0.0)


def _fit_forecast_series(y: pd.Series, horizon: int = 6) -> Tuple[pd.Series, Dict[str, float]]:
    """Fit a seasonal model when possible; fallback to naive average when data is short."""
    y = y.astype(float)
    metrics: Dict[str, float] = {}
    # If fewer than 12 points, use simple moving average forecast
    if len(y) < 12:
        mean_val = y.tail(min(6, len(y))).mean() if len(y) > 0 else 0.0
        forecast = pd.Series([mean_val] * horizon, index=pd.date_range(start=y.index[-1] + pd.offsets.MonthEnd(1), periods=horizon, freq='M'))
        metrics['method'] = 'naive_mean'
        return forecast, metrics

    # Try SARIMAX with yearly seasonality (12)
    try:
        model = SARIMAX(y, order=(1, 1, 1), seasonal_order=(1, 1, 1, 12), enforce_stationarity=False, enforce_invertibility=False)
        fit = model.fit(disp=False)
        future_index = pd.date_range(start=y.index[-1] + pd.offsets.MonthEnd(1), periods=horizon, freq='M')
        forecast_values = fit.forecast(steps=horizon)
        forecast = pd.Series(forecast_values.values, index=future_index)
        metrics['method'] = 'sarimax(1,1,1)(1,1,1,12)'
        return forecast, metrics
    except Exception:
        # Fallback to naive seasonal (last 12 months average by month)
        try:
            monthly_means = y.groupby(y.index.month).mean()
            future_months = [((y.index[-1] + pd.offsets.MonthEnd(i)).month) for i in range(1, horizon + 1)]
            values = [monthly_means.get(m, y.mean()) for m in future_months]
            future_index = pd.date_range(start=y.index[-1] + pd.offsets.MonthEnd(1), periods=horizon, freq='M')
            forecast = pd.Series(values, index=future_index)
            metrics['method'] = 'seasonal_month_avg'
            return forecast, metrics
        except Exception:
            mean_val = y.mean()
            forecast = pd.Series([mean_val] * horizon, index=pd.date_range(start=y.index[-1] + pd.offsets.MonthEnd(1), periods=horizon, freq='M'))
            metrics['method'] = 'fallback_mean'
            return forecast, metrics


def forecast_demand(sales_df: pd.DataFrame, horizon_months: int = 6) -> Tuple[pd.DataFrame, pd.DataFrame]:
    monthly = _monthly_aggregate(sales_df)

    all_results: List[Dict] = []
    recs: List[Dict] = []

    # Group by dish and optionally location
    group_keys = ['dish_name'] + (['location'] if 'location' in monthly.columns else [])
    for keys, grp in monthly.groupby(group_keys):
        # Unpack keys for readability
        if isinstance(keys, tuple):
            dish = keys[0]
            loc = keys[1] if len(keys) > 1 else None
        else:
            dish = keys
            loc = None
        grp = grp.sort_values('year_month')
        # Build complete monthly index from min to max
        full_index = pd.date_range(start=grp['year_month'].min(), end=grp['year_month'].max(), freq='M')
        y = pd.Series(grp['sales'].values, index=grp['year_month'].values)
        y_full = _ensure_complete_months(y, full_index)

        # Forecast next horizon months
        fc, metrics = _fit_forecast_series(y_full, horizon=horizon_months)

        for ts, val in fc.items():
            row = {
                'dish_name': dish,
                'date': ts.date().isoformat(),
                'forecast_sales': max(0.0, float(val)),
                'method': metrics.get('method', 'na')
            }
            if loc is not None:
                row['location'] = loc
            all_results.append(row)

        # Recommendations based on growth trend (last 3 months vs next 3 months)
        past_window = y_full.tail(3).mean() if len(y_full) >= 3 else y_full.mean()
        next3 = fc.head(3).mean()
        change_pct = ((next3 - past_window) / past_window * 100.0) if past_window > 0 else (100.0 if next3 > 0 else 0.0)

        action = 'hold'
        reason = ''
        if change_pct >= 20:
            action = 'increase_inventory'
            reason = f"Forecasted demand up {change_pct:.1f}% vs recent avg"
        elif change_pct <= -20:
            action = 'decrease_inventory'
            reason = f"Forecasted demand down {abs(change_pct):.1f}% vs recent avg"
        else:
            action = 'maintain_inventory'
            reason = f"Stable demand (change {change_pct:.1f}%)"

        rec_row = {
            'dish_name': dish,
            'recent_avg_sales': round(float(past_window), 2),
            'next3_months_avg_forecast': round(float(next3), 2),
            'change_percent': round(float(change_pct), 1),
            'recommendation': action,
            'reason': reason
        }
        if loc is not None:
            rec_row['location'] = loc
        recs.append(rec_row)

    forecasts_df = pd.DataFrame(all_results)
    recommendations_df = pd.DataFrame(recs)
    return forecasts_df, recommendations_df


def main():
    print("📈 Demand Forecasting AI Model")
    print("=" * 36)

    # CLI args
    ap = argparse.ArgumentParser(description="Demand Forecasting")
    ap.add_argument('--horizon', type=int, default=6, help='Forecast horizon in months (default: 6)')
    ap.add_argument('--sales-file', type=str, default=None, help='Path to historical sales CSV (optional)')
    args = ap.parse_args()

    # Load sales
    sales = _load_sales(args.sales_file)
    if sales is None or sales.empty:
        print("❌ No historical sales found. Provide a CSV like 'Historical Sales.csv' with columns: date, dish_name, sales")
        return

    # Forecast
    horizon = max(1, int(args.horizon))
    forecasts, recs = forecast_demand(sales, horizon_months=horizon)

    # Save outputs
    fc_path = write_csv(forecasts, 'Demand Forecasts.csv')
    print(f"✅ Saved per-dish {horizon}-month forecasts to {fc_path} ({len(forecasts)} rows)")

    rec_path = write_csv(recs, 'Inventory Recommendations.csv')
    print(f"✅ Saved inventory recommendations to {rec_path} ({len(recs)} dishes)")

    # Preview
    print("\nSample forecasts (first 10 rows):")
    print(forecasts.head(10).to_string(index=False))

    print("\nTop recommendations:")
    for _, r in recs.sort_values('change_percent', ascending=False).head(10).iterrows():
        print(f"• {r['dish_name']}: {r['recommendation']} | change={r['change_percent']:+.1f}% | reason={r['reason']}")


if __name__ == '__main__':
    main()
