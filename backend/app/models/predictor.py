import numpy as np
import pandas as pd
import joblib
from pathlib import Path

MODEL_PATH = Path(__file__).parent.parent.parent / "models"


class RacePredictor:
    """着順予測モデルのラッパー"""

    def __init__(self, model_name: str = "lgbm_rank"):
        self.model_name = model_name
        self.model = None

    def load(self):
        path = MODEL_PATH / f"{self.model_name}.joblib"
        if not path.exists():
            raise FileNotFoundError(f"モデルファイルが見つかりません: {path}")
        self.model = joblib.load(path)

    def predict(self, features: pd.DataFrame) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("load() を先に呼んでください")
        return self.model.predict_proba(features)

    def rank(self, features: pd.DataFrame) -> list[int]:
        probs = self.predict(features)[:, 1]
        return np.argsort(-probs).tolist()
