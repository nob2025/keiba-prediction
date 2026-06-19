from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.data.storage import connect

router = APIRouter()


class RaceSummary(BaseModel):
    race_id: str
    race_name: str | None
    date: str
    venue: str
    distance: int | None
    surface: str | None
    grade: str | None
    race_number: int | None


class HorseEntry(BaseModel):
    horse_id: str
    name: str
    horse_number: int | None
    jockey: str | None
    trainer: str | None
    age: int | None
    sex: str | None
    weight_carry: float | None
    horse_weight: float | None
    finish_pos: int | None


class RaceDetail(RaceSummary):
    weather: str | None
    track_cond: str | None
    entries: list[HorseEntry] = []


@router.get("/upcoming", response_model=dict)
def list_upcoming_races(days: int = 7):
    """今日以降のレースを返す（出馬表収集済みのもの）"""
    from datetime import date, timedelta
    today = date.today().isoformat()
    until = (date.today() + timedelta(days=days)).isoformat()
    with connect() as conn:
        rows = conn.execute(
            """SELECT r.*, COUNT(e.id) as entry_count
               FROM races r
               LEFT JOIN entries e ON r.race_id = e.race_id
               WHERE r.date >= ? AND r.date <= ?
               GROUP BY r.race_id
               ORDER BY r.date, r.race_number""",
            (today, until),
        ).fetchall()
    races = []
    for r in rows:
        d = dict(r)
        races.append(d)
    return {"races": races}


@router.get("/", response_model=dict)
def list_races(
    date: str | None = Query(None, description="YYYY-MM-DD"),
    limit: int = Query(50, le=200),
):
    with connect() as conn:
        if date:
            rows = conn.execute(
                "SELECT * FROM races WHERE date = ? ORDER BY race_number LIMIT ?",
                (date, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM races ORDER BY date DESC, race_number LIMIT ?",
                (limit,),
            ).fetchall()

    races = [RaceSummary(**dict(r)) for r in rows]
    return {"races": [r.model_dump() for r in races]}


@router.get("/{race_id}", response_model=RaceDetail)
def get_race(race_id: str):
    with connect() as conn:
        race = conn.execute(
            "SELECT * FROM races WHERE race_id = ?", (race_id,)
        ).fetchone()
        if race is None:
            raise HTTPException(status_code=404, detail=f"レース {race_id} が見つかりません")

        entries_rows = conn.execute(
            """
            SELECT e.horse_id, h.name, e.horse_number, j.name AS jockey,
                   tr.name AS trainer, e.age, e.sex,
                   e.weight_carry, e.horse_weight, e.finish_pos
            FROM entries e
            JOIN horses h ON e.horse_id = h.horse_id
            LEFT JOIN jockeys j ON e.jockey_id = j.jockey_id
            LEFT JOIN trainers tr ON e.trainer_id = tr.trainer_id
            WHERE e.race_id = ?
            ORDER BY e.horse_number
            """,
            (race_id,),
        ).fetchall()

    entries = [HorseEntry(**dict(e)) for e in entries_rows]
    detail = RaceDetail(**dict(race), entries=entries)
    return detail
