"use client";

import Drawer from "./Drawer";
import type { LayerToggles } from "./MapView";

const VEHICLE_LEGEND: [string, string][] = [
  ["Car", "#38bdf8"],
  ["Moto", "#fbbf24"],
  ["Bus", "#a78bfa"],
  ["Truck", "#94a3b8"],
  ["Emergency", "#f87171"],
  ["Police", "#60a5fa"],
  ["Government", "#34d399"],
];

const LAYER_META: { key: keyof LayerToggles; name: string; blurb: string }[] = [
  { key: "vehicles", name: "Vehicles", blurb: "Every moving agent, colored by type" },
  { key: "heatmap", name: "Congestion heat", blurb: "Roads shade green → red as they fill" },
  { key: "lights", name: "Traffic lights", blurb: "Signal positions and their current state" },
  { key: "districts", name: "Districts", blurb: "Boundaries — click one for its stats" },
];

export default function LayersDrawer({
  layers,
  onChange,
  onClose,
}: {
  layers: LayerToggles;
  onChange: (layers: LayerToggles) => void;
  onClose: () => void;
}) {
  return (
    <Drawer title="Map layers" hint="Show only what you need right now" onClose={onClose}>
      <div className="flex flex-col gap-1.5">
        {LAYER_META.map(({ key, name, blurb }) => (
          <button
            key={key}
            role="switch"
            aria-checked={layers[key]}
            onClick={() => onChange({ ...layers, [key]: !layers[key] })}
            className="flex items-center justify-between gap-3 rounded-xl border border-white/[0.07] bg-white/[0.03] px-3 py-2.5 text-left outline-none transition-colors hover:border-white/15 focus-visible:ring-2 focus-visible:ring-sky-400/60"
          >
            <span>
              <span className="block text-xs font-medium text-slate-200">{name}</span>
              <span className="block text-[10px] text-slate-500">{blurb}</span>
            </span>
            <span
              className={`relative h-[18px] w-8 shrink-0 rounded-full transition-colors ${
                layers[key] ? "bg-sky-400/60" : "bg-white/10"
              }`}
            >
              <span
                className={`absolute top-[2px] h-[14px] w-[14px] rounded-full bg-slate-100 transition-all ${
                  layers[key] ? "left-[16px]" : "left-[2px]"
                }`}
              />
            </span>
          </button>
        ))}

        {layers.vehicles && (
          <div className="mt-1 rounded-xl border border-white/[0.07] bg-white/[0.03] p-3">
            <div className="mb-2 text-[9px] font-medium uppercase tracking-[0.16em] text-slate-500">
              Vehicle colors
            </div>
            <div className="grid grid-cols-2 gap-x-3 gap-y-1.5">
              {VEHICLE_LEGEND.map(([label, color]) => (
                <span key={label} className="flex items-center gap-1.5 text-[10px] text-slate-400">
                  <span className="h-2 w-2 rounded-full" style={{ background: color }} />
                  {label}
                </span>
              ))}
            </div>
          </div>
        )}

        {layers.heatmap && (
          <div className="flex items-center gap-2 rounded-xl border border-white/[0.07] bg-white/[0.03] px-3 py-2.5 text-[10px] text-slate-400">
            <span>Free</span>
            <span className="h-1.5 flex-1 rounded-full bg-gradient-to-r from-green-500 via-yellow-500 to-red-600" />
            <span>Jammed</span>
          </div>
        )}
      </div>
    </Drawer>
  );
}
