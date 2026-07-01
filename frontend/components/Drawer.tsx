"use client";

import { CloseIcon } from "./icons";

/** Shared drawer shell — one open at a time, anchored beside the rail. */
export default function Drawer({
  title,
  hint,
  onClose,
  children,
}: {
  title: string;
  hint?: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  return (
    <section
      aria-label={title}
      className="pointer-events-auto flex h-full w-[300px] animate-[drawer-in_180ms_ease-out] flex-col overflow-hidden rounded-2xl border border-white/10 bg-slate-950/75 shadow-2xl shadow-black/50 backdrop-blur-xl motion-reduce:animate-none"
    >
      <div className="flex items-center justify-between border-b border-white/[0.07] px-4 py-3">
        <div>
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-200">
            {title}
          </h2>
          {hint && <p className="mt-0.5 text-[10px] text-slate-500">{hint}</p>}
        </div>
        <button
          onClick={onClose}
          aria-label={`Close ${title}`}
          title="Close (Esc)"
          className="flex h-7 w-7 items-center justify-center rounded-lg text-slate-500 outline-none transition-colors hover:bg-white/[0.06] hover:text-slate-200 focus-visible:ring-2 focus-visible:ring-sky-400/60"
        >
          <CloseIcon width={13} height={13} />
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-3">{children}</div>
    </section>
  );
}
