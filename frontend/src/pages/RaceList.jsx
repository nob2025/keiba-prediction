import React, { useEffect, useState, useMemo, useRef, useCallback } from "react";
import { Link } from "react-router-dom";
import { getRaces } from "../api";

const SURFACE_COLOR = { 芝: "#27ae60", ダート: "#e67e22", 障害: "#8e44ad" };
const GRADE_COLOR   = { G1: "#e74c3c", G2: "#e67e22", G3: "#2980b9" };

function dateLabel(dateStr) {
  const today    = new Date(); today.setHours(0,0,0,0);
  const tomorrow = new Date(today); tomorrow.setDate(today.getDate()+1);
  const d = new Date(dateStr);
  if (d.getTime() === today.getTime())    return "今日";
  if (d.getTime() === tomorrow.getTime()) return "明日";
  return `${d.getMonth()+1}/${d.getDate()}(${["日","月","火","水","木","金","土"][d.getDay()]})`;
}

async function fetchUpcoming()  { return fetch("/api/races/upcoming?days=7").then(r => r.json()); }
async function fetchStatus()    { return fetch("/api/collect/status").then(r => r.json()); }

export default function RaceList() {
  const [upcoming,  setUpcoming]  = useState([]);
  const [recent,    setRecent]    = useState([]);
  const [tab,       setTab]       = useState("upcoming");
  const [loading,   setLoading]   = useState(true);
  const [collecting, setCollecting] = useState(false);
  const [collectMsg, setCollectMsg] = useState("");
  const pollRef = useRef(null);

  // 出馬表データとステータスを一緒に取得
  const refresh = useCallback(async () => {
    const [up, rc, st] = await Promise.all([
      fetchUpcoming().catch(() => ({ races: [] })),
      getRaces().catch(() => ({ races: [] })),
      fetchStatus().catch(() => ({ running: false, done: false, saved: 0, total: 0 })),
    ]);
    setUpcoming(up.races ?? []);
    setRecent(rc.races ?? []);
    setCollecting(st.running);

    if (st.running) {
      const t = st.total > 0 ? `${st.saved}/${st.total}` : `${st.saved}`;
      setCollectMsg(`出馬表を取得中... (${t} レース)`);
    } else if (st.done) {
      setCollectMsg(st.saved > 0 ? `${st.saved} レースの出馬表を取得しました` : "");
    } else if (st.error) {
      setCollectMsg(`取得エラー: ${st.error}`);
    }
    return st;
  }, []);

  // 起動時 + 収集中はポーリング
  useEffect(() => {
    let active = true;

    const poll = async () => {
      setLoading(true);
      try {
        const st = await refresh();
        setLoading(false);

        if (active && st.running) {
          pollRef.current = setTimeout(poll, 3000);
        }
      } catch {
        setLoading(false);
      }
    };

    poll();
    return () => {
      active = false;
      clearTimeout(pollRef.current);
    };
  }, [refresh]);

  // 収集中は定期リフレッシュ
  useEffect(() => {
    if (!collecting) return;
    const id = setInterval(refresh, 3000);
    return () => clearInterval(id);
  }, [collecting, refresh]);

  const upcomingByDate = useMemo(() => {
    const map = {};
    for (const r of upcoming) {
      if (!map[r.date]) map[r.date] = {};
      const v = r.venue || "その他";
      if (!map[r.date][v]) map[r.date][v] = [];
      map[r.date][v].push(r);
    }
    return map;
  }, [upcoming]);

  const recentByVenue = useMemo(() => {
    const map = {};
    for (const r of recent) {
      const v = r.venue || "その他";
      if (!map[v]) map[v] = [];
      map[v].push(r);
    }
    return map;
  }, [recent]);

  return (
    <div>
      {/* タブ */}
      <div style={styles.tabs}>
        <button
          style={{ ...styles.tab, ...(tab === "upcoming" ? styles.tabActive : {}) }}
          onClick={() => setTab("upcoming")}
        >
          🗓️ これからのレース
        </button>
        <button
          style={{ ...styles.tab, ...(tab === "recent" ? styles.tabActive : {}) }}
          onClick={() => setTab("recent")}
        >
          📋 最近の結果
        </button>
      </div>

      {/* 収集ステータスバー */}
      {collectMsg && (
        <div style={{ ...styles.statusBar, background: collecting ? "#fff8e1" : "#e8f5e9" }}>
          {collecting && <span style={styles.spinner}>⏳</span>}
          {!collecting && <span>✅</span>}
          <span style={{ marginLeft: 6 }}>{collectMsg}</span>
          {!collecting && (
            <button
              style={styles.refreshBtn}
              onClick={async () => {
                await fetch("/api/collect/start", { method: "POST" });
                setCollecting(true);
                setCollectMsg("出馬表を取得中...");
              }}
            >
              🔄 再取得
            </button>
          )}
        </div>
      )}

      {loading && !collectMsg && <p style={styles.loading}>読み込み中...</p>}

      {/* ===== これからのレース ===== */}
      {!loading && tab === "upcoming" && (
        upcoming.length === 0 ? (
          <div style={styles.emptyCard}>
            {collecting ? (
              <>
                <p style={styles.emptyTitle}>⏳ 出馬表を自動取得中...</p>
                <p style={styles.emptyDesc}>しばらくお待ちください</p>
              </>
            ) : (
              <>
                <p style={styles.emptyTitle}>開催なし / データなし</p>
                <p style={styles.emptyDesc}>本日・明日以降のレースが見つかりませんでした</p>
                <button
                  style={styles.manualBtn}
                  onClick={async () => {
                    await fetch("/api/collect/start", { method: "POST" });
                    setCollecting(true);
                    setCollectMsg("出馬表を取得中...");
                  }}
                >
                  🔄 再取得する
                </button>
              </>
            )}
          </div>
        ) : (
          Object.entries(upcomingByDate)
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([date, venues]) => (
              <div key={date} style={styles.dateSection}>
                <h2 style={styles.dateLabel}>
                  {dateLabel(date)}
                  <span style={styles.dateSub}> — {date}</span>
                </h2>
                <div style={styles.venueGrid}>
                  {Object.entries(venues).map(([venue, races]) => (
                    <div key={venue} style={styles.venueBlock}>
                      <div style={styles.venueHeader}>🏟️ {venue}</div>
                      <div style={styles.raceCards}>
                        {races
                          .sort((a, b) => (a.race_number ?? 0) - (b.race_number ?? 0))
                          .map(r => <RaceCard key={r.race_id} race={r} />)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))
        )
      )}

      {/* ===== 最近の結果 ===== */}
      {!loading && tab === "recent" && (
        <div style={styles.venueGrid}>
          {Object.entries(recentByVenue).map(([venue, races]) => (
            <div key={venue} style={styles.venueBlock}>
              <div style={styles.venueHeader}>🏟️ {venue}</div>
              <div style={styles.raceCards}>
                {races
                  .sort((a, b) => (a.race_number ?? 0) - (b.race_number ?? 0))
                  .map(r => <RaceCard key={r.race_id} race={r} showDate />)}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function RaceCard({ race, showDate }) {
  return (
    <Link to={`/race/${race.race_id}`} style={styles.card}>
      <div style={styles.cardTop}>
        <span style={styles.raceNum}>{race.race_number}R</span>
        {race.grade && (
          <span style={{ ...styles.badge, background: GRADE_COLOR[race.grade] ?? "#888" }}>
            {race.grade}
          </span>
        )}
        {showDate && <span style={styles.cardDate}>{race.date}</span>}
      </div>
      <div style={styles.raceName}>{race.race_name || "—"}</div>
      <div style={styles.cardMeta}>
        {race.surface && (
          <span style={{ ...styles.surfacePill, background: SURFACE_COLOR[race.surface] ?? "#aaa" }}>
            {race.surface}
          </span>
        )}
        {race.distance && <span style={styles.metaText}>{race.distance}m</span>}
        {race.entry_count > 0 && (
          <span style={styles.metaText}>{race.entry_count}頭</span>
        )}
      </div>
      <div style={styles.predictBtn}>予測する →</div>
    </Link>
  );
}

const styles = {
  tabs: { display: "flex", gap: 8, marginBottom: 16 },
  tab: {
    padding: "10px 20px",
    border: "none",
    borderRadius: 8,
    cursor: "pointer",
    fontSize: 14,
    fontWeight: "bold",
    background: "#e9ecef",
    color: "#555",
  },
  tabActive: { background: "#2c3e50", color: "#fff" },
  statusBar: {
    display: "flex",
    alignItems: "center",
    padding: "8px 14px",
    borderRadius: 8,
    fontSize: 13,
    color: "#555",
    marginBottom: 14,
    border: "1px solid #e0e0e0",
  },
  spinner: { animation: "spin 1s linear infinite" },
  refreshBtn: {
    marginLeft: "auto",
    padding: "4px 12px",
    background: "#fff",
    border: "1px solid #ccc",
    borderRadius: 6,
    cursor: "pointer",
    fontSize: 12,
  },
  loading: { color: "#888", padding: 24 },
  emptyCard: {
    background: "#fff",
    borderRadius: 10,
    padding: "40px 28px",
    boxShadow: "0 1px 4px rgba(0,0,0,0.1)",
    textAlign: "center",
  },
  emptyTitle: { fontSize: 18, fontWeight: "bold", color: "#555", margin: "0 0 8px" },
  emptyDesc:  { color: "#888", margin: "0 0 20px", fontSize: 14 },
  manualBtn: {
    padding: "10px 24px",
    background: "#2c3e50",
    color: "#fff",
    border: "none",
    borderRadius: 8,
    cursor: "pointer",
    fontSize: 14,
    fontWeight: "bold",
  },
  dateSection: { marginBottom: 28 },
  dateLabel: {
    fontSize: 20,
    fontWeight: "bold",
    color: "#2c3e50",
    margin: "0 0 12px",
    paddingBottom: 8,
    borderBottom: "2px solid #2c3e50",
  },
  dateSub: { fontSize: 13, color: "#888", fontWeight: "normal" },
  venueGrid: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))",
    gap: 20,
  },
  venueBlock: {
    background: "#fff",
    borderRadius: 10,
    boxShadow: "0 1px 4px rgba(0,0,0,0.08)",
    overflow: "hidden",
  },
  venueHeader: {
    background: "#2c3e50",
    color: "#fff",
    padding: "10px 14px",
    fontWeight: "bold",
    fontSize: 14,
  },
  raceCards: { padding: 10, display: "flex", flexDirection: "column", gap: 8 },
  card: {
    display: "block",
    padding: "10px 12px",
    background: "#f8f9fa",
    borderRadius: 8,
    border: "1px solid #e9ecef",
    textDecoration: "none",
    color: "inherit",
  },
  cardTop: { display: "flex", alignItems: "center", gap: 6, marginBottom: 4 },
  raceNum: { fontSize: 11, fontWeight: "bold", color: "#888" },
  badge: {
    fontSize: 10,
    fontWeight: "bold",
    color: "#fff",
    padding: "1px 6px",
    borderRadius: 3,
  },
  cardDate: { fontSize: 11, color: "#aaa", marginLeft: "auto" },
  raceName: { fontSize: 14, fontWeight: "bold", color: "#1a252f", marginBottom: 6 },
  cardMeta: { display: "flex", alignItems: "center", gap: 6, marginBottom: 8 },
  surfacePill: {
    fontSize: 11,
    color: "#fff",
    fontWeight: "bold",
    padding: "2px 7px",
    borderRadius: 10,
  },
  metaText: { fontSize: 12, color: "#888" },
  predictBtn: {
    fontSize: 12,
    fontWeight: "bold",
    color: "#2c3e50",
    textAlign: "right",
  },
};
