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

def build_features_for_race(race_id: str) -> pd.DataFrame:
    """
    特定レース（未来・過去どちらでも）の特徴量を生成する。
    出走馬の finish_pos が NULL でも動作する（予測用）。
    """
    from app.data.storage import connect

    # 対象レース情報
    with connect() as conn:
        race = conn.execute("SELECT * FROM races WHERE race_id=?", (race_id,)).fetchone()
        if race is None:
            raise ValueError(f"レース {race_id} がDBにありません")

        # 対象レースのエントリー（結果なしでも可）
        target_rows = conn.execute("""
            SELECT e.*, h.name as horse_name, j.name as jockey_name, tr.name as trainer_name
            FROM entries e
            JOIN horses h ON e.horse_id = h.horse_id
            LEFT JOIN jockeys j ON e.jockey_id = j.jockey_id
            LEFT JOIN trainers tr ON e.trainer_id = tr.trainer_id
            WHERE e.race_id = ?
            ORDER BY e.horse_number
        """, (race_id,)).fetchall()

    if not target_rows:
        raise ValueError(f"レース {race_id} の出走馬データがありません")

    race_date = pd.Timestamp(race["date"])

    # 過去データ（対象レース日より前、結果あり）
    hist_df = load_entries_df()
    hist_df["date"] = pd.to_datetime(hist_df["date"])
    hist_df = hist_df[hist_df["date"] < race_date].copy()
    hist_df = hist_df.sort_values(["date", "race_id", "horse_number"]).reset_index(drop=True)

    # 過去データにも特徴量計算用フラグを追加
    hist_df["is_win"]  = (hist_df["finish_pos"] == 1).astype(int)
    hist_df["is_top3"] = (hist_df["finish_pos"].le(3)).astype(int)
    hist_df["dist_bucket"] = hist_df["distance"].map(_dist_bucket)
    hist_df["speed_index"] = _compute_speed_index(hist_df)

    # 対象レースの各馬について特徴量を計算
    race_info = dict(race)
    dist_bucket = _dist_bucket(race_info.get("distance"))
    rows = []

    for entry in target_rows:
        e = dict(entry)
        horse_id   = e["horse_id"]
        jockey_id  = e.get("jockey_id")
        trainer_id = e.get("trainer_id")

        h = hist_df[hist_df["horse_id"] == horse_id]
        j = hist_df[hist_df["jockey_id"] == jockey_id] if jockey_id else pd.DataFrame()
        tr = hist_df[hist_df["trainer_id"] == trainer_id] if trainer_id else pd.DataFrame()

        def _rate(s): return float(s.mean()) if len(s) > 0 else float("nan")
        def _mean(s): return float(s.mean()) if len(s) > 0 else float("nan")

        # --- 馬の全体成績 ---
        n = len(h)
        horse_win_rate   = _rate(h["is_win"])
        horse_place_rate = _rate(h["is_top3"])
        horse_avg_finish = _mean(h["finish_pos"].tail(5).astype(float)) if n > 0 else float("nan")
        f1 = float(h["finish_pos"].iloc[-1]) if n >= 1 else float("nan")
        f2 = float(h["finish_pos"].iloc[-2]) if n >= 2 else float("nan")
        f3 = float(h["finish_pos"].iloc[-3]) if n >= 3 else float("nan")
        days_since = (race_date - h["date"].iloc[-1]).days if n > 0 else float("nan")

        # フォーム
        wsum = (not pd.isna(f1))*3 + (not pd.isna(f2))*2 + (not pd.isna(f3))
        horse_recent_form = (
            ((0 if pd.isna(f1) else f1)*3 + (0 if pd.isna(f2) else f2)*2 + (0 if pd.isna(f3) else f3))
            / wsum if wsum > 0 else float("nan")
        )
        prev3_mean = _mean(h["finish_pos"].iloc[-6:-3].astype(float)) if n >= 6 else float("nan")
        horse_form_trend = horse_avg_finish - prev3_mean if not pd.isna(prev3_mean) else float("nan")

        # スピード指数
        horse_avg_speed_index = _mean(h["speed_index"])
        horse_avg_last3f = _mean(pd.to_numeric(h["last3f"], errors="coerce")) if "last3f" in h.columns and len(h) > 0 else float("nan")

        # --- 条件別成績 ---
        hs = h[h["surface"] == race_info.get("surface")]
        hd = h[h["dist_bucket"] == dist_bucket]
        hv = h[h["venue"] == race_info.get("venue")]
        horse_place_rate_surface = _rate(hs["is_top3"])
        horse_place_rate_dist    = _rate(hd["is_top3"])
        horse_place_rate_venue   = _rate(hv["is_top3"])

        # --- 騎手・調教師 ---
        j100 = j.tail(100)
        jockey_n_rides        = len(j100)
        jockey_win_rate       = _rate(j100["is_win"])
        jockey_place_rate     = _rate(j100["is_top3"])
        js = j[j["surface"] == race_info.get("surface")]
        jd = j[j["dist_bucket"] == dist_bucket]
        jockey_place_rate_surface = _rate(js["is_top3"].tail(50))
        jockey_place_rate_dist    = _rate(jd["is_top3"].tail(50))

        tr100 = tr.tail(100)
        trainer_n_rides        = len(tr100)
        trainer_win_rate       = _rate(tr100["is_win"])
        trainer_place_rate     = _rate(tr100["is_top3"])
        trs = tr[tr["surface"] == race_info.get("surface")]
        trd = tr[tr["dist_bucket"] == dist_bucket]
        trainer_place_rate_surface = _rate(trs["is_top3"].tail(50))
        trainer_place_rate_dist    = _rate(trd["is_top3"].tail(50))

        # --- コンビ ---
        combo = h[h["jockey_id"] == jockey_id] if jockey_id else pd.DataFrame()
        combo_n_rides    = len(combo)
        combo_place_rate = _rate(combo["is_top3"])

        rows.append({
            "race_id": race_id,
            "horse_id": horse_id,
            "horse_name": e.get("horse_name", ""),
            "date": race_date,
            "is_win": float("nan"),
            "is_top3": float("nan"),
            "finish_pos": None,
            # ---- FEATURE_COLUMNS ----
            "distance": race_info.get("distance"),
            "surface_code": SURFACE_MAP.get(race_info.get("surface"), -1),
            "direction_code": DIRECTION_MAP.get(race_info.get("direction"), -1),
            "grade_code": GRADE_MAP.get(race_info.get("grade"), 0),
            "weather_code": WEATHER_MAP.get(race_info.get("weather"), -1),
            "track_cond_code": TRACK_COND_MAP.get(race_info.get("track_cond"), -1),
            "venue_code": VENUE_MAP.get(race_info.get("venue"), -1),
            "age": e.get("age"),
            "sex_code": SEX_MAP.get(e.get("sex"), -1),
            "weight_carry": e.get("weight_carry"),
            "horse_weight": e.get("horse_weight"),
            "horse_weight_diff": e.get("horse_weight_diff"),
            "horse_number": e.get("horse_number"),
            "gate_number": e.get("gate_number"),
            "horse_n_races": n,
            "horse_win_rate": horse_win_rate,
            "horse_place_rate": horse_place_rate,
            "horse_avg_finish": horse_avg_finish,
            "horse_finish_1": f1,
            "horse_finish_2": f2,
            "horse_finish_3": f3,
            "horse_days_since_last": days_since,
            "horse_recent_form": horse_recent_form,
            "horse_form_trend": horse_form_trend,
            "horse_place_rate_surface": horse_place_rate_surface,
            "horse_place_rate_dist": horse_place_rate_dist,
            "horse_place_rate_venue": horse_place_rate_venue,
            "horse_avg_speed_index": horse_avg_speed_index,
            "horse_avg_last3f": horse_avg_last3f,
            "jockey_n_rides": jockey_n_rides,
            "jockey_win_rate": jockey_win_rate,
            "jockey_place_rate": jockey_place_rate,
            "jockey_place_rate_surface": jockey_place_rate_surface,
            "jockey_place_rate_dist": jockey_place_rate_dist,
            "trainer_n_rides": trainer_n_rides,
            "trainer_win_rate": trainer_win_rate,
            "trainer_place_rate": trainer_place_rate,
            "trainer_place_rate_surface": trainer_place_rate_surface,
            "trainer_place_rate_dist": trainer_place_rate_dist,
            "combo_n_rides": combo_n_rides,
            "combo_place_rate": combo_place_rate,
        })

    return pd.DataFrame(rows)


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
