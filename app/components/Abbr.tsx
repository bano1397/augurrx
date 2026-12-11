import type { ReactNode } from "react";

export const GLOSSARY = {
  ROR: "Reporting odds ratio: how much more often this event is reported with the drug than with all other drugs",
  PRR: "Proportional reporting ratio: the event's share of the drug's reports vs its share of all other reports",
  IC025: "Lower bound of the information component (Bayesian disproportionality); above 0 suggests a signal",
  SDR: "Signal of disproportionate reporting: the statistical rule was met",
  FAERS: "FDA Adverse Event Reporting System",
  GVP: "EU Good Pharmacovigilance Practice",
} as const;

export function Abbr({ k, children }: { k: keyof typeof GLOSSARY; children?: ReactNode }) {
  return (
    <abbr title={GLOSSARY[k]} className="cursor-help underline decoration-dotted decoration-1 underline-offset-2">
      {children ?? k}
    </abbr>
  );
}
