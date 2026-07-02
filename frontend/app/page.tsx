"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import BottomDock from "@/components/BottomDock";
import Hint from "@/components/Hint";
import LayersDrawer from "@/components/LayersDrawer";
import LeftRail, { type DrawerKind } from "@/components/LeftRail";
import PeopleDrawer from "@/components/PeopleDrawer";
import PulseDrawer from "@/components/PulseDrawer";
import ScenariosDrawer from "@/components/ScenariosDrawer";
import SelectionPanel from "@/components/SelectionPanel";
import TopStatus from "@/components/TopStatus";
import type { LayerToggles } from "@/components/MapView";
import { api } from "@/lib/api";
import { useSim } from "@/lib/useSim";
import type { Selection } from "@/lib/types";

const MapView = dynamic(() => import("@/components/MapView"), { ssr: false });

export default function Home() {
  const sim = useSim();
  const [selection, setSelection] = useState<Selection>(null);
  const [drawer, setDrawer] = useState<DrawerKind>(null);
  const [layers, setLayers] = useState<LayerToggles>({
    vehicles: true,
    heatmap: true,
    lights: true,
    districts: true,
  });

  const toggleDrawer = useCallback(
    (kind: Exclude<DrawerKind, null>) =>
      setDrawer((cur) => (cur === kind ? null : kind)),
    [],
  );

  // Space runs/pauses, Esc dismisses — the two shortcuts an operator needs
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName)) return;
      if (e.code === "Space") {
        e.preventDefault();
        const running = sim.currRef.current?.snap.running;
        (running ? api.pause() : api.run()).catch(() => undefined);
      } else if (e.code === "Escape") {
        setSelection(null);
        setDrawer(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sim.currRef]);

  return (
    <main className="relative h-dvh w-dvw overflow-hidden bg-[#060a14]">
      <MapView sim={sim} layers={layers} selection={selection} onSelect={setSelection} />

      {/* overlay chrome — map stays the hero, everything else floats quietly */}
      <div className="pointer-events-none absolute inset-0 flex flex-col gap-3 p-3">
        <div className="flex justify-center">
          <TopStatus sim={sim} onOpenPulse={() => setDrawer("pulse")} />
        </div>

        <div className="flex min-h-0 flex-1 items-stretch gap-3">
          <div className="flex flex-col justify-start">
            <LeftRail open={drawer} onToggle={toggleDrawer} />
          </div>

          {drawer === "pulse" && <PulseDrawer sim={sim} onClose={() => setDrawer(null)} />}
          {drawer === "people" && <PeopleDrawer sim={sim} onClose={() => setDrawer(null)} />}
          {drawer === "layers" && (
            <LayersDrawer
              layers={layers}
              onChange={setLayers}
              onClose={() => setDrawer(null)}
            />
          )}
          {drawer === "scenarios" && (
            <ScenariosDrawer sim={sim} onClose={() => setDrawer(null)} />
          )}

          <div className="flex-1" />

          <div className="flex flex-col justify-start">
            <SelectionPanel
              selection={selection}
              sim={sim}
              onClose={() => setSelection(null)}
            />
          </div>
        </div>

        <div className="flex items-end justify-center gap-3">
          <BottomDock sim={sim} />
        </div>
        <div className="absolute bottom-3 left-3">
          <Hint />
        </div>
      </div>
    </main>
  );
}
