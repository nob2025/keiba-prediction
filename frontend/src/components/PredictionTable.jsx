import React from "react";

const MEDAL = ["🥇", "🥈", "🥉"];

export default function PredictionTable({ predictions }) {
  if (!predictions || predictions.length === 0) return null;

  const maxPlaceProb = Math.max(...predictions.map((h) => h.place_prob));

  return (
    <table style={styles.table}>
      <thead>
        <tr>
          {["予測順位", "馬名", "複勝確率", "単勝確率", "確率バー"].map((h) => (
            <th key={h} style={styles.th}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {predictions.map((horse) => {
          const isTop3 = horse.predicted_rank <= 3;
          const barWidth = maxPlaceProb > 0
            ? (horse.place_prob / maxPlaceProb) * 100
            : 0;
          return (
            <tr key={horse.horse_id} style={isTop3 ? styles.top3Row : styles.row}>
              <td style={styles.td}>
                {MEDAL[horse.predicted_rank - 1] ?? horse.predicted_rank}
              </td>
              <td style={{ ...styles.td, fontWeight: isTop3 ? "bold" : "normal" }}>
                {horse.name}
              </td>
              <td style={styles.td}>
                {(horse.place_prob * 100).toFixed(1)}%
              </td>
              <td style={styles.td}>
                {horse.win_prob > 0 ? `${(horse.win_prob * 100).toFixed(1)}%` : "-"}
              </td>
              <td style={styles.td}>
                <div style={styles.barTrack}>
                  <div
                    style={{
                      ...styles.barFill,
                      width: `${barWidth}%`,
                      background: isTop3 ? "#f5a623" : "#4a90d9",
                    }}
                  />
                </div>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

const styles = {
  table: {
    width: "100%",
    borderCollapse: "collapse",
    fontSize: 14,
    marginTop: 16,
  },
  th: {
    background: "#2c3e50",
    color: "#fff",
    padding: "10px 12px",
    textAlign: "left",
  },
  td: {
    padding: "8px 12px",
    borderBottom: "1px solid #ddd",
  },
  row: { background: "#fff" },
  top3Row: { background: "#fffbea" },
  barTrack: {
    background: "#eee",
    borderRadius: 4,
    height: 12,
    width: 120,
  },
  barFill: {
    height: "100%",
    borderRadius: 4,
    transition: "width 0.3s",
  },
};
