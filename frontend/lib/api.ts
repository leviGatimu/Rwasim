import type { DistrictStats, Scenario, Snapshot } from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";

export const WS_URL = API_BASE.replace(/^http/, "ws") + "/ws";

async function post(path: string, body?: unknown): Promise<unknown> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

export const api = {
  state: (): Promise<Snapshot> =>
    fetch(`${API_BASE}/api/state`).then((r) => r.json()),
  scenarios: (): Promise<Scenario[]> =>
    fetch(`${API_BASE}/api/scenarios`).then((r) => r.json()),
  districtStats: (name: string): Promise<DistrictStats> =>
    fetch(`${API_BASE}/api/districts/${encodeURIComponent(name)}/stats`).then(
      (r) => r.json(),
    ),

  run: () => post("/api/sim/run"),
  pause: () => post("/api/sim/pause"),
  reset: () => post("/api/sim/reset"),
  setSpeed: (speed: number) => post("/api/sim/speed", { speed }),
  setScenario: (key: string) => post("/api/scenario", { key }),

  closeRoad: (wayId: number, closure: string) =>
    post(`/api/roads/${wayId}/close`, { closure }),
  openRoad: (wayId: number) => post(`/api/roads/${wayId}/open`),
  setLanes: (wayId: number, lanes: number) =>
    post(`/api/roads/${wayId}/lanes`, { lanes }),
  setRoadSpeed: (wayId: number, speed_kph: number) =>
    post(`/api/roads/${wayId}/speed`, { speed_kph }),

  addLight: (lon: number, lat: number) => post("/api/lights", { lon, lat }),
  removeLight: (node: number) =>
    fetch(`${API_BASE}/api/lights/${node}`, { method: "DELETE" }).then((r) => {
      if (!r.ok) throw new Error(`remove light: ${r.status}`);
      return r.json();
    }),
  configureLight: (
    node: number,
    cfg: { green_s?: number; yellow_s?: number; mode?: string },
  ) =>
    fetch(`${API_BASE}/api/lights/${node}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    }).then((r) => {
      if (!r.ok) throw new Error(`configure light: ${r.status}`);
      return r.json();
    }),
};
