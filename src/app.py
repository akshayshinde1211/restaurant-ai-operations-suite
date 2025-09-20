import os
import subprocess
import sys
from datetime import datetime
from typing import Optional, List

import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
# Read-only mode: no image generation or writes on load

from io_utils import ROOT_DIR as PROJECT_DIR, DATA_DIR, ASSETS_DIR
logo_icon_path = os.path.join(ASSETS_DIR, 'logo.png')

st.set_page_config(
    page_title="Restaurant AI Ops",
    page_icon=(logo_icon_path if os.path.exists(logo_icon_path) else "🍽️"),
    layout="wide",
    menu_items={"Get Help": None, "Report a bug": None, "About": None}
)

# ---------- Theming (static) ----------
st.markdown(
    """
    <style>
    :root { --brand-primary: #8B4513; --brand-accent: #D2691E; --brand-light: #FFF8F0; }
    .restaurant-header {background: var(--brand-light); padding: 0.75rem 1rem; border-radius: 8px; border: 1px solid #eee;}
    .metric .stMetric {background: #fff; border: 1px solid #eee; border-radius: 8px; padding: 0.5rem;}
    h1, h2, h3 { color: var(--brand-primary); }
    /* Bigger tables and content */
    .stDataFrame table { font-size: 0.95rem; }
    .stDataFrame [data-testid="stRange"] { font-size: 0.95rem; }
    /* Hide Logs page link and Streamlit help DOM */
    a[data-testid="stSidebarNavLink"][href$="/Logs"] { display: none !important; }
    [data-testid="stHelpDoc"], [data-testid="stHelpMembersTable"] { display: none !important; }
    p:has(code.st-emotion-cache-ao4qku) { display: none !important; }
    [data-testid="stHelpValue"], [data-testid="stHelpName"], [data-testid="stHelpType"] { display: none !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------- Utilities ----------

def file_mtime(path: str) -> str:
    try:
        ts = os.path.getmtime(path)
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return "-"


def safe_read_csv(path: str) -> Optional[pd.DataFrame]:
    fp_data = os.path.join(DATA_DIR, path)
    fp_root = os.path.join(PROJECT_DIR, path)
    fp = fp_data if os.path.exists(fp_data) else fp_root
    if not os.path.exists(fp):
        return None
    try:
        return pd.read_csv(fp)
    except Exception:
        try:
            return pd.read_csv(fp, sep=';')
        except Exception:
            return None


def detect_locations() -> List[str]:
    """Scan key data files for a 'location' column and return sorted unique locations."""
    locs = set()
    for name in [
        "Sales History.csv",
        "Production Data.csv",
        "Waste Data.csv",
        "Customer Reviews.csv",
    ]:
        df = safe_read_csv(name)
        if df is not None and 'location' in df.columns:
            locs.update(df['location'].dropna().astype(str).unique().tolist())
    return sorted(locs)


def apply_location_filter(df: Optional[pd.DataFrame], selected: List[str]) -> Optional[pd.DataFrame]:
    # Filter controls removed; return df unchanged
    return df


def run_script(cmd: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, cwd=PROJECT_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return proc.returncode, proc.stdout
    except Exception as e:
        return 1, f"Failed to run {cmd}: {e}"


# ---------- India formatting helpers ----------
def indian_grouping(n: float) -> str:
    try:
        s = f"{int(round(n))}"
        # Indian grouping: last 3, then pairs
        if len(s) <= 3:
            return s
        head = s[:-3]
        tail = s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        return ",".join(parts + [tail])
    except Exception:
        return str(n)


def inr(n: float, decimals: int = 0) -> str:
    try:
        if decimals:
            return f"₹{float(n):,.{decimals}f}".replace(",", "_")  # interim
        # Integer-style with Indian grouping
        return f"₹{indian_grouping(n)}"
    except Exception:
        return f"₹{n}"


logo_path = logo_icon_path
col_h1a, col_h1b = st.columns([0.2, 0.8])
with col_h1a:
    if os.path.exists(logo_path):
        st.image(logo_path, use_container_width=True)
    else:
        st.markdown('&nbsp;')
with col_h1b:
    # Header removed per request
    st.markdown('<div class="restaurant-header">&nbsp;</div>', unsafe_allow_html=True)

# Single-location filter (read-only)
def detect_locations() -> List[str]:
    locs = set()
    for name in [
        "Sales History.csv",
        "Production Data.csv",
        "Waste Data.csv",
        "Customer Reviews.csv",
        "Demand Forecasts.csv",
    ]:
        df = safe_read_csv(name)
        if df is not None and 'location' in df.columns:
            locs.update(df['location'].dropna().astype(str).unique().tolist())
    return sorted(locs)

def apply_location_filter(df: Optional[pd.DataFrame], selected: Optional[str]) -> Optional[pd.DataFrame]:
    if df is None or selected in (None, "All") or 'location' not in df.columns:
        return df
    return df[df['location'].astype(str) == selected].copy()

available_locations = detect_locations()
sel_location = None
if available_locations:
    sel_location = st.selectbox("Location", options=["All"] + available_locations, index=0, help="View data for a specific location")

# Toolbar removed per request (no Export button)

st.title("Dashboard")

# ---------- Tabs ----------
perf_tab, pricing_tab, senti_tab, demand_tab, comp_tab, waste_tab = st.tabs([
    "Performance", "Pricing", "Sentiment", "Demand", "Competitors", "Waste"
])

# ---------- Performance Tab ----------
with perf_tab:
    st.subheader("Menu Performance Overview")
    menu_df = safe_read_csv("Menu Data.csv")
    senti_df = safe_read_csv("Sentiment Summary.csv")
    if menu_df is not None:
        # Menu Data typically doesn't have location; sentiment summary doesn't either.
        if senti_df is not None:
            menu_df = menu_df.merge(senti_df[['dish_name','avg_compound','review_count']], on='dish_name', how='left')
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Dishes", len(menu_df))
        k2.metric("Average Price (₹)", f"₹{menu_df['price'].mean():.2f}") if 'price' in menu_df.columns else k2.metric("Average Price (₹)","-")
        if 'sales' in menu_df.columns:
            k3.metric("Total Units Sold", int(menu_df['sales'].sum()))
            k4.metric("Average Rating", f"{menu_df.get('rating', pd.Series([])).mean():.2f}")
        # Caption removed per request
        # Compute cost/margin if not present
        if 'price' in menu_df.columns:
            import hashlib
            if 'cost' not in menu_df.columns:
                def derive_cost(row):
                    h = hashlib.md5(str(row['dish_name']).encode('utf-8')).hexdigest()
                    pct = (int(h[:2], 16) % 21 + 50) / 100.0  # 0.50 - 0.70
                    return float(row['price']) * pct
                menu_df['cost'] = menu_df.apply(derive_cost, axis=1)
            menu_df['Unit Margin (₹)'] = (menu_df['price'] - menu_df['cost']).clip(lower=0)
        if 'sales' in menu_df.columns and 'price' in menu_df.columns:
            menu_df['Revenue (₹)'] = menu_df['sales'] * menu_df['price']
            menu_df['Gross Profit (₹)'] = menu_df['sales'] * menu_df['Unit Margin (₹)']
            total_rev = float(menu_df['Revenue (₹)'].sum())
            total_gp = float(menu_df['Gross Profit (₹)'].sum())
            st.metric("Total Revenue (₹)", f"₹{total_rev:,.0f}")
            st.metric("Total Gross Profit (₹)", f"₹{total_gp:,.0f}")
        renamed = menu_df.rename(columns={'sales': 'Units Sold', 'price': 'Price (₹)', 'avg_compound': 'Avg Sentiment', 'review_count': 'Review Count', 'cost': 'Cost (₹)'})
        st.dataframe(renamed, use_container_width=True)
        # Summary block
        with st.container():
            st.markdown("**Summary**")
            if 'Revenue (₹)' in menu_df.columns:
                st.write(f"Total Revenue: {inr(menu_df['Revenue (₹)'].sum())} | Total Gross Profit: {inr(menu_df.get('Gross Profit (₹)', pd.Series([0])).sum())}")
        if 'sales' in menu_df.columns and 'price' in menu_df.columns:
            fig = px.scatter(menu_df, x='price', y='sales', size='Revenue (₹)', color='rating' if 'rating' in menu_df.columns else None, hover_name='dish_name', title='Price vs Units Sold')
            fig.update_layout(xaxis_title='Price (₹)', yaxis_title='Units Sold')
            st.plotly_chart(fig, use_container_width=True)
            # Profit by Dish
            if 'Gross Profit (₹)' in menu_df.columns:
                figp = px.bar(menu_df.sort_values('Gross Profit (₹)', ascending=False).head(20), x='dish_name', y='Gross Profit (₹)', title='Top Gross Profit by Dish')
                figp.update_layout(xaxis_title='Dish', yaxis_title='Gross Profit (₹)')
                st.plotly_chart(figp, use_container_width=True)
        # Recent Sales by Location (aggregated per dish)
        s_hist = safe_read_csv("Sales History.csv")
        if s_hist is not None:
            s_f = apply_location_filter(s_hist, sel_location)
            if s_f is not None and not s_f.empty:
                st.markdown("**Recent Sales**")
                agg = (
                    s_f.groupby('dish_name', as_index=False)
                       .agg(total_units=('sales_volume','sum'))
                       .sort_values('total_units', ascending=False)
                )
                st.dataframe(agg.head(50), use_container_width=True)
                st.markdown(f"_Summary_: Total Units = {indian_grouping(agg['total_units'].sum())}")
                fig2 = px.bar(agg.head(20), x='dish_name', y='total_units', title='Top Sellers')
                fig2.update_layout(xaxis_title='Dish', yaxis_title='Units Sold')
                st.plotly_chart(fig2, use_container_width=True)
                # Day-of-Week trends
                s_f['date'] = pd.to_datetime(s_f['date'], errors='coerce')
                s_f['dow'] = s_f['date'].dt.day_name()
                dow = s_f.groupby('dow', as_index=False)['sales_volume'].sum()
                # Order days
                categories = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
                dow['dow'] = pd.Categorical(dow['dow'], categories=categories, ordered=True)
                dow = dow.sort_values('dow')
                fig3 = px.bar(dow, x='dow', y='sales_volume', title='Sales by Day of Week')
                fig3.update_layout(xaxis_title='Day of Week', yaxis_title='Units Sold')
                st.plotly_chart(fig3, use_container_width=True)
                # Popularity Score (0-100) in last 30 days
                last30 = s_f[s_f['date'] >= (pd.Timestamp.now().normalize() - pd.Timedelta(days=30))]
                if not last30.empty:
                    pop = (last30.groupby('dish_name')['sales_volume'].sum()).reset_index(name='last30_units')
                    # Normalize 0-100
                    rng = pop['last30_units'].max() - pop['last30_units'].min()
                    if rng == 0:
                        pop['Popularity Score'] = 50
                    else:
                        pop['Popularity Score'] = ((pop['last30_units'] - pop['last30_units'].min()) / rng * 100).round(1)
                    st.markdown("**Popularity Score (last 30 days)**")
                    st.dataframe(pop.sort_values('Popularity Score', ascending=False), use_container_width=True)
    else:
        st.info("Generate data to populate the dashboard from the sidebar.")

# ---------- Pricing Tab ----------
with pricing_tab:
    st.subheader("AI Pricing Recommendations")
    rec_df = safe_read_csv("Pricing Recommendations.csv")
    comp_rec_df = safe_read_csv("Price Comparison Recommendations.csv")
    cols = st.columns(2)
    with cols[0]:
        st.markdown("**Demand & Competitor Aware Pricing**")
        if rec_df is not None:
            rec_df = apply_location_filter(rec_df, sel_location)
            st.dataframe(rec_df.rename(columns={'recommended_price':'Recommended Price (₹)','change_percent':'Change (%)','competitor_price':'Competitor Price (₹)','current_price':'Current Price (₹)'}), use_container_width=True)
            # Summary
            if 'change_percent' in rec_df.columns and not rec_df.empty:
                inc = int((rec_df['change_percent'] > 0).sum()); dec = int((rec_df['change_percent'] < 0).sum())
                st.markdown(f"_Summary_: Increases: {inc} • Decreases: {dec} • Avg Change: {rec_df['change_percent'].mean():+.1f}%")
            # Actionable Cards (top 5 by absolute Change %)
            top = rec_df.copy()
            if 'change_percent' in top.columns:
                top['abs_change'] = top['change_percent'].abs()
                for _, r in top.sort_values('abs_change', ascending=False).head(5).iterrows():
                    st.markdown(f"- **{r.get('dish_name','Dish')}**: Current ₹{r.get('current_price','-')}, Recommended ₹{r.get('recommended_price','-')} ({r.get('change_percent','-')}%)")
        else:
            st.info("Run Pricing Optimization from the sidebar.")
    with cols[1]:
        st.markdown("**Market Comparison Suggestions**")
        if comp_rec_df is not None:
            comp_rec_df = apply_location_filter(comp_rec_df, sel_location)
            st.dataframe(comp_rec_df.rename(columns={'suggested_price':'Suggested Price (₹)','change_percent':'Change (%)','competitor_price_median':'Competitor Median (₹)','current_price':'Current Price (₹)'}), use_container_width=True)
            # Mismatch summary (±5%)
            if {'current_price','competitor_price_median'}.issubset(comp_rec_df.columns) and not comp_rec_df.empty:
                cmp = comp_rec_df.copy()
                with np.errstate(divide='ignore', invalid='ignore'):
                    cmp['delta_pct'] = (cmp['current_price'] - cmp['competitor_price_median']) / cmp['competitor_price_median'] * 100.0
                above = int((cmp['delta_pct'] > 5).sum())
                at = int((cmp['delta_pct'].abs() <= 5).sum())
                below = int((cmp['delta_pct'] < -5).sum())
                st.markdown(f"**Market alignment**: Above: {above} • At: {at} • Below: {below}")
        else:
            st.info("Run Price Comparison from the sidebar.")

# ---------- Sentiment Tab ----------
with senti_tab:
    st.subheader("Customer Review Sentiment")
    ssum = apply_location_filter(safe_read_csv("Sentiment Summary.csv"), sel_location)
    srep = apply_location_filter(safe_read_csv("Sentiment Per Dish Report.csv"), sel_location)
    if ssum is not None:
        ssum2 = ssum.rename(columns={'avg_compound':'Avg Sentiment (compound)','review_count':'Review Count'})
        st.dataframe(ssum2.sort_values(['Review Count','Avg Sentiment (compound)'], ascending=[False, False]), use_container_width=True)
        if not ssum2.empty:
            st.markdown(f"_Summary_: Avg Sentiment = {ssum2['Avg Sentiment (compound)'].mean():.2f} • Reviews = {int(ssum2['Review Count'].sum())}")
        fig = px.bar(ssum2.sort_values('Avg Sentiment (compound)', ascending=False).head(20), x='dish_name', y='Avg Sentiment (compound)', title='Top Dishes by Sentiment')
        fig.update_layout(xaxis_title='Dish', yaxis_title='Avg Sentiment (compound)')
        st.plotly_chart(fig, use_container_width=True)
        # Top +/-
        st.markdown("**Top Positive Mentions**")
        st.dataframe(ssum2.sort_values('Avg Sentiment (compound)', ascending=False).head(5), use_container_width=True)
        st.markdown("**Top Negative Mentions**")
        st.dataframe(ssum2.sort_values('Avg Sentiment (compound)', ascending=True).head(5), use_container_width=True)
    if srep is not None:
        st.markdown("**Sample Feedback per Dish**")
        srep_f = apply_location_filter(srep, st.session_state['selected_locations']) if 'location' in (srep.columns if srep is not None else []) else srep
        st.dataframe(srep_f, use_container_width=True)
    if ssum is None and srep is None:
        st.info("Run Reviews Sentiment from the sidebar.")

# ---------- Demand Tab ----------
with demand_tab:
    st.subheader("Seasonal Demand Forecasts")
    fc = apply_location_filter(safe_read_csv("Demand Forecasts.csv"), sel_location)
    inv = apply_location_filter(safe_read_csv("Inventory Recommendations.csv"), sel_location)
    if fc is not None:
        # Apply location filter if present
        st.dataframe(fc.rename(columns={'forecast_sales':'Forecasted Sales (Monthly)'}), use_container_width=True)
        if {'dish_name','date','forecast_sales'}.issubset(fc.columns):
            dish = st.selectbox("Select dish", sorted(fc['dish_name'].unique().tolist()))
            fc_dish = fc[fc['dish_name']==dish].copy()
            st.line_chart(fc_dish.set_index('date')['forecast_sales'], height=280)
        if 'forecast_sales' in fc.columns and not fc.empty:
            st.markdown(f"_Summary_: Total Forecast (all rows) = {indian_grouping(fc['forecast_sales'].sum())}")
    if inv is not None:
        st.markdown("**Inventory Recommendations**")
        # Filters removed
        inv2 = inv.rename(columns={'change_percent':'Change (%)'})
        st.dataframe(inv2.sort_values('Change (%)', ascending=False), use_container_width=True)
    if fc is None and inv is None:
        st.info("Run Demand Forecasting from the sidebar.")

# ---------- Competitors Tab ----------
with comp_tab:
    st.subheader("Competitor Prices")
    clive = apply_location_filter(safe_read_csv("Competitor Prices Live.csv"), sel_location)
    cagg = safe_read_csv("Price Comparison Recommendations.csv")
    if clive is not None:
        st.markdown("**Live Samples**")
        st.dataframe(clive, use_container_width=True)
        if not clive.empty and 'price' in clive.columns:
            st.markdown(f"_Summary_: Rows: {len(clive)} • Avg Price: {inr(clive['price'].mean(), 2)}")
    if cagg is not None:
        st.markdown("**Aggregated Suggestions**")
        st.dataframe(cagg.rename(columns={'suggested_price':'Suggested Price','change_percent':'Change (%)','competitor_price_median':'Competitor Median'}), use_container_width=True)
    if clive is None and cagg is None:
        st.info("Generate data and run Price Comparison from the sidebar.")

# ---------- Waste Tab ----------
with waste_tab:
    st.subheader("Kitchen Waste Optimization")
    wsum = safe_read_csv("Waste Summary.csv")
    wrec = safe_read_csv("Waste Recommendations.csv")

    # If a specific location is selected and daily files have 'location', recompute KPIs in-memory
    do_loc = sel_location not in (None, "All")
    s = safe_read_csv("Sales History.csv")
    p = safe_read_csv("Production Data.csv")
    w = safe_read_csv("Waste Data.csv")
    can_compute = (
        s is not None and p is not None and w is not None and
        'location' in s.columns and 'location' in p.columns and 'location' in w.columns
    )

    if do_loc and can_compute:
        s = apply_location_filter(s, sel_location)
        p = apply_location_filter(p, sel_location)
        w = apply_location_filter(w, sel_location)
        if s is not None and p is not None and w is not None and not s.empty and not p.empty and not w.empty:
            s1 = s[['dish_name','date','sales_volume']].copy()
            p1 = p[['dish_name','date','produced_qty']].copy()
            w1 = w[['dish_name','date','waste_qty']].copy()
            s1['date'] = pd.to_datetime(s1['date'], errors='coerce')
            p1['date'] = pd.to_datetime(p1['date'], errors='coerce')
            w1['date'] = pd.to_datetime(w1['date'], errors='coerce')
            s1['sales_volume'] = pd.to_numeric(s1['sales_volume'], errors='coerce').fillna(0).astype(int)
            p1['produced_qty'] = pd.to_numeric(p1['produced_qty'], errors='coerce').fillna(0).astype(int)
            w1['waste_qty'] = pd.to_numeric(w1['waste_qty'], errors='coerce').fillna(0).astype(int)
            daily = s1.merge(p1, on=['dish_name','date'], how='outer').merge(w1, on=['dish_name','date'], how='outer').fillna(0)
            daily['overproduction'] = (daily['produced_qty'] - daily['sales_volume']).clip(lower=0)
            grp = daily.groupby('dish_name')
            wsum_calc = pd.DataFrame({
                'dish_name': grp.size().index,
                'days': grp.size().values,
                'total_sales': grp['sales_volume'].sum().values,
                'total_produced': grp['produced_qty'].sum().values,
                'total_waste': grp['waste_qty'].sum().values,
                'total_overproduction': grp['overproduction'].sum().values,
                'avg_daily_sales': grp['sales_volume'].mean().values,
                'avg_daily_produced': grp['produced_qty'].mean().values,
                'avg_daily_waste': grp['waste_qty'].mean().values,
            })
            wsum_calc['avg_waste_rate'] = np.where(
                wsum_calc['total_produced'] > 0,
                wsum_calc['total_waste'] / wsum_calc['total_produced'], 0.0
            )
            wsum2 = wsum_calc.rename(columns={'avg_waste_rate':'Average Waste Rate','avg_daily_sales':'Avg Daily Sales','avg_daily_produced':'Avg Daily Produced','avg_daily_waste':'Avg Daily Waste'})
            st.dataframe(wsum2.sort_values('Average Waste Rate', ascending=False), use_container_width=True)
            top = wsum_calc.sort_values('avg_waste_rate', ascending=False).head(15)
            fig = px.bar(top, x='dish_name', y='avg_waste_rate', title='Top Waste Rates (Selected Location)')
            fig.update_layout(xaxis_title='Dish', yaxis_title='Average Waste Rate')
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No daily data available for the selected location.")
    else:
        if wsum is not None:
            wsum2 = wsum.rename(columns={'avg_waste_rate':'Average Waste Rate','avg_daily_sales':'Avg Daily Sales','avg_daily_produced':'Avg Daily Produced','avg_daily_waste':'Avg Daily Waste'})
            st.dataframe(wsum2, use_container_width=True)
            top = wsum.sort_values('avg_waste_rate', ascending=False).head(15)
            fig = px.bar(top, x='dish_name', y='avg_waste_rate', title='Top Waste Rates')
            fig.update_layout(xaxis_title='Dish', yaxis_title='Average Waste Rate')
            st.plotly_chart(fig, use_container_width=True)
    if wrec is not None:
        st.markdown("**Recommended Actions**")
        wrec2 = wrec.rename(columns={'suggested_actions':'Suggested Actions','target_production_change':'Target Production Change','recommended_daily_batch_size':'Recommended Daily Batch Size','forecast_change_next3m_pct':'Forecast Change Next 3M (%)'})
        st.dataframe(wrec2, use_container_width=True)
    if wsum is None and wrec is None:
        st.info("Generate data and run Waste Optimization from the sidebar.")

# (Read-only mode: logs page removed from main tabs; use pages/Logs.py if needed)

st.caption("© 2025 Restaurant AI Ops • Demo with synthetic data • Mobile-responsive via Streamlit")
