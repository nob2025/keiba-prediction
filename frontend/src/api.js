import axios from "axios";

const api = axios.create({ baseURL: "/api" });

export const getRaces = (date) =>
  api.get("/races/", { params: date ? { date } : {} }).then((r) => r.data);

export const getRace = (raceId) =>
  api.get(`/races/${raceId}`).then((r) => r.data);

export const predictRace = (raceId) =>
  api.post("/predictions/", null, { params: { race_id: raceId } }).then((r) => r.data);

export const getPrediction = (raceId) =>
  api.get(`/predictions/${raceId}`).then((r) => r.data);
