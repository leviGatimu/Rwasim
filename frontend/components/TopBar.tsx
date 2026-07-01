"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Scenario } from "@/lib/types";
import type { SimState } from "@/lib/useSim";

const SPEEDS = [1, 2, 5, 10, 30];

function simClock(s: number): string {
  // simulation starts at 06:00 — rush-hour scenarios feel natural
  const total = Math.floor(s) + 6 * 3600;
  const h = Math.floor(total / 3600) % 24;
  const m = Math.floor((total % 3600) / 60);
  const sec = total % 60;
  return [h, m, sec].map((x) => String(x).padStart(2, "0")).join(":");
}

export default function TopBar({ sim }: { sim: SimState }) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const snap = sim.snapshot;

  useEffect(() => {
    api.scenarios().then(setScenarios).catch(() => undefined);
  }, []);

  const running = snap?.running ?? false;
  const active = scenarios.find((s) => s.key === snap?.scenario);

  return (
    <div className="pointer-events-auto flex items-center gap-3 rounded-2xl border border-white/10 bg-slate-950/70 px-4 py-2.5 shadow-2xl shadow-black/50 backdrop-blur-xl">
      <div className="flex items-baseline gap-2 pr-2">
        <span className="text-sm font-bold tracking-[0.25em] text-slate-100">
          RWASIM
        </span>
        <span className="text-[10px] font-medium uppercase tracking-[0.2em] text-sky-400/80">
          Kigali Command
        </span>
      </div>

      <div className="h-6 w-px bg-white/10" />

      <select
        value={snap?.scenario ?? "normal"}
        onChange={(e) => api.setScenario(e.target.value)}
        title={active?.description}
        className="rounded-lg border border-white/10 bg-white/[0.05] px-2.5 py-1.5 text-xs text-slate-200 outline-none transition-colors hover:border-white/25 focus:border-sky-400/60"
      >
        {scenarios.map((s) => (
          <option key={s.key} value={s.key} className="bg-slate-900">
            {s.name}
          </option>
        ))}
      </select>

      <div className="h-6 w-px bg-white/10" />

      <span
        className="min-w-[92px] text-center font-mono text-lg font-medium tabular-nums text-slate-100"
        title="Simulation time"
      >
        {simClock(snap?.sim_time_s ?? 0)}
      </span>

      <button
        onClick={() => (running ? api.pause() : api.run())}
        className={`rounded-lg px-4 py-1.5 text-xs font-bold uppercase tracking-widest transition-all ${
          running
            ? "border border-amber-400/40 bg-amber-400/10 text-amber-300 hover:bg-amber-400/20"
            : "border border-emerald-400/40 bg-emerald-400/15 text-emerald-300 shadow-[0_0_18px_-4px] shadow-emerald-500/50 hover:bg-emerald-400/25"
        }`}
      >
        {running ? "Pause" : "Run Simulation"}
      </button>

      <div className="flex overflow-hidden rounded-lg border border-white/10">
        {SPEEDS.map((s) => (
          <button
            key={s}
            onClick={() => api.setSpeed(s)}
            className={`px-2.5 py-1.5 font-mono text-[11px] transition-colors ${
              snap?.speed === s
                ? "bg-sky-400/25 text-sky-200"
                : "bg-white/[0.03] text-slate-400 hover:bg-white/[0.08] hover:text-slate-200"
            }`}
          >
            {s}×
          </button>
        ))}
      </div>

      <button
        onClick={() => api.reset()}
        title="Reset simulation"
        className="rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 text-xs text-slate-400 transition-colors hover:border-red-400/40 hover:text-red-300"
      >
        Reset
      </button>

      <div className="h-6 w-px bg-white/10" />

      <span className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-slate-500">
        <span
          className={`h-2 w-2 rounded-full ${
            sim.connected ? "bg-emerald-400 shadow-[0_0_8px] shadow-emerald-400/70" : "bg-red-500"
          }`}
        />
        {sim.connected ? "Live" : "Offline"}
      </span>
    </div>
  );
}
