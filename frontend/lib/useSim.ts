"use client";

import { useEffect, useRef, useState } from "react";
import { WS_URL, api } from "./api";
import type { Snapshot } from "./types";

const HISTORY_LEN = 120; // ~24s of sparkline at 5 Hz

export interface TimedSnapshot {
  snap: Snapshot;
  at: number; // performance.now() when received
}

export interface SimState {
  /** Latest snapshot for React panels (updated per WS message). */
  snapshot: Snapshot | null;
  connected: boolean;
  history: { speed: number[]; vehicles: number[]; congestion: number[] };
  /** Refs for the render loop — updated without re-rendering React. */
  currRef: React.RefObject<TimedSnapshot | null>;
  prevRef: React.RefObject<TimedSnapshot | null>;
}

export function useSim(): SimState {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [connected, setConnected] = useState(false);
  const currRef = useRef<TimedSnapshot | null>(null);
  const prevRef = useRef<TimedSnapshot | null>(null);
  const historyRef = useRef({
    speed: [] as number[],
    vehicles: [] as number[],
    congestion: [] as number[],
  });

  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;
    let retry = 500;

    const push = (arr: number[], v: number) => {
      arr.push(v);
      if (arr.length > HISTORY_LEN) arr.shift();
    };

    const apply = (snap: Snapshot) => {
      prevRef.current = currRef.current;
      currRef.current = { snap, at: performance.now() };
      push(historyRef.current.speed, snap.metrics.avg_speed_kph);
      push(historyRef.current.vehicles, snap.metrics.vehicle_count);
      push(historyRef.current.congestion, snap.metrics.congestion * 100);
      setSnapshot(snap);
    };

    // seed immediately so the UI renders before the first WS frame
    api.state().then(apply).catch(() => undefined);

    const connect = () => {
      if (closed) return;
      ws = new WebSocket(WS_URL);
      ws.onopen = () => {
        retry = 500;
        setConnected(true);
      };
      ws.onmessage = (ev) => apply(JSON.parse(ev.data) as Snapshot);
      ws.onclose = () => {
        setConnected(false);
        if (!closed) {
          setTimeout(connect, retry);
          retry = Math.min(retry * 2, 8000);
        }
      };
      ws.onerror = () => ws?.close();
    };
    connect();

    return () => {
      closed = true;
      ws?.close();
    };
  }, []);

  return { snapshot, connected, history: historyRef.current, currRef, prevRef };
}
