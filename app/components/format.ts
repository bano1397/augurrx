// Display helpers: plain-language labels for model enums, number rounding, title-casing.

export const VERDICT_LABEL: Record<string, string> = {
  VALIDATED_SIGNAL: "Validated signal",
  NOT_A_NEW_SIGNAL: "Not a new signal",
  NEEDS_MORE_DATA: "Needs more data",
};

export const LABELLED_LABEL: Record<string, string> = {
  NOT_LABELLED: "Not in label",
  LABELLED_SAME: "Already labelled",
  LABELLED_RELATED: "Related term labelled",
  UNKNOWN: "Unknown",
};

export const QUALITY_LABEL: Record<string, string> = {
  GOOD: "Good",
  MODERATE: "Moderate",
  POOR: "Poor",
  UNKNOWN: "Unknown",
};

// Reason codes (final verdict) and Skeptic objection codes share one vocabulary.
export const REASON_LABEL: Record<string, string> = {
  NONE: "None",
  LABELLED: "Already in the label",
  NOTORIETY: "Publicity-driven reporting",
  INDICATION: "Explained by the treated condition",
  CO_SUSPECT: "Other suspect drugs",
  DUPLICATES: "Duplicate reports",
  SMALL_N: "Too few reports",
  PROTOPATHIC: "Symptom preceded the drug",
  SCREENING: "Screening effect",
  INSUFFICIENT_DATA: "Insufficient data",
};

export const PHASE_LABEL: Record<string, string> = {
  VALIDATE: "Validator checking the evidence",
  CHALLENGE: "Skeptic challenging the signal",
  RESOLVE: "Validator answering objections",
  VERDICT: "Rule check on the verdict",
  WRITE: "Writing the grounded report",
};

function humanize(code: string) {
  const s = code.replaceAll("_", " ").toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export const verdictLabel = (v?: string | null) => (v ? VERDICT_LABEL[v] ?? humanize(v) : "—");
export const labelledLabel = (v?: string | null) => (v ? LABELLED_LABEL[v] ?? humanize(v) : "—");
export const qualityLabel = (v?: string | null) => (v ? QUALITY_LABEL[v] ?? humanize(v) : "—");
export const reasonLabel = (v?: string | null) => (v ? REASON_LABEL[v] ?? humanize(v) : "—");

// Replace raw verdict / label-status enums that leak into model prose with plain words.
const PROSE_ENUMS: [RegExp, string][] = [
  ...Object.entries(VERDICT_LABEL),
  ...Object.entries(LABELLED_LABEL).filter(([k]) => k !== "UNKNOWN"),
].map(([k, v]) => [new RegExp(`\\b${k}\\b`, "g"), v.toLowerCase()]);

export function plainEnums(text: string | null | undefined): string {
  if (!text) return "";
  return PROSE_ENUMS.reduce((t, [re, v]) => t.replace(re, v), text);
}

// Round decimals with 3+ fractional digits (e.g. "4.9483" -> "4.95") for display tiles only.
export function roundLongDecimals(s: string): string {
  return s.replace(/-?\d+\.\d{3,}/g, (m) => Number(m).toFixed(2));
}

export function fmt(x: number | null | undefined) {
  return x == null ? "—" : Math.abs(x) >= 100 ? x.toFixed(0) : x.toFixed(2);
}

const SMALL_WORDS = new Set(["a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "with", "vs"]);

// Title-case MedDRA-style terms. Only whitespace, hyphens, slashes, commas and brackets start a
// new word, so apostrophes stay lowercase ("Fournier's", not "Fournier'S").
export function titleCase(s: string | null | undefined): string {
  if (!s) return "";
  let index = 0;
  return s.toLowerCase().replace(/[a-z0-9][a-z0-9'’]*/g, (w: string, offset: number, all: string) => {
    const i = index++;
    const prev = offset > 0 ? all[offset - 1] : " ";
    if (!/[\s\-/,(\[]/.test(prev)) return w;
    if (i > 0 && SMALL_WORDS.has(w)) return w;
    return w.charAt(0).toUpperCase() + w.slice(1);
  });
}

// Keep short all-caps acronyms (e.g. "GERD", "NAION") when title-casing already-mixed-case text.
export function titleCaseKeepAcronyms(s: string | null | undefined): string {
  if (!s) return "";
  const tc = titleCase(s);
  if (s === s.toUpperCase()) return tc; // input was all caps: nothing to preserve
  const acr = new Set(s.match(/\b[A-Z]{2,6}\b/g) ?? []);
  return tc.replace(/\b[A-Za-z]{2,6}\b/g, (w) => (acr.has(w.toUpperCase()) ? w.toUpperCase() : w));
}

export function capitalize(s: string) {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2024-09-30" -> "30 Sep 2024" (UTC, so no off-by-one from local time zones).
// Partial dates keep their precision: "2024-07" -> "Jul 2024", "2024" -> "2024".
export function humanDate(iso: string | null | undefined) {
  if (!iso) return "—";
  const s = String(iso).trim();
  const ym = s.match(/^(\d{4})-(\d{2})$/);
  if (ym) return `${MONTHS[Number(ym[2]) - 1] ?? ym[2]} ${ym[1]}`;
  if (/^\d{4}$/.test(s)) return s;
  if (/^\d{8}$/.test(s)) return humanDate(`${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}`); // FAERS "20240930"
  if (!/^\d{4}-\d{2}-\d{2}/.test(s)) return s;
  const d = new Date(`${s.slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return s;
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
}

// "2026-12-12T14:05:09Z" -> "12 Dec 2026, 14:05 UTC".
export function humanDateTime(iso: string | null | undefined) {
  if (!iso) return "—";
  if (!/T\d{2}:\d{2}/.test(iso)) return humanDate(iso);
  const d = new Date(/(Z|[+-]\d{2}:?\d{2})$/i.test(iso) ? iso : `${iso}Z`); // naive timestamps are UTC
  if (Number.isNaN(d.getTime())) return humanDate(iso);
  const hh = String(d.getUTCHours()).padStart(2, "0");
  const mm = String(d.getUTCMinutes()).padStart(2, "0");
  return `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}, ${hh}:${mm} UTC`;
}

// Replace ISO dates inside free text ("as of 2024-09-30") with the display style.
export function humanDatesIn(text: string) {
  return text.replace(/\b\d{4}-\d{2}-\d{2}\b/g, (m) => humanDate(m));
}

// plural(1, "month") -> "1 month"; plural(8, "month") -> "8 months".
export function plural(n: number, word: string, many?: string) {
  return `${n.toLocaleString("en-US")} ${n === 1 ? word : many ?? `${word}s`}`;
}

function roundCount(x: number) {
  return x < 10 ? x.toFixed(1).replace(/\.0$/, "") : Math.round(x).toLocaleString("en-US");
}

function roundRatio(x: number) {
  return x < 10 ? x.toFixed(1).replace(/\.0$/, "") : Math.round(x).toString();
}

// "32 reports vs ~4.9 expected — reported 6.5× more often than with other drugs"
export function plainStats(s: { a?: number; expected?: number; ror?: number } | null | undefined): string | null {
  if (!s || s.a == null || s.expected == null) return null;
  const n = `${s.a.toLocaleString("en-US")} report${s.a === 1 ? "" : "s"} vs ~${roundCount(s.expected)} expected`;
  const ror = s.ror;
  if (ror == null || !Number.isFinite(ror) || ror <= 0) return n;
  if (ror >= 0.9 && ror <= 1.1) return `${n} — reported about as often as with other drugs`;
  if (ror > 1) return `${n} — reported ${roundRatio(ror)}× more often than with other drugs`;
  return `${n} — reported ${roundRatio(1 / ror)}× less often than with other drugs`;
}
