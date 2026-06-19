from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import races, predictions

app = FastAPI(title="競馬予測API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(races.router, prefix="/api/races", tags=["races"])
app.include_router(predictions.router, prefix="/api/predictions", tags=["predictions"])


@app.get("/health")
def health():
    return {"status": "ok"}
