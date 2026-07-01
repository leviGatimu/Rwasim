"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Scenario } from "@/lib/types";
import type { SimState } from "@/lib/useSim";
import Drawer from "./Drawer";

export default function ScenariosDrawer({
  sim,
  onClose,
}: {
  sim: SimState;
  onClose: () => void;
}) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const active = sim.snapshot?.scenario;

  useEffect(() => {
    api.scenarios().then(setScenarios).catch(() => undefined);
  }, []);

  return (
    <Drawer
      title="Scenarios"
      hint="Pick the conditions — the city adapts on its own"
      onClose={onClose}
    >
      <div className="flex flex-col gap-1.5">
        {scenarios.map((s) => {
          const isActive = s.key === active;
          return (
            <button
              key={s.key}
              onClick={() => api.setScenario(s.key)}
              aria-pressed={isActive}
              className={`rounded-xl border px-3 py-2.5 text-left outline-none transition-colors focus-visible:ring-2 focus-visible:ring-sky-400/60 ${
                isActive
                  ? "border-sky-400/50 bg-sky-400/10"
                  : "border-white/[0.07] bg-white/[0.03] hover:border-white/15"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span
                  className={`text-xs font-semibold ${isActive ? "text-sky-200" : "text-slate-200"}`}
                >
                  {s.name}
                </span>
                {isActive && (
                  <span className="rounded-full bg-sky-400/20 px-1.5 py-px text-[8px] font-bold uppercase tracking-wider text-sky-300">
                    active
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-[10px] leading-relaxed text-slate-500">
                {s.description}
              </p>
              <div className="mt-1.5 flex gap-1.5">
                {s.spawn_multiplier !== 1 && (
                  <Chip>
                    {s.spawn_multiplier > 1 ? "▲" : "▼"} demand ×{s.spawn_multiplier}
                  </Chip>
                )}
                {s.weather_factor < 1 && <Chip>slower roads</Chip>}
              </div>
            </button>
          );
        })}
      </div>
    </Drawer>
  );
}

function Chip({ children }: { children: React.ReactNode }) {
  return (
    <span className="rounded-full border border-white/10 bg-white/[0.04] px-1.5 py-px font-mono text-[9px] text-slate-400">
      {children}
    </span>
  );
}
