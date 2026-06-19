"""
過去レースデータ収集スクリプト

使い方:
  cd backend
  python ../scripts/collect_data.py --start 2023-01-01 --end 2023-12-31
  python ../scripts/collect_data.py --date 2024-06-01          # 1日分
  python ../scripts/collect_data.py --race-id 202406050811     # 1レース
"""

import sys
import argparse
import logging
from datetime import date, datetime
from pathlib import Path

# backend ディレクトリをパスに追加
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.data import storage, scraper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def main():
    parser = argparse.ArgumentParser(description="競馬データ収集")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--date", help="収集日 YYYY-MM-DD")
    group.add_argument("--start", help="開始日 YYYY-MM-DD (--end と一緒に使用)")
    group.add_argument("--race-id", help="レースID 12桁 (例: 202406050811)")

    parser.add_argument("--end", help="終了日 YYYY-MM-DD")
    args = parser.parse_args()

    storage.init_db()
    logger.info("DB初期化完了")

    if args.race_id:
        result = scraper.scrape_race(args.race_id)
        logger.info(f"{'保存' if result else 'スキップ'}: {args.race_id}")
        return

    if args.date:
        start = end = parse_date(args.date)
    else:
        if not args.end:
            parser.error("--start を指定するときは --end も必要です")
        start = parse_date(args.start)
        end = parse_date(args.end)

    logger.info(f"対象期間: {start} 〜 {end}")

    race_ids = scraper.fetch_race_ids_for_range(start, end)
    logger.info(f"合計レース数: {len(race_ids)}")

    ok = skip = err = 0
    for i, rid in enumerate(race_ids, 1):
        try:
            result = scraper.scrape_race(rid)
            if result:
                ok += 1
            else:
                skip += 1
        except Exception as e:
            logger.error(f"{rid}: エラー {e}")
            err += 1

        if i % 10 == 0:
            logger.info(f"進捗: {i}/{len(race_ids)} (保存:{ok} スキップ:{skip} エラー:{err})")

    logger.info(f"完了 — 保存:{ok} スキップ:{skip} エラー:{err}")


if __name__ == "__main__":
    main()
