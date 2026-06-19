"""
特徴量エンジニアリング

全ての特徴量は「対象レース日より前のデータ」のみから計算する（データ漏洩防止）。
"""

import pandas as pd
import numpy as np
from app.data.storage import connect

# ---------------------------------------------------------------------------
# 生データ読み込み
# ---------------------------------------------------------------------------

def load_entries_df() -> pd.DataFrame:
    """entries テーブルを全カラムJOINで取得"""
    sql = """
        SELECT
            e.race_id,
            e.horse_id,
            e.jockey_id,
            e.trainer_id,
            e.horse_number,
            e.gate_number,
            e.age,
            e.sex,
            e.weight_carry,
            e.horse_weight,
            e.horse_weight_diff,
            e.odds,
            e.popularity,
            e.finish_pos,
            e.finish_time,
            e.last3f,
            e.corner_pos,
            r.date,
            r.venue,
            r.distance,
            r.surface,
            r.direction,
            r.grade,
            r.weather,
            r.track_cond
        FROM entries e
        JOIN races r ON e.race_id = r.race_id
        WHERE e.finish_pos IS NOT NULL
          AND r.date IS NOT NULL
        ORDER BY r.date, e.race_id, e.horse_number
    """
    with connect() as conn:
        df = pd.read_sql_query(sql, conn, parse_dates=["date"])
    return df


# ---------------------------------------------------------------------------
# ヘルパー
# ---------------------------------------------------------------------------

def _is_top3(pos) -> int:
    return 1 if pd.notna(pos) and int(pos) <= 3 else 0

def _is_win(pos) -> int:
    return 1 if pd.notna(pos) and int(pos) == 1 else 0

def _safe_mean(series: pd.Series) -> float | None:
    s = series.dropna()
    return float(s.mean()) if len(s) > 0 else None

def _rate(series: pd.Series) -> float | None:
    s = series.dropna()
    return float(s.mean()) if len(s) > 0 else None


# ---------------------------------------------------------------------------
# 馬の過去成績集計
# ---------------------------------------------------------------------------

def _horse_stats(past: pd.DataFrame, n_recent: int = 5) -> dict:
    """past: 対象レース日より前の同一馬の出走記録"""
    if len(past) == 0:
        return {
            "horse_n_races": 0,
            "horse_win_rate": None,
            "horse_place_rate": None,
            "horse_avg_finish": None,
            "horse_finish_1": None,
            "horse_finish_2": None,
            "horse_finish_3": None,
            "horse_days_since_last": None,
        }

    recent = past.tail(n_recent)
    win_flags = past["finish_pos"].apply(_is_win)
    place_flags = past["finish_pos"].apply(_is_top3)

    last = past.iloc[-1]

    return {
        "horse_n_races": len(past),
        "horse_win_rate": _rate(win_flags),
        "horse_place_rate": _rate(place_flags),
        "horse_avg_finish": _safe_mean(recent["finish_pos"].astype(float)),
        "horse_finish_1": past.iloc[-1]["finish_pos"] if len(past) >= 1 else None,
        "horse_finish_2": past.iloc[-2]["finish_pos"] if len(past) >= 2 else None,
        "horse_finish_3": past.iloc[-3]["finish_pos"] if len(past) >= 3 else None,
        "horse_days_since_last": None,  # 呼び出し側で計算
    }


def _horse_cond_stats(past: pd.DataFrame, surface: str, distance: int, venue: str) -> dict:
    """馬の条件別成績（距離±400m, 馬場, 競馬場）"""
    def _place_rate(subset):
        if len(subset) == 0:
            return None
        return float(subset["finish_pos"].apply(_is_top3).mean())

    dist_mask = (past["distance"] - distance).abs() <= 400
    surface_mask = past["surface"] == surface
    venue_mask = past["venue"] == venue

    return {
        "horse_place_rate_dist": _place_rate(past[dist_mask]),
        "horse_place_rate_surface": _place_rate(past[surface_mask]),
        "horse_place_rate_venue": _place_rate(past[venue_mask]),
        "horse_place_rate_dist_surface": _place_rate(past[dist_mask & surface_mask]),
    }


# ---------------------------------------------------------------------------
# 騎手・調教師の成績集計
# ---------------------------------------------------------------------------

def _agent_stats(past: pd.DataFrame, prefix: str, n: int = 100) -> dict:
    """騎手または調教師の直近n走の成績"""
    recent = past.tail(n)
    if len(recent) == 0:
        return {
            f"{prefix}_n_rides": 0,
            f"{prefix}_win_rate": None,
            f"{prefix}_place_rate": None,
        }
    win_flags = recent["finish_pos"].apply(_is_win)
    place_flags = recent["finish_pos"].apply(_is_top3)
    return {
        f"{prefix}_n_rides": len(recent),
        f"{prefix}_win_rate": _rate(win_flags),
        f"{prefix}_place_rate": _rate(place_flags),
    }


def _agent_cond_stats(past: pd.DataFrame, prefix: str, surface: str, distance: int) -> dict:
    """騎手・調教師の条件別成績"""
    dist_mask = (past["distance"] - distance).abs() <= 400
    surface_mask = past["surface"] == surface

    def _place_rate(subset):
        if len(subset) == 0:
            return None
        return float(subset["finish_pos"].apply(_is_top3).mean())

    return {
        f"{prefix}_place_rate_dist": _place_rate(past[dist_mask]),
        f"{prefix}_place_rate_surface": _place_rate(past[surface_mask]),
    }


# ---------------------------------------------------------------------------
# エンコーディング
# ---------------------------------------------------------------------------

SEX_MAP = {"牡": 0, "牝": 1, "セ": 2, "騸": 2}
SURFACE_MAP = {"芝": 0, "ダート": 1, "障害": 2}
DIRECTION_MAP = {"右": 0, "左": 1, "直線": 2}
GRADE_MAP = {"G1": 3, "G2": 2, "G3": 1}
WEATHER_MAP = {"晴": 0, "曇": 1, "小雨": 2, "雨": 3, "小雪": 4, "雪": 5}
TRACK_COND_MAP = {"良": 0, "稍重": 1, "重": 2, "不良": 3}
VENUE_MAP = {
    "札幌": 0, "函館": 1, "福島": 2, "新潟": 3, "東京": 4,
    "中山": 5, "中京": 6, "京都": 7, "阪神": 8, "小倉": 9,
}


# ---------------------------------------------------------------------------
# メイン: 全エントリーの特徴量を一括生成
# ---------------------------------------------------------------------------

def build_feature_matrix() -> pd.DataFrame:
    """
    全エントリーの特徴量DataFrameを返す。
    index = (race_id, horse_id)
    """
    df = load_entries_df()
    if len(df) == 0:
        raise ValueError("DBにデータがありません。先にデータを収集してください。")

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["date", "race_id", "horse_number"]).reset_index(drop=True)

    # 目的変数
    df["is_win"] = df["finish_pos"].apply(_is_win)
    df["is_top3"] = df["finish_pos"].apply(_is_top3)

    rows = []
    for idx, row in df.iterrows():
        feat = _build_row_features(row, df)
        rows.append(feat)

    feat_df = pd.DataFrame(rows)
    return feat_df


def _build_row_features(row: pd.Series, all_df: pd.DataFrame) -> dict:
    race_date = row["date"]
    horse_id = row["horse_id"]
    jockey_id = row["jockey_id"]
    trainer_id = row["trainer_id"]

    # 過去データ（このレース日より前）
    past_mask = all_df["date"] < race_date
    horse_past = all_df[past_mask & (all_df["horse_id"] == horse_id)].copy()
    jockey_past = all_df[past_mask & (all_df["jockey_id"] == jockey_id)].copy() if pd.notna(jockey_id) else pd.DataFrame()
    trainer_past = all_df[past_mask & (all_df["trainer_id"] == trainer_id)].copy() if pd.notna(trainer_id) else pd.DataFrame()

    # --- 馬の基本成績 ---
    h_stats = _horse_stats(horse_past)
    h_cond = _horse_cond_stats(horse_past, row["surface"], row["distance"], row["venue"])

    # 前走からの日数
    days_since_last = None
    if len(horse_past) > 0:
        last_date = horse_past["date"].iloc[-1]
        days_since_last = (race_date - last_date).days

    # --- 騎手・調教師成績 ---
    j_stats = _agent_stats(jockey_past, "jockey")
    j_cond = _agent_cond_stats(jockey_past, "jockey", row["surface"], row["distance"])
    tr_stats = _agent_stats(trainer_past, "trainer")
    tr_cond = _agent_cond_stats(trainer_past, "trainer", row["surface"], row["distance"])

    feat = {
        # 識別子
        "race_id": row["race_id"],
        "horse_id": horse_id,
        "date": race_date,
        # 目的変数
        "is_win": row["is_win"],
        "is_top3": row["is_top3"],
        "finish_pos": row["finish_pos"],
        # レース条件
        "distance": row["distance"],
        "surface_code": SURFACE_MAP.get(row["surface"], -1),
        "direction_code": DIRECTION_MAP.get(row["direction"], -1),
        "grade_code": GRADE_MAP.get(row["grade"], 0),
        "weather_code": WEATHER_MAP.get(row["weather"], -1),
        "track_cond_code": TRACK_COND_MAP.get(row["track_cond"], -1),
        "venue_code": VENUE_MAP.get(row["venue"], -1),
        # エントリー情報
        "age": row["age"],
        "sex_code": SEX_MAP.get(row["sex"], -1),
        "weight_carry": row["weight_carry"],
        "horse_weight": row["horse_weight"],
        "horse_weight_diff": row["horse_weight_diff"],
        "horse_number": row["horse_number"],
        "gate_number": row["gate_number"],
        "popularity": row["popularity"],
        # 馬の成績
        **h_stats,
        "horse_days_since_last": days_since_last,
        **h_cond,
        # 騎手・調教師
        **j_stats,
        **j_cond,
        **tr_stats,
        **tr_cond,
    }
    return feat


FEATURE_COLUMNS = [
    # ---- レース条件 ----
    "distance", "surface_code", "direction_code", "grade_code",
    "weather_code", "track_cond_code", "venue_code",
    # ---- エントリー情報 ----
    "age", "sex_code", "weight_carry",
    "horse_weight", "horse_weight_diff",
    "horse_number", "gate_number",
    # ---- 馬の全体成績 ----
    "horse_n_races",
    "horse_win_rate", "horse_place_rate",
    "horse_avg_finish",           # 直近5走平均着順
    "horse_finish_1", "horse_finish_2", "horse_finish_3",
    "horse_days_since_last",
    "horse_recent_form",          # 直近3走の加重平均着順（小さいほど好調）
    "horse_form_trend",           # 直近3走平均 - その前3走平均（負なら上昇気配）
    # ---- 馬の条件別成績（正しく計算） ----
    "horse_place_rate_surface",   # 同一馬場（芝/ダート）
    "horse_place_rate_dist",      # 同一距離帯（短距離/マイル/中距離/長距離）
    "horse_place_rate_venue",     # 同一競馬場
    # ---- スピード指数 ----
    "horse_avg_speed_index",      # 過去走の平均スピード指数
    "horse_avg_last3f",           # 過去走の平均上がり3F
    # ---- 騎手 ----
    "jockey_n_rides", "jockey_win_rate", "jockey_place_rate",
    "jockey_place_rate_surface",  # 同一馬場での成績
    "jockey_place_rate_dist",     # 同一距離帯での成績
    # ---- 調教師 ----
    "trainer_n_rides", "trainer_win_rate", "trainer_place_rate",
    "trainer_place_rate_surface",
    "trainer_place_rate_dist",
    # ---- 騎手×馬コンビ ----
    "combo_n_rides",              # この騎手がこの馬に乗った回数
    "combo_place_rate",           # このコンビの複勝率
]
