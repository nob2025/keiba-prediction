from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.api import races, predictions
from app.data.storage import init_db
from app.data import upcoming_collector

app = FastAPI(title="競馬予測API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(races.router,       prefix="/api/races",       tags=["races"])
app.include_router(predictions.router, prefix="/api/predictions", tags=["predictions"])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/collect/status")
def collect_status():
    return upcoming_collector.get_status()


@app.post("/api/collect/start")
def collect_start(days: int = 3):
    """出馬表収集を手動で開始する（すでに実行中なら何もしない）"""
    s = upcoming_collector.get_status()
    if not s["running"]:
        upcoming_collector.start_background(days=days)
    return upcoming_collector.get_status()


# フロントエンド静的ファイルの配信
_dist = Path(__file__).parents[2] / "frontend" / "dist"
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=str(_dist / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        return FileResponse(str(_dist / "index.html"))


@app.on_event("startup")
def startup():
    init_db()
    upcoming_collector.start_background(days=3)
