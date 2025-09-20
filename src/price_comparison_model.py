"""
Price Comparison AI Model
=========================

Model: "Price Comparison"
Inputs:
- Current prices (from Menu Data.csv or Pricing Inputs.csv)
- Competitor live prices (Competitor Prices Live.csv)
Goal:
- Suggest price adjustments based on competitor pricing and simple market rules
Outputs:
- Price Comparison Recommendations.csv

Notes:
- This simulates a real-time integration by using a synthetic 'Competitor Prices Live.csv' with
  multiple sources and timestamps. In production, connect APIs/scrapers to populate that file.
"""

from __future__ import annotations
import os
from typing import Optional, Dict
import pandas as pd
import numpy as np
from io_utils import resolve_read_path, read_csv_any, write_csv

LOW_DEMAND_Q = 0.33  # if we had demand index; here we use a proxy if available
GAP_BUFFER = 0.05    # 5% thresholds for under/over competitor
MAX_STEP = 0.15      # cap suggestion to ±15%


def _read_csv_any(path: str) -> pd.DataFrame:
    # Keep for backward compatibility; delegate to io_utils if desired
    try:
        return pd.read_csv(path, sep=None, engine='python')
    except Exception:
        try:
            return pd.read_csv(path, sep=';')
        except Exception:
            return pd.read_csv(path)


def _load_current_prices() -> Optional[pd.DataFrame]:
    # Prefer Pricing Inputs.csv, fallback to Menu Data.csv (resolve from data/ first)
    rp = resolve_read_path('Pricing Inputs.csv')
    if os.path.exists(rp):
        df = read_csv_any(rp)
        if {'dish_name', 'current_price'}.issubset(df.columns):
            try:
                m = os.path.getmtime(rp)
                from datetime import datetime
                ts = datetime.fromtimestamp(m).isoformat(sep=' ', timespec='seconds')
                print(f"📥 Loaded Pricing Inputs.csv ({len(df)} rows, last modified: {ts})")
            except Exception:
                print(f"📥 Loaded Pricing Inputs.csv ({len(df)} rows)")
            return df[['dish_name', 'current_price']].copy()
    rp2 = resolve_read_path('Menu Data.csv')
    if os.path.exists(rp2):
        df = read_csv_any(rp2)
        if {'dish_name', 'price'}.issubset(df.columns):
            try:
                m = os.path.getmtime(rp2)
                from datetime import datetime
                ts = datetime.fromtimestamp(m).isoformat(sep=' ', timespec='seconds')
                print(f"📖 Fallback to Menu Data.csv ({len(df)} rows, last modified: {ts})")
            except Exception:
                print(f"📖 Fallback to Menu Data.csv ({len(df)} rows)")
            return df[['dish_name', 'price']].rename(columns={'price': 'current_price'})
    return None


def _load_competitor_live() -> Optional[pd.DataFrame]:
    rp = resolve_read_path('Competitor Prices Live.csv')
    if not os.path.exists(rp):
        return None
    df = read_csv_any(rp)
    if not {'dish_name', 'competitor_price'}.issubset(df.columns):
        raise ValueError("Competitor Prices Live.csv requires dish_name, competitor_price, [source], [timestamp]")
    try:
        m = os.path.getmtime(rp)
        from datetime import datetime
        ts = datetime.fromtimestamp(m).isoformat(sep=' ', timespec='seconds')
        print(f"🏷️ Loaded Competitor Prices Live.csv ({len(df)} rows, last modified: {ts})")
    except Exception:
        print(f"🏷️ Loaded Competitor Prices Live.csv ({len(df)} rows)")
    # Aggregate: use median per dish across sources; keep spread for insight
    grp = df.groupby('dish_name')
    agg = pd.DataFrame({
        'competitor_price_median': grp['competitor_price'].median(),
        'competitor_price_mean': grp['competitor_price'].mean(),
        'competitor_price_min': grp['competitor_price'].min(),
        'competitor_price_max': grp['competitor_price'].max(),
        'sources': grp.size(),
    }).reset_index()
    return agg


def _cap_move(current: float, proposed: float, cap: float = MAX_STEP) -> float:
    if current <= 0:
        return max(0.01, proposed)
    lo = current * (1 - cap)
    hi = current * (1 + cap)
    return float(np.clip(proposed, lo, hi))


def compare_and_recommend(current_df: pd.DataFrame, comp_df: pd.DataFrame) -> pd.DataFrame:
    df = current_df.merge(comp_df, on='dish_name', how='inner')
    if df.empty:
        return pd.DataFrame()

    recs = []
    for _, r in df.iterrows():
        name = r['dish_name']
        cur = float(r['current_price'])
        comp = float(r['competitor_price_median']) if pd.notnull(r['competitor_price_median']) else np.nan
        if not np.isfinite(comp):
            continue
        gap_pct = (cur - comp) / comp  # positive if we're above competitor

        # Basic rules
        if gap_pct > GAP_BUFFER:
            # Too expensive relative to market: nudge down to slightly below competitor
            target = comp * (1 - GAP_BUFFER)
            reason = f"Price {gap_pct*100:.1f}% above competitor median; suggest {int(GAP_BUFFER*100)}% below median"
        elif gap_pct < -GAP_BUFFER:
            # Cheaper than market: nudge up near competitor
            target = comp * (1 - GAP_BUFFER/2)
            reason = f"Price {abs(gap_pct)*100:.1f}% below competitor median; suggest closer to market"
        else:
            target = cur
            reason = "Within ±5% of competitor median; keep price stable"

        suggested = _cap_move(cur, target)
        change_percent = (suggested - cur) / cur * 100.0 if cur > 0 else 0.0

        recs.append({
            'dish_name': name,
            'current_price': round(cur, 2),
            'competitor_price_median': round(comp, 2),
            'competitor_price_min': round(float(r['competitor_price_min']), 2),
            'competitor_price_max': round(float(r['competitor_price_max']), 2),
            'competitor_sources': int(r['sources']),
            'suggested_price': round(float(suggested), 2),
            'change_percent': round(float(change_percent), 2),
            'reason': reason,
        })

    return pd.DataFrame(recs)


def main():
    print("🏷️ Price Comparison AI Model")
    print("=" * 32)

    current = _load_current_prices()
    if current is None or current.empty:
        print("❌ No current prices found. Provide 'Pricing Inputs.csv' or 'Menu Data.csv'.")
        return

    comp = _load_competitor_live()
    if comp is None or comp.empty:
        print("❌ No competitor live prices found. Provide 'Competitor Prices Live.csv'.")
        return

    recs = compare_and_recommend(current, comp)
    if recs.empty:
        print("⚠️ No overlapping dishes between current prices and competitor data.")
        return

    out = write_csv(recs, 'Price Comparison Recommendations.csv')
    print(f"✅ Saved competitor price-based recommendations to {out} ({len(recs)} dishes)")

    # Preview
    print("\nTop suggestions (by absolute change):")
    prev = recs.reindex(recs['change_percent'].abs().sort_values(ascending=False).index).head(10)
    for _, r in prev.iterrows():
        print(f"• {r['dish_name']}: {r['current_price']:.2f} → {r['suggested_price']:.2f} ({r['change_percent']:+.1f}%) | comp_med={r['competitor_price_median']:.2f} | reason={r['reason']}")


if __name__ == '__main__':
    main()
