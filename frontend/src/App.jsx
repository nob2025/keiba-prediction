import React from "react";
import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import RaceList from "./pages/RaceList";
import RaceDetail from "./pages/RaceDetail";

export default function App() {
  return (
    <BrowserRouter>
      <div style={styles.container}>
        <header style={styles.header}>
          <div style={styles.headerInner}>
            <Link to="/" style={styles.title}>
              🏇 競馬予測アプリ
            </Link>
            <span style={styles.subtitle}>LightGBM による着順予測</span>
          </div>
        </header>
        <main style={styles.main}>
          <Routes>
            <Route path="/" element={<RaceList />} />
            <Route path="/race/:raceId" element={<RaceDetail />} />
          </Routes>
        </main>
        <footer style={styles.footer}>
          <small>※ 予測はあくまで参考情報です。馬券購入は自己責任でお願いします。</small>
        </footer>
      </div>
    </BrowserRouter>
  );
}

const styles = {
  container: {
    fontFamily: '"Hiragino Sans", "Meiryo", sans-serif',
    minHeight: "100vh",
    background: "#f0f2f5",
    display: "flex",
    flexDirection: "column",
  },
  header: {
    background: "linear-gradient(135deg, #1a252f 0%, #2c3e50 100%)",
    padding: "0 24px",
    boxShadow: "0 2px 8px rgba(0,0,0,0.3)",
  },
  headerInner: {
    maxWidth: 1100,
    margin: "0 auto",
    height: 56,
    display: "flex",
    alignItems: "center",
    gap: 16,
  },
  title: {
    color: "#fff",
    textDecoration: "none",
    fontSize: 22,
    fontWeight: "bold",
    letterSpacing: "0.02em",
  },
  subtitle: {
    color: "rgba(255,255,255,0.5)",
    fontSize: 12,
  },
  main: {
    maxWidth: 1100,
    margin: "0 auto",
    padding: "28px 16px",
    flex: 1,
    width: "100%",
    boxSizing: "border-box",
  },
  footer: {
    textAlign: "center",
    padding: "12px 16px",
    color: "#999",
    fontSize: 12,
    borderTop: "1px solid #ddd",
    background: "#fff",
  },
};
