import pandas as pd


FEATURE_COLUMNS = [
    "horse_age",
    "horse_sex_code",
    "jockey_win_rate",
    "trainer_win_rate",
    "horse_avg_finish",
    "horse_recent_finish_1",
    "horse_recent_finish_2",
    "horse_recent_finish_3",
    "distance_diff",       # 今回距離 - 直近距離
    "surface_change",      # 芝↔ダート変更フラグ
    "weight",
    "weight_diff",
    "odds",
]


def build_features(race_df: pd.DataFrame) -> pd.DataFrame:
    """レースエントリーDataFrameから特徴量を生成する"""
    df = race_df.copy()
    # TODO: 各特徴量の計算ロジックを実装
    return df[FEATURE_COLUMNS]
