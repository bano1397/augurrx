import { Fragment, type ReactNode } from "react";
import { plainEnums } from "./format";

// Renders the small markdown subset the models emit (paragraphs, "- " bullets, **bold**)
// as React elements. No HTML injection: everything else is plain text.

function inline(text: string, key: string): ReactNode[] {
  const parts = plainEnums(text).split(/(\*\*[^*]+\*\*)/g);
  return parts.map((p, i) =>
    p.startsWith("**") && p.endsWith("**") && p.length > 4
      ? <strong key={`${key}-${i}`} className="font-semibold text-ink">{p.slice(2, -2)}</strong>
      : <Fragment key={`${key}-${i}`}>{p}</Fragment>,
  );
}

export function RichText({ text, className = "" }: { text: string | null | undefined; className?: string }) {
  if (!text) return null;
  const blocks: ReactNode[] = [];
  let bullets: string[] = [];
  let para: string[] = [];
  const flushPara = () => {
    if (para.length) blocks.push(<p key={`p${blocks.length}`}>{inline(para.join(" "), `p${blocks.length}`)}</p>);
    para = [];
  };
  const flushList = () => {
    if (bullets.length) {
      const k = `l${blocks.length}`;
      blocks.push(
        <ul key={k} className="list-disc space-y-1 pl-5">
          {bullets.map((b, i) => <li key={i}>{inline(b, `${k}-${i}`)}</li>)}
        </ul>,
      );
    }
    bullets = [];
  };
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    const m = line.match(/^[-*•]\s+(.*)$/);
    if (m) {
      flushPara();
      bullets.push(m[1]);
    } else if (!line) {
      flushPara();
      flushList();
    } else {
      flushList();
      para.push(line);
    }
  }
  flushPara();
  flushList();
  return <div className={`space-y-2 ${className}`}>{blocks}</div>;
}
