"use client";

import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";

export const GLOSSARY = {
  ROR: "Reporting odds ratio: how much more often this event is reported with the drug than with all other drugs",
  PRR: "Proportional reporting ratio: the event's share of the drug's reports vs its share of all other reports",
  IC025: "Lower bound of the information component (Bayesian disproportionality); above 0 suggests a signal",
  SDR: "Signal of disproportionate reporting: the statistical rule was met",
  FAERS: "FDA Adverse Event Reporting System",
  GVP: "EU Good Pharmacovigilance Practice",
} as const;

// Short plain-English versions for the always-visible glossary line.
const SHORT: Record<keyof typeof GLOSSARY, string> = {
  ROR: "how much more often the event is reported with this drug than with others",
  PRR: "a similar ratio based on shares of reports",
  IC025: "a cautious Bayesian version; above 0 suggests a signal",
  SDR: "the statistical alert rule was met",
  FAERS: "the FDA's database of spontaneous side-effect reports",
  GVP: "the EU's pharmacovigilance rulebook",
};

// Tappable / focusable abbreviation. Hover, keyboard focus and tap all show the definition, which is
// rendered position: fixed so it is never clipped by scrolling panels or tables.
export function Abbr({ k, children }: { k: keyof typeof GLOSSARY; children?: ReactNode }) {
  const id = useId();
  const btn = useRef<HTMLButtonElement>(null);
  const [pinned, setPinned] = useState(false);
  const [hover, setHover] = useState(false);
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  const open = pinned || hover;

  const place = useCallback(() => {
    const r = btn.current?.getBoundingClientRect();
    if (!r) return;
    const width = Math.min(288, window.innerWidth - 16);
    const left = Math.max(8, Math.min(r.left, window.innerWidth - width - 8));
    setPos({ left, top: r.bottom + 6 });
  }, []);

  useEffect(() => {
    if (!open) return;
    place();
    const close = () => { setPinned(false); setHover(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    const onDown = (e: PointerEvent) => { if (!btn.current?.contains(e.target as Node)) close(); };
    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onDown);
    return () => {
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("resize", close);
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onDown);
    };
  }, [open, place]);

  return (
    <>
      <button
        ref={btn}
        type="button"
        aria-describedby={id}
        aria-expanded={open}
        onClick={(e) => { e.preventDefault(); e.stopPropagation(); setPinned((p) => !p); }}
        onMouseEnter={() => setHover(true)}
        onMouseLeave={() => setHover(false)}
        onFocus={() => setHover(true)}
        onBlur={() => { setHover(false); setPinned(false); }}
        className="inline cursor-help p-0 align-baseline underline decoration-dotted decoration-1 underline-offset-2"
      >
        <abbr className="no-underline">{children ?? k}</abbr>
      </button>
      <span
        id={id}
        role="tooltip"
        hidden={!open}
        style={pos ? { left: pos.left, top: pos.top } : undefined}
        className="fixed z-50 block w-72 max-w-[calc(100vw-16px)] rounded-lg border border-line bg-card px-3 py-2 text-left text-xs font-normal normal-case leading-snug tracking-normal text-ink shadow-lg"
      >
        <strong className="font-semibold">{k}</strong>: {GLOSSARY[k]}
      </span>
    </>
  );
}

// Compact always-visible glossary for pages that use the abbreviations heavily.
export function GlossaryLine({ keys = ["ROR", "PRR", "IC025", "SDR", "FAERS"] }: { keys?: (keyof typeof GLOSSARY)[] }) {
  return (
    <p className="text-xs leading-relaxed text-muted">
      <span className="font-medium text-ink">Glossary: </span>
      {keys.map((k, i) => (
        <span key={k}>
          <strong className="font-semibold text-ink">{k}</strong> = {SHORT[k]}{i < keys.length - 1 ? " · " : "."}
        </span>
      ))}
    </p>
  );
}
