import sqlite3
from pathlib import Path
from contextlib import contextmanager

DB_PATH = Path(__file__).parents[3] / "data" / "keiba.db"

# SQLite の並行書き込み耐性を高める設定
_TIMEOUT = 30  # 秒: ロック解放待ち時間


def _configure(conn: sqlite3.Connection):
    conn.execute("PRAGMA journal_mode=WAL")   # Write-Ahead Logging: 読み書き並行
    conn.execute("PRAGMA synchronous=NORMAL") # WAL 時は NORMAL で十分
    conn.execute("PRAGMA busy_timeout=30000") # 30秒待つ (ms 単位)


def init_db():
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS races (
            race_id     TEXT PRIMARY KEY,
            date        TEXT NOT NULL,
            venue       TEXT NOT NULL,
            race_name   TEXT,
            race_number INTEGER,
            distance    INTEGER,
            surface     TEXT,
            direction   TEXT,
            grade       TEXT,
            weather     TEXT,
            track_cond  TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS horses (
            horse_id  TEXT PRIMARY KEY,
            name      TEXT NOT NULL,
            sex       TEXT,
            birth_year INTEGER
        );

        CREATE TABLE IF NOT EXISTS jockeys (
            jockey_id TEXT PRIMARY KEY,
            name      TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS trainers (
            trainer_id TEXT PRIMARY KEY,
            name       TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS entries (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            race_id       TEXT NOT NULL,
            horse_id      TEXT NOT NULL,
            jockey_id     TEXT,
            trainer_id    TEXT,
            gate_number   INTEGER,
            horse_number  INTEGER,
            age           INTEGER,
            sex           TEXT,
            weight_carry  REAL,
            horse_weight  REAL,
            horse_weight_diff REAL,
            odds          REAL,
            popularity    INTEGER,
            finish_pos    INTEGER,
            finish_time   TEXT,
            last3f        REAL,
            margin        TEXT,
            corner_pos    TEXT,
            UNIQUE(race_id, horse_number),
            FOREIGN KEY(race_id)   REFERENCES races(race_id),
            FOREIGN KEY(horse_id)  REFERENCES horses(horse_id),
            FOREIGN KEY(jockey_id) REFERENCES jockeys(jockey_id),
            FOREIGN KEY(trainer_id) REFERENCES trainers(trainer_id)
        );

        CREATE INDEX IF NOT EXISTS idx_entries_race ON entries(race_id);
        CREATE INDEX IF NOT EXISTS idx_entries_horse ON entries(horse_id);
        CREATE INDEX IF NOT EXISTS idx_races_date ON races(date);
        """)
        # 既存DBへのカラム追加（初回のみ）
        cols = [r[1] for r in conn.execute("PRAGMA table_info(entries)").fetchall()]
        if "last3f" not in cols:
            conn.execute("ALTER TABLE entries ADD COLUMN last3f REAL")


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=_TIMEOUT)
    conn.row_factory = sqlite3.Row
    _configure(conn)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def upsert_race(race: dict):
    with connect() as conn:
        conn.execute("""
            INSERT INTO races (race_id, date, venue, race_name, race_number,
                distance, surface, direction, grade, weather, track_cond)
            VALUES (:race_id, :date, :venue, :race_name, :race_number,
                :distance, :surface, :direction, :grade, :weather, :track_cond)
            ON CONFLICT(race_id) DO UPDATE SET
                race_name  = excluded.race_name,
                weather    = excluded.weather,
                track_cond = excluded.track_cond
        """, race)


def upsert_horse(horse: dict):
    with connect() as conn:
        conn.execute("""
            INSERT INTO horses (horse_id, name, sex, birth_year)
            VALUES (:horse_id, :name, :sex, :birth_year)
            ON CONFLICT(horse_id) DO UPDATE SET name = excluded.name
        """, horse)


def upsert_jockey(jockey: dict):
    with connect() as conn:
        conn.execute("""
            INSERT INTO jockeys (jockey_id, name) VALUES (:jockey_id, :name)
            ON CONFLICT(jockey_id) DO UPDATE SET name = excluded.name
        """, jockey)


def upsert_trainer(trainer: dict):
    with connect() as conn:
        conn.execute("""
            INSERT INTO trainers (trainer_id, name) VALUES (:trainer_id, :name)
            ON CONFLICT(trainer_id) DO UPDATE SET name = excluded.name
        """, trainer)


def upsert_entry(entry: dict):
    with connect() as conn:
        conn.execute("""
            INSERT INTO entries (
                race_id, horse_id, jockey_id, trainer_id,
                gate_number, horse_number, age, sex,
                weight_carry, horse_weight, horse_weight_diff,
                odds, popularity, finish_pos, finish_time, last3f, margin, corner_pos
            ) VALUES (
                :race_id, :horse_id, :jockey_id, :trainer_id,
                :gate_number, :horse_number, :age, :sex,
                :weight_carry, :horse_weight, :horse_weight_diff,
                :odds, :popularity, :finish_pos, :finish_time, :last3f, :margin, :corner_pos
            )
            ON CONFLICT(race_id, horse_number) DO UPDATE SET
                finish_pos   = excluded.finish_pos,
                finish_time  = excluded.finish_time,
                last3f       = excluded.last3f,
                margin       = excluded.margin,
                odds         = excluded.odds,
                popularity   = excluded.popularity,
                horse_weight = excluded.horse_weight,
                corner_pos   = excluded.corner_pos
        """, entry)


def race_exists(race_id: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM entries WHERE race_id = ? LIMIT 1", (race_id,)
        ).fetchone()
        return row is not None
