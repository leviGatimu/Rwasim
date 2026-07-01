"use client";

import type { LayerToggles } from "./MapView";

const VEHICLE_LEGEND: [string, string][] = [
  ["Car", "#38bdf8"],
  ["Moto", "#fbbf24"],
  ["Bus", "#a78bfa"],
  ["Truck", "#94a3b8"],
  ["Emergency", "#f87171"],
  ["Police", "#60a5fa"],
  ["Gov", "#34d399"],
];

interface Props {
  layers: LayerToggles;
  onChange: (layers: LayerToggles) => void;
}

export default function Legend({ layers, onChange }: Props) {
  const toggle = (k: keyof LayerToggles) =>
    onChange({ ...layers, [k]: !layers[k] });

  const Toggle = ({ k, label }: { k: keyof LayerToggles; label: string }) => (
    <button
      onClick={() => toggle(k)}
      className={`rounded-md px-2 py-1 text-[10px] font-medium uppercase tracking-wider transition-colors ${
        layers[k]
          ? "bg-sky-400/20 text-sky-200"
          : "bg-white/[0.04] text-slate-500 hover:text-slate-300"
      }`}
    >
      {label}
    </button>
  );

  return (
    <div className="pointer-events-auto flex flex-col gap-2 rounded-2xl border border-white/10 bg-slate-950/70 p-3 shadow-2xl shadow-black/50 backdrop-blur-xl">
      <div className="flex gap-1.5">
        <Toggle k="vehicles" label="Vehicles" />
        <Toggle k="heatmap" label="Heatmap" />
        <Toggle k="lights" label="Lights" />
        <Toggle k="districts" label="Districts" />
      </div>
      {layers.vehicles && (
        <div className="flex flex-wrap gap-x-3 gap-y-1 px-0.5">
          {VEHICLE_LEGEND.map(([label, color]) => (
            <span key={label} className="flex items-center gap-1 text-[10px] text-slate-400">
              <span className="h-2 w-2 rounded-full" style={{ background: color }} />
              {label}
            </span>
          ))}
        </div>
      )}
      {layers.heatmap && (
        <div className="flex items-center gap-1.5 px-0.5 text-[10px] text-slate-400">
          <span>Free</span>
          <span className="h-1.5 w-24 rounded-full bg-gradient-to-r from-green-500 via-yellow-500 to-red-600" />
          <span>Jammed</span>
        </div>
      )}
    </div>
  );
}
