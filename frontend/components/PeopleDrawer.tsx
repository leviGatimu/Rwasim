"use client";

import { useCallback, useEffect, useState } from "react";
import { API_BASE } from "@/lib/api";
import type { SimState } from "@/lib/useSim";
import Drawer from "./Drawer";

interface PeopleSummary {
  total: number;
  at_home: number;
  commuting: number;
  at_work: number;
  out_in_the_city: number;
  in_transit_by_mode: { car: number; moto: number; bus: number; walk: number };
  avg_commute_s: number;
  trips_started: number;
  trips_completed: number;
}

interface CitizenProfile {
  id: number;
  age: number;
  occupation: string;
  income: string;
  mode: string;
  home_district: string;
  work_district: string | null;
  workplace: string | null;
  leaves_home: string | null;
  returns_home: string | null;
  evening_stop: string | null;
  weekly_shopping: string;
  nearest_hospital: string | null;
  school: string | null;
  status: string;
}

const MODE_COLORS: Record<string, string> = {
  car: "#38bdf8",
  moto: "#fbbf24",
  bus: "#a78bfa",
  walk: "#4ade80",
};

export default function PeopleDrawer({
  sim,
  onClose,
}: {
  sim: SimState;
  onClose: () => void;
}) {
  const people = (sim.snapshot as unknown as { people?: PeopleSummary })?.people;
  const [citizen, setCitizen] = useState<CitizenProfile | null>(null);

  const meetSomeone = useCallback(() => {
    fetch(`${API_BASE}/api/population/sample`)
      .then((r) => (r.ok ? r.json() : null))
      .then(setCitizen)
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    meetSomeone();
  }, [meetSomeone]);

  if (!people) {
    return (
      <Drawer title="People" hint="Synthetic citizens power the traffic" onClose={onClose}>
        <p className="px-1 text-xs text-slate-500">
          The population is still being generated — give it a few seconds.
        </p>
      </Drawer>
    );
  }

  const transit = people.in_transit_by_mode;
  const transitTotal = transit.car + transit.moto + transit.bus + transit.walk;
  const commuteMin = Math.round(people.avg_commute_s / 60);

  return (
    <Drawer
      title="People"
      hint={`${people.total.toLocaleString()} synthetic citizens — no real person is represented`}
      onClose={onClose}
    >
      <div className="flex flex-col gap-2">
        <div className="grid grid-cols-2 gap-2">
          <Big label="At home" value={people.at_home} />
          <Big label="At work" value={people.at_work} />
          <Big label="On the move" value={people.commuting} />
          <Big label="Out in the city" value={people.out_in_the_city} />
        </div>

        <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-3">
          <div className="mb-2 flex items-baseline justify-between">
            <span className="text-[9px] font-medium uppercase tracking-[0.16em] text-slate-500">
              How they travel right now
            </span>
            <span className="font-mono text-[10px] text-slate-500">
              {transitTotal.toLocaleString()} in transit
            </span>
          </div>
          {transitTotal === 0 ? (
            <p className="text-[10px] text-slate-500">Nobody is traveling at the moment.</p>
          ) : (
            <>
              <div className="flex h-2 overflow-hidden rounded-full bg-white/5">
                {(["car", "moto", "bus", "walk"] as const).map((m) =>
                  transit[m] > 0 ? (
                    <span
                      key={m}
                      style={{
                        width: `${(transit[m] / transitTotal) * 100}%`,
                        background: MODE_COLORS[m],
                      }}
                    />
                  ) : null,
                )}
              </div>
              <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1">
                {(["car", "moto", "bus", "walk"] as const).map((m) => (
                  <span key={m} className="flex items-center gap-1 text-[10px] text-slate-400">
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ background: MODE_COLORS[m] }}
                    />
                    {m} {transit[m].toLocaleString()}
                  </span>
                ))}
              </div>
            </>
          )}
        </div>

        <div className="grid grid-cols-2 gap-2">
          <Big label="Avg commute" value={commuteMin} suffix=" min" />
          <Big label="Trips today" value={people.trips_completed} />
        </div>

        {/* meet a citizen */}
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-[9px] font-medium uppercase tracking-[0.16em] text-slate-500">
              Meet a citizen
            </span>
            <button
              onClick={meetSomeone}
              className="rounded-full bg-white/[0.06] px-2 py-0.5 text-[10px] text-slate-300 outline-none transition-colors hover:bg-white/[0.12] focus-visible:ring-2 focus-visible:ring-sky-400/60"
            >
              Someone else
            </button>
          </div>
          {citizen ? (
            <div className="flex flex-col gap-1">
              <div className="flex items-baseline justify-between">
                <span className="font-mono text-sm font-semibold text-sky-200">
                  Citizen #{citizen.id}
                </span>
                <span className="text-[10px] text-slate-400">{citizen.status}</span>
              </div>
              <Fact label="Age" value={String(citizen.age)} />
              <Fact label="Occupation" value={citizen.occupation} />
              {citizen.workplace && <Fact label="Works at" value={citizen.workplace} />}
              <Fact
                label="Lives / works"
                value={`${citizen.home_district}${citizen.work_district ? ` → ${citizen.work_district}` : ""}`}
              />
              {citizen.leaves_home && (
                <Fact
                  label="Day"
                  value={`leaves ${citizen.leaves_home}, back ${citizen.returns_home}`}
                />
              )}
              <Fact label="Gets around by" value={citizen.mode} />
              {citizen.evening_stop && (
                <Fact label="Evening stop" value={citizen.evening_stop} />
              )}
              {citizen.nearest_hospital && (
                <Fact label="Health care" value={citizen.nearest_hospital} />
              )}
              <Fact label="Weekly shopping" value={citizen.weekly_shopping} />
            </div>
          ) : (
            <p className="text-[10px] text-slate-500">Loading…</p>
          )}
        </div>
      </div>
    </Drawer>
  );
}

function Big({ label, value, suffix = "" }: { label: string; value: number; suffix?: string }) {
  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] px-3 py-2.5">
      <div className="text-[9px] font-medium uppercase tracking-[0.16em] text-slate-500">
        {label}
      </div>
      <div className="mt-1 font-mono text-lg font-semibold leading-none text-slate-100">
        {value.toLocaleString()}
        {suffix && <span className="text-[10px] font-normal text-slate-500">{suffix}</span>}
      </div>
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-2 text-[11px]">
      <span className="shrink-0 text-slate-500">{label}</span>
      <span className="truncate text-right text-slate-200">{value}</span>
    </div>
  );
}
