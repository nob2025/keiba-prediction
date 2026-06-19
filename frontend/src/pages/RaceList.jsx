import React, { useEffect, useState } from "react";
import axios from "axios";
import { Link } from "react-router-dom";

export default function RaceList() {
  const [races, setRaces] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    axios.get("/api/races/")
      .then((res) => setRaces(res.data.races))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p>読み込み中...</p>;
  if (races.length === 0) return <p>レース情報がありません（データ収集後に表示されます）</p>;

  return (
    <ul>
      {races.map((r) => (
        <li key={r.race_id}>
          <Link to={`/race/${r.race_id}`}>{r.race_name} ({r.date})</Link>
        </li>
      ))}
    </ul>
  );
}
