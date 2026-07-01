"use client";

import maplibregl, { Map as MLMap, MapMouseEvent } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef } from "react";
import { API_BASE } from "@/lib/api";
import type { SimState } from "@/lib/useSim";
import type { Selection, Snapshot, VehicleTuple } from "@/lib/types";

const KIGALI: [number, number] = [30.0619, -1.9441];
const STYLE_URL =
  "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";

const VEHICLE_COLORS: [number, string][] = [
  [0, "#38bdf8"], // car
  [1, "#a78bfa"], // bus
  [2, "#fbbf24"], // moto
  [3, "#94a3b8"], // truck
  [4, "#f87171"], // emergency
  [5, "#60a5fa"], // police
  [6, "#34d399"], // government
];

const CLASS_COLOR: [string, string][] = [
  ["motorway", "#94a9cc"],
  ["trunk", "#94a9cc"],
  ["primary", "#8296bd"],
  ["secondary", "#64769c"],
  ["tertiary", "#4d5d81"],
];
const CLASS_FALLBACK = "#3d4a68";

function roadColorExpression(heatmap: boolean): unknown {
  const byClass: unknown[] = ["match", ["get", "highway"]];
  for (const [k, c] of CLASS_COLOR) byClass.push(k, c);
  byClass.push(CLASS_FALLBACK);

  const congestion: unknown = [
    "interpolate",
    ["linear"],
    ["coalesce", ["feature-state", "congestion"], 0],
    0, byClass,
    0.15, "#22c55e",
    0.45, "#eab308",
    0.7, "#f97316",
    0.95, "#dc2626",
  ];

  return [
    "case",
    ["boolean", ["feature-state", "closed"], false], "#ef4444",
    ["boolean", ["feature-state", "selected"], false], "#f8fafc",
    heatmap ? congestion : byClass,
  ];
}

export interface LayerToggles {
  vehicles: boolean;
  heatmap: boolean;
  lights: boolean;
  districts: boolean;
}

interface Props {
  sim: SimState;
  layers: LayerToggles;
  selection: Selection;
  onSelect: (sel: Selection) => void;
}

export default function MapView({ sim, layers, selection, onSelect }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const readyRef = useRef(false);
  const congestedWaysRef = useRef<Set<number>>(new Set());
  const closedWaysRef = useRef<Set<number>>(new Set());
  const selectedWayRef = useRef<number | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  // ------------------------------------------------------------- map init
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: STYLE_URL,
      center: KIGALI,
      zoom: 12.6,
      pitch: 45,
      bearing: -12,
      attributionControl: { compact: true },
    });
    mapRef.current = map;
    if (process.env.NODE_ENV !== "production") {
      (window as unknown as Record<string, unknown>).__rwasimMap = map;
      map.on("error", (e) => console.error("[rwasim map]", e.error ?? e));
    }
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-right");

    map.on("load", () => {
      map.addSource("districts", {
        type: "geojson",
        data: `${API_BASE}/api/districts`,
        promoteId: "name",
      });
      map.addSource("roads", {
        type: "geojson",
        data: `${API_BASE}/api/network`,
        promoteId: "id",
      });
      map.addSource("vehicles", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource("sim-lights", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });

      map.addLayer({
        id: "district-fill",
        type: "fill",
        source: "districts",
        paint: {
          "fill-color": "#7dd3fc",
          "fill-opacity": [
            "case",
            ["boolean", ["feature-state", "selected"], false], 0.14,
            0.03,
          ],
        },
      });
      map.addLayer({
        id: "district-line",
        type: "line",
        source: "districts",
        paint: {
          "line-color": "#38bdf8",
          "line-opacity": 0.25,
          "line-width": 1.2,
        },
      });

      // subtle 3D building extrusions where the basemap provides footprints
      try {
        const carto = map.getStyle().sources?.carto ? "carto" : null;
        if (carto) {
          map.addLayer({
            id: "buildings-3d",
            type: "fill-extrusion",
            source: carto,
            "source-layer": "building",
            minzoom: 14,
            paint: {
              "fill-extrusion-color": "#1a2234",
              "fill-extrusion-height": ["coalesce", ["get", "render_height"], 8],
              "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0],
              "fill-extrusion-opacity": 0.7,
            },
          });
        }
      } catch {
        /* basemap without building layer — skip extrusions */
      }

      map.addLayer({
        id: "roads-base",
        type: "line",
        source: "roads",
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": roadColorExpression(false) as never,
          "line-width": [
            "interpolate", ["exponential", 1.6], ["zoom"],
            10, ["match", ["get", "highway"], ["trunk", "primary"], 1.6, 0.7],
            14, ["match", ["get", "highway"], ["trunk", "primary"], 5, 2.5],
            17, ["match", ["get", "highway"], ["trunk", "primary"], 14, 8],
          ] as never,
          "line-opacity": 0.9,
        },
      });
      map.addLayer({
        id: "roads-closed",
        type: "line",
        source: "roads",
        layout: { "line-cap": "butt" },
        paint: {
          "line-color": "#fca5a5",
          "line-dasharray": [1.2, 1.6],
          "line-width": 2.5,
          "line-opacity": [
            "case",
            ["boolean", ["feature-state", "closed"], false], 1,
            0,
          ],
        },
      });

      map.addLayer({
        id: "vehicles",
        type: "circle",
        source: "vehicles",
        paint: {
          "circle-radius": [
            "interpolate", ["linear"], ["zoom"],
            11, ["match", ["get", "c"], 1, 2.4, 3, 2.4, 1.7],
            15, ["match", ["get", "c"], 1, 6, 3, 6, 4.2],
          ] as never,
          "circle-color": (["match", ["get", "c"]] as unknown[])
            .concat(VEHICLE_COLORS.flat())
            .concat(["#e2e8f0"]) as never,
          "circle-opacity": 0.95,
          "circle-blur": 0.15,
        },
      });

      map.addLayer({
        id: "sim-lights",
        type: "circle",
        source: "sim-lights",
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 11, 3, 16, 8] as never,
          "circle-color": [
            "match", ["get", "state"],
            "green_a", "#4ade80",
            "green_b", "#4ade80",
            "#fbbf24",
          ] as never,
          "circle-stroke-color": "#0f172a",
          "circle-stroke-width": 1.5,
        },
      });

      readyRef.current = true;
    });

    // ------------------------------------------------------ interactions
    const pickRoad = (e: MapMouseEvent) =>
      map.queryRenderedFeatures(
        [
          [e.point.x - 6, e.point.y - 6],
          [e.point.x + 6, e.point.y + 6],
        ],
        { layers: ["roads-base"] },
      )[0];

    map.on("click", (e) => {
      const lightHit = map.queryRenderedFeatures(
        [
          [e.point.x - 8, e.point.y - 8],
          [e.point.x + 8, e.point.y + 8],
        ],
        { layers: ["sim-lights"] },
      )[0];
      if (lightHit) {
        onSelectRef.current({ kind: "light", node: lightHit.properties!.node as number });
        return;
      }
      const road = pickRoad(e);
      if (road) {
        onSelectRef.current({
          kind: "road",
          wayId: road.properties!.id as number,
          name: (road.properties!.name as string) || "Unnamed road",
          highway: road.properties!.highway as string,
          lngLat: [e.lngLat.lng, e.lngLat.lat],
        });
        return;
      }
      const district = map.queryRenderedFeatures(e.point, {
        layers: ["district-fill"],
      })[0];
      if (district) {
        onSelectRef.current({ kind: "district", name: district.properties!.name as string });
        return;
      }
      onSelectRef.current(null);
    });

    map.on("mousemove", (e) => {
      map.getCanvas().style.cursor = pickRoad(e) ? "pointer" : "";
    });

    return () => {
      map.remove();
      mapRef.current = null;
      readyRef.current = false;
    };
  }, []);

  // ------------------------------------------------- snapshot-driven state
  const snap = sim.snapshot;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !snap) return;

    // congestion feature-states (heatmap)
    const nextCongested = new Set<number>();
    for (const [way, c] of snap.congestion) {
      nextCongested.add(way);
      map.setFeatureState({ source: "roads", id: way }, { congestion: c });
    }
    for (const way of congestedWaysRef.current) {
      if (!nextCongested.has(way)) {
        map.setFeatureState({ source: "roads", id: way }, { congestion: 0 });
      }
    }
    congestedWaysRef.current = nextCongested;

    // closures
    const nextClosed = new Set(snap.closed_ways);
    for (const way of nextClosed) {
      map.setFeatureState({ source: "roads", id: way }, { closed: true });
    }
    for (const way of closedWaysRef.current) {
      if (!nextClosed.has(way)) {
        map.setFeatureState({ source: "roads", id: way }, { closed: false });
      }
    }
    closedWaysRef.current = nextClosed;

    // traffic lights
    const lightsSrc = map.getSource("sim-lights") as maplibregl.GeoJSONSource | undefined;
    lightsSrc?.setData({
      type: "FeatureCollection",
      features: snap.lights.map((l) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [l.lon, l.lat] },
        properties: { node: l.node, state: l.state },
      })),
    });
  }, [snap]);

  // ------------------------------------------------------- layer toggles
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    const vis = (id: string, on: boolean) => {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
      }
    };
    vis("vehicles", layers.vehicles);
    vis("sim-lights", layers.lights);
    vis("district-fill", layers.districts);
    vis("district-line", layers.districts);
    if (map.getLayer("roads-base")) {
      map.setPaintProperty(
        "roads-base",
        "line-color",
        roadColorExpression(layers.heatmap) as never,
      );
    }
  }, [layers, snap === null]);

  // --------------------------------------------------- selection highlight
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    if (selectedWayRef.current !== null) {
      map.setFeatureState(
        { source: "roads", id: selectedWayRef.current },
        { selected: false },
      );
      selectedWayRef.current = null;
    }
    map.removeFeatureState({ source: "districts" });
    if (selection?.kind === "road") {
      map.setFeatureState(
        { source: "roads", id: selection.wayId },
        { selected: true },
      );
      selectedWayRef.current = selection.wayId;
    } else if (selection?.kind === "district") {
      map.setFeatureState(
        { source: "districts", id: selection.name },
        { selected: true },
      );
    }
  }, [selection]);

  // ------------------------------------------- vehicle interpolation loop
  useEffect(() => {
    let raf = 0;
    let lastDraw = 0;
    const draw = (now: number) => {
      raf = requestAnimationFrame(draw);
      if (now - lastDraw < 33) return; // ~30 fps for the vehicle layer
      lastDraw = now;
      const map = mapRef.current;
      const curr = sim.currRef.current;
      if (!map || !readyRef.current || !curr) return;
      const src = map.getSource("vehicles") as maplibregl.GeoJSONSource | undefined;
      if (!src) return;

      const prev = sim.prevRef.current;
      let vehicles: VehicleTuple[] = curr.snap.vehicles;
      if (prev && prev.at < curr.at) {
        const t = Math.min((performance.now() - curr.at) / (curr.at - prev.at), 1.4);
        const prevById = new Map<number, VehicleTuple>();
        for (const v of prev.snap.vehicles) prevById.set(v[0], v);
        vehicles = curr.snap.vehicles.map((v) => {
          const p = prevById.get(v[0]);
          if (!p) return v;
          return [
            v[0],
            p[1] + (v[1] - p[1]) * t,
            p[2] + (v[2] - p[2]) * t,
            v[3],
            v[4],
            v[5],
          ] as VehicleTuple;
        });
      }

      src.setData({
        type: "FeatureCollection",
        features: vehicles.map((v) => ({
          type: "Feature",
          geometry: { type: "Point", coordinates: [v[1], v[2]] },
          properties: { c: v[4] },
        })),
      });
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [sim.currRef, sim.prevRef]);

  // inline style: maplibre's stylesheet sets `position: relative` on the
  // container, which would defeat the Tailwind `absolute inset-0` classes
  return <div ref={containerRef} style={{ position: "absolute", inset: 0 }} />;
}
