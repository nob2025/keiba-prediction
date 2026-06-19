"""
特徴量の生成結果を確認するスクリプト

使い方:
  cd D:\code\keiba-prediction
  backend\.venv\Scripts\python scripts/check_features.py
"""

import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

import pandas as pd
from app.data.storage import init_db
from app.data.features import build_feature_matrix, FEATURE_COLUMNS

init_db()

print("特徴量を生成中...")
feat_df = build_feature_matrix()

print(f"\n件数: {len(feat_df):,} エントリー ({feat_df['race_id'].nunique()} レース)")
print(f"期間: {feat_df['date'].min().date()} 〜 {feat_df['date'].max().date()}")
print(f"\n--- 特徴量の欠損率 ---")
missing = feat_df[FEATURE_COLUMNS].isnull().mean().sort_values(ascending=False)
print(missing[missing > 0].to_string())

print(f"\n--- 基本統計 ---")
print(feat_df[FEATURE_COLUMNS].describe().round(3).to_string())

print(f"\n--- 目的変数 ---")
print(f"  1着率  : {feat_df['is_win'].mean():.3f} ({feat_df['is_win'].sum()} 件)")
print(f"  3着内率: {feat_df['is_top3'].mean():.3f} ({feat_df['is_top3'].sum()} 件)")

# サンプル表示
print(f"\n--- サンプル (先頭5行) ---")
sample_cols = ["race_id", "date", "finish_pos", "is_top3",
               "horse_n_races", "horse_win_rate", "horse_avg_finish",
               "jockey_win_rate", "distance", "surface_code"]
print(feat_df[sample_cols].head().to_string(index=False))
