"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { Sample } from "./components/types";
import { VerdictChip } from "./components/VerdictChip";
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
      <section className="relative overflow-hidden rounded-3xl border border-line bg-card px-6 py-10 md:px-10 md:py-14">
        <div aria-hidden className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-signal/10 blur-3xl" />
        <div className="grid gap-8 lg:grid-cols-[1.35fr_1fr] lg:items-center">
          <div>
            <p className="mb-3 text-sm font-medium uppercase tracking-wider text-signal">Pharmacovigilance agent</p>
            <h1 className="text-4xl font-semibold leading-tight tracking-tight md:text-5xl">
              Real drug-safety signal, or <span className="text-signal">false alarm</span>?
            </h1>
            <p className="mt-4 max-w-xl text-lg text-muted">
              AI that checks whether a reported drug side effect is a real new risk, using only the data available at the time.
              Every number is traced to its source. Then a human decides.
            </p>
          </div>
          <CasePreview />
        </div>
        <dl className="mt-8 grid gap-3 sm:grid-cols-3">
          <HeroStat value="8 months" label="Ozempic vision loss: validated with Sep 2024 data (after the study was published), before Europe’s regulator concluded" />
          <HeroStat value="4–6 of 6" label="statistical false alarms cleared in a 24-case backtest (two runs)" href="/backtest" />
          <HeroStat value="100%" label="of report numbers traced to evidence; approval is blocked otherwise" />
        </dl>
      </section>

      <ol aria-label="How it works" className="grid gap-3 sm:grid-cols-5">
        {[
          ["Detect", "Statistics on FDA reports, as of a date"],
          ["Validate", "Claude checks label, literature, cases"],
          ["Challenge", "A Skeptic agent attacks the signal"],
          ["Prove", "Every claim traced to hash-chained evidence"],
          ["Decide", "A human approves, then sees what regulators did"],
        ].map(([t, d], i) => (
          <li key={t} className="rounded-xl border border-line bg-card p-4">
            <span className="num inline-flex h-7 w-7 items-center justify-center rounded-full bg-signal-soft font-mono text-xs font-semibold text-signal">{i + 1}</span>
            <p className="mt-2 font-semibold">{t}</p>
            <p className="mt-0.5 text-sm text-muted">{d}</p>
          </li>
        ))}
      </ol>

      <section aria-labelledby="samples-h">
        <h2 id="samples-h" className="mb-1 text-xl font-semibold">Try a real case</h2>
        <p className="mb-4 text-sm text-muted">Real FDA data, frozen at a past date. The outcome stays hidden until you decide.</p>
        <div className="grid gap-4 md:grid-cols-3">
          {samples.map((s) => (
            <article key={s.id} className="flex flex-col rounded-xl border border-line bg-card p-5 transition-colors hover:border-signal/50">
              <span className="num w-fit rounded-full bg-signal-soft px-2.5 py-0.5 text-xs font-medium text-signal">Frozen at {humanDate(s.as_of)}</span>
              <h3 className="mt-3 text-lg font-semibold">{SAMPLE_TITLES[s.id] ?? s.title}</h3>
              <p className="mt-1 text-sm text-muted">Real side effect or not? You decide, then see what regulators did.</p>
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

function HeroStat({ value, label, href }: { value: string; label: string; href?: string }) {
  return (
    <div className="rounded-xl border border-line bg-paper/60 p-4">
      <dt className="num font-mono text-3xl font-semibold text-signal">{value}</dt>
      <dd className="mt-1 text-sm text-muted">
        {label}
        {href && <> · <Link href={href} className="text-accent underline underline-offset-2">See the backtest</Link></>}
      </dd>
    </div>
  );
}

// Real numbers from the saved NAION run (data/runs/67014833768d.json); shown as a preview of the run page.
function CasePreview() {
  return (
    <div aria-label="Example investigation" className="rounded-2xl border border-line bg-paper/70 p-5 shadow-2xl shadow-black/20">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-semibold">Semaglutide → NAION</p>
        <span className="num rounded-full bg-signal-soft px-2.5 py-0.5 text-xs font-medium text-signal">Frozen at 30 Sep 2024</span>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3">
        <div className="rounded-lg border border-line p-3">
          <p className="text-xs text-muted">Reports</p>
          <p className="num font-mono text-2xl">32</p>
          <p className="num text-xs text-muted">vs ~4.9 expected</p>
        </div>
        <div className="rounded-lg border border-line p-3">
          <p className="text-xs text-muted">ROR</p>
          <p className="num font-mono text-2xl">6.55</p>
          <p className="num text-xs text-muted">95% CI 4.62–9.28</p>
        </div>
      </div>
      <ul className="mt-4 space-y-2 text-sm">
        <li className="flex gap-2"><span className="text-validated" aria-hidden>✓</span><span>Not on any of the 3 US labels in force</span></li>
        <li className="flex gap-2"><span className="text-signal" aria-hidden>!</span><span>Skeptic: reports jumped after a July 2024 study</span></li>
        <li className="flex gap-2"><span className="text-validated" aria-hidden>✓</span><span>29 claims traced to evidence</span></li>
      </ul>
      <div className="mt-4 flex items-center justify-between rounded-lg bg-validated-soft px-3 py-2">
        <span className="text-sm font-semibold text-validated">Validated signal</span>
        <span className="text-xs text-validated">awaiting human decision</span>
      </div>
    </div>
  );
}
