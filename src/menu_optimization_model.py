"""
Menu Optimization AI Model
==========================

This module implements an AI-powered menu optimization system that analyzes
dish performance and provides recommendations for menu management.

Inputs: dish_name, price, popularity, sales, rating
Goal: Recommend dishes to keep/remove, optimize pricing
Outputs: Suggested items to keep, remove, or update pricing
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, classification_report
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Tuple, Any
import os
from io_utils import get_assets_path
import warnings
warnings.filterwarnings('ignore')


class MenuOptimizationModel:
    """
    AI Model for Menu Optimization
    
    This class implements machine learning algorithms to analyze menu items
    and provide actionable recommendations for restaurant menu management.
    """
    
    def __init__(self):
        self.price_optimizer = RandomForestRegressor(n_estimators=100, random_state=42)
        self.performance_classifier = RandomForestClassifier(n_estimators=100, random_state=42)
        self.scaler = StandardScaler()
        self.label_encoder = LabelEncoder()
        self.is_trained = False
        self.feature_importance = {}
        
    def load_data(self, csv_path: str) -> pd.DataFrame:
        """Load and preprocess menu data from CSV file."""
        try:
            df = pd.read_csv(csv_path)
            # Show last modified time for transparency this run
            try:
                mtime = os.path.getmtime(csv_path)
                from datetime import datetime
                ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
                print(f"✅ Loaded {len(df)} menu items from {csv_path} (last modified: {ts})")
            except Exception:
                print(f"✅ Loaded {len(df)} menu items from {csv_path}")
            return df
        except Exception as e:
            print(f"❌ Error loading data: {e}")
            return None
    
    def preprocess_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Preprocess the menu data for machine learning.
        
        Args:
            df: Raw menu dataframe
            
        Returns:
            Processed dataframe ready for ML
        """
        # Create a copy to avoid modifying original data
        processed_df = df.copy()
        
        # Calculate derived features
        processed_df['revenue'] = processed_df['price'] * processed_df['sales']
        processed_df['profit_margin'] = processed_df['price'] * 0.3  # Assume 30% profit margin
        processed_df['profit_per_sale'] = processed_df['price'] * 0.3
        processed_df['profit_total'] = processed_df['profit_per_sale'] * processed_df['sales']
        processed_df['popularity_per_sale'] = processed_df['popularity'] / (processed_df['sales'] + 1)
        processed_df['price_per_rating'] = processed_df['price'] / processed_df['rating']
        
        # Create performance categories
        processed_df['performance_score'] = (
            processed_df['sales'] * 0.4 + 
            processed_df['popularity'] * 0.3 + 
            processed_df['rating'] * 20 * 0.3
        )
        
        # Categorize performance (High, Medium, Low)
        performance_quantiles = processed_df['performance_score'].quantile([0.33, 0.67])
        processed_df['performance_category'] = pd.cut(
            processed_df['performance_score'],
            bins=[-np.inf, performance_quantiles[0.33], performance_quantiles[0.67], np.inf],
            labels=['Low', 'Medium', 'High']
        )
        
        # Calculate optimal price indicators
        processed_df['revenue_per_popularity'] = processed_df['revenue'] / (processed_df['popularity'] + 1)

        # Optionally merge sentiment summary if available (without affecting ML feature vectors)
        sentiment_path = 'Sentiment Summary.csv'
        if os.path.exists(sentiment_path):
            try:
                sent_df = pd.read_csv(sentiment_path)
                expected_cols = {'dish_name', 'avg_compound', 'review_count', 'recent_30d_reviews'}
                if expected_cols.issubset(set(sent_df.columns)):
                    # Log file mtime and rows
                    try:
                        mtime = os.path.getmtime(sentiment_path)
                        from datetime import datetime
                        ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
                        print(f"🧾 Sentiment Summary loaded ({len(sent_df)} rows, last modified: {ts})")
                    except Exception:
                        print(f"🧾 Sentiment Summary loaded ({len(sent_df)} rows)")
                    processed_df = processed_df.merge(
                        sent_df[['dish_name', 'avg_compound', 'review_count', 'recent_30d_reviews']],
                        on='dish_name', how='left'
                    )
                    # Fill missing values with neutral/zeros
                    processed_df['avg_compound'] = processed_df['avg_compound'].fillna(0.0)
                    processed_df['review_count'] = processed_df['review_count'].fillna(0).astype(int)
                    processed_df['recent_30d_reviews'] = processed_df['recent_30d_reviews'].fillna(0).astype(int)
                else:
                    print("⚠️ Sentiment Summary.csv missing expected columns — skipping merge")
            except Exception as e:
                print(f"⚠️ Failed to merge sentiment summary: {e}")
        
        return processed_df
    
    def prepare_features(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Prepare feature matrices for training.
        
        Returns:
            X: Feature matrix
            y_price: Target for price optimization
            y_performance: Target for performance classification
        """
        # Select features for the model
        feature_columns = [
            'price', 'popularity', 'sales', 'rating',
            'revenue', 'profit_margin', 'popularity_per_sale', 'price_per_rating'
        ]
        
        X = df[feature_columns].values
        
        # Target for price optimization (optimal price based on performance)
        y_price = df['price'].values
        
        # Target for performance classification
        y_performance = self.label_encoder.fit_transform(df['performance_category'])
        
        return X, y_price, y_performance
    
    def train_model(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Train the menu optimization model.
        
        Args:
            df: Preprocessed menu dataframe
            
        Returns:
            Training results and metrics
        """
        print("🚀 Training Menu Optimization Model...")
        
        # Prepare features
        X, y_price, y_performance = self.prepare_features(df)
        
        # Scale features
        X_scaled = self.scaler.fit_transform(X)
        
        # Split data for training
        X_train, X_test, y_price_train, y_price_test, y_perf_train, y_perf_test = train_test_split(
            X_scaled, y_price, y_performance, test_size=0.2, random_state=42
        )
        
        # Train price optimization model
        self.price_optimizer.fit(X_train, y_price_train)
        price_predictions = self.price_optimizer.predict(X_test)
        price_mse = mean_squared_error(y_price_test, price_predictions)
        
        # Train performance classification model
        self.performance_classifier.fit(X_train, y_perf_train)
        perf_predictions = self.performance_classifier.predict(X_test)
        
        # Store feature importance
        feature_names = [
            'price', 'popularity', 'sales', 'rating',
            'revenue', 'profit_margin', 'popularity_per_sale', 'price_per_rating'
        ]
        
        self.feature_importance = {
            'price_optimization': dict(zip(feature_names, self.price_optimizer.feature_importances_)),
            'performance_classification': dict(zip(feature_names, self.performance_classifier.feature_importances_))
        }
        
        self.is_trained = True
        
        results = {
            'price_mse': price_mse,
            'price_rmse': np.sqrt(price_mse),
            'performance_accuracy': np.mean(perf_predictions == y_perf_test),
            'feature_importance': self.feature_importance
        }
        
        print(f"✅ Model trained successfully!")
        print(f"   Price RMSE: {results['price_rmse']:.2f}")
        print(f"   Performance Accuracy: {results['performance_accuracy']:.2%}")
        
        return results
    
    def predict_optimal_price(self, dish_data: Dict[str, float]) -> float:
        """
        Predict optimal price for a dish based on its characteristics.
        
        Args:
            dish_data: Dictionary with dish characteristics
            
        Returns:
            Optimal price prediction
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        # Safely extract inputs with defaults and validation
        price = dish_data.get('price', None)
        if price is None:
            raise ValueError("Missing required field 'price' in dish_data")
        popularity = dish_data.get('popularity', 0.0)
        sales = dish_data.get('sales', 0.0)
        rating = dish_data.get('rating', 4.0)
        # Avoid divide-by-zero for rating-derived features
        rating = max(float(rating), 0.1)
        
        # Prepare feature vector
        features = np.array([[
            float(price),
            float(popularity),
            float(sales),
            float(rating),
            float(price) * float(sales),  # revenue
            float(price) * 0.3,  # profit_margin
            float(popularity) / (float(sales) + 1.0),  # popularity_per_sale
            float(price) / float(rating)  # price_per_rating
        ]])
        
        # Scale features
        features_scaled = self.scaler.transform(features)
        
        # Predict optimal price
        optimal_price = self.price_optimizer.predict(features_scaled)[0]
        
        return optimal_price
    
    def classify_performance(self, dish_data: Dict[str, float]) -> str:
        """
        Classify dish performance as High, Medium, or Low.
        
        Args:
            dish_data: Dictionary with dish characteristics
            
        Returns:
            Performance category
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        # Safely extract inputs with defaults and validation
        price = dish_data.get('price', None)
        if price is None:
            raise ValueError("Missing required field 'price' in dish_data")
        popularity = dish_data.get('popularity', 0.0)
        sales = dish_data.get('sales', 0.0)
        rating = dish_data.get('rating', 4.0)
        rating = max(float(rating), 0.1)
        
        # Prepare feature vector (same as price prediction)
        features = np.array([[
            float(price),
            float(popularity),
            float(sales),
            float(rating),
            float(price) * float(sales),
            float(price) * 0.3,
            float(popularity) / (float(sales) + 1.0),
            float(price) / float(rating)
        ]])
        
        # Scale features
        features_scaled = self.scaler.transform(features)
        
        # Predict performance category
        performance_idx = self.performance_classifier.predict(features_scaled)[0]
        performance_category = self.label_encoder.inverse_transform([performance_idx])[0]
        
        return performance_category
    
    def generate_recommendations(self, df: pd.DataFrame, competitor_prices: Dict[str, float] = None) -> Dict[str, List[Dict]]:
        """
        Generate comprehensive menu recommendations.
        
        Args:
            df: Menu dataframe
            competitor_prices: Optional mapping of dish_name -> competitor price
            
        Returns:
            Dictionary with recommendations for keep, remove, and price updates
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before generating recommendations")
        
        recommendations = {
            'keep': [],
            'remove': [],
            'update_pricing': []
        }
        
        # Compute profitability threshold for removal consideration (bottom quartile)
        profit_threshold = df['profit_total'].quantile(0.25) if 'profit_total' in df.columns else None
        
        for idx, row in df.iterrows():
            dish_data = {
                'price': row['price'],
                'popularity': row['popularity'],
                'sales': row['sales'],
                'rating': row['rating']
            }
            
            # Get predictions
            optimal_price = self.predict_optimal_price(dish_data)
            performance = self.classify_performance(dish_data)
            
            # Calculate metrics
            current_price = row['price']
            price_difference = optimal_price - current_price
            price_change_percent = (price_difference / current_price) * 100
            
            dish_info = {
                'dish_name': row['dish_name'],
                'current_price': current_price,
                'optimal_price': optimal_price,
                'price_difference': price_difference,
                'price_change_percent': price_change_percent,
                'performance': performance,
                'current_sales': row['sales'],
                'current_popularity': row['popularity'],
                'rating': row['rating'],
                'profit_total': row.get('profit_total', np.nan)
            }

            # Attach sentiment info if present
            if 'avg_compound' in row and 'review_count' in row:
                dish_info['avg_compound'] = row['avg_compound']
                dish_info['review_count'] = int(row['review_count']) if not pd.isna(row['review_count']) else 0
                dish_info['recent_30d_reviews'] = int(row['recent_30d_reviews']) if 'recent_30d_reviews' in row and not pd.isna(row['recent_30d_reviews']) else 0
            
            # Make recommendations based on performance, sales, profitability, and sentiment (if available)
            low_profit = (profit_threshold is not None and row.get('profit_total', np.inf) <= profit_threshold)
            negative_sentiment = ('avg_compound' in row and row['avg_compound'] <= -0.2)
            positive_sentiment = ('avg_compound' in row and row['avg_compound'] >= 0.3)
            strong_volume = ('review_count' in row and row['review_count'] >= max(5, df['review_count'].median() if 'review_count' in df.columns else 5))

            if performance == 'Low' and (row['sales'] < 80 or low_profit) and not positive_sentiment:
                # Low performing dishes with poor sales - consider removal
                base_reason = f"Low performance (sales: {row['sales']}, popularity: {row['popularity']})"
                if low_profit:
                    base_reason += f"; Low profitability (profit_total: {row.get('profit_total', np.nan):.2f})"
                if negative_sentiment:
                    base_reason += f"; Negative sentiment (avg_compound: {row['avg_compound']:.2f})"
                dish_info['reason'] = base_reason
                recommendations['remove'].append(dish_info)
                
            elif performance == 'High' or (performance == 'Medium' and row['rating'] >= 4.5):
                # High performing dishes or medium with excellent ratings - keep
                reason = f"Strong performance (rating: {row['rating']}, sales: {row['sales']})"
                if positive_sentiment:
                    reason += f"; Positive sentiment (avg_compound: {row['avg_compound']:.2f})"
                dish_info['reason'] = reason
                recommendations['keep'].append(dish_info)
                
            else:
                # Medium performance dishes - keep but consider price optimization
                reason = "Moderate performance — consider price optimization"
                if positive_sentiment and strong_volume:
                    reason += "; Strong customer sentiment — pair with promotions"
                elif negative_sentiment:
                    reason += "; Address negative feedback (quality/experience)"
                dish_info['reason'] = reason
                recommendations['keep'].append(dish_info)
            
            # Check for significant price optimization opportunities
            if abs(price_change_percent) > 10:  # More than 10% price change suggested
                price_info = dish_info.copy()
                if price_change_percent > 0:
                    price_info['recommendation'] = f"Increase price by {price_change_percent:.1f}%"
                else:
                    price_info['recommendation'] = f"Decrease price by {abs(price_change_percent):.1f}%"
                
                price_info['reason'] = "Significant price optimization opportunity detected"
                recommendations['update_pricing'].append(price_info)

            # Competitor-aware price recommendations
            if competitor_prices and isinstance(competitor_prices, dict):
                comp_price = competitor_prices.get(row['dish_name'])
                if comp_price is not None and np.isfinite(comp_price):
                    # Determine gap vs competitor
                    gap_pct = ((current_price - comp_price) / comp_price) * 100
                    # Popularity signal
                    pop = row['popularity']
                    # Heuristic rules
                    comp_price_info = dish_info.copy()
                    comp_price_info['competitor_price'] = float(comp_price)
                    comp_price_info['competitor_gap_percent'] = float(gap_pct)
                    if pop >= df['popularity'].quantile(0.67) and gap_pct < -5:
                        comp_price_info['recommendation'] = "Raise price closer to competitor (high popularity, priced low)"
                        comp_price_info['reason'] = f"High popularity ({pop}) and {abs(gap_pct):.1f}% below competitor"
                        recommendations['update_pricing'].append(comp_price_info)
                    elif pop <= df['popularity'].quantile(0.33) and gap_pct > 5:
                        comp_price_info['recommendation'] = "Lower price to be more competitive (low popularity, priced high)"
                        comp_price_info['reason'] = f"Low popularity ({pop}) and {gap_pct:.1f}% above competitor"
                        recommendations['update_pricing'].append(comp_price_info)

        return recommendations
    
    def visualize_analysis(self, df: pd.DataFrame, save_path: str = None):
        """
        Create visualizations for menu analysis.
        
        Args:
            df: Processed menu dataframe
            save_path: Optional path to save the plot
        """
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('Menu Optimization Analysis', fontsize=16, fontweight='bold')
        
        # 1. Price vs Sales scatter plot
        axes[0, 0].scatter(df['price'], df['sales'], c=df['rating'], cmap='viridis', alpha=0.7)
        axes[0, 0].set_xlabel('Price')
        axes[0, 0].set_ylabel('Sales')
        axes[0, 0].set_title('Price vs Sales (colored by Rating)')
        cbar1 = plt.colorbar(axes[0, 0].collections[0], ax=axes[0, 0])
        cbar1.set_label('Rating')
        
        # 2. Performance distribution
        performance_counts = df['performance_category'].value_counts()
        axes[0, 1].pie(performance_counts.values, labels=performance_counts.index, autopct='%1.1f%%')
        axes[0, 1].set_title('Performance Category Distribution')
        
        # 3. Revenue analysis
        df['revenue'] = df['price'] * df['sales']
        top_revenue = df.nlargest(8, 'revenue')
        axes[1, 0].barh(top_revenue['dish_name'], top_revenue['revenue'])
        axes[1, 0].set_xlabel('Revenue')
        axes[1, 0].set_title('Top Revenue Generating Dishes')
        axes[1, 0].tick_params(axis='y', labelsize=8)
        
        # 4. Feature importance (if model is trained)
        if self.is_trained and self.feature_importance:
            importance_data = self.feature_importance['price_optimization']
            features = list(importance_data.keys())
            importance_values = list(importance_data.values())
            
            axes[1, 1].barh(features, importance_values)
            axes[1, 1].set_xlabel('Feature Importance')
            axes[1, 1].set_title('Price Optimization Feature Importance')
            axes[1, 1].tick_params(axis='y', labelsize=8)
        
        plt.tight_layout()
        # Read-only mode: do not save or show figures. Dashboard handles visualization.
        plt.close(fig)
    
    def print_recommendations_summary(self, recommendations: Dict[str, List[Dict]]):
        """
        Print a formatted summary of recommendations.
        
        Args:
            recommendations: Dictionary with menu recommendations
        """
        print("\n" + "="*60)
        print("🍽️  MENU OPTIMIZATION RECOMMENDATIONS")
        print("="*60)
        
        # Keep recommendations
        print(f"\n✅ DISHES TO KEEP ({len(recommendations['keep'])} items):")
        print("-" * 40)
        for dish in recommendations['keep']:
            print(f"• {dish['dish_name']}")
            print(f"  Current: ${dish['current_price']:.2f} | Sales: {dish['current_sales']} | Rating: {dish['rating']}")
            print(f"  Performance: {dish.get('performance','-')} | {dish.get('reason','-')}")
            print()
        
        # Remove recommendations
        print(f"\n❌ DISHES TO CONSIDER REMOVING ({len(recommendations['remove'])} items):")
        print("-" * 40)
        for dish in recommendations['remove']:
            print(f"• {dish['dish_name']}")
            print(f"  Current: ${dish['current_price']:.2f} | Sales: {dish['current_sales']} | Rating: {dish['rating']}")
            print(f"  Reason: {dish.get('reason','-')}")
            print()
        
        # Price update recommendations
        print(f"\n💰 PRICING OPTIMIZATION OPPORTUNITIES ({len(recommendations['update_pricing'])} items):")
        print("-" * 40)
        for dish in recommendations['update_pricing']:
            print(f"• {dish['dish_name']}")
            print(f"  Current: ${dish['current_price']:.2f} → Optimal: ${dish['optimal_price']:.2f}")
            print(f"  {dish['recommendation']}")
            print(f"  Reason: {dish['reason']}")
            print()
        
        print("="*60)


def main():
    """
    Main function to demonstrate the Menu Optimization Model.
    """
    print("🍽️ Menu Optimization AI Model")
    print("=" * 40)
    
    # Initialize the model
    model = MenuOptimizationModel()
    
    # Load and preprocess data
    df = model.load_data('Menu Data.csv')
    if df is None:
        return
    
    processed_df = model.preprocess_data(df)
    print(f"📊 Processed {len(processed_df)} menu items with {processed_df.shape[1]} features")
    
    # Train the model
    training_results = model.train_model(processed_df)
    
    # Optionally load competitor prices if available
    competitor_prices_path = 'Competitor Prices.csv'
    competitor_prices: Dict[str, float] = None
    if os.path.exists(competitor_prices_path):
        try:
            comp_df = pd.read_csv(competitor_prices_path)
            # Expect columns: dish_name, competitor_price
            if 'dish_name' in comp_df.columns and 'competitor_price' in comp_df.columns:
                competitor_prices = {
                    str(r['dish_name']): float(r['competitor_price'])
                    for _, r in comp_df.iterrows() if pd.notnull(r['competitor_price'])
                }
                # Log file mtime and row count
                try:
                    mtime = os.path.getmtime(competitor_prices_path)
                    from datetime import datetime
                    ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
                    print(f"📥 Loaded competitor prices for {len(competitor_prices)} dishes (last modified: {ts})")
                except Exception:
                    print(f"📥 Loaded competitor prices for {len(competitor_prices)} dishes")
            else:
                print("⚠️ Competitor Prices.csv missing required columns ['dish_name','competitor_price'] — skipping")
        except Exception as e:
            print(f"⚠️ Failed to load competitor prices: {e}")

    # Generate recommendations
    print("\n🔍 Generating menu recommendations...")
    recommendations = model.generate_recommendations(processed_df, competitor_prices=competitor_prices)
    
    # Print summary
    model.print_recommendations_summary(recommendations)
    
    # Create visualizations
    print("\n📊 Creating analysis visualizations...")
    model.visualize_analysis(processed_df, 'menu_analysis.png')
    
    return model, processed_df, recommendations


if __name__ == "__main__":
    model, df, recommendations = main()
