"""
学習済みモデルをロードして予測するラッパー。
"""

from pathlib import Path

import joblib
import pandas as pd
import numpy as np

from app.data.features_fast import FEATURE_COLUMNS

MODEL_DIR = Path(__file__).parents[3] / "backend" / "models"


class RacePredictor:
    """
    LightGBM 二値分類モデルのラッパー。

    使い方:
        predictor = RacePredictor.load("is_top3")
        results = predictor.predict_race(entries_df)
    """

    def __init__(self, model, target: str):
        self._model = model
        self.target = target

    @classmethod
    def load(cls, target: str = "is_top3") -> "RacePredictor":
        path = MODEL_DIR / f"lgbm_{target}.pkl"
        if not path.exists():
            raise FileNotFoundError(
                f"モデルファイルが見つかりません: {path}\n"
                "先に scripts/train_model.py を実行してください。"
            )
        model = joblib.load(path)
        return cls(model, target)

    def predict_proba(self, features: pd.DataFrame) -> np.ndarray:
        """各馬の確率を返す (shape: [n_horses])"""
        return self._model.predict(features[FEATURE_COLUMNS])

    def predict_race(self, entries_df: pd.DataFrame) -> pd.DataFrame:
        """
        entries_df: FEATURE_COLUMNS を含む DataFrame (1レース分)
        Returns: horse_id, prob, predicted_rank を付加した DataFrame
        """
        df = entries_df.copy()
        df["prob"] = self.predict_proba(df)
        df = df.sort_values("prob", ascending=False).reset_index(drop=True)
        df["predicted_rank"] = range(1, len(df) + 1)
        return df

    @property
    def feature_names(self) -> list[str]:
        return FEATURE_COLUMNS
