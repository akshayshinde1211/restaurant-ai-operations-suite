"""
Reviews Sentiment Pipeline
=========================

- Ingest customer reviews from CSV exports (POS, online platforms)
- Run sentiment analysis using NLTK VADER
- Aggregate per-dish sentiment KPIs and export a summary CSV

Input files (optional but at least one Reviews.csv needed to run):
- Reviews.csv with columns: dish_name, review_text, source, review_date, star_rating
  • review_date can be any parseable date string
  • star_rating is optional (1-5); used for correlation with sentiment

Output files:
- Sentiment Scored Reviews.csv (each review with sentiment scores)
- Sentiment Summary.csv (per-dish rollup)
"""

from __future__ import annotations
import os
import sys
from typing import Optional, List
import pandas as pd
import numpy as np
from io_utils import read_csv_any, resolve_read_path, write_csv
from datetime import datetime, timedelta

# Sentiment
import nltk
from nltk.sentiment import SentimentIntensityAnalyzer


def _ensure_vader():
    try:
        _ = SentimentIntensityAnalyzer()
        return
    except Exception:
        nltk.download('vader_lexicon')
    # Retry
    _ = SentimentIntensityAnalyzer()


DEFAULT_REVIEW_FILES: List[str] = [
    'Customer Reviews.csv',
    'Reviews.csv',
    'POS Reviews.csv',
    'Online Reviews.csv',
]


def _load_reviews(path: str | None = None) -> Optional[pd.DataFrame]:
    # Resolve input path: CLI-provided path > explicit path > common defaults
    candidate_paths: List[str] = []
    if path:
        candidate_paths.append(path)
    candidate_paths.extend([p for p in DEFAULT_REVIEW_FILES if p not in candidate_paths])

    chosen_path = None
    for p in candidate_paths:
        if os.path.exists(p):
            chosen_path = p
            break
    if not chosen_path:
        return None

    # Robust CSV loading with delimiter sniffing (handles semicolons)
    try:
        df = read_csv_any(chosen_path)
    except Exception:
        df = read_csv_any(chosen_path)
    # Log file mtime and rows
    try:
        mtime = os.path.getmtime(chosen_path)
        from datetime import datetime
        ts = datetime.fromtimestamp(mtime).isoformat(sep=' ', timespec='seconds')
        print(f"📥 Loaded {chosen_path} with {len(df)} rows (last modified: {ts})")
    except Exception:
        print(f"📥 Loaded {chosen_path} with {len(df)} rows")

    # Simple schema normalization for common variations
    cols = {c.lower().strip(): c for c in df.columns}
    # dish name mapping
    dish_col = cols.get('dish_name') or cols.get('item_name') or cols.get('menu_item') or cols.get('product_name')
    text_col = (
        cols.get('review_text')
        or cols.get('customer_review')
        or cols.get('text')
        or cols.get('comment')
        or cols.get('review')
        or cols.get('feedback')
    )
    source_col = cols.get('source') or cols.get('channel')
    date_col = cols.get('review_date') or cols.get('date') or cols.get('created_at')
    star_col = cols.get('star_rating') or cols.get('rating') or cols.get('stars')

    if not dish_col or not text_col:
        raise ValueError("Customer reviews CSV must contain dish_name/item_name/menu_item and review_text/text/comment columns")

    df_norm = pd.DataFrame({
        'dish_name': df[dish_col],
        'review_text': df[text_col],
        'source': df[source_col] if source_col else 'unknown',
        'review_date': pd.to_datetime(df[date_col], errors='coerce') if date_col else pd.NaT,
        'star_rating': pd.to_numeric(df[star_col], errors='coerce') if star_col else np.nan,
    })
    # If a precomputed sentiment score exists, carry it forward
    sent_col = cols.get('sentiment_score') or cols.get('sentiment')
    if sent_col:
        df_norm['sentiment_score'] = pd.to_numeric(df[sent_col], errors='coerce')
    return df_norm[['dish_name', 'review_text', 'source', 'review_date', 'star_rating']]


def _score_reviews(df: pd.DataFrame) -> pd.DataFrame:
    """Score reviews with VADER; if a precomputed 'sentiment_score' exists, use it as compound."""
    _ensure_vader()
    sia = SentimentIntensityAnalyzer()
    texts = df['review_text'].fillna('').astype(str)
    scores = texts.apply(sia.polarity_scores).apply(pd.Series)
    scored = pd.concat([df.reset_index(drop=True), scores], axis=1)
    # If provided sentiment_score exists, prefer it for compound
    if 'sentiment_score' in df.columns:
        provided = pd.to_numeric(df['sentiment_score'], errors='coerce')
        if provided.notna().any():
            scored['compound'] = provided.fillna(scored['compound'])
            print("ℹ️ Using provided 'sentiment_score' where available for compound sentiment")
    # compound in [-1,1]; pos/neu/neg are proportions
    return scored


def _aggregate(scored: pd.DataFrame) -> pd.DataFrame:
    now = pd.Timestamp.now(tz=None)
    # Recent window (30 days)
    if scored['review_date'].notna().any():
        recent_mask = scored['review_date'] >= (now - pd.Timedelta(days=30))
    else:
        recent_mask = pd.Series([False] * len(scored))

    grp = scored.groupby('dish_name')
    # Compute boolean flags once to avoid deprecated groupby.apply
    pos_flag = (scored['compound'] >= 0.05)
    neg_flag = (scored['compound'] <= -0.05)
    pos_rate = pos_flag.groupby(scored['dish_name']).mean()
    neg_rate = neg_flag.groupby(scored['dish_name']).mean()

    summary = pd.DataFrame({
        'dish_name': grp.size().index,
        'review_count': grp.size().values,
        'avg_compound': grp['compound'].mean().values,
        'avg_pos': grp['pos'].mean().values,
        'avg_neg': grp['neg'].mean().values,
        'avg_neu': grp['neu'].mean().values,
        'pct_positive_reviews': pos_rate.reindex(grp.size().index).values,
        'pct_negative_reviews': neg_rate.reindex(grp.size().index).values,
        'avg_star_rating': grp['star_rating'].mean().values,
    })

    # Recent volume
    if recent_mask.any():
        recent_grp = scored[recent_mask].groupby('dish_name')
        summary = summary.merge(
            recent_grp.size().rename('recent_30d_reviews'),
            on='dish_name', how='left'
        )
    else:
        summary['recent_30d_reviews'] = 0

    # Fill NaNs for counts
    summary['recent_30d_reviews'] = summary['recent_30d_reviews'].fillna(0).astype(int)

    # Sort by highest reviewed dishes first, then by sentiment
    summary = summary.sort_values(['review_count', 'avg_compound'], ascending=[False, False])
    return summary


def run(path: str | None = None):
    print("🗣️ Reviews Sentiment Pipeline")
    print("=" * 32)
    # Support CLI arg: python3 reviews_sentiment.py [path]
    cli_path = sys.argv[1] if len(sys.argv) > 1 else path
    reviews = _load_reviews(cli_path)
    if reviews is None or reviews.empty:
        print("❌ No reviews found. Provide a customer reviews CSV with columns (or mappable):\n"
              "   dish_name/item_name/menu_item, review_text/text/comment, [source/channel], [review_date/date], [star_rating/rating/stars]")
        return

    scored = _score_reviews(reviews)
    scored_path = write_csv(scored, 'Sentiment Scored Reviews.csv')
    print(f"✅ Saved per-review sentiment to {scored_path} ({len(scored)} rows)")

    summary = _aggregate(scored)
    summary_path = write_csv(summary, 'Sentiment Summary.csv')
    print(f"✅ Saved per-dish sentiment summary to {summary_path} ({len(summary)} dishes)")

    # Preview
    print("\nTop dishes by number of reviews:")
    for _, r in summary.head(10).iterrows():
        print(f"• {r['dish_name']} | comp={r['avg_compound']:.2f} | reviews={int(r['review_count'])} | recent30d={int(r['recent_30d_reviews'])}")

    # Build a per-dish report with sample customer feedback (top positive & negative)
    reports = []
    for _, row in summary.iterrows():
        dish = row['dish_name']
        dish_reviews = scored[scored['dish_name'] == dish].copy()
        if dish_reviews.empty:
            continue
        # Sort by compound to get top positive/negative examples
        dish_reviews = dish_reviews.sort_values('compound', ascending=False)
        # Deduplicate feedback texts
        top_pos = dish_reviews.head(4)['review_text'].drop_duplicates().fillna('').astype(str).head(2).tolist()
        top_neg = dish_reviews.sort_values('compound', ascending=True).head(4)['review_text'].drop_duplicates().fillna('').astype(str).head(2).tolist()
        reports.append({
            'dish_name': dish,
            'avg_compound': float(row['avg_compound']),
            'review_count': int(row['review_count']),
            'top_positive_feedback_1': top_pos[0] if len(top_pos) > 0 else '',
            'top_positive_feedback_2': top_pos[1] if len(top_pos) > 1 else '',
            'top_negative_feedback_1': top_neg[0] if len(top_neg) > 0 else '',
            'top_negative_feedback_2': top_neg[1] if len(top_neg) > 1 else '',
        })

    report_df = pd.DataFrame(reports)
    report_csv = write_csv(report_df, 'Sentiment Per Dish Report.csv')
    print(f"✅ Saved detailed per-dish report to {report_csv} ({len(report_df)} dishes)")

    # Display concise per-dish sentiment and sample feedback in console
    print("\nPer-dish sentiment with sample feedback (top positive & negative):")
    for _, item in report_df.iterrows():
        print(f"\n🍽️ {item['dish_name']} | avg_compound={item['avg_compound']:.2f} | reviews={item['review_count']}")
        if item['top_positive_feedback_1']:
            print(f"  👍 {item['top_positive_feedback_1']}")
        if item['top_positive_feedback_2']:
            print(f"  👍 {item['top_positive_feedback_2']}")
        if item['top_negative_feedback_1']:
            print(f"  👎 {item['top_negative_feedback_1']}")
        if item['top_negative_feedback_2']:
            print(f"  👎 {item['top_negative_feedback_2']}")


if __name__ == '__main__':
    run()
