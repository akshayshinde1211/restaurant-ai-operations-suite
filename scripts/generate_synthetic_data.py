"""
Synthetic CSV Data Generator
===========================

Generates realistic synthetic datasets for the menu optimization suite:
- Sales History.csv
- Customer Reviews.csv
- Competitor Prices.csv
- Competitor Prices Live.csv (simulated real-time; multiple sources)
- Pricing Inputs.csv
- Menu Data.csv
- Production Data.csv (daily produced quantities per dish)
- Waste Data.csv (daily waste quantities per dish)

Defaults produce 30 dishes, ~180 days of sales history (>5,000 rows),
which far exceeds the 200+ rows requirement. You can control sizes via args.

Usage examples:
- python3 generate_synthetic_data.py
- python3 generate_synthetic_data.py --dishes 40 --days 365
- python3 generate_synthetic_data.py --minimal 250   # ~250 sales rows
"""

from __future__ import annotations
import argparse
import os
import random
from datetime import datetime, timedelta
from typing import List, Dict

import numpy as np
import pandas as pd
from io_utils import write_csv

RNG = np.random.default_rng(42)

DISHES_DEFAULT = [
    "Butter Chicken", "Paneer Tikka", "Biryani", "Aloo Gobi", "Palak Paneer",
    "Dal Makhani", "Tandoori Chicken", "Chole Bhature", "Pav Bhaji", "Dosa",
    "Samosa", "Methi Thepla", "Kachori", "Momos", "Vada Pav", "Rajma Chawal",
    "Baingan Bharta", "Pesarattu", "Kadhi Pakora", "Tandoori Roti", "Gulab Jamun",
    "Rasgulla", "Jalebi", "Pulao", "Tandoori Fish", "Malai Kofta", "Pani Puri",
    "Aloo Paratha", "Bhindi Masala", "Pongal", "Lassi", "Kheer", "Rogan Josh",
    "Gosht Biryani", "Chana Masala", "Hakka Noodles", "Cheese Naan",
    "Mutton Seekh Kebab", "Dhokla", "Litti Chokha", "Fish Curry", "Sev Puri",
    "Tandoori Shrimp", "Amritsari Macchi", "Chili Paneer", "Keema Naan",
    "Shahi Paneer"
]

LOCATIONS = [f"Location {i}" for i in range(1, 26)]  # 25 locations

INGREDIENT_BANK = [
    "Chicken", "Paneer", "Rice", "Tomato", "Onion", "Spices", "Cream",
    "Garlic", "Ginger", "Chili", "Coriander", "Cumin", "Masala",
    "Butter", "Yogurt", "Mint", "Lemon", "Cheese", "Potato", "Flour"
]


def random_ingredients(k: int = 4) -> str:
    return ", ".join(random.sample(INGREDIENT_BANK, k))


def generate_menu(dishes: List[str]) -> pd.DataFrame:
    rows = []
    for d in dishes:
        base_price = float(RNG.uniform(59.99, 549.99))
        popularity = int(RNG.integers(40, 200))
        sales = int(RNG.integers(60, 600))
        rating = round(float(RNG.uniform(3.8, 4.9)), 1)
        rows.append({
            'dish_name': d,
            'ingredients': random_ingredients(4),
            'price': round(base_price, 2),
            'popularity': popularity,
            'sales': sales,
            'rating': rating
        })
    return pd.DataFrame(rows)


def generate_competitors(dishes: List[str], menu: pd.DataFrame) -> pd.DataFrame:
    comp = []
    price_map = dict(zip(menu['dish_name'], menu['price']))
    for d in dishes:
        p = price_map[d]
        comp_price = float(p * RNG.uniform(0.9, 1.1))
        comp.append({'dish_name': d, 'competitor_price': round(comp_price, 2)})
    return pd.DataFrame(comp)


def generate_competitors_live(dishes: List[str], menu: pd.DataFrame) -> pd.DataFrame:
    # Simulate multiple competitor sources with slight deviations and timestamps
    sources = ["google", "yelp", "ubereats"]
    now = datetime.utcnow()
    price_map = dict(zip(menu['dish_name'], menu['price']))
    rows = []
    for d in dishes:
        base = float(price_map[d])
        for s in sources:
            # allow a bit larger variance to simulate market movement
            price = round(float(base * RNG.uniform(0.88, 1.12)), 2)
            ts = (now - timedelta(minutes=int(RNG.integers(0, 120)))).isoformat(timespec='seconds') + 'Z'
            rows.append({
                'dish_name': d,
                'competitor_price': price,
                'source': s,
                'timestamp': ts,
            })
    return pd.DataFrame(rows)


def generate_pricing_inputs(dishes: List[str], menu: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for d in dishes:
        price = float(menu.loc[menu['dish_name'] == d, 'price'].iloc[0])
        demand = int(RNG.integers(80, 400))
        rows.append({'dish_name': d, 'current_price': round(price, 2), 'demand': demand})
    return pd.DataFrame(rows)


def seasonal_multiplier(date: datetime) -> float:
    # Simple seasonality: weekends higher, monthly wave
    weekend = 1.2 if date.weekday() >= 5 else 1.0
    month_wave = 1.0 + 0.15 * np.sin((date.timetuple().tm_yday / 365.0) * 2 * np.pi)
    return weekend * month_wave


def generate_sales_history(dishes: List[str], menu: pd.DataFrame, days: int) -> pd.DataFrame:
    end_date = datetime.today().date()
    start_date = end_date - timedelta(days=days - 1)
    price_map = dict(zip(menu['dish_name'], menu['price']))

    rows = []
    for d in dishes:
        base_demand = float(RNG.uniform(10, 60))  # baseline units per day
        volatility = float(RNG.uniform(0.05, 0.25))
        for i in range(days):
            dt = start_date + timedelta(days=i)
            season = seasonal_multiplier(datetime(dt.year, dt.month, dt.day))
            noise = RNG.normal(0, volatility * base_demand)
            units = max(0.0, base_demand * season + noise)
            units_int = int(round(units))
            price = float(price_map[d])
            revenue = round(units_int * price, 2)
            rows.append({
                'dish_name': d,
                'date': dt.isoformat(),
                'sales_volume': units_int,
                'price': round(price, 2),
                'revenue': revenue,
                'location': RNG.choice(LOCATIONS)
            })
    df = pd.DataFrame(rows)
    return df


def generate_production_and_waste(sales_df: pd.DataFrame) -> (pd.DataFrame, pd.DataFrame):
    """Create Production Data and Waste Data using sales history as baseline.
    Production = sales + overproduction (randomized by dish),
    Waste = max(production - sales, 0) with some additional spoilage variance.
    """
    df = sales_df.copy()
    # Assign dish-specific overproduction factors (avg 0% to 20%)
    dishes = df['dish_name'].unique().tolist()
    op_map = {d: float(RNG.uniform(0.0, 0.2)) for d in dishes}
    # Daily production as sales + overproduction + small noise
    df['overproduction_rate'] = df['dish_name'].map(op_map)
    df['planned_over'] = (df['sales_volume'] * df['overproduction_rate']).round().astype(int)
    # Add small random variation
    noise = RNG.integers(-2, 3, size=len(df))
    produced = (df['sales_volume'].astype(int) + df['planned_over'] + noise).clip(lower=0)
    production = pd.DataFrame({
        'dish_name': df['dish_name'],
        'date': df['date'],
        'produced_qty': produced.astype(int),
        'location': df['location']
    })

    # Waste = produced - sold + spoilage noise >= 0
    spoilage = RNG.integers(0, 2, size=len(df))  # small additional waste
    waste_qty = (produced - df['sales_volume'].astype(int) + spoilage).clip(lower=0)
    waste = pd.DataFrame({
        'dish_name': df['dish_name'],
        'date': df['date'],
        'waste_qty': waste_qty.astype(int),
        'location': df['location']
    })
    return production, waste

POS_REVIEW_TEMPLATES_POS = [
    "Amazing flavor, would order again!",
    "Spicy and crispy, just right.",
    "Comforting and delicious.",
    "Perfectly cooked and well-seasoned.",
    "Fresh and vibrant taste!",
]
POS_REVIEW_TEMPLATES_NEG = [
    "Too oily for my liking.",
    "Could be more flavorful.",
    "Overcooked a bit.",
    "A tad too salty.",
    "Texture wasn't great.",
]


def generate_customer_reviews(dishes: List[str]) -> pd.DataFrame:
    rows = []
    for d in dishes:
        n = int(RNG.integers(2, 6))
        for _ in range(n):
            positive = bool(RNG.integers(0, 2))
            if positive:
                txt = random.choice(POS_REVIEW_TEMPLATES_POS)
                sent = float(RNG.uniform(0.4, 0.95))
                rating = float(RNG.uniform(4.1, 5.0))
            else:
                txt = random.choice(POS_REVIEW_TEMPLATES_NEG)
                sent = float(RNG.uniform(-0.7, 0.2))
                rating = float(RNG.uniform(2.5, 4.2))
            rows.append({
                'dish_name': d,
                'customer_review': txt,
                'sentiment_score': round(sent, 2),
                'rating': round(rating, 1),
                'location': RNG.choice(LOCATIONS)
            })
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description="Generate synthetic CSV datasets")
    ap.add_argument('--dishes', type=int, default=30, help='Number of dishes to include')
    ap.add_argument('--days', type=int, default=180, help='Number of days of sales history to generate')
    ap.add_argument('--minimal', type=int, default=0, help='If >0, target approximately this many sales rows (overrides days)')
    args = ap.parse_args()

    # Prepare dish list
    dishes = DISHES_DEFAULT.copy()
    if args.dishes > len(dishes):
        # Extend by adding generic names if more than default list requested
        extra = [f"Dish {i}" for i in range(args.dishes - len(dishes))]
        dishes.extend(extra)
    else:
        dishes = dishes[:args.dishes]

    # Determine days if minimal is set
    if args.minimal and args.dishes > 0:
        # Roughly rows = dishes * days; solve days ~ minimal / dishes
        approx_days = max(7, int(np.ceil(args.minimal / max(1, args.dishes))))
        args.days = approx_days

    # Ensure unique dish names and fill to requested count if needed
    # Preserve order with dict.fromkeys
    dishes = list(dict.fromkeys(dishes))
    if len(dishes) < args.dishes:
        base_idx = 1
        while len(dishes) < args.dishes:
            candidate = f"Chef's Special {base_idx}"
            if candidate not in dishes:
                dishes.append(candidate)
            base_idx += 1

    print(f"Generating data for {len(dishes)} dishes and {args.days} days (~{len(dishes)*args.days} sales rows)...")

    # Generate datasets
    menu_df = generate_menu(dishes)
    comp_df = generate_competitors(dishes, menu_df)
    comp_live_df = generate_competitors_live(dishes, menu_df)
    pricing_inputs_df = generate_pricing_inputs(dishes, menu_df)
    sales_df = generate_sales_history(dishes, menu_df, args.days)
    prod_df, waste_df = generate_production_and_waste(sales_df)
    reviews_df = generate_customer_reviews(dishes)

    # Write to CSVs in data/ via io_utils
    write_csv(menu_df, 'Menu Data.csv')
    write_csv(comp_df, 'Competitor Prices.csv')
    write_csv(comp_live_df, 'Competitor Prices Live.csv')
    write_csv(pricing_inputs_df, 'Pricing Inputs.csv')
    write_csv(sales_df, 'Sales History.csv')
    write_csv(reviews_df, 'Customer Reviews.csv')
    write_csv(prod_df, 'Production Data.csv')
    write_csv(waste_df, 'Waste Data.csv')

    print("✅ Wrote files:")
    print(f"- Menu Data.csv ({len(menu_df)} rows)")
    print(f"- Competitor Prices.csv ({len(comp_df)} rows)")
    print(f"- Competitor Prices Live.csv ({len(comp_live_df)} rows)")
    print(f"- Pricing Inputs.csv ({len(pricing_inputs_df)} rows)")
    print(f"- Sales History.csv ({len(sales_df)} rows)")
    print(f"- Customer Reviews.csv ({len(reviews_df)} rows)")
    print(f"- Production Data.csv ({len(prod_df)} rows)")
    print(f"- Waste Data.csv ({len(waste_df)} rows)")


if __name__ == '__main__':
    main()
