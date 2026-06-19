import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { getRace, predictRace } from "../api";
import PredictionTable from "../components/PredictionTable";

const SURFACE_COLOR = { 芝: "#27ae60", ダート: "#e67e22", 障害: "#8e44ad" };
const COND_COLOR = { 良: "#3498db", 稍重: "#f39c12", 重: "#e67e22", 不良: "#e74c3c" };

export default function RaceDetail() {
  const { raceId } = useParams();
  const [race, setRace] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [loadingRace, setLoadingRace] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    getRace(raceId)
      .then(setRace)
      .catch(() => {})
      .finally(() => setLoadingRace(false));
  }, [raceId]);

  const run = () => {
    setLoading(true);
    setError(null);
    predictRace(raceId)
      .then(setResult)
      .catch((e) => setError(e.response?.data?.detail ?? e.message))
      .finally(() => setLoading(false));
  };

  return (
    <div>
      <p style={{ marginBottom: 12 }}>
        <Link to="/" style={{ color: "#2c3e50", textDecoration: "none", fontSize: 13 }}>
          ← 開催一覧に戻る
        </Link>
      </p>

      {/* レース情報カード */}
      <div style={styles.raceInfoCard}>
        {loadingRace ? (
          <p style={{ color: "#888" }}>レース情報を読み込み中...</p>
        ) : race ? (
          <>
            <div style={styles.raceInfoHeader}>
              <div>
                <span style={styles.raceIdBadge}>{raceId}</span>
                {race.grade && (
                  <span style={{
                    ...styles.gradeBadge,
                    background: race.grade === "G1" ? "#e74c3c" : race.grade === "G2" ? "#e67e22" : "#2980b9"
                  }}>
                    {race.grade}
                  </span>
                )}
              </div>
              <h2 style={styles.raceName}>{race.race_name || "—"}</h2>
              <div style={styles.raceMeta}>
                <span>{race.date}</span>
                <span style={styles.dot}>·</span>
                <span>{race.venue}</span>
                {race.race_number && <><span style={styles.dot}>·</span><span>{race.race_number}R</span></>}
              </div>
            </div>
            <div style={styles.raceInfoTags}>
              {race.surface && (
                <span style={{ ...styles.tag, background: SURFACE_COLOR[race.surface] ?? "#aaa", color: "#fff" }}>
                  {race.surface}
                </span>
              )}
              {race.distance && (
                <span style={styles.tagGray}>{race.distance}m</span>
              )}
              {race.track_cond && (
                <span style={{ ...styles.tag, background: COND_COLOR[race.track_cond] ?? "#aaa", color: "#fff" }}>
                  馬場: {race.track_cond}
                </span>
              )}
              {race.weather && (
                <span style={styles.tagGray}>天候: {race.weather}</span>
              )}
              {race.entries && (
                <span style={styles.tagGray}>{race.entries.length}頭立て</span>
              )}
            </div>
          </>
        ) : (
          <p style={{ color: "#888" }}>レース情報なし（レースIDのみで予測可能）</p>
        )}
      </div>

      {/* 予測ボタン */}
      <div style={styles.actionBar}>
        <button onClick={run} disabled={loading} style={styles.predictBtn}>
          {loading ? (
            <>⏳ 予測中...</>
          ) : (
            <>🤖 AI予測を実行</>
          )}
        </button>
        {result && (
          <span style={styles.modelBadge}>
            モデル: {result.model_version}
          </span>
        )}
      </div>

      {error && (
        <div style={styles.errorBox}>
          <strong>⚠️ エラー:</strong> {error}
        </div>
      )}

      {/* 予測結果 */}
      {result && (
        <div style={styles.resultCard}>
          <h3 style={styles.resultTitle}>予測結果</h3>
          <PredictionTable predictions={result.predictions} race={race} />
        </div>
      )}

      {/* 出走馬一覧（予測前） */}
      {!result && race?.entries?.length > 0 && (() => {
        const hasResults = race.entries.some(e => e.finish_pos != null);
        const cols = hasResults
          ? ["馬番", "馬名", "騎手", "斤量", "馬体重", "着順"]
          : ["馬番", "馬名", "騎手", "斤量", "馬体重"];
        return (
          <div style={styles.entriesCard}>
            <h3 style={styles.sectionTitle}>
              出走馬一覧
              {!hasResults && (
                <span style={styles.upcomingTag}>出走予定</span>
              )}
            </h3>
            <table style={styles.entriesTable}>
              <thead>
                <tr>
                  {cols.map(h => <th key={h} style={styles.th}>{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {race.entries.map(e => {
                  const isTop = e.finish_pos != null && e.finish_pos <= 3;
                  return (
                    <tr key={e.horse_id} style={{ background: isTop ? "#fffbea" : "#fff" }}>
                      <td style={{ ...styles.td, fontWeight: "bold" }}>{e.horse_number}</td>
                      <td style={styles.td}>{e.name}</td>
                      <td style={styles.td}>{e.jockey || "—"}</td>
                      <td style={styles.td}>{e.weight_carry ?? "—"}</td>
                      <td style={styles.td}>{e.horse_weight ?? "—"}</td>
                      {hasResults && (
                        <td style={{ ...styles.td, fontWeight: "bold", color: isTop ? "#e67e22" : "inherit" }}>
                          {e.finish_pos ?? "—"}
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        );
      })()}
    </div>
  );
}

const styles = {
  raceInfoCard: {
    background: "#fff",
    borderRadius: 10,
    boxShadow: "0 1px 4px rgba(0,0,0,0.1)",
    padding: "20px 24px",
    marginBottom: 16,
  },
  raceInfoHeader: { marginBottom: 12 },
  raceIdBadge: {
    fontSize: 11,
    fontFamily: "monospace",
    color: "#888",
    background: "#f0f2f5",
    padding: "2px 8px",
    borderRadius: 4,
    marginRight: 8,
  },
  gradeBadge: {
    fontSize: 11,
    fontWeight: "bold",
    color: "#fff",
    padding: "2px 8px",
    borderRadius: 4,
  },
  raceName: { margin: "6px 0 4px", fontSize: 22, fontWeight: "bold", color: "#1a252f" },
  raceMeta: { color: "#888", fontSize: 13, display: "flex", gap: 4, alignItems: "center" },
  dot: { color: "#ccc" },
  raceInfoTags: { display: "flex", gap: 8, flexWrap: "wrap" },
  tag: {
    display: "inline-block",
    padding: "3px 10px",
    borderRadius: 20,
    fontSize: 12,
    fontWeight: "bold",
  },
  tagGray: {
    display: "inline-block",
    padding: "3px 10px",
    borderRadius: 20,
    fontSize: 12,
    background: "#f0f2f5",
    color: "#555",
  },
  actionBar: {
    display: "flex",
    alignItems: "center",
    gap: 16,
    marginBottom: 16,
  },
  predictBtn: {
    padding: "12px 28px",
    background: "linear-gradient(135deg, #2c3e50, #3d566e)",
    color: "#fff",
    border: "none",
    borderRadius: 8,
    cursor: "pointer",
    fontSize: 15,
    fontWeight: "bold",
    boxShadow: "0 2px 6px rgba(0,0,0,0.15)",
  },
  modelBadge: {
    fontSize: 12,
    color: "#888",
    background: "#f0f2f5",
    padding: "4px 10px",
    borderRadius: 20,
  },
  errorBox: {
    padding: "12px 16px",
    background: "#ffeaea",
    border: "1px solid #e74c3c",
    borderRadius: 8,
    color: "#c0392b",
    marginBottom: 16,
  },
  resultCard: {
    background: "#fff",
    borderRadius: 10,
    boxShadow: "0 1px 4px rgba(0,0,0,0.1)",
    padding: "20px 24px",
    marginBottom: 16,
  },
  resultTitle: { margin: "0 0 16px", fontSize: 16, fontWeight: "bold", color: "#2c3e50" },
  entriesCard: {
    background: "#fff",
    borderRadius: 10,
    boxShadow: "0 1px 4px rgba(0,0,0,0.1)",
    padding: "20px 24px",
  },
  sectionTitle: { margin: "0 0 12px", fontSize: 15, fontWeight: "bold", color: "#2c3e50" },
  upcomingTag: {
    marginLeft: 10,
    fontSize: 11,
    fontWeight: "bold",
    color: "#fff",
    background: "#27ae60",
    padding: "2px 8px",
    borderRadius: 10,
    verticalAlign: "middle",
  },
  entriesTable: { width: "100%", borderCollapse: "collapse", fontSize: 14 },
  th: {
    background: "#f0f2f5",
    padding: "8px 12px",
    textAlign: "left",
    color: "#555",
    fontWeight: "bold",
    fontSize: 12,
  },
  td: {
    padding: "9px 12px",
    borderBottom: "1px solid #f0f2f5",
  },
};
