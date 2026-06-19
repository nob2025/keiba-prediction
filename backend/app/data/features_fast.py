"""
特徴量生成（高速版）

設計原則:
  - 全ての過去成績系特徴量は shift(1) で当日レースを除外（データ漏洩防止）
  - groupby(horse_id, condition) で条件別成績を正しく計算
  - NaN は LightGBM が直接扱えるためそのまま残す
"""

import re
import pandas as pd
import numpy as np

from app.data.storage import connect
from app.data.features import (
    load_entries_df, FEATURE_COLUMNS,
    SEX_MAP, SURFACE_MAP, DIRECTION_MAP, GRADE_MAP,
    WEATHER_MAP, TRACK_COND_MAP, VENUE_MAP,
)


# ---------------------------------------------------------------------------
# 距離帯のバケット
# ---------------------------------------------------------------------------

def _dist_bucket(d) -> str:
    if pd.isna(d):
        return "unknown"
    d = int(d)
    if d <= 1400:
        return "sprint"
    elif d <= 1800:
        return "mile"
    elif d <= 2200:
        return "middle"
    else:
        return "long"


# ---------------------------------------------------------------------------
# タイム → 秒数
# ---------------------------------------------------------------------------

def _time_to_sec(t) -> float | None:
    """'2:24.3' → 144.3"""
    if not t or pd.isna(t):
        return None
    m = re.match(r"(\d+):(\d+\.\d+)", str(t))
    if m:
        return int(m.group(1)) * 60 + float(m.group(2))
    try:
        return float(t)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# スピード指数: distance(m) / time(sec) を各距離×馬場内で偏差値化
# ---------------------------------------------------------------------------

def _compute_speed_index(df: pd.DataFrame) -> pd.Series:
    """
    raw_speed = distance / finish_time_sec
    同一(distance, surface) グループ内で標準化 → スピード指数
    欠損は NaN のまま
    """
    sec = df["finish_time"].map(_time_to_sec)
    raw = df["distance"] / sec.replace(0, np.nan)

    speed_idx = raw.copy() * np.nan  # NaN で初期化
    for (dist, surf), grp in df.groupby(["distance", "surface"]):
        idx = grp.index
        vals = raw.loc[idx]
        mu = vals.mean()
        sigma = vals.std(ddof=1)
        if sigma and sigma > 0:
            speed_idx.loc[idx] = (vals - mu) / sigma * 10 + 50  # 偏差値スケール
        else:
            speed_idx.loc[idx] = 50.0
    return speed_idx


# ---------------------------------------------------------------------------
# ローリング成績計算ユーティリティ
# ---------------------------------------------------------------------------

def _shift_expanding_mean(s: pd.Series) -> pd.Series:
    return s.shift(1).expanding().mean()

def _shift_rolling_mean(s: pd.Series, n: int) -> pd.Series:
    return s.shift(1).rolling(n, min_periods=1).mean()

def _shift_expanding_count(s: pd.Series) -> pd.Series:
    return s.shift(1).expanding().count().fillna(0)


# ---------------------------------------------------------------------------
# メイン
# ---------------------------------------------------------------------------

def build_feature_matrix_fast() -> pd.DataFrame:
    df = load_entries_df()
    if len(df) == 0:
        raise ValueError("DBにデータがありません。先にデータを収集してください。")

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["date", "race_id", "horse_number"]).reset_index(drop=True)

    # ---- 目的変数 ----
    df["is_win"]  = (df["finish_pos"] == 1).astype(int)
    df["is_top3"] = (df["finish_pos"].le(3)).astype(int)

    # ---- エンコーディング ----
    df["surface_code"]    = df["surface"].map(SURFACE_MAP).fillna(-1).astype(int)
    df["direction_code"]  = df["direction"].map(DIRECTION_MAP).fillna(-1).astype(int)
    df["grade_code"]      = df["grade"].map(GRADE_MAP).fillna(0).astype(int)
    df["weather_code"]    = df["weather"].map(WEATHER_MAP).fillna(-1).astype(int)
    df["track_cond_code"] = df["track_cond"].map(TRACK_COND_MAP).fillna(-1).astype(int)
    df["venue_code"]      = df["venue"].map(VENUE_MAP).fillna(-1).astype(int)
    df["sex_code"]        = df["sex"].map(SEX_MAP).fillna(-1).astype(int)

    # 距離帯
    df["dist_bucket"] = df["distance"].map(_dist_bucket)

    # スピード指数（当該レース）
    df["speed_index"] = _compute_speed_index(df)

    # ================================================================
    # 馬ごとの全体ローリング成績
    # ================================================================
    g_horse = df.groupby("horse_id", group_keys=False)

    df["horse_win_rate"]  = g_horse["is_win"].transform(_shift_expanding_mean)
    df["horse_place_rate"] = g_horse["is_top3"].transform(_shift_expanding_mean)
    df["horse_avg_finish"] = g_horse["finish_pos"].transform(
        lambda s: _shift_rolling_mean(s, 5)
    )
    df["horse_n_races"] = g_horse["is_win"].transform(_shift_expanding_count).astype(int)

    # 直近 1〜3 走の着順
    for i, col in enumerate(["horse_finish_1", "horse_finish_2", "horse_finish_3"], 1):
        df[col] = g_horse["finish_pos"].transform(lambda s, i=i: s.shift(i))

    # 前走からの日数
    df["prev_date"] = g_horse["date"].transform(lambda s: s.shift(1))
    df["horse_days_since_last"] = (df["date"] - df["prev_date"]).dt.days
    df = df.drop(columns=["prev_date"])

    # ---- フォーム特徴量 ----
    # 直近3走の加重平均着順: 最新=weight 3, 2走前=2, 3走前=1
    f1 = df["horse_finish_1"].astype(float)
    f2 = df["horse_finish_2"].astype(float)
    f3 = df["horse_finish_3"].astype(float)
    weight_sum = (~f1.isna()).astype(float)*3 + (~f2.isna()).astype(float)*2 + (~f3.isna()).astype(float)*1
    weighted_pos = f1.fillna(0)*3 + f2.fillna(0)*2 + f3.fillna(0)*1
    df["horse_recent_form"] = weighted_pos / weight_sum.replace(0, np.nan)

    # フォームトレンド: 直近3走平均 - その前3走平均（負なら上昇気配）
    prev3 = g_horse["finish_pos"].transform(lambda s: s.shift(4).rolling(3, min_periods=1).mean())
    df["horse_form_trend"] = df["horse_avg_finish"] - prev3  # 現在-過去（負なら改善）

    # スピード指数の過去平均
    df["horse_avg_speed_index"] = g_horse["speed_index"].transform(_shift_expanding_mean)

    # 上がり3F の過去平均
    df["horse_avg_last3f"] = g_horse["last3f"].transform(_shift_expanding_mean)

    # ================================================================
    # 馬の条件別成績（正しく groupby で計算）
    # ================================================================

    # 同一馬場
    df["horse_place_rate_surface"] = (
        df.groupby(["horse_id", "surface"], group_keys=False)["is_top3"]
        .transform(_shift_expanding_mean)
    )

    # 同一距離帯
    df["horse_place_rate_dist"] = (
        df.groupby(["horse_id", "dist_bucket"], group_keys=False)["is_top3"]
        .transform(_shift_expanding_mean)
    )

    # 同一競馬場
    df["horse_place_rate_venue"] = (
        df.groupby(["horse_id", "venue"], group_keys=False)["is_top3"]
        .transform(_shift_expanding_mean)
    )

    # ================================================================
    # 騎手の成績（全体 + 条件別）
    # ================================================================
    g_jockey = df.groupby("jockey_id", group_keys=False)
    df["jockey_win_rate"]   = g_jockey["is_win"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["jockey_place_rate"] = g_jockey["is_top3"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["jockey_n_rides"] = g_jockey["is_win"].transform(_shift_expanding_count).astype(int)

    # 騎手×馬場
    df["jockey_place_rate_surface"] = (
        df.groupby(["jockey_id", "surface"], group_keys=False)["is_top3"]
        .transform(lambda s: s.shift(1).rolling(50, min_periods=1).mean())
    )

    # 騎手×距離帯
    df["jockey_place_rate_dist"] = (
        df.groupby(["jockey_id", "dist_bucket"], group_keys=False)["is_top3"]
        .transform(lambda s: s.shift(1).rolling(50, min_periods=1).mean())
    )

    # ================================================================
    # 調教師の成績（全体 + 条件別）
    # ================================================================
    g_trainer = df.groupby("trainer_id", group_keys=False)
    df["trainer_win_rate"]   = g_trainer["is_win"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["trainer_place_rate"] = g_trainer["is_top3"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["trainer_n_rides"] = g_trainer["is_win"].transform(_shift_expanding_count).astype(int)

    df["trainer_place_rate_surface"] = (
        df.groupby(["trainer_id", "surface"], group_keys=False)["is_top3"]
        .transform(lambda s: s.shift(1).rolling(50, min_periods=1).mean())
    )
    df["trainer_place_rate_dist"] = (
        df.groupby(["trainer_id", "dist_bucket"], group_keys=False)["is_top3"]
        .transform(lambda s: s.shift(1).rolling(50, min_periods=1).mean())
    )

    # ================================================================
    # 騎手×馬コンビ成績
    # ================================================================
    df["combo_n_rides"] = (
        df.groupby(["horse_id", "jockey_id"], group_keys=False)["is_top3"]
        .transform(_shift_expanding_count)
        .astype(int)
    )
    df["combo_place_rate"] = (
        df.groupby(["horse_id", "jockey_id"], group_keys=False)["is_top3"]
        .transform(_shift_expanding_mean)
    )

    return df[
        ["race_id", "horse_id", "date", "is_win", "is_top3", "finish_pos"]
        + FEATURE_COLUMNS
    ]
