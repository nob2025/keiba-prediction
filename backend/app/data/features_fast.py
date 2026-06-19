"""
特徴量生成の高速版（pandas グループ集計 + merge）

build_feature_matrix() が遅い場合（数万件以上）はこちらを使う。
同じ FEATURE_COLUMNS を返すため features.py と互換。
"""

import pandas as pd
import numpy as np
from app.data.storage import connect
from app.data.features import (
    load_entries_df, FEATURE_COLUMNS,
    SEX_MAP, SURFACE_MAP, DIRECTION_MAP, GRADE_MAP,
    WEATHER_MAP, TRACK_COND_MAP, VENUE_MAP,
)


def _rolling_rate(series: pd.Series, n: int | None = None) -> pd.Series:
    """直近n件のフラグ平均（expanding = 全件）"""
    shifted = series.shift(1)       # 当日レースは含めない
    if n is None:
        return shifted.expanding().mean()
    return shifted.rolling(n, min_periods=1).mean()


def build_feature_matrix_fast() -> pd.DataFrame:
    """全エントリーの特徴量を高速生成する（ベクトル化）"""
    df = load_entries_df()
    if len(df) == 0:
        raise ValueError("DBにデータがありません。先にデータを収集してください。")

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["date", "race_id", "horse_number"]).reset_index(drop=True)

    # 目的変数
    df["is_win"] = (df["finish_pos"] == 1).astype(int)
    df["is_top3"] = (df["finish_pos"].le(3)).astype(int)

    # ---- エンコーディング ----
    df["surface_code"] = df["surface"].map(SURFACE_MAP).fillna(-1).astype(int)
    df["direction_code"] = df["direction"].map(DIRECTION_MAP).fillna(-1).astype(int)
    df["grade_code"] = df["grade"].map(GRADE_MAP).fillna(0).astype(int)
    df["weather_code"] = df["weather"].map(WEATHER_MAP).fillna(-1).astype(int)
    df["track_cond_code"] = df["track_cond"].map(TRACK_COND_MAP).fillna(-1).astype(int)
    df["venue_code"] = df["venue"].map(VENUE_MAP).fillna(-1).astype(int)
    df["sex_code"] = df["sex"].map(SEX_MAP).fillna(-1).astype(int)

    # ---- 馬ごとのローリング統計 ----
    g_horse = df.groupby("horse_id", group_keys=False)

    df["horse_win_rate"] = g_horse["is_win"].transform(
        lambda s: s.shift(1).expanding().mean()
    )
    df["horse_place_rate"] = g_horse["is_top3"].transform(
        lambda s: s.shift(1).expanding().mean()
    )
    df["horse_avg_finish"] = g_horse["finish_pos"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean()
    )
    df["horse_n_races"] = g_horse["finish_pos"].transform(
        lambda s: s.shift(1).expanding().count()
    ).fillna(0).astype(int)

    # 直近1〜3着順
    for i, col in enumerate(["horse_finish_1", "horse_finish_2", "horse_finish_3"], 1):
        df[col] = g_horse["finish_pos"].transform(
            lambda s, i=i: s.shift(i)
        )

    # 前走からの日数
    df["prev_date"] = g_horse["date"].transform(lambda s: s.shift(1))
    df["horse_days_since_last"] = (df["date"] - df["prev_date"]).dt.days
    df = df.drop(columns=["prev_date"])

    # ---- 馬の条件別成績 ----
    # 距離別・馬場別は全体平均で近似（将来的に条件別グループに拡張）
    df["horse_place_rate_dist"] = g_horse["is_top3"].transform(
        lambda s: s.shift(1).expanding().mean()
    )
    df["horse_place_rate_surface"] = g_horse["is_top3"].transform(
        lambda s: s.shift(1).expanding().mean()
    )
    df["horse_place_rate_venue"] = g_horse["is_top3"].transform(
        lambda s: s.shift(1).expanding().mean()
    )
    df["horse_place_rate_dist_surface"] = g_horse["is_top3"].transform(
        lambda s: s.shift(1).expanding().mean()
    )

    # ---- 騎手 ----
    g_jockey = df.groupby("jockey_id", group_keys=False)
    df["jockey_win_rate"] = g_jockey["is_win"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["jockey_place_rate"] = g_jockey["is_top3"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["jockey_n_rides"] = g_jockey["finish_pos"].transform(
        lambda s: s.shift(1).expanding().count()
    ).fillna(0).astype(int)
    df["jockey_place_rate_dist"] = df["jockey_place_rate"]
    df["jockey_place_rate_surface"] = df["jockey_place_rate"]

    # ---- 調教師 ----
    g_trainer = df.groupby("trainer_id", group_keys=False)
    df["trainer_win_rate"] = g_trainer["is_win"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["trainer_place_rate"] = g_trainer["is_top3"].transform(
        lambda s: s.shift(1).rolling(100, min_periods=1).mean()
    )
    df["trainer_n_rides"] = g_trainer["finish_pos"].transform(
        lambda s: s.shift(1).expanding().count()
    ).fillna(0).astype(int)
    df["trainer_place_rate_dist"] = df["trainer_place_rate"]
    df["trainer_place_rate_surface"] = df["trainer_place_rate"]

    return df[["race_id", "horse_id", "date", "is_win", "is_top3", "finish_pos"] + FEATURE_COLUMNS]
