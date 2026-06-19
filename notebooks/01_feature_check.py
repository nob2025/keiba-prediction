"""
特徴量確認スクリプト (Jupyter 不要でも動く)
使い方: backend\.venv\Scripts\python notebooks/01_feature_check.py
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, "backend")

import pandas as pd
import numpy as np
from app.data.storage import init_db
from app.data.features_fast import build_feature_matrix_fast, FEATURE_COLUMNS

init_db()

print("=" * 60)
print("特徴量生成 (高速版)")
print("=" * 60)
df = build_feature_matrix_fast()

print(f"\n件数   : {len(df):,} エントリー")
print(f"レース数: {df['race_id'].nunique():,}")
print(f"馬数   : {df['horse_id'].nunique():,}")
print(f"期間   : {df['date'].min().date()} 〜 {df['date'].max().date()}")

# ---- 欠損率 ----
print("\n--- 特徴量 欠損率 (>0 のみ表示) ---")
missing = df[FEATURE_COLUMNS].isnull().mean().sort_values(ascending=False)
missing_nonzero = missing[missing > 0]
if len(missing_nonzero):
    print(missing_nonzero.round(3).to_string())
else:
    print("  欠損なし")

# ---- 目的変数 ----
print("\n--- 目的変数 ---")
print(f"  1着率  : {df['is_win'].mean():.3f}  ({df['is_win'].sum():,} 件)")
print(f"  3着内率: {df['is_top3'].mean():.3f} ({df['is_top3'].sum():,} 件)")

# ---- 特徴量と着順の相関 ----
print("\n--- 特徴量と is_top3 の相関 (絶対値降順) ---")
numeric_feats = [c for c in FEATURE_COLUMNS if df[c].dtype != object]
corr = df[numeric_feats + ["is_top3"]].corr()["is_top3"].drop("is_top3")
print(corr.abs().sort_values(ascending=False).round(3).head(15).to_string())

# ---- 馬の過去成績のある行のみ確認 ----
has_history = df["horse_n_races"] > 0
print(f"\n--- 過去成績あり: {has_history.sum()} 件 / {len(df)} 件 ---")
if has_history.sum() > 0:
    sample_cols = [
        "race_id", "finish_pos", "is_top3",
        "horse_n_races", "horse_win_rate", "horse_avg_finish",
        "horse_days_since_last", "jockey_win_rate",
    ]
    print(df.loc[has_history, sample_cols].head(10).to_string(index=False))
