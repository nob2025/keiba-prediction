import React from "react";
import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import RaceList from "./pages/RaceList";
import RaceDetail from "./pages/RaceDetail";

export default function App() {
  return (
    <BrowserRouter>
      <div style={styles.container}>
        <header style={styles.header}>
          <Link to="/" style={styles.title}>🏇 競馬予測アプリ</Link>
        </header>
        <main style={styles.main}>
          <Routes>
            <Route path="/" element={<RaceList />} />
            <Route path="/race/:raceId" element={<RaceDetail />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

const styles = {
  container: { fontFamily: "sans-serif", minHeight: "100vh", background: "#f4f6f8" },
  header: {
    background: "#2c3e50",
    padding: "12px 24px",
    boxShadow: "0 2px 4px rgba(0,0,0,0.2)",
  },
  title: {
    color: "#fff",
    textDecoration: "none",
    fontSize: 20,
    fontWeight: "bold",
  },
  main: {
    maxWidth: 960,
    margin: "0 auto",
    padding: "24px 16px",
  },
};
