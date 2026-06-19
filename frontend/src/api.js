import axios from "axios";

const api = axios.create({ baseURL: "/api" });

export const getRaces = (date) =>
  api.get("/races/", { params: date ? { date, limit: 200 } : { limit: 200 } }).then((r) => r.data);

export const getRace = (raceId) =>
  api.get(`/races/${raceId}`).then((r) => r.data);

export const predictRace = (raceId) =>
  api.post("/predictions/", null, { params: { race_id: raceId } }).then((r) => r.data);
