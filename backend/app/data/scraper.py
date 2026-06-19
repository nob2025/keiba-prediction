"""
netkeiba.com スクレイパー

注意: スクレイピングはnetkeiba利用規約の範囲内で、
      十分なインターバルを設けて実行してください。
"""

import re
import time
import logging
from datetime import date, timedelta

import requests
from bs4 import BeautifulSoup

from app.data import storage

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}
REQUEST_INTERVAL = 2.0  # 秒


def _get(url: str) -> BeautifulSoup:
    time.sleep(REQUEST_INTERVAL)
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    # db.netkeiba.com は EUC-JP
    if "db.netkeiba.com" in url:
        resp.encoding = "euc-jp"
    else:
        resp.encoding = resp.apparent_encoding
    return BeautifulSoup(resp.text, "lxml")


# ---------------------------------------------------------------------------
# レースID取得
# ---------------------------------------------------------------------------

def fetch_race_ids_for_date(kaisai_date: str) -> list[str]:
    """
    開催日（YYYYMMDD）のレースID一覧を返す。
    Returns: ["202401010101", ...]
    """
    url = f"https://db.netkeiba.com/race/list/{kaisai_date}/"
    soup = _get(url)
    race_ids = []
    for a in soup.select("a[href]"):
        m = re.search(r"/race/(\d{12})/", a["href"])
        if m:
            rid = m.group(1)
            if rid not in race_ids:
                race_ids.append(rid)
    logger.info(f"{kaisai_date}: {len(race_ids)} races found")
    return race_ids


def fetch_race_ids_for_range(start: date, end: date) -> list[str]:
    """start〜end の全開催日のレースIDを収集する"""
    all_ids: list[str] = []
    current = start
    while current <= end:
        try:
            ids = fetch_race_ids_for_date(current.strftime("%Y%m%d"))
            all_ids.extend(ids)
        except Exception as e:
            logger.warning(f"{current}: スキップ ({e})")
        current += timedelta(days=1)
    return all_ids


# ---------------------------------------------------------------------------
# レース結果スクレイピング
# ---------------------------------------------------------------------------

def _parse_time(text: str) -> str | None:
    text = text.strip()
    return text if re.match(r"^\d+:\d+\.\d+$", text) else None


def _to_int(text: str) -> int | None:
    try:
        return int(text.strip().replace(",", ""))
    except (ValueError, AttributeError):
        return None


def _to_float(text: str) -> float | None:
    try:
        return float(text.strip().replace(",", ""))
    except (ValueError, AttributeError):
        return None


def scrape_shutuba(race_id: str, retries: int = 2) -> bool:
    """
    出馬表（レース前）をスクレイピングして DB に保存する。
    結果が出た後は scrape_race() で上書きする。
    """
    url = f"https://race.netkeiba.com/race/shutuba.html?race_id={race_id}"
    soup = None
    for attempt in range(retries + 1):
        try:
            soup = _get(url)
            break
        except Exception as e:
            if attempt < retries:
                time.sleep(REQUEST_INTERVAL)
            else:
                logger.warning(f"{race_id}: 出馬表取得失敗 {e}")
                return False

    # レース基本情報
    race_info = _parse_race_info_shutuba(soup, race_id)
    storage.upsert_race(race_info)

    # 出馬表テーブル
    table = soup.select_one("table.Shutuba_Table, table#shutuba_table, .HorseList")
    if table is None:
        # フォールバック: tbody の tr を探す
        rows = soup.select("tr.HorseList")
    else:
        rows = table.select("tr.HorseList, tr[class*='HorseList']")

    if not rows:
        logger.warning(f"{race_id}: 出馬表テーブルなし")
        return False

    for row in rows:
        cells = row.select("td")
        if len(cells) < 6:
            continue

        horse_link   = row.select_one("a[href*='/horse/']")
        jockey_link  = row.select_one("a[href*='/jockey/']")
        trainer_link = row.select_one("a[href*='/trainer/']")

        horse_id   = _extract_id(horse_link,   r"/horse/(\w+)")
        jockey_id  = _extract_id(jockey_link,  r"/jockey/(?:result/recent/)?(\w+)")
        trainer_id = _extract_id(trainer_link, r"/trainer/(?:result/recent/)?(\w+)")

        if not horse_id:
            continue

        # 出馬表の列: 枠|馬番|馬名|性齢|斤量|騎手|調教師|馬体重|...
        def _cell(i):
            return cells[i].get_text(strip=True) if i < len(cells) else ""

        gate_num     = _to_int(_cell(0))
        horse_num    = _to_int(_cell(1))
        sex_age      = _cell(3)          # 例: "牡3"
        weight_carry = _to_float(_cell(4))
        hw_text      = _cell(7)          # 馬体重 "504(+2)" or "計不"
        horse_weight, weight_diff = _parse_horse_weight(hw_text)

        if horse_id:
            storage.upsert_horse({
                "horse_id": horse_id,
                "name": horse_link.get_text(strip=True) if horse_link else "",
                "sex": sex_age[0] if sex_age else None,
                "birth_year": None,
            })
        if jockey_id:
            storage.upsert_jockey({
                "jockey_id": jockey_id,
                "name": jockey_link.get_text(strip=True) if jockey_link else "",
            })
        if trainer_id:
            storage.upsert_trainer({
                "trainer_id": trainer_id,
                "name": trainer_link.get_text(strip=True) if trainer_link else "",
            })

        entry = {
            "race_id": race_id,
            "horse_id": horse_id,
            "jockey_id": jockey_id,
            "trainer_id": trainer_id,
            "gate_number": gate_num,
            "horse_number": horse_num,
            "age": _to_int(sex_age[1:]) if len(sex_age) > 1 else None,
            "sex": sex_age[0] if sex_age else None,
            "weight_carry": weight_carry,
            "horse_weight": horse_weight,
            "horse_weight_diff": weight_diff,
            "odds": None,
            "popularity": None,
            "finish_pos": None,   # レース前なので結果なし
            "finish_time": None,
            "last3f": None,
            "margin": None,
            "corner_pos": None,
        }
        storage.upsert_entry(entry)

    n = len(rows)
    logger.info(f"{race_id}: 出馬表保存 ({n} 頭)")
    return True


def _parse_race_info_shutuba(soup: BeautifulSoup, race_id: str) -> dict:
    """race.netkeiba.com の出馬表ページからレース情報を抽出"""
    venue_map = {
        "01": "札幌", "02": "函館", "03": "福島", "04": "新潟",
        "05": "東京", "06": "中山", "07": "中京", "08": "京都",
        "09": "阪神", "10": "小倉",
        "30": "門別", "35": "盛岡", "36": "水沢",
        "42": "浦和", "43": "船橋", "44": "大井", "45": "川崎",
        "46": "金沢", "47": "笠松", "48": "名古屋",
        "50": "園田", "51": "姫路", "54": "高知", "55": "佐賀",
        "65": "荒尾",
    }
    venue_code = race_id[4:6]
    year = race_id[:4]

    full_text = soup.get_text(" ", strip=True)

    # レース名
    race_name = ""
    el = soup.select_one(".RaceName, .race_name, h1.RaceTitle")
    if el:
        race_name = el.get_text(strip=True)

    # 距離・馬場
    distance, surface, direction = None, None, None
    m = re.search(r"(芝|ダ|障)([右左直])?(\d+)m", full_text)
    if m:
        s = m.group(1)
        surface = "芝" if s == "芝" else "ダート" if s == "ダ" else "障害"
        direction = {"右": "右", "左": "左", "直": "直線"}.get(m.group(2))
        distance = int(m.group(3))

    # 日付
    date_m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", full_text)
    race_date = (
        f"{date_m.group(1)}-{date_m.group(2).zfill(2)}-{date_m.group(3).zfill(2)}"
        if date_m else f"{year}-01-01"
    )

    # グレード
    grade = None
    for g, label in [("GI", "G1"), ("GII", "G2"), ("GIII", "G3")]:
        if g in full_text or g in race_name:
            grade = label
            break

    return {
        "race_id": race_id,
        "date": race_date,
        "venue": venue_map.get(venue_code, venue_code),
        "race_name": race_name,
        "race_number": _to_int(race_id[10:12]),
        "distance": distance,
        "surface": surface,
        "direction": direction,
        "grade": grade,
        "weather": None,
        "track_cond": None,
    }


def scrape_race(race_id: str, retries: int = 2) -> bool:
    """
    race_id のレース結果をスクレイピングしてDBに保存する。
    Returns: True=成功, False=スキップ(既存 or エラー)
    """
    if storage.race_exists(race_id):
        logger.debug(f"{race_id}: 既存スキップ")
        return False

    url = f"https://db.netkeiba.com/race/{race_id}/"
    soup = None
    for attempt in range(retries + 1):
        try:
            soup = _get(url)
            break
        except Exception as e:
            if attempt < retries:
                logger.debug(f"{race_id}: リトライ {attempt+1}/{retries} ({e})")
                time.sleep(REQUEST_INTERVAL)
            else:
                logger.warning(f"{race_id}: 取得失敗 {e}")
                return False

    # --- レース基本情報 ---
    race_info = _parse_race_info(soup, race_id)
    storage.upsert_race(race_info)

    # --- 結果テーブル ---
    result_table = soup.select_one("table.race_table_01")
    if result_table is None:
        logger.warning(f"{race_id}: 結果テーブルなし")
        return False

    # カラム定義 (db.netkeiba.com の race_table_01)
    # 0:着順 1:枠番 2:馬番 3:馬名 4:性齢 5:斤量 6:騎手 7:タイム
    # 8:着差 9-13:指数 14:通過 15:上り 16:単勝 17:人気 18:馬体重
    # 19:調教タイム 20:厩舎コメント 21:備考 22:調教師 23:馬主 24:賞金
    rows = result_table.select("tr")[1:]  # ヘッダー除く
    for row in rows:
        cols = [td.get_text(strip=True) for td in row.select("td")]
        if len(cols) < 19:
            continue

        horse_link = row.select_one("td a[href*='/horse/']")
        jockey_link = row.select_one("td a[href*='/jockey/']")
        trainer_link = row.select_one("td a[href*='/trainer/']")

        horse_id = _extract_id(horse_link, r"/horse/(\w+)/")
        jockey_id = _extract_id(jockey_link, r"/jockey/(?:result/recent/)?(\w+)/")
        trainer_id = _extract_id(trainer_link, r"/trainer/(?:result/recent/)?(\w+)/")

        if horse_id:
            storage.upsert_horse({
                "horse_id": horse_id,
                "name": horse_link.get_text(strip=True) if horse_link else "",
                "sex": cols[4][0] if cols[4] else None,
                "birth_year": None,
            })
        if jockey_id:
            storage.upsert_jockey({
                "jockey_id": jockey_id,
                "name": jockey_link.get_text(strip=True) if jockey_link else "",
            })
        if trainer_id:
            storage.upsert_trainer({
                "trainer_id": trainer_id,
                "name": trainer_link.get_text(strip=True) if trainer_link else "",
            })

        # 馬体重 "504(-2)" -> weight=504, diff=-2
        horse_weight, weight_diff = _parse_horse_weight(cols[18])

        entry = {
            "race_id": race_id,
            "horse_id": horse_id or "",
            "jockey_id": jockey_id,
            "trainer_id": trainer_id,
            "gate_number": _to_int(cols[1]),
            "horse_number": _to_int(cols[2]),
            "age": _to_int(cols[4][1:]) if len(cols[4]) > 1 else None,
            "sex": cols[4][0] if cols[4] else None,
            "weight_carry": _to_float(cols[5]),
            "horse_weight": horse_weight,
            "horse_weight_diff": weight_diff,
            "odds": _to_float(cols[16]),
            "popularity": _to_int(cols[17]),
            "finish_pos": _to_int(cols[0]),
            "finish_time": _parse_time(cols[7]),
            "last3f": _to_float(cols[15]),   # 上がり3F (秒)
            "margin": cols[8],
            "corner_pos": cols[14],
        }
        storage.upsert_entry(entry)

    logger.info(f"{race_id}: 保存完了 ({len(rows)} 頭)")
    return True


def _parse_race_info(soup: BeautifulSoup, race_id: str) -> dict:
    venue_map = {
        # JRA
        "01": "札幌", "02": "函館", "03": "福島", "04": "新潟",
        "05": "東京", "06": "中山", "07": "中京", "08": "京都",
        "09": "阪神", "10": "小倉",
        # NAR（地方競馬）
        "30": "門別", "35": "盛岡", "36": "水沢",
        "42": "浦和", "43": "船橋", "44": "大井", "45": "川崎",
        "46": "金沢", "47": "笠松", "48": "名古屋",
        "50": "園田", "51": "姫路", "54": "高知", "55": "佐賀",
        "65": "荒尾",
    }
    venue_code = race_id[4:6]
    year = race_id[:4]

    # db.netkeiba.com の構造: .mainrace_data または dl.racedata
    data_el = soup.select_one(".mainrace_data, dl.racedata, .data_intro")
    data_text = data_el.get_text(" ", strip=True) if data_el else ""

    # レース名: "11 R 第91回東京優駿(GI) 芝左2400m ..." から抽出
    race_name = ""
    name_m = re.search(r"\d+\s*R\s+(.+?)\s+(?:芝|ダ|障)", data_text)
    if name_m:
        race_name = name_m.group(1).strip()
    elif data_el:
        # dd タグの先頭テキストを試みる
        dd = data_el.select_one("dd")
        if dd:
            race_name = dd.get_text(strip=True)

    distance = None
    surface = None
    direction = None
    m = re.search(r"(芝|ダ|障)([右左直])?(\d+)m", data_text)
    if m:
        s = m.group(1)
        surface = "芝" if s == "芝" else "ダート" if s == "ダ" else "障害"
        direction = m.group(2) if m.group(2) else None
        if direction == "直":
            direction = "直線"
        distance = int(m.group(3))
    if direction is None:
        if "右" in data_text:
            direction = "右"
        elif "左" in data_text:
            direction = "左"

    grade = None
    for g in ["GI", "GII", "GIII"]:
        if g in data_text or g in race_name:
            grade = {"GI": "G1", "GII": "G2", "GIII": "G3"}[g]
            break

    weather = None
    track_cond = None
    weather_m = re.search(r"天候\s*:\s*(\S+)", data_text)
    if weather_m:
        weather = weather_m.group(1)
    cond_m = re.search(r"(?:芝|ダート)\s*:\s*(\S+)", data_text)
    if cond_m:
        track_cond = cond_m.group(1)

    # 日付: ページ全体から YYYY年M月D日 を探す
    full_text = soup.get_text()
    date_m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", full_text)
    if date_m:
        race_date = f"{date_m.group(1)}-{date_m.group(2).zfill(2)}-{date_m.group(3).zfill(2)}"
    else:
        race_date = f"{year}-01-01"

    race_number = _to_int(race_id[10:12])

    return {
        "race_id": race_id,
        "date": race_date,
        "venue": venue_map.get(venue_code, venue_code),
        "race_name": race_name,
        "race_number": race_number,
        "distance": distance,
        "surface": surface,
        "direction": direction,
        "grade": grade,
        "weather": weather,
        "track_cond": track_cond,
    }


def _parse_horse_weight(text: str):
    m = re.match(r"(\d+)\(([+-]?\d+)\)", text)
    if m:
        return float(m.group(1)), float(m.group(2))
    return None, None


def _extract_id(link, pattern: str) -> str | None:
    if link is None:
        return None
    m = re.search(pattern, link.get("href", ""))
    return m.group(1) if m else None
