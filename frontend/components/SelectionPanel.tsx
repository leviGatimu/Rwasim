"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { DistrictStats, Selection } from "@/lib/types";
import type { SimState } from "@/lib/useSim";

const CLOSURES = ["temporary", "permanent", "construction", "emergency"] as const;

function Panel({
  title,
  subtitle,
  onClose,
  children,
}: {
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  return (
    <div className="pointer-events-auto flex w-80 flex-col gap-3 rounded-2xl border border-white/10 bg-slate-950/75 p-4 shadow-2xl shadow-black/50 backdrop-blur-xl">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-sm font-semibold text-slate-100">{title}</div>
          {subtitle && (
            <div className="mt-0.5 text-[10px] uppercase tracking-[0.16em] text-sky-400/80">
              {subtitle}
            </div>
          )}
        </div>
        <button
          onClick={onClose}
          className="rounded-md px-1.5 text-slate-500 transition-colors hover:text-slate-200"
          aria-label="Close panel"
        >
          ✕
        </button>
      </div>
      {children}
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between text-xs">
      <span className="text-slate-400">{label}</span>
      <span className="font-mono text-slate-100">{value}</span>
    </div>
  );
}

const buttonClass =
  "rounded-lg border border-white/10 bg-white/[0.05] px-3 py-1.5 text-xs text-slate-200 transition-colors hover:border-sky-400/50 hover:bg-sky-400/10 disabled:opacity-40";

// ------------------------------------------------------------------ road
function RoadPanel({
  sel,
  sim,
  onClose,
}: {
  sel: Extract<Selection, { kind: "road" }>;
  sim: SimState;
  onClose: () => void;
}) {
  const [closure, setClosure] = useState<string>("temporary");
  const [lanes, setLanesState] = useState(2);
  const [speed, setSpeedState] = useState(50);
  const isClosed = sim.snapshot?.closed_ways.includes(sel.wayId) ?? false;

  return (
    <Panel title={sel.name} subtitle={`${sel.highway} · way ${sel.wayId}`} onClose={onClose}>
      <div className="flex flex-col gap-2 rounded-xl border border-white/10 bg-white/[0.03] p-3">
        <div className="text-[10px] font-medium uppercase tracking-[0.14em] text-slate-400">
          Road Control
        </div>
        {isClosed ? (
          <button className={buttonClass} onClick={() => api.openRoad(sel.wayId)}>
            ⛌ Reopen Road
          </button>
        ) : (
          <div className="flex gap-2">
            <select
              value={closure}
              onChange={(e) => setClosure(e.target.value)}
              className="flex-1 rounded-lg border border-white/10 bg-white/[0.05] px-2 py-1.5 text-xs text-slate-200 outline-none"
            >
              {CLOSURES.map((c) => (
                <option key={c} value={c} className="bg-slate-900">
                  {c}
                </option>
              ))}
            </select>
            <button
              className="rounded-lg border border-red-400/40 bg-red-400/10 px-3 py-1.5 text-xs font-semibold text-red-300 transition-colors hover:bg-red-400/20"
              onClick={() => api.closeRoad(sel.wayId, closure)}
            >
              Close
            </button>
          </div>
        )}
      </div>

      <div className="flex flex-col gap-2.5 rounded-xl border border-white/10 bg-white/[0.03] p-3">
        <div className="flex items-center justify-between">
          <span className="text-xs text-slate-400">Lanes / direction</span>
          <div className="flex items-center gap-2">
            <button
              className={buttonClass}
              onClick={() => {
                const v = Math.max(1, lanes - 1);
                setLanesState(v);
                api.setLanes(sel.wayId, v);
              }}
            >
              −
            </button>
            <span className="w-5 text-center font-mono text-sm text-slate-100">{lanes}</span>
            <button
              className={buttonClass}
              onClick={() => {
                const v = Math.min(4, lanes + 1);
                setLanesState(v);
                api.setLanes(sel.wayId, v);
              }}
            >
              +
            </button>
          </div>
        </div>
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">Speed limit</span>
            <span className="font-mono text-slate-100">{speed} km/h</span>
          </div>
          <input
            type="range"
            min={20}
            max={100}
            step={5}
            value={speed}
            onChange={(e) => setSpeedState(Number(e.target.value))}
            onMouseUp={() => api.setRoadSpeed(sel.wayId, speed)}
            onTouchEnd={() => api.setRoadSpeed(sel.wayId, speed)}
            className="accent-sky-400"
          />
        </div>
        <button
          className={buttonClass}
          onClick={() => api.addLight(sel.lngLat[0], sel.lngLat[1]).catch(() => undefined)}
        >
          ＋ Add traffic light at nearest intersection
        </button>
      </div>
    </Panel>
  );
}

// -------------------------------------------------------------- district
function DistrictPanel({
  name,
  onClose,
}: {
  name: string;
  onClose: () => void;
}) {
  const [stats, setStats] = useState<DistrictStats | null>(null);

  useEffect(() => {
    let live = true;
    const load = () =>
      api
        .districtStats(name)
        .then((s) => live && setStats(s))
        .catch(() => undefined);
    load();
    const iv = setInterval(load, 2000);
    return () => {
      live = false;
      clearInterval(iv);
    };
  }, [name]);

  return (
    <Panel title={name} subtitle="District" onClose={onClose}>
      {stats ? (
        <div className="flex flex-col gap-1.5 rounded-xl border border-white/10 bg-white/[0.03] p-3">
          <Row
            label="Population (2022)"
            value={stats.population ? stats.population.toLocaleString() : "n/a"}
          />
          <Row label="Road network" value={`${stats.road_km.toLocaleString()} km`} />
          <Row label="Vehicles now" value={String(stats.vehicle_count)} />
          <Row label="Avg speed" value={`${stats.avg_speed_kph} km/h`} />
          <Row label="Congested segments" value={String(stats.congested_segments)} />
          <Row label="Traffic lights" value={String(stats.traffic_lights)} />
        </div>
      ) : (
        <div className="text-xs text-slate-500">Loading…</div>
      )}
      <div className="text-[10px] leading-relaxed text-slate-500">
        Live figures come straight from the simulation engine. Simulation
        coverage in V1 focuses on Kigali districts.
      </div>
    </Panel>
  );
}

// ----------------------------------------------------------------- light
function LightPanel({
  node,
  sim,
  onClose,
}: {
  node: number;
  sim: SimState;
  onClose: () => void;
}) {
  const light = sim.snapshot?.lights.find((l) => l.node === node);
  const [green, setGreen] = useState(light?.green_s ?? 25);
  const [yellow, setYellow] = useState(light?.yellow_s ?? 3);

  if (!light) return null;

  return (
    <Panel title="Traffic Light" subtitle={`node ${node}`} onClose={onClose}>
      <div className="flex flex-col gap-2.5 rounded-xl border border-white/10 bg-white/[0.03] p-3">
        <Row label="Current state" value={light.state.replace("_", " ")} />
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">Green duration</span>
            <span className="font-mono text-slate-100">{green}s</span>
          </div>
          <input
            type="range"
            min={5}
            max={90}
            value={green}
            onChange={(e) => setGreen(Number(e.target.value))}
            onMouseUp={() => api.configureLight(node, { green_s: green })}
            className="accent-emerald-400"
          />
        </div>
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">Yellow duration</span>
            <span className="font-mono text-slate-100">{yellow}s</span>
          </div>
          <input
            type="range"
            min={1}
            max={8}
            value={yellow}
            onChange={(e) => setYellow(Number(e.target.value))}
            onMouseUp={() => api.configureLight(node, { yellow_s: yellow })}
            className="accent-amber-400"
          />
        </div>
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-400">Timing mode</span>
          <select
            value={light.mode}
            onChange={(e) => api.configureLight(node, { mode: e.target.value })}
            className="rounded-lg border border-white/10 bg-white/[0.05] px-2 py-1 text-xs text-slate-200 outline-none"
          >
            <option value="fixed" className="bg-slate-900">Manual</option>
            <option value="adaptive" className="bg-slate-900">Adaptive</option>
            <option value="ai" className="bg-slate-900">AI</option>
          </select>
        </div>
        <button
          className="rounded-lg border border-red-400/40 bg-red-400/10 px-3 py-1.5 text-xs font-semibold text-red-300 transition-colors hover:bg-red-400/20"
          onClick={() => {
            api.removeLight(node);
            onClose();
          }}
        >
          Remove Light
        </button>
      </div>
    </Panel>
  );
}

export default function SelectionPanel({
  selection,
  sim,
  onClose,
}: {
  selection: Selection;
  sim: SimState;
  onClose: () => void;
}) {
  if (!selection) return null;
  if (selection.kind === "road") {
    return <RoadPanel key={selection.wayId} sel={selection} sim={sim} onClose={onClose} />;
  }
  if (selection.kind === "district") {
    return <DistrictPanel key={selection.name} name={selection.name} onClose={onClose} />;
  }
  return <LightPanel key={selection.node} node={selection.node} sim={sim} onClose={onClose} />;
}
