"use client";

import type { ComponentType, SVGProps } from "react";
import {
  BuildIcon,
  LayersIcon,
  PeopleIcon,
  PulseIcon,
  ScenarioIcon,
  ShieldIcon,
  TransitIcon,
} from "./icons";

export type DrawerKind = "pulse" | "people" | "layers" | "scenarios" | null;

interface RailItem {
  key: Exclude<DrawerKind, null>;
  label: string;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
}

const ITEMS: RailItem[] = [
  { key: "pulse", label: "Pulse", icon: PulseIcon },
  { key: "people", label: "People", icon: PeopleIcon },
  { key: "layers", label: "Layers", icon: LayersIcon },
  { key: "scenarios", label: "Scenarios", icon: ScenarioIcon },
];

// V2 modules — visible so the platform's shape is clear, quiet so they don't compete
const UPCOMING: { label: string; icon: ComponentType<SVGProps<SVGSVGElement>> }[] = [
  { label: "Transit", icon: TransitIcon },
  { label: "Services", icon: ShieldIcon },
  { label: "Build", icon: BuildIcon },
];

export default function LeftRail({
  open,
  onToggle,
}: {
  open: DrawerKind;
  onToggle: (kind: Exclude<DrawerKind, null>) => void;
}) {
  return (
    <nav
      aria-label="Modules"
      className="pointer-events-auto flex w-12 flex-col items-center gap-1 rounded-2xl border border-white/10 bg-slate-950/70 py-2 shadow-xl shadow-black/40 backdrop-blur-xl"
    >
      {ITEMS.map(({ key, label, icon: Icon }) => (
        <button
          key={key}
          onClick={() => onToggle(key)}
          title={label}
          aria-pressed={open === key}
          className={`group relative flex h-9 w-9 items-center justify-center rounded-xl outline-none transition-colors focus-visible:ring-2 focus-visible:ring-sky-400/60 ${
            open === key
              ? "bg-sky-400/20 text-sky-200"
              : "text-slate-500 hover:bg-white/[0.06] hover:text-slate-200"
          }`}
        >
          <Icon />
          <Tip>{label}</Tip>
        </button>
      ))}

      <div className="my-1.5 h-px w-6 bg-white/10" />

      {UPCOMING.map(({ label, icon: Icon }) => (
        <button
          key={label}
          disabled
          title={`${label} — arrives in V2`}
          className="group relative flex h-9 w-9 cursor-default items-center justify-center rounded-xl text-slate-700"
        >
          <Icon />
          <Tip>
            {label}
            <span className="ml-1.5 rounded bg-sky-400/15 px-1 py-px font-mono text-[8px] text-sky-300/80">
              V2
            </span>
          </Tip>
        </button>
      ))}
    </nav>
  );
}

function Tip({ children }: { children: React.ReactNode }) {
  return (
    <span className="pointer-events-none absolute left-full ml-2 hidden items-center whitespace-nowrap rounded-md border border-white/10 bg-slate-900/95 px-2 py-1 text-[10px] font-medium text-slate-200 shadow-lg group-hover:flex">
      {children}
    </span>
  );
}
