"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import Legend from "@/components/Legend";
import MetricsPanel from "@/components/MetricsPanel";
import SelectionPanel from "@/components/SelectionPanel";
import TopBar from "@/components/TopBar";
import type { LayerToggles } from "@/components/MapView";
import { useSim } from "@/lib/useSim";
import type { Selection } from "@/lib/types";

const MapView = dynamic(() => import("@/components/MapView"), { ssr: false });

export default function Home() {
  const sim = useSim();
  const [selection, setSelection] = useState<Selection>(null);
  const [layers, setLayers] = useState<LayerToggles>({
    vehicles: true,
    heatmap: true,
    lights: true,
    districts: true,
  });

  return (
    <main className="relative h-dvh w-dvw overflow-hidden bg-[#060a14]">
      <MapView sim={sim} layers={layers} selection={selection} onSelect={setSelection} />

      {/* overlay chrome */}
      <div className="pointer-events-none absolute inset-0 flex flex-col p-3">
        <div className="flex justify-center">
          <TopBar sim={sim} />
        </div>
        <div className="mt-3 flex flex-1 items-start justify-between overflow-hidden">
          <MetricsPanel sim={sim} />
          <SelectionPanel
            selection={selection}
            sim={sim}
            onClose={() => setSelection(null)}
          />
        </div>
        <div className="flex justify-start">
          <Legend layers={layers} onChange={setLayers} />
        </div>
      </div>
    </main>
  );
}
