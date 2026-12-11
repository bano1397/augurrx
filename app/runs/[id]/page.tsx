"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";
import type { Candidate, Evidence, Outcome, Run } from "../../components/types";
import { VerdictChip } from "../../components/VerdictChip";
import { Abbr, GlossaryLine } from "../../components/Abbr";
import { RichText } from "../../components/RichText";
import {
  PHASE_LABEL, capitalize, fmt, humanDate, humanDateTime, humanDatesIn, labelledLabel, plainEnums, plainStats, plural,
  qualityLabel, reasonLabel, roundLongDecimals, titleCase, verdictLabel,
} from "../../components/format";

const ACTIVE = new Set(["SCREEN", "INVESTIGATE"]);
const STATUS_LABEL: Record<string, string> = {
  SCREEN: "Screening", INVESTIGATE: "Investigating", AWAIT_HUMAN: "Awaiting human decision", DONE: "Decided", FAILED: "Stopped",
};
// Short event names for the document title of the sample cases.
const SAMPLE_SHORT: Record<string, string> = { naion: "NAION", thyroid: "Thyroid cancer", suicidality: "Suicidal thoughts" };
// Well-known acronyms appended to plain-English event names in the heading.
const PT_ACRONYM: Record<string, string> = {
  "OPTIC ISCHAEMIC NEUROPATHY": "NAION",
  "OPTIC ISCHEMIC NEUROPATHY": "NAION",
  "POSTERIOR REVERSIBLE ENCEPHALOPATHY SYNDROME": "PRES",
  "REVERSIBLE CEREBRAL VASOCONSTRICTION SYNDROME": "RCVS",
  "STEVENS-JOHNSON SYNDROME": "SJS",
  "TOXIC EPIDERMAL NECROLYSIS": "TEN",
};

// The candidate the run is about: the focus event, or the only candidate.
function mainCandidate(run: Run): Candidate | null {
  const focus = run.candidates.filter((c) => c.focus);
  if (focus.length === 1) return focus[0];
  if (run.candidates.length === 1) return run.candidates[0];
  return null;
}

// "OPTIC ISCHAEMIC NEUROPATHY" -> "optic ischaemic neuropathy (NAION)"; several PTs -> "a, b or c".
function plainEvent(pts: string[]) {
  const words = pts.map((p) => p.toLowerCase());
  const joined = words.length > 1 ? `${words.slice(0, -1).join(", ")} or ${words[words.length - 1]}` : words[0] ?? "";
  const acr = [...new Set(pts.map((p) => PT_ACRONYM[p.toUpperCase()]).filter(Boolean))];
  return acr.length ? `${joined} (${acr.join(", ")})` : joined;
}

// The server sends {"detail": "..."} on 409/422/429; fall back to a generic message.
async function serverDetail(r: Response, fallback: string) {
  const d = await r.json().catch(() => null);
  return d && typeof d.detail === "string" ? d.detail : fallback;
}

type OpenEvidence = (id: string, opener?: HTMLElement | null) => void;

export default function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [run, setRun] = useState<Run | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [openEv, setOpenEv] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const driving = useRef(false);

  const load = useCallback(async () => {
    const r = await fetch(`/api/runs/${id}`);
    if (!r.ok) throw new Error(r.status === 404 ? "Investigation not found." : await serverDetail(r, "Could not load the investigation."));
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
          if (!r.ok) throw new Error(await serverDetail(r, "A step failed on the server. Reload to retry."));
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

  const drug = run ? capitalize(run.drugs.join(", ")) : "";
  const eventShort = run
    ? (run.label && SAMPLE_SHORT[run.label]) || (run.candidates[0] ? titleCase(run.candidates[0].pts[0]) : null)
    : null;
  useEffect(() => {
    if (!run) return;
    document.title = `${drug}${eventShort ? ` · ${eventShort}` : ""} — AugurRx`;
  }, [run, drug, eventShort]);

  const openEvidence: OpenEvidence = useCallback((evId, el) => {
    opener.current = el ?? (document.activeElement as HTMLElement | null);
    setOpenEv(evId);
  }, []);

  if (err && !run) return <p role="alert" className="rounded-lg bg-blocked-soft p-4 text-blocked">{err}</p>;
  if (!run) return <p className="text-muted">Loading investigation…</p>;

  const ledger = Object.fromEntries(run.ledger.map((e) => [e.id, e]));
  const active = ACTIVE.has(run.status);
  const cite = (ids: string[]) => <Cites ids={ids} onOpen={openEvidence} />;
  const main = mainCandidate(run);
  const eventText = main
    ? plainEvent(main.pts)
    : run.candidates.length
      ? plural(run.candidates.length, "candidate event")
      : active ? "screening all reported events" : "no candidate events";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="min-w-0">
          <p className="text-sm text-muted">Drug-safety investigation{run.blinded ? " · blinded mode (names hidden from the AI)" : ""}{run.replay_of ? " · saved real run" : ""}</p>
          <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">
            {drug} <span aria-hidden className="text-muted">→</span><span className="sr-only">and</span> {eventText}
          </h1>
        </div>
        <AsOf date={run.as_of} />
        <span className="rounded-full border border-line bg-card px-3 py-1 text-sm">{STATUS_LABEL[run.status] ?? run.status}</span>
      </header>

      <SummaryBanner run={run} main={main} />
      <Announcer run={run} />

      {run.error && (
        <p role="alert" className="rounded-lg bg-blocked-soft p-4 text-sm text-blocked">
          This run stopped: {run.error}. Partial evidence is kept below; nothing was invented to fill the gap.
        </p>
      )}
      {err && <p role="alert" className="rounded-lg bg-blocked-soft p-3 text-sm text-blocked">{err}</p>}

      {/* DOM order puts the main column first (mobile reads it first); lg reorders into three columns. */}
      <div className="grid gap-6 lg:grid-cols-[220px_minmax(0,1fr)_280px]">
        <div className="min-w-0 space-y-6 lg:order-2">
          {run.candidates.length === 0 && !active && (
            <p className="rounded-xl border border-line bg-card p-5 text-sm">
              No candidate met the screening rule as of {humanDate(run.as_of)}. That is a result too: no statistical signal.
            </p>
          )}
          {run.candidates.map((c, i) => (
            <CandidateCard key={i} c={c} cite={cite} working={active && run.cursor.candidate === i} phase={run.cursor.phase}
              drug={drug} caseSeries={caseSeriesFor(run.ledger, c)} />
          ))}
          {run.status === "AWAIT_HUMAN" && <DecisionForm run={run} onDone={setRun} />}
          {run.status === "DONE" && run.decision && <DecisionRecord run={run} />}
        </div>

        <div className="lg:order-1">
          <Timeline run={run} active={active} />
        </div>

        <div className="lg:order-3">
          <LedgerPanel ledger={run.ledger} onOpen={openEvidence} />
        </div>
      </div>

      <GlossaryLine />

      <footer className="border-t border-line pt-3 text-xs text-muted">
        Investigation <span className="font-mono">{run.id}</span>
        {run.replay_of && <> · replay of saved real run <span className="font-mono">{run.replay_of}</span>{run.created_at ? <> (recorded {humanDate(run.created_at)})</> : null}, no new AI calls</>}
        {run.blinded ? " · blinded mode" : ""}
      </footer>

      {openEv && ledger[openEv] && (
        <EvidenceDrawer ev={ledger[openEv]} onClose={() => setOpenEv(null)} returnFocus={opener} />
      )}
    </div>
  );
}

function SummaryBanner({ run, main }: { run: Run; main: Candidate | null }) {
  const decided = run.candidates.filter((c) => c.verdict);
  const one = run.candidates.length === 1 ? run.candidates[0] : null;
  let verdict: string;
  if (one?.verdict) verdict = verdictLabel(one.verdict.final_verdict);
  else if (decided.length && !one) {
    const counts = new Map<string, number>();
    decided.forEach((c) => counts.set(c.verdict!.final_verdict, (counts.get(c.verdict!.final_verdict) ?? 0) + 1));
    verdict = [...counts].map(([v, n]) => `${verdictLabel(v)} ×${n}`).join(", ");
  } else verdict = run.status === "FAILED" ? "Stopped before a verdict" : "Verdict pending";
  const showJump = run.status === "AWAIT_HUMAN" || (run.status === "DONE" && !!run.decision);
  const code = (one ?? main)?.verdict?.final_verdict;
  const tone = code === "VALIDATED_SIGNAL" ? "text-validated" : code === "NOT_A_NEW_SIGNAL" ? "text-refuted" : code === "NEEDS_MORE_DATA" ? "text-signal" : "text-ink";
  const ring = code === "VALIDATED_SIGNAL" ? "border-validated/50" : code === "NEEDS_MORE_DATA" ? "border-signal/50" : "border-line";
  const reason = (one ?? main)?.verdict?.reason_code;
  const s = main?.stats;
  const g = main?.grounding;
  return (
    <section aria-label="Verdict and key numbers" className={`rounded-2xl border ${ring} bg-card`}>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4">
        <div>
          <p className="text-sm text-muted">AugurRx verdict with data as of <span className="num">{humanDate(run.as_of)}</span></p>
          <p className={`mt-0.5 text-2xl font-semibold tracking-tight md:text-3xl ${tone}`}>
            {verdict}
            {reason && reason !== "NONE" && <span className="ml-3 align-middle text-base font-normal text-muted">· {reasonLabel(reason)}</span>}
          </p>
        </div>
        {showJump && (
          <a href="#decision" className="ml-auto rounded-lg bg-ink px-4 py-2 text-sm font-medium text-paper hover:opacity-90">
            Jump to decision <span aria-hidden>↓</span>
          </a>
        )}
      </div>
      <dl className="grid grid-cols-2 border-t border-line sm:grid-cols-3 lg:grid-cols-5">
        {s?.a != null && <Tile label="Reports" value={Number(s.a).toLocaleString("en-US")} sub={s.expected != null ? `vs ~${Number(s.expected).toFixed(1)} expected` : undefined} />}
        {s?.ror != null && <Tile label={<Abbr k="ROR" />} value={fmt(s.ror)} sub={s.ror_lo != null ? `95% CI ${fmt(s.ror_lo)}–${fmt(s.ror_hi)}` : undefined} />}
        <Tile label="Evidence items" value={String(run.ledger.length)} sub="hash-chained ledger" />
        <Tile label="Claims traced" value={g ? String(g.claims_checked) : "—"}
          sub={g ? (g.passed ? "grounding check passed" : "grounding check FAILED") : "report pending"} tone={g ? (g.passed ? "text-validated" : "text-blocked") : undefined} />
        <Tile label="AI time · cost" value={`${Math.round(run.usage.agent_seconds)}s`} sub={`$${run.usage.cost_usd.toFixed(2)} model cost`} />
      </dl>
    </section>
  );
}

function Tile({ label, value, sub, tone }: { label: React.ReactNode; value: string; sub?: string; tone?: string }) {
  return (
    <div className="border-line px-5 py-3 [&:not(:first-child)]:border-l">
      <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
      <dd className="num mt-0.5 font-mono text-2xl font-medium">{value}</dd>
      {sub && <dd className={`num text-xs ${tone ?? "text-muted"}`}>{sub}</dd>}
    </div>
  );
}

// Small polite status region: announces phase changes and verdicts only (not every DOM update).
function Announcer({ run }: { run: Run }) {
  const active = ACTIVE.has(run.status);
  const c = run.candidates[run.cursor.candidate];
  let msg = STATUS_LABEL[run.status] ?? run.status;
  if (active && c) msg = `${PHASE_LABEL[run.cursor.phase] ?? capitalize(run.cursor.phase.toLowerCase())}: ${titleCase(c.pts[0])}.`;
  const verdicts = run.candidates
    .filter((x) => x.verdict)
    .map((x) => `${titleCase(x.pts[0])}: ${verdictLabel(x.verdict!.final_verdict)}.`)
    .join(" ");
  return <p role="status" className="sr-only">{msg}{verdicts ? ` Verdicts — ${verdicts}` : ""}</p>;
}

function AsOf({ date }: { date: string }) {
  return (
    <div className="rounded-lg border border-signal/40 bg-signal-soft px-3 py-1.5 text-sm">
      <span className="text-muted">Knowledge frozen at </span>
      <span className="num font-medium text-signal">{humanDate(date)}</span>
    </div>
  );
}

function Timeline({ run, active }: { run: Run; active: boolean }) {
  const items = run.events.filter((e) => ["step", "tool_call", "verdict", "grounding", "grounding_failed", "error", "candidate"].includes(e.type));
  // A failed draft followed by a passing rewrite is the self-check working, not an error.
  const recovered = items.map((e, i) => {
    if (e.type !== "grounding_failed") return false;
    const next = items.slice(i + 1).find((x) => x.type === "grounding" || x.type === "grounding_failed");
    return next?.type === "grounding" && !!next.passed;
  });
  const list = (
    <ol className="space-y-2 text-xs">
      {items.map((e, i) => (
        <li key={i} className="flex gap-2">
          <span aria-hidden className={`mt-1 h-2 w-2 shrink-0 rounded-full ${dot(e.type, recovered[i])}`} />
          <span className="min-w-0 break-words">{describe(e, recovered[i])}</span>
        </li>
      ))}
      {active && (
        <li className="flex gap-2 text-muted">
          <span aria-hidden className="mt-1 h-2 w-2 animate-pulse rounded-full bg-signal" />
          working…
        </li>
      )}
    </ol>
  );
  return (
    <>
      {/* Mobile: collapsed under the main content. */}
      <details className="rounded-xl border border-line bg-card p-4 lg:hidden">
        <summary className="cursor-pointer text-sm font-semibold">
          Agent activity <span className="font-normal text-muted">({plural(items.length, "step")})</span>
        </summary>
        <div className="mt-3">{list}</div>
      </details>
      {/* Desktop: sticky left column. */}
      <aside aria-label="Agent activity" className="hidden rounded-xl border border-line bg-card p-4 lg:sticky lg:top-20 lg:block lg:max-h-[75vh] lg:overflow-auto">
        <h2 className="mb-3 text-sm font-semibold">Agent activity</h2>
        {list}
      </aside>
    </>
  );
}

function dot(t: string, recovered = false) {
  if (t === "grounding_failed") return recovered ? "bg-signal" : "bg-blocked";
  return t === "error" ? "bg-blocked" : t === "verdict" ? "bg-validated" : t === "step" ? "bg-ink" : "bg-line";
}

function describe(e: Run["events"][number], recovered = false) {
  switch (e.type) {
    case "step": return <strong>{humanDatesIn(String(e.name))}</strong>;
    case "candidate": return <>Candidate: {e.pts.map((p: string) => titleCase(p)).join(", ")} {e.sdr ? <>(<Abbr k="SDR" />)</> : ""} <code className="font-mono">{e.evidence_id}</code></>;
    case "tool_call": return <><span className="capitalize">{e.agent}</span> → <code className="font-mono">{e.tool}</code></>;
    case "verdict": return <>Verdict: {verdictLabel(String(e.final_verdict))}</>;
    case "grounding": return <>Grounding {e.passed ? "passed" : "FAILED"} ({plural(Number(e.claims_checked ?? 0), "claim")} checked)</>;
    case "grounding_failed":
      return recovered
        ? <span className="text-signal">Self-check caught an unsupported number <span aria-hidden>→</span><span className="sr-only">so the report was</span> rewritten</span>
        : <>Self-check caught an unsupported claim; rewriting</>;
    case "error": return <>Error: {e.message}</>;
    default: return e.type;
  }
}

function Cites({ ids, onOpen }: { ids: string[]; onOpen: OpenEvidence }) {
  if (!ids?.length) return null;
  return (
    <span className="ml-1 inline-flex flex-wrap gap-1 align-baseline">
      {ids.map((id) => (
        <button key={id} onClick={(e) => onOpen(id, e.currentTarget)} className="rounded bg-paper px-1 font-mono text-[11px] text-accent underline-offset-2 hover:underline"
          aria-label={`Open evidence ${id}`}>{id}</button>
      ))}
    </span>
  );
}

const CASE_SERIES_TOOLS = new Set(["faers_case_series", "case_series"]);

// The case-series evidence item for a candidate (same preferred terms), if the agents fetched one.
function caseSeriesFor(ledger: Evidence[], c: Candidate): Evidence | null {
  const key = [...c.pts].map((p) => p.toUpperCase()).sort().join("|");
  const all = ledger.filter((e) => CASE_SERIES_TOOLS.has(e.tool) && e.summary?.aggregate);
  const same = all.filter((e) => Array.isArray(e.summary.pts) && [...e.summary.pts].map((p: string) => p.toUpperCase()).sort().join("|") === key);
  return same[same.length - 1] ?? null;
}

type CaseAggregate = {
  sampled?: number; drug_withdrawn?: number; positive_dechallenge_info?: number; target_not_primary_suspect?: number;
  physician_or_hcp_reported?: number; serious?: number; multiple_suspects?: number; possible_duplicates?: number;
};

// Older runs named the withdrawal count "positive_dechallenge_info". It only means the drug was withdrawn:
// FAERS does not code what happened afterwards, so it is not dechallenge.
function withdrawnCount(a: CaseAggregate) {
  return a.drug_withdrawn ?? a.positive_dechallenge_info;
}

function CaseSeriesLine({ ev, drug, cite, full }: { ev: Evidence; drug: string; cite: (ids: string[]) => React.ReactNode; full: boolean }) {
  const a = ev.summary.aggregate as CaseAggregate;
  const n = a.sampled ?? 0;
  if (!n) return null;
  const withdrawn = withdrawnCount(a);
  const parts: string[] = [];
  if (a.target_not_primary_suspect != null)
    parts.push(`${a.target_not_primary_suspect} of ${n} (${Math.round((a.target_not_primary_suspect / n) * 100)}%) list ${drug.toLowerCase()} as a concomitant or secondary drug, not the primary suspect`);
  if (a.physician_or_hcp_reported != null) parts.push(`${a.physician_or_hcp_reported} reported by health professionals`);
  if (a.multiple_suspects) parts.push(`${a.multiple_suspects} name more than one suspect drug`);
  if (withdrawn != null) parts.push(`drug withdrawn in ${withdrawn} (outcome after withdrawal is not coded, so this is not dechallenge)`);
  return (
    <div className="border-b border-line px-5 py-3 text-sm text-muted">
      <p className={full ? "" : "line-clamp-1"}><span className="font-medium text-ink">Case sample ({plural(n, "report")}):</span> {parts.join(" · ")}.</p>
      {cite([ev.id])}
    </div>
  );
}

function CandidateCard({ c, cite, working, phase, drug, caseSeries }: {
  c: Candidate; cite: (ids: string[]) => React.ReactNode; working: boolean; phase: string; drug: string; caseSeries: Evidence | null;
}) {
  const s = c.stats;
  const v = c.validator_final ?? c.validator_1;
  const plain = plainStats(s);
  const [full, setFull] = useState(false);
  const toggle = (
    <button type="button" onClick={() => setFull(!full)} aria-expanded={full}
      className="ml-auto shrink-0 rounded-md px-2 py-0.5 text-xs font-medium text-accent hover:bg-paper">
      {full ? "Show less" : "Show full reasoning"}
    </button>
  );
  return (
    <article className="rounded-xl border border-line bg-card">
      <header className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-4">
        <h2 className="text-lg font-semibold">{c.pts.map((p) => titleCase(p)).join(" / ")}</h2>
        {s.sdr ? <Badge tone="signal">Statistical signal (<Abbr k="SDR" />)</Badge> : <Badge tone="refuted">No <Abbr k="SDR" /></Badge>}
        {c.dme && <Badge tone="blocked">Rare serious event<span className="sr-only"> (on AugurRx&rsquo;s own short list, not EMA&rsquo;s official list)</span></Badge>}
        {c.verdict && <span className="ml-auto"><VerdictChip v={c.verdict.final_verdict} /></span>}
        {working && !c.verdict && <span className="ml-auto text-xs text-muted">{PHASE_LABEL[phase] ?? phase.toLowerCase()}…</span>}
      </header>

      {plain && (
        <p className="border-b border-line px-5 py-3 text-sm">
          <span className="num">{plain}</span>
          <span className="text-muted"> in <Abbr k="FAERS" />, as of the frozen date.{full ? " Counts include reports listing the drug in any role (suspect or concomitant)." : ""}</span>
        </p>
      )}
      {caseSeries && <CaseSeriesLine ev={caseSeries} drug={drug} cite={cite} full={full} />}

      <div className="grid gap-4 px-5 py-4 sm:grid-cols-5">
        <Metric label="Reports (n)" value={s.a} />
        <Metric label={<Abbr k="ROR" />} value={fmt(s.ror)} sub={s.ror_lo != null ? `95% CI ${fmt(s.ror_lo)}–${fmt(s.ror_hi)}` : "n/a"} />
        <Metric label={<Abbr k="PRR" />} value={fmt(s.prr)} />
        <Metric label={<Abbr k="IC025" />} value={fmt(s.ic025)} />
        <div className="text-xs text-muted">Rule: {s.sdr_rule} {cite([c.evidence_id])}</div>
      </div>

      {v && (
        <section className="border-t border-line px-5 py-4" aria-label="Validator checklist">
          <div className="mb-1 flex items-center gap-2">
            <h3 className="text-sm font-semibold">Validator checklist <span className="font-normal text-muted">(<Abbr k="GVP" /> Module IX validation)</span></h3>
            {toggle}
          </div>
          <p className="mb-3 text-xs text-muted">
            <span aria-hidden>▲</span> supports the signal · <span aria-hidden>▼</span> argues against · <span aria-hidden>•</span> neutral · <span aria-hidden>?</span> unavailable
          </p>
          <dl className="grid gap-2 text-sm">
            {Object.entries(v.checklist).map(([k, item]) => (
              <div key={k} className="grid gap-1 sm:grid-cols-[150px_1fr]">
                <dt className="font-medium capitalize">{k.replaceAll("_", " ")}<Finding f={item.finding} /></dt>
                <dd className="text-muted"><p className={full ? "" : "line-clamp-2"}>{plainEnums(item.answer)}</p>{cite(item.evidence_ids)}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-xs text-muted">
            Label status: <span className="text-ink">{labelledLabel(v.labelled_status)}</span> · Case quality:{" "}
            <span className="text-ink">{qualityLabel(v.case_quality)}</span> · Confidence: <span className="text-ink">{capitalize(v.confidence)}</span>
          </p>
        </section>
      )}

      {c.skeptic && (
        <section className="border-t border-line bg-paper/60 px-5 py-4" aria-label="Skeptic objections">
          <div className="mb-2 flex items-center gap-2">
            <h3 className="text-sm font-semibold">Skeptic&rsquo;s objections</h3>
            {toggle}
          </div>
          {c.skeptic.objections.length === 0 && <p className="text-sm text-muted">No evidence-backed objection found.</p>}
          <ul className="space-y-3 text-sm">
            {c.skeptic.objections.map((o, i) => {
              const resp = c.validator_final?.responses_to_objections?.find((r) => r.objection_code === o.code);
              return (
                <li key={i} className="rounded-lg border border-line bg-card p-3">
                  <p><Badge tone={o.severity === "fatal" ? "blocked" : o.severity === "major" ? "signal" : "refuted"}>{reasonLabel(o.code)} · {o.severity}</Badge></p>
                  <p className={`mt-1 ${full ? "" : "line-clamp-3"}`}>{plainEnums(o.claim)}</p>
                  {cite(o.evidence_ids)}
                  {resp && (
                    <div className="mt-2 border-l-2 border-validated pl-3 text-muted">
                      <p className={full ? "" : "line-clamp-2"}><strong className="text-ink">Validator {resp.concede ? "concedes" : "responds"}:</strong> {plainEnums(resp.response)}</p>
                      {cite(resp.evidence_ids)}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
          {!!c.skeptic.dropped_without_evidence?.length && (
            <p className="mt-2 text-xs text-muted">{plural(c.skeptic.dropped_without_evidence.length, "objection")} discarded automatically for citing no evidence.</p>
          )}
        </section>
      )}

      {c.verdict && (
        <section className="border-t border-line px-5 py-4">
          <p className="text-sm"><strong>Final verdict:</strong> <VerdictChip v={c.verdict.final_verdict} />{" "}
            {c.verdict.reason_code !== "NONE" && <span className="text-muted">Reason: {reasonLabel(c.verdict.reason_code)}</span>}</p>
          {v?.rationale && <div className={full ? "" : "line-clamp-3"}><RichText text={v.rationale} className="mt-2 text-sm text-muted" /></div>}
          {c.verdict.overrides.map((o, i) => (
            <p key={i} className="mt-2 rounded bg-signal-soft p-2 text-xs text-signal">Rule check override: {plainEnums(o)}</p>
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
          ? <>Grounding check passed: {plural(g.claims_checked, "claim")} traced to the evidence ledger; no evidence or date after the as-of date; ledger hash chain {g.ledger_chain_valid ? "intact" : "BROKEN"}.</>
          : <>Grounding check FAILED — this report is blocked from approval. {g?.failures.slice(0, 3).join(" · ")}</>}
      </div>
      <h3 className="text-lg font-semibold">{plainEnums(r.title)}</h3>
      <p className="mt-2">{plainEnums(r.summary.text)}{cite(r.summary.evidence_ids)}</p>
      {r.key_numbers.length > 0 && (
        <dl className="my-4 grid gap-3 sm:grid-cols-3">
          {r.key_numbers.map((k, i) => {
            const shown = roundLongDecimals(k.value);
            return (
              <div key={i} className="rounded-lg border border-line p-3">
                <dt className="text-xs text-muted">{k.label}</dt>
                <dd className="num font-mono text-lg">
                  <span title={shown !== k.value ? `Exact: ${k.value}` : undefined}>{shown}</span>{cite([k.evidence_id])}
                </dd>
              </div>
            );
          })}
        </dl>
      )}
      <div className="mt-4 rounded-lg border-l-4 border-signal bg-signal-soft/50 p-3">
        <h4 className="text-xs font-semibold uppercase tracking-wide text-signal">Recommended action</h4>
        <p className="mt-1 text-sm">{plainEnums(r.recommended_action)}</p>
      </div>
      <details className="group mt-4 rounded-lg border border-line">
        <summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium text-accent">
          <span className="group-open:hidden">Read the full report ({plural(r.sections.length, "section")} + limitations) ▾</span>
          <span className="hidden group-open:inline">Hide the full report ▴</span>
        </summary>
        <div className="border-t border-line px-4 pb-4">
          {r.sections.map((s, i) => (
            <div key={i} className="mt-4">
              <h4 className="font-semibold">{plainEnums(s.heading)}</h4>
              {s.paragraphs.map((p, j) => <p key={j} className="mt-1 text-sm leading-relaxed">{plainEnums(p.text)}{cite(p.evidence_ids)}</p>)}
            </div>
          ))}
          <h4 className="mt-4 font-semibold">Limitations</h4>
          <ul className="list-disc pl-5 text-sm text-muted">{r.limitations.map((l, i) => <li key={i}>{plainEnums(l)}</li>)}</ul>
        </div>
      </details>
    </section>
  );
}

// The verdict the human is agreeing or disagreeing with: the focus candidate's, else one shared by every decided candidate.
function runVerdict(run: Run): string | undefined {
  const main = mainCandidate(run);
  if (main?.verdict) return main.verdict.final_verdict;
  const vs = [...new Set(run.candidates.filter((c) => c.verdict).map((c) => c.verdict!.final_verdict))];
  return vs.length === 1 ? vs[0] : undefined;
}

// For scoring, "needs more data" counts as "a real risk worth follow-up" (as in the backtest's follow-up metric).
type Call = "risk" | "no_risk";
function verdictCall(v: string | undefined): Call | null {
  if (v === "VALIDATED_SIGNAL" || v === "NEEDS_MORE_DATA") return "risk";
  if (v === "NOT_A_NEW_SIGNAL") return "no_risk";
  return null;
}

const DECISION_TEXT: Record<string, { approve: string; reject: string }> = {
  VALIDATED_SIGNAL: { approve: "Approve: I agree it's a real new risk to assess", reject: "Reject: I disagree, it's not a new risk" },
  NEEDS_MORE_DATA: { approve: "Approve: I agree it's a possible new risk worth follow-up", reject: "Reject: I disagree, no follow-up is needed" },
  NOT_A_NEW_SIGNAL: { approve: "Approve: I agree it's not a new risk", reject: "Reject: I disagree, it's a real new risk" },
};

function DecisionForm({ run, onDone }: { run: Run; onDone: (r: Run) => void }) {
  const [name, setName] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState<null | "approve" | "reject">(null);
  const blocked = run.candidates.some((c) => c.grounding && !c.grounding.passed);
  const noName = !name.trim();
  const verdict = runVerdict(run);
  const text = (verdict && DECISION_TEXT[verdict]) || { approve: "Approve the assessment", reject: "Reject: I disagree with the assessment" };
  async function send(decision: "approve" | "reject") {
    setMsg(null);
    setBusy(decision);
    try {
      const r = await fetch(`/api/runs/${run.id}/decision`, {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ reviewer: name, decision, note }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) {
        setMsg(typeof d.detail === "string" ? d.detail : "Could not record the decision. Please check your name and try again.");
        return;
      }
      onDone(d);
    } catch {
      setMsg("Could not reach the server. Please try again.");
    } finally {
      setBusy(null);
    }
  }
  return (
    <section id="decision" className="scroll-mt-24 rounded-xl border-2 border-ink bg-card p-5" aria-labelledby="decision-h">
      <h2 id="decision-h" className="text-lg font-semibold">Human decision</h2>
      <p className="text-sm text-muted">The agent recommends; a named reviewer decides. Your decision is written to the audit trail with the ledger&rsquo;s hash.</p>
      {verdict && (
        <p className="mt-2 text-sm">
          AugurRx&rsquo;s call: <VerdictChip v={verdict} />{" "}
          <span className="text-muted">Approve if you agree with it, reject if you don&rsquo;t. Your answer is scored against the regulator afterwards.</span>
        </p>
      )}
      <div className="mt-3 grid gap-3 sm:grid-cols-[220px_1fr]">
        <label className="text-sm">
          <span className="mb-1 block font-medium">Reviewer name</span>
          <input id="reviewer" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" maxLength={80}
            aria-describedby={noName ? "decision-hint" : undefined}
            className="w-full rounded-lg border border-field bg-paper px-3 py-2 text-sm" />
        </label>
        <label className="text-sm">
          <span className="mb-1 block font-medium">Note <span className="font-normal text-muted">(optional)</span></span>
          <input id="note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={500}
            className="w-full rounded-lg border border-field bg-paper px-3 py-2 text-sm" />
        </label>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button disabled={noName || blocked || !!busy} onClick={() => send("approve")} aria-busy={busy === "approve"}
          aria-describedby={noName ? "decision-hint" : blocked ? "decision-blocked" : undefined}
          className="rounded-lg bg-validated px-4 py-2 text-sm font-medium text-on-fill disabled:opacity-40">
          {busy === "approve" ? "Recording approval…" : text.approve}
        </button>
        <button disabled={noName || !!busy} onClick={() => send("reject")} aria-busy={busy === "reject"}
          aria-describedby={noName ? "decision-hint" : undefined}
          className="rounded-lg border border-field px-4 py-2 text-sm font-medium disabled:opacity-40">
          {busy === "reject" ? "Recording rejection…" : text.reject}
        </button>
        {noName && <p id="decision-hint" className="text-xs text-muted">Enter your name to approve or reject — decisions are signed.</p>}
      </div>
      {blocked && <p id="decision-blocked" className="mt-2 text-xs text-blocked">Approval is disabled: a report failed the grounding check (fail-closed).</p>}
      {msg && <p role="alert" className="mt-2 text-sm text-blocked">{msg}</p>}
    </section>
  );
}

function truthCall(truth: string): Call | null {
  return truth === "positive" ? "risk" : truth === "negative" ? "no_risk" : null;
}

const CALL_TEXT: Record<Call, string> = { risk: "a real new risk", no_risk: "not a new risk" };

function Mark({ ok }: { ok: boolean | null }) {
  if (ok === null) return null;
  return ok
    ? <span className="text-validated"><span aria-hidden>✓</span> matched the regulator</span>
    : <span className="text-blocked"><span aria-hidden>✗</span> differed from the regulator</span>;
}

function DecisionRecord({ run }: { run: Run }) {
  const d = run.decision!;
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const reveal = async () => {
    setErr(null);
    setBusy(true);
    try {
      const r = await fetch(`/api/samples/${encodeURIComponent(run.label ?? "")}/outcome?run_id=${encodeURIComponent(run.id)}`);
      if (!r.ok) {
        setErr(await serverDetail(r, r.status === 409 ? "The outcome is revealed only after a recorded decision." : "Outcome not available."));
        return;
      }
      setOutcome(await r.json());
    } catch {
      setErr("Could not reach the server. Please try again.");
    } finally {
      setBusy(false);
    }
  };
  const lead = outcome ? Math.round((Date.parse(outcome.date) - Date.parse(run.as_of)) / (1000 * 60 * 60 * 24 * 30.44)) : null;
  const verdict = runVerdict(run);
  const agentCall = verdictCall(verdict);
  // Approve = the agent's call; reject = the opposite.
  const humanCall: Call | null = agentCall && (d.decision === "approve" ? agentCall : agentCall === "risk" ? "no_risk" : "risk");
  const truth = outcome ? truthCall(outcome.truth) : null;
  const agentOk = truth && agentCall ? agentCall === truth : null;
  const humanOk = truth && humanCall ? humanCall === truth : null;
  return (
    <section id="decision" className="scroll-mt-24 rounded-xl border border-line bg-card p-5" aria-labelledby="audit-h">
      <h2 id="audit-h" className="text-lg font-semibold">Audit record</h2>
      <p className="text-sm">
        <strong>{d.decision === "approve" ? "Approved" : "Rejected"}</strong> by {d.reviewer} on <span className="num">{humanDateTime(d.at)}</span>
        {d.note && <> — &ldquo;{d.note}&rdquo;</>}
      </p>
      <p className="mt-1 break-all text-xs text-muted">Ledger head hash: <span className="font-mono">{d.ledger_head}</span></p>
      {run.label && !outcome && (
        <button onClick={reveal} disabled={busy} aria-busy={busy}
          className="mt-4 rounded-lg bg-ink px-4 py-2 text-sm font-medium text-paper disabled:opacity-50">
          {busy ? "Revealing…" : "Reveal what regulators actually did →"}
        </button>
      )}
      {err && <p role="alert" className="mt-2 text-sm text-blocked">{err}</p>}
      {outcome && (
        <div className="mt-4 space-y-4">
          <dl className="grid gap-3 sm:grid-cols-3" aria-label="Scorecard">
            <div className="rounded-lg border border-line p-3">
              <dt className="text-xs text-muted">AugurRx</dt>
              <dd className="mt-1 font-semibold">{verdictLabel(verdict)}</dd>
              {agentCall && <dd className="text-xs text-muted">Called it {CALL_TEXT[agentCall]}</dd>}
              <dd className="mt-1 text-sm font-medium"><Mark ok={agentOk} /></dd>
            </div>
            <div className="rounded-lg border border-line p-3">
              <dt className="text-xs text-muted">You ({d.reviewer})</dt>
              <dd className="mt-1 font-semibold">{d.decision === "approve" ? "Approved" : "Rejected"}</dd>
              {humanCall && (
                <dd className="text-xs text-muted">
                  {d.decision === "approve" ? "Agreed" : "Disagreed"}: your answer was {CALL_TEXT[humanCall]}
                </dd>
              )}
              <dd className="mt-1 text-sm font-medium"><Mark ok={humanOk} /></dd>
            </div>
            <div className="rounded-lg border-2 border-signal bg-signal-soft p-3">
              <dt className="text-xs text-muted">Regulators</dt>
              <dd className="mt-1 font-semibold">
                {outcome.truth === "positive" ? "Confirmed it's a side effect" : "Found no causal link"}
              </dd>
              <dd className="num text-xs text-muted">{humanDate(outcome.date)}</dd>
            </div>
          </dl>
          {verdict === "NEEDS_MORE_DATA" && (
            <p className="text-xs text-muted">
              Scoring note: &ldquo;needs more data&rdquo; counts as &ldquo;a real risk worth follow-up&rdquo;, so it matches a confirmed side
              effect and differs from a &ldquo;no causal link&rdquo; outcome (the same rule as the backtest&rsquo;s follow-up metric).
            </p>
          )}
          <div className="rounded-lg border border-line bg-paper p-4">
            <p className="text-sm font-semibold">What happened next ({humanDate(outcome.date)}):</p>
            <p className="mt-1 text-sm">{outcome.summary}</p>
            {lead !== null && lead > 0 && (
              <p className="mt-2 text-sm">
                This investigation was frozen at {humanDate(run.as_of)}: <strong className="num">{plural(lead, "month")}</strong> before that regulatory conclusion.
              </p>
            )}
            <a href={outcome.source} target="_blank" rel="noreferrer" className="mt-2 inline-block text-xs text-accent underline">
              Source<span className="sr-only"> (opens in a new tab)</span>
            </a>
          </div>
        </div>
      )}
    </section>
  );
}

function LedgerPanel({ ledger, onOpen }: { ledger: Evidence[]; onOpen: OpenEvidence }) {
  return (
    <aside aria-label="Evidence ledger" className="rounded-xl border border-line bg-card p-4 lg:sticky lg:top-20 lg:max-h-[75vh] lg:overflow-auto">
      <h2 className="text-sm font-semibold">Evidence ledger</h2>
      <p className="mb-3 text-xs text-muted">Every tool call, hash-chained. Click to inspect the raw request.</p>
      <ol className="space-y-1.5">
        {ledger.map((e) => (
          <li key={e.id}>
            <button onClick={(ev) => onOpen(e.id, ev.currentTarget)} className="w-full rounded-lg px-2 py-1.5 text-left text-xs hover:bg-paper">
              <span className="font-mono font-medium text-accent">{e.id}</span>{" "}
              <span>{e.tool.replaceAll("_", " ")}</span>
              <span className="block text-muted">
                as of {humanDate(e.as_of)}{e.evidence_date ? ` · dated ${humanDate(e.evidence_date)}` : ""}{e.cached ? " · cached" : ""}
              </span>
              <span className="block font-mono text-[10px] text-muted">#{e.hash.slice(0, 12)}</span>
            </button>
          </li>
        ))}
      </ol>
    </aside>
  );
}

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

function EvidenceDrawer({ ev, onClose, returnFocus }: { ev: Evidence; onClose: () => void; returnFocus: React.RefObject<HTMLElement | null> }) {
  const panel = useRef<HTMLDivElement>(null);
  const closeBtn = useRef<HTMLButtonElement>(null);

  // Focus Close on open, lock body scroll, restore focus to the opener on close.
  useEffect(() => {
    closeBtn.current?.focus();
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const opener = returnFocus.current;
    return () => {
      document.body.style.overflow = prevOverflow;
      if (opener && document.contains(opener)) opener.focus();
    };
  }, [returnFocus]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key !== "Tab" || !panel.current) return;
      const els = Array.from(panel.current.querySelectorAll<HTMLElement>(FOCUSABLE));
      if (!els.length) return;
      const first = els[0];
      const last = els[els.length - 1];
      const inside = panel.current.contains(document.activeElement);
      if (e.shiftKey && (document.activeElement === first || !inside)) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && (document.activeElement === last || !inside)) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-30 flex justify-end bg-black/30" onClick={onClose}>
      <div ref={panel} role="dialog" aria-modal="true" aria-labelledby="evidence-h"
        className="h-full w-full max-w-xl overflow-auto overscroll-contain bg-card p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between gap-3">
          <h2 id="evidence-h" className="text-lg font-semibold"><span className="font-mono">{ev.id}</span> · {ev.tool}</h2>
          <button ref={closeBtn} onClick={onClose} className="rounded-lg border border-field px-3 py-1 text-sm">Close</button>
        </div>
        <dl className="mt-4 space-y-2 text-sm">
          <Row k="As of" v={humanDate(ev.as_of)} />
          <Row k="Evidence date" v={humanDate(ev.evidence_date)} />
          <Row k="Fetched" v={`${humanDateTime(ev.fetched_at)}${ev.cached ? " (served from cache)" : ""}`} />
          <Row k="Response SHA-256" v={ev.response_sha256} mono />
          <Row k="Entry hash" v={ev.hash} mono />
          <Row k="Previous hash" v={ev.prev_hash || "(first entry)"} mono />
        </dl>
        <a href={ev.source_url} target="_blank" rel="noreferrer" className="mt-3 inline-block break-all text-xs text-accent underline">{ev.source_url}</a>
        {CASE_SERIES_TOOLS.has(ev.tool) && ev.summary?.aggregate && <CaseAggregateTable a={ev.summary.aggregate as CaseAggregate} />}
        <h3 className="mt-5 text-sm font-semibold">Request</h3>
        <pre className="mt-1 overflow-auto rounded-lg bg-paper p-3 text-xs">{JSON.stringify(ev.request, null, 2)}</pre>
        <h3 className="mt-4 text-sm font-semibold">Recorded result</h3>
        <pre className="mt-1 max-h-[50vh] overflow-auto rounded-lg bg-paper p-3 text-xs">{JSON.stringify(ev.summary, null, 2)}</pre>
      </div>
    </div>
  );
}

const AGG_LABEL: [keyof CaseAggregate, string][] = [
  ["sampled", "Reports sampled"],
  ["serious", "Serious"],
  ["physician_or_hcp_reported", "Reported by health professionals"],
  ["target_not_primary_suspect", "Drug not the primary suspect (concomitant or other role)"],
  ["multiple_suspects", "More than one suspect drug"],
  ["possible_duplicates", "Possible duplicates"],
];

function CaseAggregateTable({ a }: { a: CaseAggregate }) {
  const withdrawn = withdrawnCount(a);
  return (
    <>
      <h3 className="mt-5 text-sm font-semibold">Case sample in plain words</h3>
      <dl className="mt-1 space-y-1 text-sm">
        {AGG_LABEL.filter(([k]) => a[k] != null).map(([k, label]) => <Row key={k} k={label} v={String(a[k])} />)}
        {withdrawn != null && <Row k="Drug withdrawn" v={`${withdrawn} (outcome after withdrawal is not coded in FAERS, so this is not dechallenge)`} />}
      </dl>
      {a.positive_dechallenge_info != null && a.drug_withdrawn == null && (
        <p className="mt-1 text-xs text-muted">This older run stored the withdrawal count as &ldquo;positive_dechallenge_info&rdquo;; it means only that the drug was withdrawn.</p>
      )}
    </>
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

function Metric({ label, value, sub }: { label: React.ReactNode; value: string | number; sub?: string }) {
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

const FINDING_GLYPH: Record<string, string> = { supports_signal: "▲", against_signal: "▼", neutral: "•", unavailable: "?" };
const FINDING_TEXT: Record<string, string> = { supports_signal: "supports the signal", against_signal: "argues against", neutral: "neutral", unavailable: "unavailable" };

function Finding({ f }: { f: string }) {
  if (!FINDING_GLYPH[f]) return null;
  return (
    <span className="ml-1 text-muted" title={FINDING_TEXT[f]}>
      <span aria-hidden>{FINDING_GLYPH[f]}</span>
      <span className="sr-only"> ({FINDING_TEXT[f]})</span>
    </span>
  );
}
