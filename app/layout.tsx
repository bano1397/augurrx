import type { Metadata } from "next";
import { Inter, IBM_Plex_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";
import { Abbr } from "./components/Abbr";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const plex = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-plex-mono" });

const DESCRIPTION =
  "AI that checks whether a reported drug side effect is a real new risk, using only the data available at the time. " +
  "Claude agents validate FDA adverse-event signals point-in-time, a Skeptic agent argues back, every number is traced to " +
  "its source, and a human decides. Backtested on a published reference set of label changes and negative controls.";

export const metadata: Metadata = {
  metadataBase: new URL("https://augurrx.vercel.app"),
  title: "AugurRx — drug-safety signals, proven on history",
  description: DESCRIPTION,
  applicationName: "AugurRx",
  openGraph: {
    type: "website",
    siteName: "AugurRx",
    title: "AugurRx — drug-safety signals, proven on history",
    description: DESCRIPTION,
    locale: "en_US",
  },
  twitter: {
    card: "summary_large_image",
    title: "AugurRx — drug-safety signals, proven on history",
    description: DESCRIPTION,
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${plex.variable}`}>
      <body className="min-h-screen font-sans antialiased">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:p-2">Skip to content</a>
        <header className="border-b border-line bg-card/80 backdrop-blur sticky top-0 z-20">
          <nav className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3" aria-label="Main">
            <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
              <span aria-hidden className="inline-block h-5 w-5 rounded-full border-2 border-signal" />
              AugurRx
            </Link>
            <span className="hidden text-sm text-muted sm:inline">Drug-safety signals, proven on history</span>
            <div className="ml-auto flex gap-4 text-sm">
              <Link href="/" className="hover:underline">Investigate</Link>
              <Link href="/backtest" className="hover:underline">Backtest</Link>
              <Link href="/methods" className="hover:underline">Methods &amp; limits</Link>
            </div>
          </nav>
        </header>
        <main id="main" className="mx-auto max-w-6xl px-4 py-8">{children}</main>
        <footer className="mx-auto max-w-6xl px-4 pb-10 pt-4 text-xs leading-relaxed text-muted">
          Decision support for drug-safety professionals, not medical advice. <Abbr k="FAERS" /> data via openFDA: &ldquo;Do not rely on
          openFDA to make decisions regarding medical care.&rdquo; Spontaneous reports cannot establish causality. MIT licensed ·
          Built by Shehar Bano for Agent Stack 48.
        </footer>
      </body>
    </html>
  );
}
