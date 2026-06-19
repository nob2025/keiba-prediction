"""
直近レースの出馬表を収集するスクリプト。

使い方:
  python scripts/collect_upcoming.py          # 今日から3日分
  python scripts/collect_upcoming.py --days 7 # 今日から7日分
"""
import sys
import logging
import argparse
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))

from app.data.storage import init_db
from app.data.scraper import fetch_race_ids_for_date, scrape_shutuba

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=3, help="今日から何日先まで収集するか")
    args = parser.parse_args()

    init_db()
    today = date.today()
    total_saved = 0

    for d in range(args.days):
        target = today + timedelta(days=d)
        label = "今日" if d == 0 else "明日" if d == 1 else f"{d}日後"
        date_str = target.strftime("%Y%m%d")

        logger.info(f"=== {label} ({target}) ===")
        race_ids = fetch_race_ids_for_date(date_str)
        if not race_ids:
            logger.info("  レースなし")
            continue

        logger.info(f"  {len(race_ids)} レース発見")
        for race_id in race_ids:
            ok = scrape_shutuba(race_id)
            if ok:
                total_saved += 1

    logger.info(f"完了: {total_saved} レースの出馬表を保存しました")


if __name__ == "__main__":
    main()
