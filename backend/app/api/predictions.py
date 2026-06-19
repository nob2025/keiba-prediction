from functools import lru_cache
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models.predictor import RacePredictor
from app.data.storage import connect
from app.data.features_fast import build_features_for_race
from app.data.features import FEATURE_COLUMNS

router = APIRouter()


class HorsePrediction(BaseModel):
    horse_id: str
    name: str
    horse_number: int | None = None
    gate_number: int | None = None
    win_prob: float
    place_prob: float
    predicted_rank: int


class PredictionResponse(BaseModel):
    race_id: str
    predictions: list[HorsePrediction]
    model_version: str = "lgbm_is_top3"


@lru_cache(maxsize=1)
def _get_place_model() -> RacePredictor:
    return RacePredictor.load("is_top3")


@lru_cache(maxsize=1)
def _get_win_model() -> RacePredictor | None:
    try:
        return RacePredictor.load("is_win")
    except FileNotFoundError:
        return None


@router.post("/", response_model=PredictionResponse)
def predict(race_id: str):
    try:
        place_model = _get_place_model()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=f"モデルが見つかりません: {e}")

    win_model = _get_win_model()

    try:
        feat_df = build_features_for_race(race_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    if len(feat_df) == 0:
        raise HTTPException(status_code=404, detail=f"レース {race_id} の出走馬データがありません")

    result_df   = place_model.predict_race(feat_df)
    place_probs = result_df.set_index("horse_id")["prob"]

    win_probs = {}
    if win_model:
        win_result = win_model.predict_race(feat_df)
        win_probs  = win_result.set_index("horse_id")["prob"].to_dict()

    # 馬名・馬番・枠番を horse_name / horse_number / gate_number から取得
    name_map  = feat_df.set_index("horse_id")["horse_name"].to_dict()
    num_map   = feat_df.set_index("horse_id")["horse_number"].to_dict()
    gate_map  = feat_df.set_index("horse_id")["gate_number"].to_dict()

    predictions = []
    for rank, row in enumerate(result_df.itertuples(), 1):
        hid = row.horse_id
        predictions.append(HorsePrediction(
            horse_id=hid,
            name=name_map.get(hid, hid),
            horse_number=num_map.get(hid),
            gate_number=gate_map.get(hid),
            place_prob=round(float(place_probs.get(hid, 0)), 4),
            win_prob=round(float(win_probs.get(hid, 0)), 4),
            predicted_rank=rank,
        ))

    return PredictionResponse(race_id=race_id, predictions=predictions)


@router.get("/{race_id}", response_model=PredictionResponse)
def get_prediction(race_id: str):
    return predict(race_id)
