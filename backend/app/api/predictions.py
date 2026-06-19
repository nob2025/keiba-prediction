from functools import lru_cache
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models.predictor import RacePredictor
from app.data.storage import connect
from app.data.features_fast import build_feature_matrix_fast, FEATURE_COLUMNS

router = APIRouter()


class HorsePrediction(BaseModel):
    horse_id: str
    name: str
    win_prob: float
    place_prob: float
    predicted_rank: int


class PredictionResponse(BaseModel):
    race_id: str
    predictions: list[HorsePrediction]
    model_version: str = "lgbm_is_top3"


@lru_cache(maxsize=1)
def _get_predictor() -> RacePredictor:
    return RacePredictor.load("is_top3")


def _get_win_predictor() -> RacePredictor:
    try:
        return RacePredictor.load("is_win")
    except FileNotFoundError:
        return None


@router.post("/", response_model=PredictionResponse)
def predict(race_id: str):
    try:
        place_model = _get_predictor()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))

    win_model = _get_win_predictor()

    # 特徴量を生成（対象レースのみ）
    try:
        feat_df = build_feature_matrix_fast()
        race_feat = feat_df[feat_df["race_id"] == race_id]
        if len(race_feat) == 0:
            raise HTTPException(status_code=404, detail=f"レース {race_id} のデータがありません")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # 予測
    result_df = place_model.predict_race(race_feat)
    place_probs = result_df.set_index("horse_id")["prob"]

    win_probs = {}
    if win_model:
        win_result = win_model.predict_race(race_feat)
        win_probs = win_result.set_index("horse_id")["prob"].to_dict()

    # 馬名を取得
    horse_ids = result_df["horse_id"].tolist()
    with connect() as conn:
        placeholders = ",".join("?" * len(horse_ids))
        names = {
            row["horse_id"]: row["name"]
            for row in conn.execute(
                f"SELECT horse_id, name FROM horses WHERE horse_id IN ({placeholders})",
                horse_ids,
            ).fetchall()
        }

    predictions = []
    for rank, row in enumerate(result_df.itertuples(), 1):
        predictions.append(HorsePrediction(
            horse_id=row.horse_id,
            name=names.get(row.horse_id, row.horse_id),
            place_prob=round(float(place_probs.get(row.horse_id, 0)), 4),
            win_prob=round(float(win_probs.get(row.horse_id, 0)), 4),
            predicted_rank=rank,
        ))

    return PredictionResponse(race_id=race_id, predictions=predictions)


@router.get("/{race_id}", response_model=PredictionResponse)
def get_prediction(race_id: str):
    return predict(race_id)
