import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import axios from "axios";

export default function RaceDetail() {
  const { raceId } = useParams();
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const runPrediction = () => {
    setLoading(true);
    setError(null);
    axios.post("/api/predictions/", { race_id: raceId })
      .then((res) => setPrediction(res.data))
      .catch((e) => setError(e.response?.data?.detail ?? "予測に失敗しました"))
      .finally(() => setLoading(false));
  };

  return (
    <div>
      <h2>レース: {raceId}</h2>
      <button onClick={runPrediction} disabled={loading}>
        {loading ? "予測中..." : "予測実行"}
      </button>
      {error && <p style={{ color: "red" }}>{error}</p>}
      {prediction && (
        <table border="1" cellPadding="8" style={{ marginTop: 16, borderCollapse: "collapse" }}>
          <thead>
            <tr>
              <th>予測順位</th>
              <th>馬名</th>
              <th>1着確率</th>
              <th>3着内確率</th>
            </tr>
          </thead>
          <tbody>
            {prediction.predictions.map((h, i) => (
              <tr key={h.horse_id} style={{ background: i < 3 ? "#fffbe6" : "white" }}>
                <td>{h.predicted_rank}</td>
                <td>{h.name}</td>
                <td>{(h.win_prob * 100).toFixed(1)}%</td>
                <td>{(h.place_prob * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
