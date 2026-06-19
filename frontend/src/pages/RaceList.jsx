import React, { useEffect, useState, useMemo } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getRaces } from "../api";

const SURFACE_COLOR = { 芝: "#27ae60", ダート: "#e67e22", 障害: "#8e44ad" };
const GRADE_COLOR = { G1: "#e74c3c", G2: "#e67e22", G3: "#2980b9" };

export default function RaceList() {
  const [races, setRaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedDate, setSelectedDate] = useState("");
  const [raceId, setRaceId] = useState("");
  const navigate = useNavigate();

  // 全日付リストを最初に取得
  const [allDates, setAllDates] = useState([]);

  useEffect(() => {
    getRaces()
      .then((data) => {
        const rs = data.races ?? [];
        const dates = [...new Set(rs.map((r) => r.date))].sort().reverse();
        setAllDates(dates);
        if (dates.length > 0) setSelectedDate(dates[0]);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedDate) return;
    setLoading(true);
    getRaces(selectedDate)
      .then((data) => setRaces(data.races ?? []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [selectedDate]);

  // 競馬場ごとにグループ化
  const byVenue = useMemo(() => {
    const map = {};
    for (const r of races) {
      const v = r.venue || "その他";
      if (!map[v]) map[v] = [];
      map[v].push(r);
    }
    return map;
  }, [races]);

  const handleIdSubmit = (e) => {
    e.preventDefault();
    if (raceId.length === 12) navigate(`/race/${raceId}`);
  };

  return (
    <div>
      {/* ID直接入力 */}
      <div style={styles.card}>
        <h3 style={styles.cardTitle}>🔍 レースIDで直接検索</h3>
        <p style={styles.hint}>例: 202405021211（2024年・東京・第2回・12日目・11R = 日本ダービー）</p>
        <form onSubmit={handleIdSubmit} style={styles.inputRow}>
          <input
            type="text"
            value={raceId}
            onChange={(e) => setRaceId(e.target.value.replace(/\D/g, ""))}
            placeholder="12桁のレースID"
            maxLength={12}
            style={styles.input}
          />
          <button
            type="submit"
            disabled={raceId.length !== 12}
            style={{ ...styles.btn, opacity: raceId.length === 12 ? 1 : 0.5 }}
          >
            予測する →
          </button>
        </form>
      </div>

      {/* 日付タブ */}
      <div style={styles.card}>
        <div style={styles.cardHeader}>
          <h3 style={styles.cardTitle}>📅 開催日から選ぶ</h3>
          <div style={styles.dateTabs}>
            {allDates.map((d) => (
              <button
                key={d}
                onClick={() => setSelectedDate(d)}
                style={{
                  ...styles.dateTab,
                  ...(d === selectedDate ? styles.dateTabActive : {}),
                }}
              >
                {d}
              </button>
            ))}
          </div>
        </div>

        {error && <p style={styles.error}>{error}</p>}
        {loading ? (
          <p style={styles.loading}>読み込み中...</p>
        ) : (
          <div style={styles.venueGrid}>
            {Object.entries(byVenue).map(([venue, venueRaces]) => (
              <div key={venue} style={styles.venueBlock}>
                <h4 style={styles.venueTitle}>{venue}</h4>
                <div style={styles.raceList}>
                  {venueRaces
                    .sort((a, b) => (a.race_number ?? 0) - (b.race_number ?? 0))
                    .map((r) => (
                      <Link key={r.race_id} to={`/race/${r.race_id}`} style={styles.raceCard}>
                        <div style={styles.raceCardTop}>
                          <span style={styles.raceNum}>{r.race_number}R</span>
                          {r.grade && (
                            <span style={{ ...styles.gradeBadge, background: GRADE_COLOR[r.grade] ?? "#888" }}>
                              {r.grade}
                            </span>
                          )}
                        </div>
                        <div style={styles.raceName}>
                          {r.race_name || "—"}
                        </div>
                        <div style={styles.raceMeta}>
                          {r.surface && (
                            <span style={{ ...styles.surfaceDot, background: SURFACE_COLOR[r.surface] ?? "#aaa" }} />
                          )}
                          {r.surface && <span>{r.surface}</span>}
                          {r.distance && <span>{r.distance}m</span>}
                        </div>
                      </Link>
                    ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  card: {
    background: "#fff",
    borderRadius: 10,
    boxShadow: "0 1px 4px rgba(0,0,0,0.1)",
    padding: "20px 24px",
    marginBottom: 20,
  },
  cardHeader: { marginBottom: 16 },
  cardTitle: { margin: "0 0 8px", fontSize: 16, fontWeight: "bold", color: "#2c3e50" },
  hint: { color: "#888", fontSize: 12, margin: "0 0 12px" },
  inputRow: { display: "flex", gap: 10, alignItems: "center" },
  input: {
    padding: "9px 14px",
    border: "1px solid #ced4da",
    borderRadius: 6,
    fontSize: 15,
    width: 220,
    fontFamily: "monospace",
  },
  btn: {
    padding: "9px 20px",
    background: "#2c3e50",
    color: "#fff",
    border: "none",
    borderRadius: 6,
    cursor: "pointer",
    fontSize: 14,
    fontWeight: "bold",
  },
  dateTabs: { display: "flex", gap: 6, flexWrap: "wrap" },
  dateTab: {
    padding: "5px 12px",
    border: "1px solid #ced4da",
    borderRadius: 20,
    background: "#f8f9fa",
    cursor: "pointer",
    fontSize: 13,
    color: "#555",
  },
  dateTabActive: {
    background: "#2c3e50",
    color: "#fff",
    borderColor: "#2c3e50",
  },
  loading: { color: "#888", padding: "12px 0" },
  error: { color: "#e74c3c", padding: "8px 0" },
  venueGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
    gap: 20,
    marginTop: 16,
  },
  venueBlock: {},
  venueTitle: {
    margin: "0 0 10px",
    fontSize: 15,
    fontWeight: "bold",
    color: "#34495e",
    borderLeft: "3px solid #2c3e50",
    paddingLeft: 8,
  },
  raceList: { display: "flex", flexDirection: "column", gap: 6 },
  raceCard: {
    display: "block",
    padding: "10px 14px",
    background: "#f8f9fa",
    borderRadius: 8,
    border: "1px solid #e9ecef",
    textDecoration: "none",
    color: "inherit",
    transition: "background 0.15s",
  },
  raceCardTop: { display: "flex", alignItems: "center", gap: 6, marginBottom: 4 },
  raceNum: { fontSize: 12, fontWeight: "bold", color: "#2c3e50" },
  gradeBadge: {
    fontSize: 10,
    fontWeight: "bold",
    color: "#fff",
    padding: "1px 6px",
    borderRadius: 3,
  },
  raceName: { fontSize: 14, fontWeight: "bold", color: "#2c3e50", marginBottom: 4 },
  raceMeta: { display: "flex", alignItems: "center", gap: 6, fontSize: 12, color: "#888" },
  surfaceDot: { width: 8, height: 8, borderRadius: "50%", display: "inline-block" },
};
