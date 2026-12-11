# AugurRx — drug-safety signals, proven on history

[![CI](https://github.com/bano1397/augurrx/actions/workflows/ci.yml/badge.svg)](https://github.com/bano1397/augurrx/actions/workflows/ci.yml)
[![Wellknown status](https://wellknown.network/agents/augurrx/badge.svg)](https://wellknown.network/agents/augurrx)

**AugurRx is an AI agent for pharmacovigilance.** It screens FDA adverse-event reports *as of any past or present date*,
validates each statistical signal against the drug label, the literature and the individual case reports, lets a
**Skeptic** agent attack it, and writes a report whose numbers and citations are checked against a hash-chained
evidence ledger. A named human approves or rejects. For historical cases you can then **reveal what regulators actually
decided**.

Built solo by **Shehar Bano** for LabLab's *Agent Stack 48* (11–13 Dec 2026). Track: Specialized AI Agents
(fits Human+Tech Week's *Healthspan* and *Human+AI Collaboration & Trust* themes).

- **Live demo:** https://augurrx.vercel.app — open any of the three cases instantly (saved real runs, no AI cost)
- **Demo video:** _link added at submission_
- **MCP endpoint (for other AI agents):** `POST https://augurrx.vercel.app/api/mcp` · A2A card: https://augurrx.vercel.app/.well-known/agent-card.json

![AugurRx investigation: semaglutide and NAION, knowledge frozen at 2024-09-30](docs/screenshots/run.png)

| Home | Backtest |
|---|---|
| ![Home](docs/screenshots/home.png) | ![Backtest](docs/screenshots/backtest.png) |

---

## Why

Drug makers and safety-outsourcing firms are legally required to detect and validate safety signals (EU GVP Module IX).
Screening every drug–event pair produces many statistical alerts to triage, and the statistics alone are unreliable: on a
peer-reviewed reference set of 137 drug–event pairs, the standard
EudraVigilance-style rule alone (ROR lower 95% CI > 1, n ≥ 5) caught **42% of real signals and raised 15 false alarms**.
Validation — *is it already labelled? is it publicity? is it the disease being treated?* — is slow expert work.
AugurRx does that work transparently, shows its sources, and leaves the decision to a human.

## What makes it different

1. **Point-in-time everything (temporal firewall).** Every tool is bound to the run's *as-of* date: FAERS counts use
   `receivedate ≤ as_of`; labels are the Drugs@FDA label versions in force on that date; PubMed is cut at that date. The
   AI cannot ask for later data, and the grounding check rejects reports that mention a later date or year.
2. **An agent that argues with itself.** The Skeptic may only raise typed objections (notoriety, confounding by
   indication, already labelled, co-suspect drugs, duplicates, small n, protopathic bias, screening bias); objections
   that cite no ledger evidence are dropped automatically. The Validator must answer each one or concede.
3. **Fail-closed grounding.** Every number in the title, summary, sections, key figures, recommended action and
   limitations must match (at the precision shown) a value in the cited evidence or the ledger; every cited id must exist;
   dates after the as-of date are rejected. Failures are rewritten once, then the report is blocked from approval.
   (It checks that a value *appears* in the evidence, not that the sentence interprets it correctly — that is the
   human reviewer's job.)
4. **Backtested judgment, with contamination measured.** The agent's verdicts are scored against a published reference
   set (FDA label changes and curated negative controls) and recent regulator decisions, next to the statistics-only baseline, and re-run with drug names hidden to see how much the model "remembers".

## The three demo cases (real data, final code)

| Case (data frozen at) | Statistics alone | AugurRx verdict | What regulators later did |
|---|---|---|---|
| Semaglutide + NAION / sudden vision loss (2024-09-30) | signal (first in the quarter ending 2024-09-30) | **Validated for formal assessment** — not in the 3 US labels in force, all 20 sampled cases serious, published cohort study; comparators dulaglutide (ROR 0.20) and tirzepatide (0.47) show no signal; the Skeptic shows reports rose from under 1 to 24 per quarter after the July 2024 study (stimulated reporting) | EMA PRAC concluded it is a very rare side effect, 2025-06-06 (**8 months later**) |
| Semaglutide + thyroid cancer (2023-09-30) | signal | **Not a new signal** — thyroid C-cell tumour boxed warning on all three US labels; other GLP-1 drugs show the same pattern | EMA PRAC assessed the signal: no causal link, 26 Oct 2023 — the same conclusion for a different reason (PRAC reviewed the evidence; the US C-cell warning does not cover papillary cancer) |
| Semaglutide + suicidality (2023-06-30) | no signal | **Not a new signal** — reported less often than expected; depression/suicidality already in the Wegovy label | EMA PRAC assessed the signal: no causal link, 2024-04-12 |

**What "8 months" means.** The NAION signal was not early detection: the statistics first crossed the threshold in the
quarter ending 30 Sep 2024, after a JAMA Ophthalmology study (online 3 Jul 2024) made it public — the run says so
itself. AugurRx validated it with data frozen three months after the signal became public, and 8 months before PRAC
concluded it is a very rare side effect. Validating a signal (worth formal assessment) is not the same as confirming it.

Saved runs: [`data/runs/`](data/runs) (cost $0.35–0.49 and about 2 minutes of AI time each on Claude Opus 5.5). Earlier, pre-audit
versions are kept in [`data/runs_old/`](data/runs_old) for transparency.

## Backtest results

All numbers are produced by `scripts/backtest.py` into [`data/backtest/results.json`](data/backtest/results.json) and
shown on https://augurrx.vercel.app/backtest (with 95% Wilson confidence intervals). Reference set: Harpaz et al. 2014
time-indexed reference standard (62 FDA label changes in 2013 + 75 negative controls), data frozen at 2012-12-31.

**Test set (24 cases not used to develop the prompts).** "Flag for follow-up" = validated *or* needs-more-data. The final
code (v2.1) was re-run on the same cases after earlier results were seen, so this is not a strictly held-out estimate.

| On the same 24 test cases | Sensitivity | Specificity | PPV |
|---|---|---|---|
| Statistics alone (ROR lo > 1, n ≥ 5) | 50% | 50% | 50% |
| **AugurRx, flag for follow-up — final code (v2.1)** | **58%** | **75%** | **70%** |
| AugurRx, flag for follow-up — v2 run of the same cases | 58% | 92% | 88% |
| AugurRx, validated only (both runs) | 8% | 100% | 100% |

LLM verdicts vary between runs, so we report the range (specificity 75–92%). **The set deliberately includes 6
statistical false alarms and 6 statistical hits, so statistics score 50%/50% on it by design.** Among those 12
statistical signals AugurRx (v2.1) kept 2 of 6 true and cleared 4 of 6 false; most of its extra sensitivity is "needs
more data" on low-count cases (four of them stimulant–priapism pairs from one FDA class action). With 12 cases per arm,
none of these differences is statistically significant.

**Every evaluation we ran:** v1-dev (too cautious) → v2-dev (validation standard made explicit) → v2-test (test set) →
v3-test (a code rule, fresh test set, *reverted* because follow-up specificity fell to 22%) → v2.1-test (final code
after a six-tester audit, same pairs as v2-test). Total backtest spend ≈ $19 (including the blinded test).

**Does the AI just remember history?** 12 of the test cases re-run with drug, brand and event names hidden: real signals
flagged 2/6 in both modes (but not the same two); false alarms cleared 6/6 → 4/6 when blinded. A no-data probe says "recognised today" for 83%
of the real signals and 33% of negatives. **Too few cases to tell whether memory drives the verdicts; some memory effect
is plausible**, which is why every number comes from point-in-time tools and the probe is published.

**Recent regulator decisions** (curated, 9 cases): first quarter in which the statistical rule fired vs the regulator
action — NAION fired in the quarter ending 2024-09-30, after the signal was public, and 8 months before EMA's
conclusion. Ileus is not a lead (AugurRx found it already in the Rybelsus label of Jan 2023). Lead times measured to an
EU decision can be inflated where the US acted earlier (e.g. finasteride: FDA updated the US label in 2022), so we don't
claim them. Fournier's gangrene and pseudoephedrine PRES/RCVS never fired in FAERS (honest misses).

## Architecture

```mermaid
flowchart LR
  UI[Next.js app] -- REST --> API[FastAPI on Vercel]
  Agent[Any AI agent] -- MCP Streamable HTTP --> API
  API --> SM[Run state machine<br/>one step per request]
  SM --> D[Detector<br/>deterministic stats]
  SM --> V[Validator<br/>Claude Opus 5.5]
  SM --> S[Skeptic<br/>Claude Opus 5.5]
  SM --> R[Rule check<br/>code]
  SM --> W[Writer<br/>Claude Opus 5.5]
  W --> G[Grounding check<br/>code, fail-closed]
  D & V & S --> T[Point-in-time tools]
  T --> F[openFDA FAERS]
  T --> L[Drugs@FDA label PDFs]
  T --> P[PubMed E-utilities]
  T --> LED[(Hash-chained<br/>evidence ledger)]
  SM --> DB[(Postgres / SQLite)]
```

- `augurrx/stats.py` — ROR/PRR/χ²/IC, unit-tested against hand calculations
- `augurrx/openfda.py`, `faers.py` — point-in-time FAERS queries, trends, case series
- `augurrx/labels.py` — label in force on the as-of date (Drugs@FDA dated PDFs)
- `augurrx/literature.py` — PubMed with an as-of cut-off
- `augurrx/agents.py`, `llm.py`, `agent_tools.py` — Validator, Skeptic, Writer; verdict rule check; blinded mode
- `augurrx/grounding.py`, `ledger.py` — fail-closed grounding; append-only hash chain
- `augurrx/pipeline.py` — run state machine (each step well under Vercel's 300 s limit; attempt cap)
- `augurrx/guards.py` — input validation and a global daily AI spend cap for the public demo
- `augurrx/mcp_server.py` — MCP tools for other agents
- `scripts/backtest.py`, `scripts/run_samples.py` — backtests and demo runs

## Run it locally

Prerequisites: [uv](https://docs.astral.sh/uv/), Node 20+, Python 3.12 (uv installs it).

```bash
uv sync && npm install
uv run pytest                                  # 42 tests, no keys or network needed (also run in CI)
cp .env.example .env                           # add ANTHROPIC_API_KEY for live runs (optional for saved runs)
uv run uvicorn api.index:app --port 8799       # API (the dev web app proxies /api to port 8799)
npm run dev                                    # web app on http://localhost:3000
```

**No API key?** The three saved real runs open instantly ("Open the real investigation"); only *new* live
investigations need `ANTHROPIC_API_KEY`. `npm run build && npm run start` serves the UI without the dev proxy — use
`npm run dev` locally, or deploy to Vercel where `/api/*` is the Python function.

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` | Claude Opus 5.5 for the agents (live runs only) |
| `OPENFDA_API_KEY` | raises openFDA limits (free) |
| `NCBI_API_KEY` | optional, raises PubMed limits |
| `DATABASE_URL` | Postgres in production; SQLite locally if unset |
| `AUGURRX_DAILY_BUDGET_USD` | global daily AI spend cap for the public demo (default 8) |
| `AUGURRX_MODEL`, `AUGURRX_MAX_RUNS_PER_IP`, `AUGURRX_PUBLIC_URL` | optional overrides |

Reproduce the backtest: `uv run python scripts/backtest.py --baseline --curated` (free), then
`--agent 24 --tag <name>` and `--blinded 12` (these call Claude; ≈ $3.4 and ≈ $2.4).

## Use it from any AI agent (MCP)

`POST https://augurrx.vercel.app/api/mcp` (Streamable HTTP, stateless, no auth). Tools: `disproportionality`,
`reporting_trend`, `label_as_of`, `literature_as_of` (free data tools), and `start_assessment` / `advance_assessment`
(full agent run; limited per day on the public deployment).

## Discoverable by other agents (Wellknown)

AugurRx is listed and **ownership-verified** on the Wellknown agent index: https://wellknown.network/agents/augurrx
(ownership proved with `/.well-known/wellknown-verify.txt`). It publishes everything a registry or agent needs to find
and call it:

| File | What it is |
|---|---|
| [`/.well-known/ard.json`](public/.well-known/ard.json) | Agentic Resource Discovery manifest (advertised in `robots.txt` by an `Agentmap:` line) |
| [`/mcp/server.json`](public/mcp/server.json) | MCP server card → Streamable HTTP endpoint `/api/mcp` (6 tools) |
| [`/.well-known/agent-card.json`](public/.well-known/agent-card.json) | A2A agent card → JSON-RPC endpoint `/api/a2a` (`message/send` with a data part `{tool, arguments}`) |

[`scripts/wellknown_discovery_demo.py`](scripts/wellknown_discovery_demo.py) shows the full loop with the Claude API MCP
connector:

1. A Claude agent connected **only** to Wellknown's MCP server is asked for a point-in-time FAERS statistics tool. It
   searches the index, calls `check_status` and accepts AugurRx only because Wellknown *observed* it live and its owner
   is verified, then returns `https://augurrx.vercel.app/api/mcp`.
2. That discovered endpoint (not hard-coded) is attached as a new MCP server, limited to the free data tools. Claude
   calls `disproportionality` and `label_as_of` and answers: 32 reports vs ~4.9 expected, ROR 6.55 (95% CI 4.62–9.28),
   not in any of the three US labels in force on 2024-09-30. Cost ≈ $0.12 ([saved output](docs/wellknown_demo_output.txt)).

## Limitations

- Spontaneous reports suffer from under-reporting, stimulated reporting and duplicates; disproportionality cannot establish causality.
- US data only: EU-driven signals can be missed (pseudoephedrine and PRES/RCVS never fired in FAERS).
- openFDA serves the *latest* version of each case: receipt dates are point-in-time, but follow-up information, MedDRA
  coding and drug-name harmonisation are current. Exact point-in-time case content would need the quarterly FAERS files.
- Drugs are matched by FDA's harmonised generic name (falling back to the reported active substance when that field is
  missing, e.g. dulaglutide); this counts the drug in any role, not only as the suspect (EudraVigilance counts suspect
  and interacting drugs only). Each case series reports how many sampled cases list the drug as a non-primary suspect.
- FAERS "drug withdrawn" is not dechallenge: the outcome after withdrawal is not coded.
- US labels serve as the reference safety information; EU product information can differ.
- The rare-serious-event list used to keep low-count cases is our own short list, not EMA's official DME/IME list.
- Case series use openFDA's first 20 matching reports, not a random sample; duplicate detection is a heuristic.
- MedDRA hierarchies are licensed, so we work at preferred-term level.
- Large language models know some outcomes; tools cannot see them and we measured the effect (see Backtest), but it is not eliminated.
- Decision support for drug-safety professionals — **not medical advice**.

## Prior art and credits

- Harpaz R. et al. *A time-indexed reference standard of adverse drug reactions.* Scientific Data 1, 140043 (2014). Data: figshare 1133904, **CC0** — included in `data/reference/`.
- The open-source [prodrome](https://github.com/mithinsagar/prodrome) project measures how much warning statistical criteria give before label changes, point-in-time. AugurRx differs by backtesting an *agent's validation judgment*; no code was reused.
- Data: openFDA (U.S. FDA), PubMed (U.S. NLM).

## AI-assisted development disclosure

Built with Claude Code (Claude Opus 5.5). Research and design were done before the event (including a feasibility check
of the openFDA counts used in one unit test); **all code in this repository was written during the Agent Stack 48 build
window (11–13 Dec 2026)** — see the commit history. A six-agent audit (security, statistics, claims, API, fresh clone,
UI) was run on the finished system and its findings fixed.

## License

MIT — see [LICENSE](LICENSE).
