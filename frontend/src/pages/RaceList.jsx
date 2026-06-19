import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getRaces } from "../api";

export default function RaceList() {
  const [races, setRaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [raceId, setRaceId] = useState("");

  useEffect(() => {
    getRaces()
      .then((data) => setRaces(data.races ?? []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p>読み込み中...</p>;

  return (
    <div>
      {/* レースID 直接入力 */}
      <div style={styles.directInput}>
        <h3>レースIDを直接入力</h3>
        <p style={{ color: "#666", fontSize: 13 }}>
          例: 202405021211（2024年 東京 第2回 第12日 第11レース = 日本ダービー）
        </p>
        <div style={{ display: "flex", gap: 8 }}>
          <input
            type="text"
            value={raceId}
            onChange={(e) => setRaceId(e.target.value)}
            placeholder="12桁のレースID"
            style={styles.input}
            maxLength={12}
          />
          <Link
            to={raceId.length === 12 ? `/race/${raceId}` : "#"}
            style={{
              ...styles.button,
              opacity: raceId.length === 12 ? 1 : 0.5,
              pointerEvents: raceId.length === 12 ? "auto" : "none",
            }}
          >
            予測する
          </Link>
        </div>
      </div>

      {/* APIから取得したレース一覧 */}
      {error && <p style={{ color: "red" }}>{error}</p>}
      {races.length > 0 ? (
        <div style={{ marginTop: 24 }}>
          <h3>最近のレース</h3>
          <ul style={{ listStyle: "none", padding: 0 }}>
            {races.map((r) => (
              <li key={r.race_id} style={styles.raceItem}>
                <Link to={`/race/${r.race_id}`}>
                  {r.race_name || r.race_id}
                </Link>
                <span style={{ color: "#888", fontSize: 13, marginLeft: 12 }}>
                  {r.date} {r.venue}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <p style={{ marginTop: 24, color: "#888" }}>
          レース一覧はデータ収集後に自動表示されます。
        </p>
      )}
    </div>
  );
}

const styles = {
  directInput: {
    padding: 20,
    background: "#f8f9fa",
    borderRadius: 8,
    border: "1px solid #dee2e6",
  },
  input: {
    padding: "8px 12px",
    border: "1px solid #ced4da",
    borderRadius: 6,
    fontSize: 15,
    width: 200,
  },
  button: {
    padding: "8px 20px",
    background: "#2c3e50",
    color: "#fff",
    borderRadius: 6,
    textDecoration: "none",
    fontSize: 15,
  },
  raceItem: {
    padding: "8px 0",
    borderBottom: "1px solid #eee",
  },
};
