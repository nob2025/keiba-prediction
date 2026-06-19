import React from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import RaceList from "./pages/RaceList";
import RaceDetail from "./pages/RaceDetail";

export default function App() {
  return (
    <BrowserRouter>
      <div style={{ fontFamily: "sans-serif", maxWidth: 960, margin: "0 auto", padding: "16px" }}>
        <h1>競馬予測アプリ</h1>
        <Routes>
          <Route path="/" element={<RaceList />} />
          <Route path="/race/:raceId" element={<RaceDetail />} />
        </Routes>
      </div>
    </BrowserRouter>
  );
}
