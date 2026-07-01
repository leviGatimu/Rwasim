// Vehicle wire format: [id, lon, lat, bearing, typeCode, speedKph]
export type VehicleTuple = [number, number, number, number, number, number];

export const VEHICLE_TYPES = [
  "car",
  "bus",
  "moto",
  "truck",
  "emergency",
  "police",
  "government",
] as const;

export interface LightState {
  node: number;
  lon: number;
  lat: number;
  state: "green_a" | "yellow_a" | "green_b" | "yellow_b";
  mode: "fixed" | "adaptive" | "ai";
  green_s: number;
  yellow_s: number;
}

export interface CongestedRoad {
  edge: number;
  way: number;
  name: string;
  congestion: number;
  occupancy: number;
}

export interface Metrics {
  sim_time_s: number;
  vehicle_count: number;
  waiting_count: number;
  avg_speed_kph: number;
  avg_travel_time_s: number;
  delay_index: number;
  congestion: number;
  completed_trips: number;
  stranded_trips: number;
  road_utilization: number;
  closed_roads: number;
  most_congested: CongestedRoad[];
}

export interface Snapshot {
  sim_time_s: number;
  running: boolean;
  scenario: string;
  speed: number;
  tps: number;
  vehicles: VehicleTuple[];
  congestion: [number, number][]; // [wayId, 0..1]
  closed_ways: number[];
  lights: LightState[];
  metrics: Metrics;
}

export interface Scenario {
  key: string;
  name: string;
  description: string;
  spawn_multiplier: number;
  weather_factor: number;
}

export interface DistrictStats {
  id: number;
  name: string;
  population: number | null;
  road_km: number;
  vehicle_count: number;
  avg_speed_kph: number;
  congested_segments: number;
  traffic_lights: number;
}

export type Selection =
  | { kind: "road"; wayId: number; name: string; highway: string; lngLat: [number, number] }
  | { kind: "district"; name: string }
  | { kind: "light"; node: number }
  | null;
