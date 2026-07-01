"use client";

import type { SimState } from "@/lib/useSim";

/** Slim glanceable strip: who you are, three vital signs, connection. */
export default function TopStatus({
  sim,
  onOpenPulse,
}: {
  sim: SimState;
  onOpenPulse: () => void;
}) {
  const m = sim.snapshot?.metrics;
  const congestion = m ? Math.round(m.congestion * 100) : 0;

  return (
    <header className="pointer-events-auto flex h-11 items-center gap-4 rounded-full border border-white/10 bg-slate-950/70 pl-4 pr-3 shadow-xl shadow-black/40 backdrop-blur-xl">
      <div className="flex items-baseline gap-2">
        <span className="text-[13px] font-bold tracking-[0.28em] text-slate-100">
          RWASIM
        </span>
        <span className="text-[9px] font-medium uppercase tracking-[0.22em] text-sky-400/70">
          Kigali
        </span>
      </div>

      <div className="h-4 w-px bg-white/10" />

      <button
        onClick={onOpenPulse}
        title="Open live analytics"
        className="group flex items-center gap-4 rounded-full px-1 py-1 outline-none transition-colors hover:bg-white/[0.04] focus-visible:ring-2 focus-visible:ring-sky-400/60"
      >
        <Vital label="vehicles" value={m ? String(m.vehicle_count) : "—"} />
        <Vital label="km/h avg" value={m ? String(m.avg_speed_kph) : "—"} />
        <Vital
          label="congestion"
          value={m ? `${congestion}%` : "—"}
          tone={congestion > 50 ? "alert" : congestion > 25 ? "warn" : "ok"}
        />
        {m !== undefined && m.closed_roads > 0 && (
          <Vital label="closed" value={String(m.closed_roads)} tone="alert" />
        )}
      </button>

      <div className="h-4 w-px bg-white/10" />

      <span
        className="flex items-center gap-1.5 text-[9px] font-medium uppercase tracking-[0.18em] text-slate-500"
        title={sim.connected ? "Receiving live simulation data" : "Reconnecting to simulation"}
      >
        <span
          className={`h-1.5 w-1.5 rounded-full ${
            sim.connected
              ? "bg-emerald-400 shadow-[0_0_6px] shadow-emerald-400/80"
              : "bg-red-500 animate-pulse"
          }`}
        />
        {sim.connected ? "live" : "offline"}
      </span>
    </header>
  );
}

function Vital({
  label,
  value,
  tone = "ok",
}: {
  label: string;
  value: string;
  tone?: "ok" | "warn" | "alert";
}) {
  const color =
    tone === "alert" ? "text-red-300" : tone === "warn" ? "text-amber-300" : "text-slate-100";
  return (
    <span className="flex items-baseline gap-1.5">
      <span className={`font-mono text-sm font-semibold tabular-nums ${color}`}>{value}</span>
      <span className="text-[9px] uppercase tracking-[0.14em] text-slate-500">{label}</span>
    </span>
  );
}
