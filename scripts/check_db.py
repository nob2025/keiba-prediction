"""DB の収集状況を確認するスクリプト"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.data.storage import connect, init_db

init_db()

with connect() as conn:
    races = conn.execute("SELECT COUNT(*) FROM races").fetchone()[0]
    horses = conn.execute("SELECT COUNT(*) FROM horses").fetchone()[0]
    entries = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
    jockeys = conn.execute("SELECT COUNT(*) FROM jockeys").fetchone()[0]
    trainers = conn.execute("SELECT COUNT(*) FROM trainers").fetchone()[0]

    print(f"レース数   : {races:,}")
    print(f"馬数       : {horses:,}")
    print(f"騎手数     : {jockeys:,}")
    print(f"調教師数   : {trainers:,}")
    print(f"出走記録数 : {entries:,}")

    if races > 0:
        rows = conn.execute(
            "SELECT date, venue, COUNT(*) FROM races GROUP BY date ORDER BY date DESC LIMIT 10"
        ).fetchall()
        print("\n最新10開催日:")
        for r in rows:
            print(f"  {r[0]}  {r[1]}  {r[2]}レース")
