import type { Metadata } from "next";

// The run page is a client component, so per-run metadata is set in the browser (document.title).
// This gives link previews a good generic title and description.
export const metadata: Metadata = {
  title: "Drug-safety investigation — AugurRx",
  description:
    "A point-in-time drug-safety investigation: FDA adverse-event statistics, label, literature and case review, a Skeptic agent's objections, a grounded report and a human decision.",
  openGraph: {
    type: "article",
    siteName: "AugurRx",
    title: "Drug-safety investigation — AugurRx",
    description:
      "Was it a real new side effect? See the evidence as it stood on the date, decide, then reveal what regulators concluded.",
    // A segment-level openGraph object replaces the root one, so name the shared image explicitly.
    images: [{ url: "/opengraph-image.png", width: 1200, height: 630, alt: "AugurRx: drug-safety signals, proven on history" }],
  },
  twitter: {
    card: "summary_large_image",
    title: "Drug-safety investigation — AugurRx",
    description:
      "Was it a real new side effect? See the evidence as it stood on the date, decide, then reveal what regulators concluded.",
    images: ["/opengraph-image.png"],
  },
};

export default function RunLayout({ children }: { children: React.ReactNode }) {
  return children;
}
