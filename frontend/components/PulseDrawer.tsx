"use client";

import type { SimState } from "@/lib/useSim";
import Drawer from "./Drawer";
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
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] px-3 py-2.5">
      <div className="text-[9px] font-medium uppercase tracking-[0.16em] text-slate-500">
        {label}
      </div>
      <div className="mt-1 flex items-end justify-between gap-2">
        <div>
          <div className="font-mono text-lg font-semibold leading-none text-slate-100">
            {value}
          </div>
          {sub && <div className="mt-1 text-[10px] text-slate-500">{sub}</div>}
        </div>
        {spark && <Sparkline data={spark} color={color} width={64} height={24} />}
      </div>
    </div>
  );
}

export default function PulseDrawer({
  sim,
  onClose,
}: {
  sim: SimState;
  onClose: () => void;
}) {
  const m = sim.snapshot?.metrics;
  const congestion = m ? Math.round(m.congestion * 100) : 0;

  return (
    <Drawer
      title="City Pulse"
      hint="Everything here comes straight from the simulation"
      onClose={onClose}
    >
      {!m ? (
        <p className="px-1 text-xs text-slate-500">
          Waiting for the simulation. Press play in the dock below to bring the
          city to life.
        </p>
      ) : (
        <div className="flex flex-col gap-2">
          <div className="grid grid-cols-2 gap-2">
            <Stat
              label="Vehicles"
              value={String(m.vehicle_count)}
              sub={`${m.waiting_count} at lights`}
              spark={sim.history.vehicles.slice()}
              color="#a78bfa"
            />
            <Stat
              label="Avg speed"
              value={String(m.avg_speed_kph)}
              sub="km/h"
              spark={sim.history.speed.slice()}
              color="#38bdf8"
            />
            <Stat
              label="Congestion"
              value={`${congestion}%`}
              sub={m.closed_roads ? `${m.closed_roads} roads closed` : "no closures"}
              spark={sim.history.congestion.slice()}
              color={congestion > 50 ? "#f87171" : "#4ade80"}
            />
            <Stat
              label="Door to door"
              value={fmtDuration(m.avg_travel_time_s)}
              sub={`×${m.delay_index} vs empty roads`}
            />
            <Stat
              label="Trips finished"
              value={String(m.completed_trips)}
              sub={m.stranded_trips ? `${m.stranded_trips} stranded` : "none stranded"}
            />
            <Stat
              label="Roads in use"
              value={`${Math.round(m.road_utilization * 100)}%`}
              sub="of the network"
            />
          </div>

          {m.most_congested.length > 0 && (
            <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-3">
              <div className="mb-2 text-[9px] font-medium uppercase tracking-[0.16em] text-slate-500">
                Pressure points
              </div>
              <ul className="flex flex-col gap-1.5">
                {m.most_congested.slice(0, 5).map((r) => (
                  <li
                    key={r.edge}
                    className="flex items-center justify-between gap-2 text-[11px]"
                  >
                    <span className="truncate text-slate-300">{r.name}</span>
                    <span className="flex shrink-0 items-center gap-1.5">
                      <span className="inline-block h-1.5 w-10 overflow-hidden rounded-full bg-white/10">
                        <span
                          className="block h-full rounded-full"
                          style={{
                            width: `${Math.round(r.congestion * 100)}%`,
                            background:
                              r.congestion > 0.7
                                ? "#ef4444"
                                : r.congestion > 0.4
                                  ? "#f59e0b"
                                  : "#22c55e",
                          }}
                        />
                      </span>
                      <span className="w-8 text-right font-mono text-slate-500">
                        {Math.round(r.congestion * 100)}%
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </Drawer>
  );
}
