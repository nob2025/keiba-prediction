import React, { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { predictRace } from "../api";
import PredictionTable from "../components/PredictionTable";

export default function RaceDetail() {
  const { raceId } = useParams();
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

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
      <p style={{ marginBottom: 8 }}>
        <Link to="/">← レース一覧</Link>
      </p>
      <h2>レース予測: {raceId}</h2>

      <button onClick={run} disabled={loading} style={styles.button}>
        {loading ? "予測中..." : "予測を実行"}
      </button>

      {error && (
        <div style={styles.error}>
          <strong>エラー:</strong> {error}
        </div>
      )}

      {result && (
        <div>
          <p style={{ color: "#666", fontSize: 13 }}>
            モデル: {result.model_version} &nbsp;|&nbsp;
            {result.predictions.length} 頭出走
          </p>
          <PredictionTable predictions={result.predictions} />
        </div>
      )}
    </div>
  );
}

const styles = {
  button: {
    padding: "10px 24px",
    background: "#2c3e50",
    color: "#fff",
    border: "none",
    borderRadius: 6,
    cursor: "pointer",
    fontSize: 15,
  },
  error: {
    marginTop: 12,
    padding: "10px 16px",
    background: "#ffeaea",
    border: "1px solid #e74c3c",
    borderRadius: 6,
    color: "#c0392b",
  },
};
