from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class Horse(BaseModel):
    horse_id: str
    name: str
    jockey: str
    trainer: str
    weight: float | None = None
    age: int | None = None
    sex: str | None = None


class RaceEntry(BaseModel):
    race_id: str
    race_name: str
    date: str
    venue: str
    distance: int
    surface: str  # 芝 or ダート
    grade: str | None = None
    horses: list[Horse] = []


@router.get("/{race_id}")
def get_race(race_id: str):
    # TODO: DB or scraping からレース情報を取得
    return {"race_id": race_id, "message": "実装予定"}


@router.get("/")
def list_races(date: str | None = None):
    # TODO: 開催日のレース一覧を返す
    return {"races": [], "message": "実装予定"}
