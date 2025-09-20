"""
Pricing Optimization AI Model
=============================

Model: "Pricing Optimization"
Inputs per dish: dish_name, current_price, demand, competitor_price (optional)
Goal: Recommend new price for each dish based on competitive pricing and demand.
Outputs: Per-dish price recommendation with rationale.

Files supported (all optional except at least one input source):
- Pricing Inputs.csv  (columns: dish_name, current_price, demand)
- Competitor Prices.csv (columns: dish_name, competitor_price)
- Menu Data.csv       (fallback to derive current_price=price and demand=sales)
"""

from __future__ import annotations
import os
from typing import Dict, Optional
import pandas as pd
import numpy as np
from io_utils import resolve_read_path, read_csv_any, write_csv

# Configuration defaults
MAX_ADJUSTMENT_PERCENT = 15.0  # absolute cap for any single price move
BELOW_COMPETITOR_BUFFER = 0.05 # 5% below competitor for low-demand/high-price cases
ABOVE_COMPETITOR_BUFFER = 0.05 # 5% above competitor for high-demand/low-price cases
LOW_DEMAND_Q = 0.33
HIGH_DEMAND_Q = 0.67
GAP_SENSITIVITY = 0.5  # how strongly to move towards competitor when gap is big


def _load_pricing_inputs() -> Optional[pd.DataFrame]:
    """Load pricing inputs from Pricing Inputs.csv or fallback to Menu Data.csv.
    Returns None if neither exists.
    """
    rp = resolve_read_path('Pricing Inputs.csv')
    if os.path.exists(rp):
        df = read_csv_any(rp)
        # Log file mtime and rows
        try:
            mtime = os.path.getmtime(rp)
            from datetime import datetime
            ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
            print(f"📥 Loaded Pricing Inputs.csv with {len(df)} rows (last modified: {ts})")
        except Exception:
            print(f"📥 Loaded Pricing Inputs.csv with {len(df)} rows")
        required = {'dish_name', 'current_price', 'demand'}
        if not required.issubset(df.columns):
            raise ValueError("Pricing Inputs.csv must have columns: dish_name,current_price,demand")
        return df[['dish_name', 'current_price', 'demand']].copy()

    rp2 = resolve_read_path('Menu Data.csv')
    if os.path.exists(rp2):
        df = read_csv_any(rp2)
        try:
            mtime = os.path.getmtime(rp2)
            from datetime import datetime
            ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
            print(f"📖 Fallback to Menu Data.csv with {len(df)} rows (last modified: {ts})")
        except Exception:
            print(f"📖 Fallback to Menu Data.csv with {len(df)} rows")
        # Fallback mapping: current_price=price, demand=sales (or popularity if sales missing)
        demand_col = 'sales' if 'sales' in df.columns else ('popularity' if 'popularity' in df.columns else None)
        if demand_col is None or 'price' not in df.columns:
            return None
        out = pd.DataFrame({
            'dish_name': df['dish_name'],
            'current_price': df['price'],
            'demand': df[demand_col]
        })
        return out

    return None


def _load_competitor_prices() -> Optional[Dict[str, float]]:
    """Load competitor prices from Competitor Prices.csv if present."""
    rp = resolve_read_path('Competitor Prices.csv')
    if not os.path.exists(rp):
        return None
    cdf = read_csv_any(rp)
    try:
        mtime = os.path.getmtime(rp)
        from datetime import datetime
        ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
        print(f"🏷️ Loaded Competitor Prices.csv with {len(cdf)} rows (last modified: {ts})")
    except Exception:
        print(f"🏷️ Loaded Competitor Prices.csv with {len(cdf)} rows")
    if not {'dish_name', 'competitor_price'}.issubset(cdf.columns):
        raise ValueError("Competitor Prices.csv must have columns: dish_name,competitor_price")
    cdf = cdf.dropna(subset=['dish_name', 'competitor_price'])
    return {str(r['dish_name']): float(r['competitor_price']) for _, r in cdf.iterrows()}


def _normalize_demand(demand_series: pd.Series) -> pd.Series:
    """Min-max normalize demand to [0,1]; handle constant series safely."""
    d = demand_series.astype(float)
    dmin, dmax = float(d.min()), float(d.max())
    if dmax - dmin < 1e-9:
        return pd.Series(np.zeros(len(d)), index=demand_series.index)
    return (d - dmin) / (dmax - dmin)


def _cap_adjustment(current_price: float, proposed_price: float, cap_percent: float = MAX_ADJUSTMENT_PERCENT) -> float:
    if current_price <= 0:
        return max(proposed_price, 0.01)
    max_up = current_price * (1 + cap_percent / 100.0)
    max_down = current_price * (1 - cap_percent / 100.0)
    return float(np.clip(proposed_price, max_down, max_up))


def recommend_prices(inputs_df: pd.DataFrame, competitor_prices: Optional[Dict[str, float]] = None) -> pd.DataFrame:
    """
    Produce competitor- and demand-aware price recommendations.

    Strategy (heuristic but effective):
    - Normalize demand to [0,1] to form demand_index.
    - Compute competitor gap if competitor_price exists: gap_pct = (current - comp)/comp.
    - Blend towards competitor price using alpha = f(demand_index, |gap|).
    - Apply buffers: underpriced at high demand may go slightly above competitor; overpriced at low demand may go below.
    - Cap the single-step adjustment by MAX_ADJUSTMENT_PERCENT.
    """
    df = inputs_df.copy()
    df['demand_index'] = _normalize_demand(df['demand'])

    comp_price_col = []
    rec_price_col = []
    change_pct_col = []
    rationale_col = []

    for _, row in df.iterrows():
        name = row['dish_name']
        p_cur = float(row['current_price'])
        d_idx = float(row['demand_index'])

        comp_price = float(competitor_prices.get(name)) if competitor_prices and name in competitor_prices else np.nan
        comp_price_col.append(comp_price if np.isfinite(comp_price) else np.nan)

        # Default target if no competitor info: gentle move based on demand
        target = p_cur
        rationale = []

        if np.isfinite(comp_price):
            gap_pct = (p_cur - comp_price) / comp_price  # positive if we're above competitor
            # Move strength alpha depends on demand and gap size
            alpha = min(1.0, GAP_SENSITIVITY * (abs(gap_pct) * 2) + (0.3 + 0.4 * d_idx))
            # Baseline blend towards competitor
            blended = (1 - alpha) * p_cur + alpha * comp_price

            # High demand and under competitor by >5%: allow slight premium
            if d_idx >= HIGH_DEMAND_Q and gap_pct < -ABOVE_COMPETITOR_BUFFER:
                target = blended * (1 + ABOVE_COMPETITOR_BUFFER)
                rationale.append("High demand; priced below competitor — nudge above by 5%")
            # Low demand and above competitor by >5%: discount below competitor
            elif d_idx <= LOW_DEMAND_Q and gap_pct > BELOW_COMPETITOR_BUFFER:
                target = blended * (1 - BELOW_COMPETITOR_BUFFER)
                rationale.append("Low demand; priced above competitor — discount 5% below")
            else:
                target = blended
                rationale.append("Aligned closer to competitor considering demand")
        else:
            # No competitor price: small demand-driven nudge
            if d_idx >= HIGH_DEMAND_Q:
                target = p_cur * 1.05
                rationale.append("High demand — gentle +5% increase")
            elif d_idx <= LOW_DEMAND_Q:
                target = p_cur * 0.95
                rationale.append("Low demand — gentle -5% decrease")
            else:
                target = p_cur
                rationale.append("Moderate demand — keep price stable")

        # Cap adjustment
        p_new = _cap_adjustment(p_cur, target)
        rec_price_col.append(p_new)
        change_pct = (p_new - p_cur) / p_cur * 100.0 if p_cur > 0 else np.nan
        change_pct_col.append(change_pct)
        rationale_col.append("; ".join(rationale))

    out = pd.DataFrame({
        'dish_name': df['dish_name'],
        'current_price': df['current_price'],
        'demand': df['demand'],
        'demand_index': df['demand_index'].round(3),
        'competitor_price': comp_price_col,
        'recommended_price': rec_price_col,
        'change_percent': np.round(change_pct_col, 2),
        'rationale': rationale_col,
    })

    return out


def main():
    print("🧮 Pricing Optimization AI Model")
    print("=" * 40)

    pricing_inputs = _load_pricing_inputs()
    if pricing_inputs is None or pricing_inputs.empty:
        print("❌ No inputs found. Provide 'Pricing Inputs.csv' or a suitable 'Menu Data.csv'.")
        return

    comp_prices = _load_competitor_prices()
    if comp_prices:
        print(f"📥 Loaded competitor prices for {len(comp_prices)} dishes")
    else:
        print("ℹ️ No competitor prices found — running demand-only adjustments")

    recs = recommend_prices(pricing_inputs, comp_prices)

    # Save results
    out_path = write_csv(recs, 'Pricing Recommendations.csv')
    print(f"✅ Saved recommendations to {out_path}")

    # Print a short preview
    preview = recs.head(10)
    print("\nTop recommendations preview:")
    for _, r in preview.iterrows():
        name = r['dish_name']
        cp = r['current_price']
        rp = r['recommended_price']
        ch = r['change_percent']
        comp = r['competitor_price']
        print(f"• {name}: {cp:.2f} → {rp:.2f} ({ch:+.1f}%)" + (f" vs competitor {comp:.2f}" if np.isfinite(comp) else ""))


if __name__ == '__main__':
    main()
