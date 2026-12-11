import { verdictLabel } from "./format";

export function VerdictChip({ v }: { v: string }) {
  const map: Record<string, string> = {
    VALIDATED_SIGNAL: "bg-validated-soft text-validated",
    NOT_A_NEW_SIGNAL: "bg-refuted-soft text-refuted",
    NEEDS_MORE_DATA: "bg-signal-soft text-signal",
  };
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${map[v] ?? "bg-refuted-soft"}`}>{verdictLabel(v)}</span>;
}
