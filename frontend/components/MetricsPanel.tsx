"use client";

import type { SimState } from "@/lib/useSim";
import Sparkline from "./Sparkline";

function fmtDuration(s: number): string {
  if (s <= 0) return "—";
  const m = Math.floor(s / 60);
  return m > 0 ? `${m}m ${Math.round(s % 60)}s` : `${Math.round(s)}s`;
}

function Stat({
  label,
  value,
  sub,
  spark,
  color = "#38bdf8",
}: {
  label: string;
  value: string;
  sub?: string;
  spark?: number[];
  color?: string;
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2.5 backdrop-blur-md transition-colors hover:border-white/20">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10px] font-medium uppercase tracking-[0.14em] text-slate-400">
          {label}
        </span>
      </div>
      <div className="mt-1 flex items-end justify-between gap-2">
        <div>
          <div className="font-mono text-xl font-semibold leading-none text-slate-100">
            {value}
          </div>
          {sub && <div className="mt-1 text-[10px] text-slate-500">{sub}</div>}
        </div>
        {spark && <Sparkline data={spark} color={color} width={72} height={26} />}
      </div>
    </div>
  );
}

export default function MetricsPanel({ sim }: { sim: SimState }) {
  const m = sim.snapshot?.metrics;
  if (!m) return null;
  const congestionPct = Math.round(m.congestion * 100);

  return (
    <div className="pointer-events-auto flex w-72 flex-col gap-2 rounded-2xl border border-white/10 bg-slate-950/70 p-3 shadow-2xl shadow-black/50 backdrop-blur-xl">
      <div className="flex items-center justify-between px-1">
        <span className="text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-300">
          Live Analytics
        </span>
        <span className="font-mono text-[10px] text-slate-500">
          {sim.snapshot?.tps ?? 0} tps
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <Stat
          label="Vehicles"
          value={String(m.vehicle_count)}
          sub={`${m.waiting_count} waiting`}
          spark={sim.history.vehicles.slice()}
          color="#a78bfa"
        />
        <Stat
          label="Avg Speed"
          value={`${m.avg_speed_kph}`}
          sub="km/h"
          spark={sim.history.speed.slice()}
          color="#38bdf8"
        />
        <Stat
          label="Congestion"
          value={`${congestionPct}%`}
          sub={`${m.closed_roads} roads closed`}
          spark={sim.history.congestion.slice()}
          color={congestionPct > 50 ? "#f87171" : "#4ade80"}
        />
        <Stat
          label="Travel Time"
          value={fmtDuration(m.avg_travel_time_s)}
          sub={`delay ×${m.delay_index}`}
        />
        <Stat
          label="Trips Done"
          value={String(m.completed_trips)}
          sub={m.stranded_trips ? `${m.stranded_trips} stranded` : "0 stranded"}
        />
        <Stat
          label="Utilization"
          value={`${Math.round(m.road_utilization * 100)}%`}
          sub="of road network"
        />
      </div>

      {m.most_congested.length > 0 && (
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-2.5">
          <div className="mb-1.5 text-[10px] font-medium uppercase tracking-[0.14em] text-slate-400">
            Most Congested
          </div>
          <ul className="flex flex-col gap-1">
            {m.most_congested.slice(0, 5).map((r) => (
              <li
                key={r.edge}
                className="flex items-center justify-between gap-2 text-[11px]"
              >
                <span className="truncate text-slate-300">{r.name}</span>
                <span className="flex items-center gap-1.5">
                  <span
                    className="inline-block h-1.5 w-10 overflow-hidden rounded-full bg-white/10"
                    aria-hidden
                  >
                    <span
                      className="block h-full rounded-full"
                      style={{
                        width: `${Math.round(r.congestion * 100)}%`,
                        background:
                          r.congestion > 0.7 ? "#ef4444" : r.congestion > 0.4 ? "#f59e0b" : "#22c55e",
                      }}
                    />
                  </span>
                  <span className="w-8 text-right font-mono text-slate-400">
                    {Math.round(r.congestion * 100)}%
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
