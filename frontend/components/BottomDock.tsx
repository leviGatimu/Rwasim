"use client";

import { api } from "@/lib/api";
import type { SimState } from "@/lib/useSim";
import { PauseIcon, PlayIcon, ResetIcon } from "./icons";

const SPEEDS = [1, 2, 5, 10, 30];

function simClock(s: number): string {
  // the simulated day starts at 06:00
  const total = Math.floor(s) + 6 * 3600;
  const h = Math.floor(total / 3600) % 24;
  const m = Math.floor((total % 3600) / 60);
  const sec = total % 60;
  return [h, m, sec].map((x) => String(x).padStart(2, "0")).join(":");
}

/** The timeline dock — the one place where time is controlled. */
export default function BottomDock({ sim }: { sim: SimState }) {
  const snap = sim.snapshot;
  const running = snap?.running ?? false;

  return (
    <div className="pointer-events-auto flex items-center gap-3 rounded-full border border-white/10 bg-slate-950/75 py-2 pl-2 pr-4 shadow-2xl shadow-black/50 backdrop-blur-xl">
      <button
        onClick={() => (running ? api.pause() : api.run())}
        title={running ? "Pause simulation (Space)" : "Run simulation (Space)"}
        aria-label={running ? "Pause simulation" : "Run simulation"}
        className={`relative flex h-11 w-11 items-center justify-center rounded-full outline-none transition-all focus-visible:ring-2 focus-visible:ring-sky-400/70 ${
          running
            ? "bg-amber-400/15 text-amber-300 hover:bg-amber-400/25"
            : "bg-emerald-400/15 text-emerald-300 shadow-[0_0_22px_-4px] shadow-emerald-500/50 hover:bg-emerald-400/25"
        }`}
      >
        {running && (
          <span className="absolute inset-0 animate-[dock-pulse_2.4s_ease-in-out_infinite] rounded-full border border-amber-300/30 motion-reduce:hidden" />
        )}
        {running ? <PauseIcon width={18} height={18} /> : <PlayIcon width={18} height={18} />}
      </button>

      <span
        className="min-w-[86px] text-center font-mono text-base font-medium tabular-nums text-slate-100"
        title="Simulation time"
      >
        {simClock(snap?.sim_time_s ?? 0)}
      </span>

      <div className="flex overflow-hidden rounded-full border border-white/10">
        {SPEEDS.map((s) => (
          <button
            key={s}
            onClick={() => api.setSpeed(s)}
            title={`Simulate at ${s}× real time`}
            className={`px-2.5 py-1.5 font-mono text-[11px] outline-none transition-colors focus-visible:bg-sky-400/30 ${
              snap?.speed === s
                ? "bg-amber-400/20 text-amber-200"
                : "bg-white/[0.03] text-slate-500 hover:bg-white/[0.08] hover:text-slate-200"
            }`}
          >
            {s}×
          </button>
        ))}
      </div>

      <div className="h-5 w-px bg-white/10" />

      <button
        onClick={() => api.reset()}
        title="Reset the day — clears vehicles, closures and edits"
        aria-label="Reset simulation"
        className="flex h-8 w-8 items-center justify-center rounded-full text-slate-500 outline-none transition-colors hover:bg-white/[0.06] hover:text-slate-200 focus-visible:ring-2 focus-visible:ring-sky-400/60"
      >
        <ResetIcon width={15} height={15} />
      </button>
    </div>
  );
}
