import { Abbr } from "../components/Abbr";

export const metadata = { title: "Methods & limits — AugurRx" };

export default function Methods() {
  return (
    <article className="prose-sm max-w-3xl space-y-6 leading-relaxed">
      <h1 className="text-3xl font-semibold tracking-tight">Methods &amp; limits</h1>

      <section>
        <h2 className="text-xl font-semibold">What AugurRx does</h2>
        <p className="mt-2 text-muted">
          AugurRx supports the <em>signal validation</em> step that EU Good Pharmacovigilance Practice (GVP Module IX) requires of
          drug-safety teams. It does not diagnose patients and does not make regulatory decisions: a named human reviewer approves
          or rejects every assessment.
        </p>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Point-in-time data (the temporal firewall)</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
          <li><strong><Abbr k="FAERS" /></strong> (openFDA): every count is restricted to reports with <code>receivedate ≤ as-of</code>.
            Drug counts include reports that list the drug in any role (suspect or concomitant); each run shows, from its case
            sample, the share of reports where the drug is not the primary suspect.</li>
          <li><strong>US labels</strong>: the latest Drugs@FDA label PDF dated on or before the as-of date, for every application of
            the drug. These US labels serve as the reference safety information for &ldquo;is it already labelled?&rdquo;.</li>
          <li><strong>Literature</strong>: PubMed records added on or before the as-of date; papers whose earliest known date is later are dropped.</li>
          <li>Tools are bound to the run&rsquo;s date — the AI cannot request a later one — and the grounding check rejects any report that mentions a later date or cites later evidence.</li>
        </ul>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Statistics (deterministic code, never the AI)</h2>
        <p className="mt-2 text-muted">
          Reporting odds ratio with 95% CI, proportional reporting ratio with Yates χ², and the BCPNN information component (IC025,
          Norén 2013 approximation). Default signal rule (EudraVigilance-style): ROR lower 95% bound &gt; 1 and n ≥ 5. Rare serious
          events on our own short curated list (not EMA&rsquo;s official Designated or Important Medical Event lists) get
          case review even with fewer reports.
        </p>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Agents</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
          <li><strong>Validator</strong> (Claude Opus 5.5): a seven-item checklist — label, strength, seriousness, case quality, confounders, literature, plausibility — each answer citing evidence ids.
            In the case sample, FAERS &ldquo;drug withdrawn&rdquo; is reported only as a withdrawal: the outcome after withdrawal is
            not coded, so it is never presented as (positive) dechallenge.</li>
          <li><strong>Skeptic</strong> (Claude Opus 5.5): may only raise typed objections (notoriety, confounding by indication, labelled, co-suspect, duplicates, small n, protopathic bias, screening bias) and each must cite evidence, or it is discarded automatically.</li>
          <li><strong>Rule check</strong> (code): the final verdict must be consistent with the evidence — e.g. an event already in the label cannot be a new signal.</li>
          <li><strong>Writer</strong> (Claude Opus 5.5) + <strong>grounding check</strong> (code): every number must appear in the evidence it cites; failures are rewritten once, then blocked from approval.</li>
        </ul>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Limitations</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
          <li>Spontaneous reports are subject to under-reporting, stimulated reporting and duplicates; disproportionality cannot establish causality.</li>
          <li>US data only. Signals driven by EU data (e.g. pseudoephedrine and PRES/RCVS) can be missed.</li>
          <li>Counts include reports where the drug is only concomitant, which can dilute or inflate a signal; the case sample shows how often that happens.</li>
          <li>&ldquo;Point-in-time&rdquo; uses FDA receipt dates in today&rsquo;s database; a report received before the as-of date but published later is still counted.</li>
          <li>MedDRA hierarchies are licensed, so we work at preferred-term level; synonym grouping is approximate.</li>
          <li>The rule &ldquo;already labelled &rArr; not a new signal&rdquo; can miss new aspects of a known risk (greater severity, a new tumour type), which GVP Module IX still treats as signals. In the thyroid example the US C-cell tumour warning does not cover papillary cancer, so AugurRx reaches EMA&rsquo;s conclusion for a different reason.</li>
          <li>Brand names shown for label applications come from today&rsquo;s Drugs@FDA product list; the label text itself is the version in force on the as-of date.</li>
          <li>Large language models may know later outcomes from training. We measure this with a blinded mode and report it on the Backtest page.</li>
        </ul>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Worked example: what &ldquo;8 months&rdquo; means</h2>
        <p className="mt-2 text-muted">
          For semaglutide and NAION (sudden vision loss), statistics first crossed the threshold in the quarter ending 30 Sep 2024,
          after a <em>JAMA Ophthalmology</em> cohort study (published online 3 Jul 2024) made the question public. AugurRx validated
          the signal with data frozen at 30 Sep 2024, 8 months before EMA&rsquo;s safety committee concluded on 6 Jun 2025 that it is
          a very rare side effect. That is validation of a public signal, not early detection; validating a signal (worth formal
          assessment) is not the same as confirming it.
        </p>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Prior art and credits</h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
          <li>Harpaz R. et al., &ldquo;A time-indexed reference standard of adverse drug reactions&rdquo;, <em>Scientific Data</em> 2014 (CC0) — our backtest reference set (FDA label changes and curated negative controls; the negatives are reference-set controls, not regulator decisions).</li>
          <li>The open-source <em>prodrome</em> project measures signal-to-label latency of statistical criteria point-in-time; AugurRx differs by backtesting an agent&rsquo;s validation judgment.</li>
          <li>Data: openFDA (FDA), PubMed (NLM). Built with Claude Opus 5.5 and Claude Code; research and design before the event, all code written during Agent Stack 48 (11–13 Dec 2026).</li>
        </ul>
      </section>
    </article>
  );
}
