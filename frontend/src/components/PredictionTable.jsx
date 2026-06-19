import React from "react";

const MEDAL = { 1: "🥇", 2: "🥈", 3: "🥉" };
const GATE_COLORS = [
  "#fff",
  "#fff",       // 1枠: 白
  "#111",       // 2枠: 黒
  "#e74c3c",    // 3枠: 赤
  "#3498db",    // 4枠: 青
  "#f1c40f",    // 5枠: 黄
  "#2ecc71",    // 6枠: 緑
  "#e67e22",    // 7枠: 橙
  "#e91e8c",    // 8枠: ピンク
];
const GATE_BG = [
  "#fff", "#fff", "#555", "#e74c3c", "#3498db",
  "#f1c40f", "#2ecc71", "#e67e22", "#e91e8c",
];

export default function PredictionTable({ predictions }) {
  if (!predictions || predictions.length === 0) return null;

  const maxProb = Math.max(...predictions.map((h) => h.place_prob));

  return (
    <div style={{ overflowX: "auto" }}>
      <table style={styles.table}>
        <thead>
          <tr>
            {["予測", "枠", "馬番", "馬名", "複勝確率", "単勝確率", "確率バー"].map((h) => (
              <th key={h} style={styles.th}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {predictions.map((horse) => {
            const top3 = horse.predicted_rank <= 3;
            const barPct = maxProb > 0 ? (horse.place_prob / maxProb) * 100 : 0;
            const gate = horse.gate_number ?? 0;
            return (
              <tr
                key={horse.horse_id}
                style={{ background: top3 ? "#fffbea" : "#fff" }}
              >
                {/* 予測順位 */}
                <td style={{ ...styles.td, textAlign: "center", fontSize: 18 }}>
                  {MEDAL[horse.predicted_rank] ?? (
                    <span style={{ color: "#aaa", fontSize: 14 }}>{horse.predicted_rank}</span>
                  )}
                </td>

                {/* 枠番 */}
                <td style={{ ...styles.td, textAlign: "center" }}>
                  {gate > 0 && (
                    <span style={{
                      display: "inline-block",
                      width: 22,
                      height: 22,
                      borderRadius: "50%",
                      background: GATE_BG[gate] ?? "#888",
                      color: gate === 1 ? "#333" : gate === 5 ? "#333" : "#fff",
                      fontSize: 11,
                      fontWeight: "bold",
                      lineHeight: "22px",
                      textAlign: "center",
                    }}>
                      {gate}
                    </span>
                  )}
                </td>

                {/* 馬番 */}
                <td style={{ ...styles.td, textAlign: "center", fontWeight: "bold", fontSize: 15 }}>
                  {horse.horse_number ?? "—"}
                </td>

                {/* 馬名 */}
                <td style={{ ...styles.td, fontWeight: top3 ? "bold" : "normal", minWidth: 100 }}>
                  {horse.name}
                </td>

                {/* 複勝確率 */}
                <td style={{ ...styles.td, textAlign: "right", fontWeight: "bold", color: top3 ? "#e67e22" : "#333" }}>
                  {(horse.place_prob * 100).toFixed(1)}%
                </td>

                {/* 単勝確率 */}
                <td style={{ ...styles.td, textAlign: "right", color: "#888" }}>
                  {horse.win_prob > 0 ? `${(horse.win_prob * 100).toFixed(1)}%` : "—"}
                </td>

                {/* 確率バー */}
                <td style={{ ...styles.td, width: 140 }}>
                  <div style={styles.barTrack}>
                    <div
                      style={{
                        ...styles.barFill,
                        width: `${barPct}%`,
                        background: top3 ? "#f5a623" : "#b0bec5",
                      }}
                    />
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p style={{ color: "#aaa", fontSize: 11, marginTop: 8 }}>
        ※ 複勝確率 = 3着以内に入る予測確率。単勝確率 = 1着予測確率。
      </p>
    </div>
  );
}

const styles = {
  table: {
    width: "100%",
    borderCollapse: "collapse",
    fontSize: 14,
  },
  th: {
    background: "#2c3e50",
    color: "#fff",
    padding: "10px 12px",
    textAlign: "left",
    fontSize: 12,
    whiteSpace: "nowrap",
  },
  td: {
    padding: "10px 12px",
    borderBottom: "1px solid #f0f2f5",
    whiteSpace: "nowrap",
  },
  barTrack: {
    background: "#eee",
    borderRadius: 4,
    height: 10,
    width: 120,
    overflow: "hidden",
  },
  barFill: {
    height: "100%",
    borderRadius: 4,
    transition: "width 0.4s ease",
  },
};
