"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";
import type { Candidate, Evidence, Run } from "../../components/types";
import { VerdictChip } from "../../components/VerdictChip";

const ACTIVE = new Set(["SCREEN", "INVESTIGATE"]);

export default function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [run, setRun] = useState<Run | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [openEv, setOpenEv] = useState<string | null>(null);
  const driving = useRef(false);

  const load = useCallback(async () => {
    const r = await fetch(`/api/runs/${id}`);
    if (!r.ok) throw new Error(r.status === 404 ? "Investigation not found." : "Could not load the investigation.");
    const d: Run = await r.json();
    setRun(d);
    return d;
  }, [id]);

  // Drive the run forward one step at a time (each step is one short server request).
  useEffect(() => {
    let stop = false;
    (async () => {
      try {
        let d = await load();
        if (driving.current) return;
        driving.current = true;
        while (!stop && ACTIVE.has(d.status)) {
          const r = await fetch(`/api/runs/${id}/advance`, { method: "POST" });
          if (r.status === 202) {
            await new Promise((res) => setTimeout(res, 4000));
            d = await load();
            continue;
          }
          if (!r.ok) throw new Error("A step failed on the server. Reload to retry.");
          d = await r.json();
          setRun(d);
        }
      } catch (e) {
        setErr((e as Error).message);
      } finally {
        driving.current = false;
      }
    })();
    return () => {
      stop = true;
    };
  }, [id, load]);

  if (err && !run) return <p role="alert" className="rounded-lg bg-blocked-soft p-4 text-blocked">{err}</p>;
  if (!run) return <p className="text-muted">Loading investigation…</p>;

  const ledger = Object.fromEntries(run.ledger.map((e) => [e.id, e]));
  const active = ACTIVE.has(run.status);
  const cite = (ids: string[]) => <Cites ids={ids} onOpen={setOpenEv} />;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end gap-x-6 gap-y-2">
        <div>
          <p className="text-sm text-muted">
            Investigation {run.id}{run.blinded ? " · blinded mode" : ""}
            {run.replay_of && <> · replay of saved real run <span className="font-mono">{run.replay_of}</span> (recorded {run.created_at?.slice(0, 10)}, no new AI calls)</>}
          </p>
          <h1 className="text-3xl font-semibold capitalize tracking-tight">{run.drugs.join(", ")}</h1>
        </div>
        <AsOf date={run.as_of} />
        <Status run={run} />
        <dl className="ml-auto flex gap-5 text-sm">
          <Stat label="Evidence items" value={String(run.ledger.length)} />
          <Stat label="AI time" value={`${run.usage.agent_seconds}s`} />
          <Stat label="Model cost" value={`$${run.usage.cost_usd.toFixed(2)}`} />
        </dl>
      </header>

      {run.error && (
        <p role="alert" className="rounded-lg bg-blocked-soft p-4 text-sm text-blocked">
          This run stopped: {run.error}. Partial evidence is kept below; nothing was invented to fill the gap.
        </p>
      )}
      {err && <p role="alert" className="rounded-lg bg-blocked-soft p-3 text-sm text-blocked">{err}</p>}

      <div className="grid gap-6 lg:grid-cols-[220px_1fr_280px]">
        <Timeline run={run} active={active} />

        <div className="min-w-0 space-y-6" aria-live="polite">
          {run.candidates.length === 0 && !active && (
            <p className="rounded-xl border border-line bg-card p-5 text-sm">
              No candidate met the screening rule as of {run.as_of}. That is a result too: no statistical signal.
            </p>
          )}
          {run.candidates.map((c, i) => (
            <CandidateCard key={i} c={c} cite={cite} ledger={ledger} working={active && run.cursor.candidate === i} phase={run.cursor.phase} />
          ))}
          {run.status === "AWAIT_HUMAN" && <DecisionForm run={run} onDone={setRun} />}
          {run.status === "DONE" && run.decision && <DecisionRecord run={run} />}
        </div>

        <LedgerPanel ledger={run.ledger} onOpen={setOpenEv} />
      </div>

      {openEv && ledger[openEv] && <EvidenceDrawer ev={ledger[openEv]} onClose={() => setOpenEv(null)} />}
    </div>
  );
}

function AsOf({ date }: { date: string }) {
  return (
    <div className="rounded-lg border border-signal/40 bg-signal-soft px-3 py-1.5 text-sm">
      <span className="text-muted">Knowledge frozen at </span>
      <span className="num font-mono font-medium text-signal">{date}</span>
    </div>
  );
}

function Status({ run }: { run: Run }) {
  const label: Record<string, string> = {
    SCREEN: "Screening", INVESTIGATE: "Investigating", AWAIT_HUMAN: "Awaiting human decision", DONE: "Decided", FAILED: "Stopped",
  };
  return <span className="rounded-full border border-line bg-card px-3 py-1 text-sm">{label[run.status] ?? run.status}</span>;
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="num font-mono font-medium">{value}</dd>
    </div>
  );
}

function Timeline({ run, active }: { run: Run; active: boolean }) {
  const items = run.events.filter((e) => ["step", "tool_call", "verdict", "grounding", "grounding_failed", "error", "candidate"].includes(e.type));
  return (
    <aside aria-label="Agent activity" className="rounded-xl border border-line bg-card p-4 lg:sticky lg:top-20 lg:max-h-[75vh] lg:overflow-auto">
      <h2 className="mb-3 text-sm font-semibold">Agent activity</h2>
      <ol className="space-y-2 text-xs">
        {items.map((e, i) => (
          <li key={i} className="flex gap-2">
            <span aria-hidden className={`mt-1 h-2 w-2 shrink-0 rounded-full ${dot(e.type)}`} />
            <span className="min-w-0 break-words">{describe(e)}</span>
          </li>
        ))}
        {active && (
          <li className="flex gap-2 text-muted">
            <span aria-hidden className="mt-1 h-2 w-2 animate-pulse rounded-full bg-signal" />
            working…
          </li>
        )}
      </ol>
    </aside>
  );
}

function dot(t: string) {
  return t === "error" || t === "grounding_failed" ? "bg-blocked" : t === "verdict" ? "bg-validated" : t === "step" ? "bg-ink" : "bg-line";
}

function describe(e: Run["events"][number]) {
  switch (e.type) {
    case "step": return <strong>{e.name}</strong>;
    case "candidate": return <>Candidate: {e.pts.join(", ")} {e.sdr ? "(SDR)" : ""} <code className="font-mono">{e.evidence_id}</code></>;
    case "tool_call": return <><span className="capitalize">{e.agent}</span> → <code className="font-mono">{e.tool}</code></>;
    case "verdict": return <>Verdict: {String(e.final_verdict).replaceAll("_", " ").toLowerCase()}</>;
    case "grounding": return <>Grounding {e.passed ? "passed" : "FAILED"} ({e.claims_checked} claims)</>;
    case "grounding_failed": return <>Draft failed grounding; rewriting</>;
    case "error": return <>Error: {e.message}</>;
    default: return e.type;
  }
}

function Cites({ ids, onOpen }: { ids: string[]; onOpen: (id: string) => void }) {
  if (!ids?.length) return null;
  return (
    <span className="ml-1 inline-flex flex-wrap gap-1 align-baseline">
      {ids.map((id) => (
        <button key={id} onClick={() => onOpen(id)} className="rounded bg-paper px-1 font-mono text-[11px] text-accent underline-offset-2 hover:underline"
          aria-label={`Open evidence ${id}`}>{id}</button>
      ))}
    </span>
  );
}

function CandidateCard({ c, cite, ledger, working, phase }: {
  c: Candidate; cite: (ids: string[]) => React.ReactNode; ledger: Record<string, Evidence>; working: boolean; phase: string;
}) {
  const s = c.stats;
  const v = c.validator_final ?? c.validator_1;
  return (
    <article className="rounded-xl border border-line bg-card">
      <header className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-4">
        <h2 className="text-lg font-semibold">{c.pts.join(" / ")}</h2>
        {s.sdr ? <Badge tone="signal">Statistical signal (SDR)</Badge> : <Badge tone="refuted">No SDR</Badge>}
        {c.dme && <Badge tone="blocked">Rare serious event</Badge>}
        {c.verdict && <span className="ml-auto"><VerdictChip v={c.verdict.final_verdict} /></span>}
        {working && !c.verdict && <span className="ml-auto text-xs text-muted">{phase.toLowerCase()}…</span>}
      </header>

      <div className="grid gap-4 px-5 py-4 sm:grid-cols-5">
        <Metric label="Reports (n)" value={s.a} />
        <Metric label="ROR" value={fmt(s.ror)} sub={s.ror_lo != null ? `95% CI ${fmt(s.ror_lo)}–${fmt(s.ror_hi)}` : "n/a"} />
        <Metric label="PRR" value={fmt(s.prr)} />
        <Metric label="IC025" value={fmt(s.ic025)} />
        <div className="text-xs text-muted">Rule: {s.sdr_rule} {cite([c.evidence_id])}</div>
      </div>

      {v && (
        <section className="border-t border-line px-5 py-4" aria-label="Validator checklist">
          <h3 className="mb-2 text-sm font-semibold">Validator checklist <span className="font-normal text-muted">(GVP Module IX validation)</span></h3>
          <dl className="grid gap-2 text-sm">
            {Object.entries(v.checklist).map(([k, item]) => (
              <div key={k} className="grid gap-1 sm:grid-cols-[130px_1fr]">
                <dt className="font-medium capitalize">{k.replace("_", " ")}<Finding f={item.finding} /></dt>
                <dd className="text-muted">{item.answer}{cite(item.evidence_ids)}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-xs text-muted">Label status: {v.labelled_status} · Case quality: {v.case_quality} · Confidence: {v.confidence}</p>
        </section>
      )}

      {c.skeptic && (
        <section className="border-t border-line bg-paper/60 px-5 py-4" aria-label="Skeptic objections">
          <h3 className="mb-2 text-sm font-semibold">Skeptic&rsquo;s objections</h3>
          {c.skeptic.objections.length === 0 && <p className="text-sm text-muted">No evidence-backed objection found.</p>}
          <ul className="space-y-3 text-sm">
            {c.skeptic.objections.map((o, i) => {
              const resp = c.validator_final?.responses_to_objections?.find((r) => r.objection_code === o.code);
              return (
                <li key={i} className="rounded-lg border border-line bg-card p-3">
                  <p><Badge tone={o.severity === "fatal" ? "blocked" : o.severity === "major" ? "signal" : "refuted"}>{o.code} · {o.severity}</Badge></p>
                  <p className="mt-1">{o.claim}{cite(o.evidence_ids)}</p>
                  {resp && (
                    <p className="mt-2 border-l-2 border-validated pl-3 text-muted">
                      <strong className="text-ink">Validator {resp.concede ? "concedes" : "responds"}:</strong> {resp.response}{cite(resp.evidence_ids)}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
          {!!c.skeptic.dropped_without_evidence?.length && (
            <p className="mt-2 text-xs text-muted">{c.skeptic.dropped_without_evidence.length} objection(s) discarded automatically for citing no evidence.</p>
          )}
        </section>
      )}

      {c.verdict && (
        <section className="border-t border-line px-5 py-4">
          <p className="text-sm"><strong>Final verdict:</strong> <VerdictChip v={c.verdict.final_verdict} />{" "}
            {c.verdict.reason_code !== "NONE" && <span className="text-muted">reason: {c.verdict.reason_code}</span>}</p>
          {v?.rationale && <p className="mt-1 text-sm text-muted">{v.rationale}</p>}
          {c.verdict.overrides.map((o, i) => (
            <p key={i} className="mt-2 rounded bg-signal-soft p-2 text-xs text-signal">Rule check override: {o}</p>
          ))}
        </section>
      )}

      {c.report && <ReportView c={c} cite={cite} />}
    </article>
  );
}

function ReportView({ c, cite }: { c: Candidate; cite: (ids: string[]) => React.ReactNode }) {
  const r = c.report!;
  const g = c.grounding;
  return (
    <section className="border-t border-line px-5 py-5" aria-label="Signal assessment report">
      <div className={`mb-4 rounded-lg p-3 text-sm ${g?.passed ? "bg-validated-soft text-validated" : "bg-blocked-soft text-blocked"}`}>
        {g?.passed
          ? <>Grounding check passed: {g.claims_checked} claims traced to the evidence ledger; no evidence or date after the as-of date; ledger hash chain {g.ledger_chain_valid ? "intact" : "BROKEN"}.</>
          : <>Grounding check FAILED — this report is blocked from approval. {g?.failures.slice(0, 3).join(" · ")}</>}
      </div>
      <h3 className="text-lg font-semibold">{r.title}</h3>
      <p className="mt-2">{r.summary.text}{cite(r.summary.evidence_ids)}</p>
      {r.key_numbers.length > 0 && (
        <dl className="my-4 grid gap-3 sm:grid-cols-3">
          {r.key_numbers.map((k, i) => (
            <div key={i} className="rounded-lg border border-line p-3">
              <dt className="text-xs text-muted">{k.label}</dt>
              <dd className="num font-mono text-lg">{k.value}{cite([k.evidence_id])}</dd>
            </div>
          ))}
        </dl>
      )}
      {r.sections.map((s, i) => (
        <div key={i} className="mt-4">
          <h4 className="font-semibold">{s.heading}</h4>
          {s.paragraphs.map((p, j) => <p key={j} className="mt-1 text-sm leading-relaxed">{p.text}{cite(p.evidence_ids)}</p>)}
        </div>
      ))}
      <h4 className="mt-4 font-semibold">Recommended action</h4>
      <p className="text-sm">{r.recommended_action}</p>
      <h4 className="mt-4 font-semibold">Limitations</h4>
      <ul className="list-disc pl-5 text-sm text-muted">{r.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul>
    </section>
  );
}

function DecisionForm({ run, onDone }: { run: Run; onDone: (r: Run) => void }) {
  const [name, setName] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const blocked = run.candidates.some((c) => c.grounding && !c.grounding.passed);
  async function send(decision: "approve" | "reject") {
    setMsg(null);
    const r = await fetch(`/api/runs/${run.id}/decision`, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ reviewer: name, decision, note }),
    });
    const d = await r.json();
    if (!r.ok) return setMsg(typeof d.detail === "string" ? d.detail : "Please enter your name.");
    onDone(d);
  }
  return (
    <section className="rounded-xl border-2 border-ink bg-card p-5" aria-label="Human decision">
      <h2 className="text-lg font-semibold">Human decision</h2>
      <p className="text-sm text-muted">The agent recommends; a named reviewer decides. Your decision is written to the audit trail with the ledger&rsquo;s hash.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-[200px_1fr]">
        <input aria-label="Reviewer name" placeholder="Your name" value={name} onChange={(e) => setName(e.target.value)}
          className="rounded-lg border border-line bg-paper px-3 py-2 text-sm" />
        <input aria-label="Note" placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)}
          className="rounded-lg border border-line bg-paper px-3 py-2 text-sm" />
      </div>
      <div className="mt-3 flex gap-2">
        <button disabled={!name.trim() || blocked} onClick={() => send("approve")}
          className="rounded-lg bg-validated px-4 py-2 text-sm font-medium text-white disabled:opacity-40">Approve assessment</button>
        <button disabled={!name.trim()} onClick={() => send("reject")}
          className="rounded-lg border border-line px-4 py-2 text-sm font-medium">Reject</button>
      </div>
      {blocked && <p className="mt-2 text-xs text-blocked">Approval is disabled: a report failed the grounding check (fail-closed).</p>}
      {msg && <p role="alert" className="mt-2 text-sm text-blocked">{msg}</p>}
    </section>
  );
}

function DecisionRecord({ run }: { run: Run }) {
  const d = run.decision!;
  const [outcome, setOutcome] = useState<{ summary: string; date: string; source: string; truth: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const reveal = async () => {
    const r = await fetch(`/api/samples/${run.label}/outcome?run_id=${run.id}`);
    if (!r.ok) return setErr("Outcome not available.");
    setOutcome(await r.json());
  };
  const lead = outcome ? Math.round((Date.parse(outcome.date) - Date.parse(run.as_of)) / (1000 * 60 * 60 * 24 * 30.44)) : null;
  return (
    <section className="rounded-xl border border-line bg-card p-5" aria-label="Audit record">
      <h2 className="text-lg font-semibold">Audit record</h2>
      <p className="text-sm">
        <strong>{d.decision === "approve" ? "Approved" : "Rejected"}</strong> by {d.reviewer} at <span className="num font-mono">{d.at}</span>
        {d.note && <> — &ldquo;{d.note}&rdquo;</>}
      </p>
      <p className="mt-1 break-all text-xs text-muted">Ledger head hash: <span className="font-mono">{d.ledger_head}</span></p>
      {run.label && !outcome && (
        <button onClick={reveal} className="mt-4 rounded-lg bg-ink px-4 py-2 text-sm font-medium text-paper">
          Reveal what regulators actually did →
        </button>
      )}
      {err && <p className="mt-2 text-sm text-blocked">{err}</p>}
      {outcome && (
        <div className="mt-4 rounded-lg border-2 border-signal bg-signal-soft p-4">
          <p className="text-sm font-semibold">What happened next ({outcome.date}):</p>
          <p className="mt-1 text-sm">{outcome.summary}</p>
          {lead !== null && lead > 0 && (
            <p className="mt-2 text-sm">
              This investigation was frozen at {run.as_of}: <strong className="num">{lead} months</strong> before that regulatory conclusion.
            </p>
          )}
          <a href={outcome.source} target="_blank" rel="noreferrer" className="mt-2 inline-block text-xs text-accent underline">Source</a>
        </div>
      )}
    </section>
  );
}

function LedgerPanel({ ledger, onOpen }: { ledger: Evidence[]; onOpen: (id: string) => void }) {
  return (
    <aside aria-label="Evidence ledger" className="rounded-xl border border-line bg-card p-4 lg:sticky lg:top-20 lg:max-h-[75vh] lg:overflow-auto">
      <h2 className="text-sm font-semibold">Evidence ledger</h2>
      <p className="mb-3 text-xs text-muted">Every tool call, hash-chained. Click to inspect the raw request.</p>
      <ol className="space-y-1.5">
        {ledger.map((e) => (
          <li key={e.id}>
            <button onClick={() => onOpen(e.id)} className="w-full rounded-lg px-2 py-1.5 text-left text-xs hover:bg-paper">
              <span className="font-mono font-medium text-accent">{e.id}</span>{" "}
              <span>{e.tool.replaceAll("_", " ")}</span>
              <span className="block text-muted">
                as of {e.as_of ?? "—"}{e.evidence_date ? ` · dated ${e.evidence_date}` : ""}{e.cached ? " · cached" : ""}
              </span>
              <span className="block font-mono text-[10px] text-muted">#{e.hash.slice(0, 12)}</span>
            </button>
          </li>
        ))}
      </ol>
    </aside>
  );
}

function EvidenceDrawer({ ev, onClose }: { ev: Evidence; onClose: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-30 flex justify-end bg-black/30" onClick={onClose} role="dialog" aria-modal="true" aria-label={`Evidence ${ev.id}`}>
      <div className="h-full w-full max-w-xl overflow-auto bg-card p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold"><span className="font-mono">{ev.id}</span> · {ev.tool}</h2>
          <button onClick={onClose} className="rounded-lg border border-line px-3 py-1 text-sm">Close</button>
        </div>
        <dl className="mt-4 space-y-2 text-sm">
          <Row k="As of" v={ev.as_of ?? "—"} />
          <Row k="Evidence date" v={ev.evidence_date ?? "—"} />
          <Row k="Fetched" v={`${ev.fetched_at}${ev.cached ? " (served from cache)" : ""}`} />
          <Row k="Response SHA-256" v={ev.response_sha256} mono />
          <Row k="Entry hash" v={ev.hash} mono />
          <Row k="Previous hash" v={ev.prev_hash || "(first entry)"} mono />
        </dl>
        <a href={ev.source_url} target="_blank" rel="noreferrer" className="mt-3 inline-block break-all text-xs text-accent underline">{ev.source_url}</a>
        <h3 className="mt-5 text-sm font-semibold">Request</h3>
        <pre className="mt-1 overflow-auto rounded-lg bg-paper p-3 text-xs">{JSON.stringify(ev.request, null, 2)}</pre>
        <h3 className="mt-4 text-sm font-semibold">Recorded result</h3>
        <pre className="mt-1 max-h-[50vh] overflow-auto rounded-lg bg-paper p-3 text-xs">{JSON.stringify(ev.summary, null, 2)}</pre>
      </div>
    </div>
  );
}

function Row({ k, v, mono }: { k: string; v: string; mono?: boolean }) {
  return (
    <div className="grid grid-cols-[130px_1fr] gap-2">
      <dt className="text-muted">{k}</dt>
      <dd className={`break-all ${mono ? "font-mono text-xs" : ""}`}>{v}</dd>
    </div>
  );
}

function Metric({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div>
      <p className="text-xs text-muted">{label}</p>
      <p className="num font-mono text-xl font-medium">{value ?? "—"}</p>
      {sub && <p className="num font-mono text-xs text-muted">{sub}</p>}
    </div>
  );
}

function Badge({ tone, children }: { tone: "signal" | "refuted" | "blocked" | "validated"; children: React.ReactNode }) {
  const t = { signal: "bg-signal-soft text-signal", refuted: "bg-refuted-soft text-refuted", blocked: "bg-blocked-soft text-blocked", validated: "bg-validated-soft text-validated" }[tone];
  return <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${t}`}>{children}</span>;
}

function Finding({ f }: { f: string }) {
  const m: Record<string, string> = { supports_signal: "▲", against_signal: "▼", neutral: "•", unavailable: "?" };
  const t: Record<string, string> = { supports_signal: "supports the signal", against_signal: "argues against", neutral: "neutral", unavailable: "unavailable" };
  return <span className="ml-1 text-muted" title={t[f]} aria-label={t[f]}>{m[f] ?? ""}</span>;
}

function fmt(x: number | null | undefined) {
  return x == null ? "—" : x >= 100 ? x.toFixed(0) : x.toFixed(2);
}
