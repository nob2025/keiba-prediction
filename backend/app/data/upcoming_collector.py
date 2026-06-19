"""
出馬表自動収集モジュール。
FastAPI 起動時にバックグラウンドスレッドで実行する。
"""
import threading
import logging
from datetime import date, timedelta

logger = logging.getLogger(__name__)

# ---- 収集状態（スレッドセーフ読み書き） ----
_lock = threading.Lock()
_state = {
    "running": False,
    "done": False,
    "saved": 0,
    "total": 0,
    "error": None,
}


def get_status() -> dict:
    with _lock:
        return dict(_state)


def _set(**kw):
    with _lock:
        _state.update(kw)


def collect(days: int = 3) -> int:
    """
    今日から days 日分の出馬表を収集する。
    返り値: 保存したレース数
    """
    from app.data.storage import init_db
    from app.data.scraper import fetch_race_ids_for_date, scrape_shutuba

    if _state["running"]:
        return 0

    _set(running=True, done=False, saved=0, total=0, error=None)
    try:
        init_db()
        today = date.today()
        all_ids: list[str] = []

        for d in range(days):
            target = today + timedelta(days=d)
            date_str = target.strftime("%Y%m%d")
            try:
                ids = fetch_race_ids_for_date(date_str)
                all_ids.extend(ids)
            except Exception as e:
                logger.warning(f"日程取得失敗 {date_str}: {e}")

        _set(total=len(all_ids))
        saved = 0
        for race_id in all_ids:
            try:
                ok = scrape_shutuba(race_id)
                if ok:
                    saved += 1
                    _set(saved=saved)
            except Exception as e:
                logger.warning(f"{race_id}: 出馬表取得失敗 {e}")

        _set(done=True, saved=saved)
        logger.info(f"出馬表収集完了: {saved}/{len(all_ids)} レース")
        return saved

    except Exception as e:
        _set(error=str(e))
        logger.error(f"出馬表収集エラー: {e}")
        return 0
    finally:
        _set(running=False)


def start_background(days: int = 3):
    """バックグラウンドスレッドで collect() を実行する"""
    t = threading.Thread(target=collect, args=(days,), daemon=True)
    t.start()
    logger.info("出馬表収集をバックグラウンドで開始しました")
