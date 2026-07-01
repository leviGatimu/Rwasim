"use client";

import { useEffect, useState } from "react";

const KEY = "rwasim.hint.dismissed";

/** One-time orientation hint for first-time operators. */
export default function Hint() {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (!localStorage.getItem(KEY)) setVisible(true);
  }, []);

  if (!visible) return null;

  return (
    <div className="pointer-events-auto flex items-center gap-3 rounded-full border border-white/10 bg-slate-950/80 py-2 pl-4 pr-2 text-[11px] text-slate-300 shadow-xl shadow-black/40 backdrop-blur-xl">
      <span>
        Press <Key>Space</Key> to run the city · click any road to control it
      </span>
      <button
        onClick={() => {
          localStorage.setItem(KEY, "1");
          setVisible(false);
        }}
        className="rounded-full bg-white/[0.06] px-2.5 py-1 text-[10px] font-medium text-slate-300 outline-none transition-colors hover:bg-white/[0.12] focus-visible:ring-2 focus-visible:ring-sky-400/60"
      >
        Got it
      </button>
    </div>
  );
}

function Key({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="rounded border border-white/15 bg-white/[0.06] px-1.5 py-px font-mono text-[10px] text-slate-200">
      {children}
    </kbd>
  );
}
