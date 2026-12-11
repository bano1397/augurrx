# AugurRx: demo video script

**Length:** about 4:30 (the hard limit is 5:00). **Speaker:** Shehar Bano. **Pace:** calm, about 140 words a minute.

Every number spoken below is real and visible in the app, the deck, or `data/backtest/results.json`. Don't add numbers
that aren't in this script.

The story judges should remember: **a real case → the agent argues with itself → a human decides → history reveals
the answer → we prove it on 24 more cases → other agents can use it.**

---

## A. Before you record (15 minutes)

1. **Mac settings**
   - Turn on Do Not Disturb (Control Centre → Focus).
   - Close Slack, WhatsApp and email.
   - Plug in a headset mic if you have one (it sounds better than the laptop mic).
2. **Chrome**
   - Use a clean window with the bookmarks bar hidden (Cmd+Shift+B) and the zoom at 110% (Cmd + `+`).
   - Make it full screen, using the green button.
3. **Open these tabs in this order:**
   1. https://augurrx.vercel.app (Home)
   2. https://augurrx.vercel.app/backtest
   3. https://wellknown.network/agents/augurrx
4. **Terminal** (for scene 11)
   - Set a large font (Cmd + `+` a few times), then run:
     `cd ~/Desktop/Shehar/AgentStack48/augurrx && clear && cat docs/wellknown_demo_output.txt`
   - Scroll to the top of the output and leave the window ready.
5. **Preview**
   - Open `docs/video/01-hook.png`, `docs/video/02-end.png` and `docs/deck/AugurRx-deck.pdf` (go to page 9).
   - Use View → Enter Full Screen when you record them.
6. **Screen recorder**
   - Press Cmd+Shift+5 → **Options** → Microphone: your mic.
   - Choose **Record Entire Screen**. 
7. **Rehearse once without recording.** Read the lines aloud with a timer.

> **Never show:** the `.env` file, API keys, the Vercel or Neon dashboards, your email inbox, or other browser tabs.

**How to record (easiest way):** record **each scene as a separate short clip**. If you stumble, re-record only that
clip. At the end, join the clips in QuickTime: open clip 1, use **Edit → Add Clip to End** for each of the others,
then **File → Export As → 1080p**. iMovie also works if you prefer it.

---

## B. The script

Each scene lists what to **SHOW**, what to **DO**, and what to **SAY**. Start speaking about one second after you
start recording, and stop one second after the last word.

### Scene 1: Hook (0:00–0:12)
**SHOW:** `docs/video/01-hook.png`, full screen.
**DO:** Nothing. Let it sit.
**SAY:**
> "In June 2025, Europe's drug regulator concluded that Ozempic can — very rarely — cause sudden vision loss.
> When the warning signs first appeared, could a safety team have checked them quickly, and proven its reasoning?"

### Scene 2: The problem and the product (0:12–0:37)
**SHOW:** the Home tab, starting at the top.
**DO:** Pause on the headline "Real drug-safety signal, or false alarm?", then scroll slowly down to the five steps
(Detect → Validate → Challenge → Prove → Decide).
**SAY:**
> "Drug makers must watch patient reports for early warnings, called signals. Simple statistics raise false alarms
> and miss real risks, and checking each alert is slow expert work.
> AugurRx is an AI agent that does that checking, cites every source, and leaves the final decision to a human."

### Scene 3: Open the real case and freeze time (0:37–0:55)
**SHOW:** the Home tab, on the "Try a real case" cards.
**DO:**
1. On **"Semaglutide & sudden vision loss (NAION)"**, click **"Open the real investigation (instant)"**.
2. On the run page, move the mouse over the badge **"Knowledge frozen at 30 Sep 2024"**.
**SAY:**
> "This is a real investigation on real FDA data, frozen at the 30th of September 2024. Every tool the agent uses
> can only see data up to that date — so every number comes from the data, not from the model's memory."

### Scene 4: Statistics and evidence (0:55–1:25)
**SHOW:** the run page.
**DO:**
1. Point at the big verdict panel at the top: **Validated signal**, then the tiles **Reports 32** and **ROR 6.55**.
2. Scroll to **"Validator checklist (GVP Module IX validation)"** and move slowly down it.
3. Click one **E** chip, for example **E2** under "Labelled" (the label), so the evidence drawer opens. Hold it for 2 seconds, then
   close it.
**SAY:**
> "32 reports where about five were expected. Then Claude Opus 5.5, as the Validator, works through the European
> validation checklist. On the label in force that day? No — none of the three US labels. Serious cases? Yes.
> Similar drugs? No signal. Every answer cites evidence, and each opens the exact FDA record behind it."

### Scene 5: The Skeptic attacks (1:25–1:50)
**SHOW:** the run page.
**DO:** Scroll to **"Skeptic's objections"** and hover over the first objection.
**SAY:**
> "Then a second agent, the Skeptic, attacks. It finds reports jumped from under one to twenty-four a quarter right
> after a July 2024 study — publicity, not necessarily the drug. The Validator accepts that, but still validates the
> signal, because the event is serious and on no label."

### Scene 6: The grounding check (1:50–2:08)
**SHOW:** the run page.
**DO:** Scroll to the report, **"Signal assessment: semaglutide and optic ischaemic neuropathy"**, and point at the
green **"Grounding check passed"** line.
**SAY:**
> "A Writer agent drafts the report. Before anyone can approve it, plain code checks every number against its
> evidence — 29 claims here — and nothing from after the frozen date. If that fails, approval is blocked."

### Scene 7: The human decides, then history is revealed (2:08–2:40)
**SHOW:** the run page.
**DO:**
1. Click **"Jump to decision ↓"**.
2. Type **Shehar Bano** in the name box.
3. Click **"Approve: I agree it's a real new risk to assess"**.
4. Click **"Reveal what regulators actually did →"**.
5. Point at the scorecard: the AugurRx tick, your tick and **8 months**.
**SAY:**
> "The agent drafts — the human decides, and the decision is logged with the evidence chain's hash.
> Now we reveal history: eight months later, Europe's safety committee concluded this is a real, very rare side
> effect. The signal was already public, so this is validation, not early detection — but it was the right call."

### Scene 8: A false alarm it clears (2:40–3:00)
**SHOW:** the Home tab.
**DO:** Click **"Investigate"** in the top bar to go back Home. On **"Semaglutide & thyroid cancer"**, click **"Open the real investigation (instant)"**. Point at the
verdict, **"Not a new signal"**, then at the label evidence.
**SAY:**
> "Thyroid cancer also looks strong in the numbers. AugurRx finds a thyroid tumour boxed warning already on all
> three US labels — not a new signal. Europe's regulator also found no causal link."

### Scene 9: Proof on history, the backtest (3:00–3:30)
**SHOW:** the Backtest tab.
**DO:**
1. Start at the top: point at the four orange tiles (**4–6 of 6** false alarms cleared, **75–92%** specificity,
   **70–88%** of flags real, **58%** kept), each with "statistics: 50%" underneath.
2. Scroll quickly through **"Every evaluation we ran (nothing hidden)"**.
**SAY:**
> "One case proves nothing, so we backtested 24 cases not used to build the prompts, frozen at the end of 2012.
> Statistics score fifty-fifty here by design. Across two runs, AugurRx cleared four to six of six false alarms, and
> 70 to 88 percent of its flags were real. Too few cases to be significant — we say so, and publish every version
> we tried, including one we threw away."

### Scene 10: Does the AI just remember? (3:30–3:45)
**SHOW:** the Backtest tab.
**DO:** Scroll to the blinded section with the cards **"Names visible"** and **"Names hidden (blinded)"**.
**SAY:**
> "Does the AI just remember history? With names hidden, it flagged as many real signals — two of six, not the same
> two — but cleared fewer false alarms. Too few cases to be sure, so we publish the test."

### Scene 11: Built for other agents, on Wellknown (3:45–4:08)
**SHOW:** the Wellknown tab (https://wellknown.network/agents/augurrx), then the Terminal.
**DO:**
1. On Wellknown, point at the listing and its verified / live status.
2. Switch to the Terminal and scroll slowly through the saved output. Pause on the line **"Trust evidence from Wellknown: live, verified yes…"** and on
   **"Discovered endpoint: https://augurrx.vercel.app/api/mcp"**.
**SAY:**
> "AugurRx is also a tool for other AI agents — an MCP server and A2A agent, verified on Wellknown. In this recorded
> run, another Claude agent finds it by search, checks it's live and verified, and calls its tools."

### Scene 12: Business and close (4:08–4:30)
**SHOW:** the deck PDF at page 9 (business) for about 10 seconds, then `docs/video/02-end.png`.
**SAY:**
> "Every drug maker and safety outsourcing firm must do this work. We'd license AugurRx per product portfolio; an
> investigation costs about fifty cents of AI, and the backtests double as audit evidence.
> AugurRx — drug-safety signals, proven on history. Built by Shehar Bano."

**End:** hold the end card for 2 seconds of silence.

---

## C. Before you upload: checks

- [ ] The total length is **under 5:00** (aim for 4:20–4:40).
- [ ] No API key, `.env` file, dashboard or private tab is visible in any frame.
- [ ] The audio is clear throughout: listen to the first and last scenes with headphones.
- [ ] Export at 1080p: **QuickTime → File → Export As → 1080p**. The file must be under 300 MB.
- [ ] Upload to YouTube with visibility **Unlisted** or **Public**, so judges can open it without signing in.
  - **Title:** "AugurRx: Drug-Safety Signals, Proven on History (Agent Stack 48)"
  - **Description:** the short description from `spec/submission-draft.md`, plus the live URL and the GitHub URL.

## D. If something goes wrong while recording

- **A page is slow:** stop the clip, reload the page, and record that scene again.
- **You stumble on a line:** pause for 2 seconds and say the sentence again. Cut the mistake later in QuickTime
  (Edit → Trim), or just re-record that scene.
- **"Open the real investigation" gives an error:** reload the Home page and click it again. Each click makes your
  own fresh copy, so this is safe.
- **You run over 5:00:** cut scene 10 first. It is the least essential.
