from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class PredictionRequest(BaseModel):
    race_id: str


class HorsePrediction(BaseModel):
    horse_id: str
    name: str
    win_prob: float       # 1着確率
    place_prob: float     # 3着以内確率
    predicted_rank: int


class PredictionResponse(BaseModel):
    race_id: str
    predictions: list[HorsePrediction]
    model_version: str


@router.post("/", response_model=PredictionResponse)
def predict(req: PredictionRequest):
    # TODO: モデルをロードして予測を実行
    raise HTTPException(status_code=501, detail="モデル未実装")


@router.get("/{race_id}", response_model=PredictionResponse)
def get_prediction(race_id: str):
    # TODO: キャッシュ済み予測を返す
    raise HTTPException(status_code=501, detail="モデル未実装")
