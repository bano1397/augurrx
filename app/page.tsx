"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { Sample } from "./components/types";
import { VerdictChip } from "./components/VerdictChip";
import { Abbr } from "./components/Abbr";
import { capitalize, humanDate } from "./components/format";

// Neutral titles: the card must not hint at what regulators later decided.
const SAMPLE_TITLES: Record<string, string> = {
  naion: "Semaglutide & sudden vision loss (NAION)",
  thyroid: "Semaglutide & thyroid cancer",
  suicidality: "Semaglutide & suicidal thoughts",
};
const STATUS_TEXT: Record<string, string> = {
  SCREEN: "screening", INVESTIGATE: "investigating", AWAIT_HUMAN: "awaiting decision", DONE: "decided", FAILED: "stopped",
};

type SampleWithRun = Sample & { saved_run_id?: string | null };
type RunRow = { id: string; status: string; label: string | null; drugs: string[]; as_of: string; verdicts: (string | null)[] };

export default function Home() {
  const router = useRouter();
  const [samples, setSamples] = useState<SampleWithRun[]>([]);
  const [recent, setRecent] = useState<RunRow[]>([]);
  const [drug, setDrug] = useState("semaglutide");
  const [asOf, setAsOf] = useState("2024-09-30");
  const [event, setEvent] = useState("");
  const [blinded, setBlinded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [opening, setOpening] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/samples").then((r) => r.json()).then(setSamples).catch(() => setErr("Could not reach the AugurRx API."));
    fetch("/api/runs?limit=8").then((r) => r.json()).then((d) => { if (Array.isArray(d)) setRecent(d); }).catch(() => {});
  }, []);

  async function start(body: object) {
    setBusy(true);
    setErr(null);
    try {
      const r = await fetch("/api/runs", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      const d = await r.json();
      if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Invalid input — check the drug name and date.");
      router.push(`/runs/${d.id}`);
    } catch (e) {
      setErr((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="space-y-12">
      <section className="grid gap-8 md:grid-cols-[1.3fr_1fr] md:items-end">
        <div>
          <p className="mb-3 text-sm font-medium uppercase tracking-wider text-signal">Pharmacovigilance agent</p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight md:text-5xl">
            Real drug-safety signal, or <span className="text-signal">false alarm</span>?
          </h1>
          <p className="mt-3 max-w-xl text-lg font-medium">
            AI that checks whether a reported drug side effect is a real new risk, using only the data available at the time.
          </p>
          <p className="mt-3 max-w-xl text-base text-muted">
            AugurRx screens FDA adverse-event reports <em>as of any date</em>, validates each signal against the label,
            literature and case reports, lets a Skeptic agent attack it, and writes a report where every number is traced
            to its source. Then a human decides.
          </p>
          <p className="mt-4 max-w-xl border-l-2 border-signal pl-3 text-sm font-medium">
            Validated the Ozempic vision-loss signal with data frozen at 30 Sep 2024, after it was published and 8 months before
            Europe&rsquo;s regulator concluded it is a real side effect · cleared 4–6 of 6 statistical false alarms in two backtest runs.{" "}
            <Link href="/backtest" className="whitespace-nowrap font-normal text-accent underline underline-offset-2">See the backtest</Link>
          </p>
        </div>
        <ol className="space-y-2 rounded-xl border border-line bg-card p-5 text-sm" aria-label="How it works">
          {[
            ["Detect", <>Deterministic statistics (<Abbr k="ROR" />, <Abbr k="PRR" />, IC) on <Abbr k="FAERS" />, point-in-time</>],
            ["Validate", "Claude agent checks label, literature, cases, confounders"],
            ["Challenge", "Skeptic agent hunts for notoriety, confounding, bias"],
            ["Prove", "Every claim grounded in a hash-chained evidence ledger"],
            ["Decide", "A human approves or rejects; then reveal what regulators did"],
          ].map(([t, d], i) => (
            <li key={String(t)} className="flex gap-3">
              <span className="num mt-0.5 font-mono text-xs text-muted">0{i + 1}</span>
              <span><strong>{t}.</strong> <span className="text-muted">{d}</span></span>
            </li>
          ))}
        </ol>
      </section>

      <section aria-labelledby="samples-h">
        <h2 id="samples-h" className="mb-1 text-xl font-semibold">Try a real case</h2>
        <p className="mb-4 text-sm text-muted">
          Real FDA data, restricted to what was known on the date shown. The outcome stays hidden until after the human decision.
        </p>
        <div className="grid gap-4 md:grid-cols-3">
          {samples.map((s) => (
            <article key={s.id} className="flex flex-col rounded-xl border border-line bg-card p-5">
              <h3 className="font-semibold">{SAMPLE_TITLES[s.id] ?? s.title}</h3>
              <p className="mt-1 text-sm text-muted">
                Data frozen at <span className="num">{humanDate(s.as_of)}</span>. Was it a real side effect? You decide, then see.
              </p>
              <div className="mt-auto flex flex-wrap gap-2 pt-4">
                {s.saved_run_id && (
                  <button
                    disabled={busy}
                    aria-busy={opening === s.id}
                    onClick={async () => {
                      setBusy(true);
                      setOpening(s.id);
                      setErr(null);
                      try {
                        const r = await fetch(`/api/samples/${s.id}/open`, { method: "POST" });
                        const d = await r.json().catch(() => ({}));
                        if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Saved run unavailable — try running it live.");
                        router.push(`/runs/${d.id}`);
                      } catch (e) {
                        setErr(e instanceof TypeError ? "Could not reach the AugurRx API." : (e as Error).message);
                        setBusy(false);
                        setOpening(null);
                      }
                    }}
                    className="rounded-lg bg-ink px-3 py-2 text-sm font-medium text-paper disabled:opacity-50"
                  >
                    {opening === s.id ? "Opening…" : "Open the real investigation (instant)"}
                  </button>
                )}
                <button
                  disabled={busy}
                  onClick={() => start({ drugs: s.drugs, as_of: s.as_of, focus_pts: s.focus_pts, screen: false, sample_id: s.id })}
                  className="px-1 py-2 text-xs text-accent underline underline-offset-2 hover:no-underline disabled:opacity-50"
                >
                  Run live with AI (~2–4 min, costs ~$0.50)
                </button>
              </div>
            </article>
          ))}
          {!samples.length && !err && <p className="text-sm text-muted">Loading cases…</p>}
        </div>
      </section>

      <section aria-labelledby="new-h" className="rounded-xl border border-line bg-card p-6">
        <h2 id="new-h" className="text-xl font-semibold">New investigation</h2>
        <form
          className="mt-4 grid gap-4 md:grid-cols-4"
          onSubmit={(e) => {
            e.preventDefault();
            const ev = event.trim();
            start({ drugs: [drug], as_of: asOf, focus_pts: ev ? [[ev.toUpperCase()]] : [], screen: !ev, blinded });
          }}
        >
          <label className="text-sm">
            <span className="mb-1 block font-medium">Drug (generic name)</span>
            <input value={drug} onChange={(e) => setDrug(e.target.value)} required maxLength={60}
              className="w-full rounded-lg border border-field bg-paper px-3 py-2" />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium">As of date</span>
            <input type="date" value={asOf} min="2005-01-01" onChange={(e) => setAsOf(e.target.value)} required
              className="num w-full rounded-lg border border-field bg-paper px-3 py-2" />
          </label>
          <label className="text-sm">
            <span className="mb-1 block font-medium">Event (optional MedDRA term)</span>
            <input value={event} onChange={(e) => setEvent(e.target.value)} placeholder="Leave empty to screen all"
              className="w-full rounded-lg border border-field bg-paper px-3 py-2" />
          </label>
          <div className="flex flex-col justify-end gap-2 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={blinded} onChange={(e) => setBlinded(e.target.checked)} className="h-4 w-4 accent-signal" />
              Blinded mode (hide names from the AI)
            </label>
            <button disabled={busy} aria-busy={busy} className="rounded-lg bg-signal px-4 py-2 font-medium text-on-fill disabled:opacity-50">
              {busy ? "Starting…" : "Investigate"}
            </button>
          </div>
        </form>
        <p className="mt-3 text-xs text-muted">Only data received on or before the date is used. Live runs call Claude Opus 5.5 and take ~2–4 min.</p>
        {err && <p role="alert" className="mt-3 rounded-lg bg-blocked-soft p-3 text-sm text-blocked">{err}</p>}
      </section>

      {recent.length > 0 && (
        <section aria-labelledby="recent-h">
          <h2 id="recent-h" className="mb-3 text-xl font-semibold">Recent live investigations by visitors</h2>
          <ul className="divide-y divide-line rounded-xl border border-line bg-card">
            {recent.map((r) => (
              <li key={r.id}>
                <Link href={`/runs/${r.id}`} className="flex flex-wrap items-center gap-3 px-4 py-3 text-sm hover:bg-paper">
                  <span className="font-medium">{capitalize(r.drugs.join(", "))}</span>
                  <span className="num text-muted">as of {humanDate(r.as_of)}</span>
                  <span className="ml-auto text-xs text-muted">{STATUS_TEXT[r.status] ?? r.status.replaceAll("_", " ").toLowerCase()}</span>
                  {r.verdicts.filter(Boolean).map((v, i) => <VerdictChip key={i} v={v!} />)}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
