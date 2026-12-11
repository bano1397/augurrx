# AugurRx: demo video script

**Length:** about 4:30 (the hard limit is 5:00). **Speaker:** Shehar Bano. **Pace:** calm and slow. The lines are short and simple on purpose.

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
> "In 2025, Europe's drug regulator said Ozempic can, very rarely, cause sudden vision loss. Could we have checked the early warning, and proven it?"

### Scene 2: The problem and the product (0:12–0:37)
**SHOW:** the Home tab, starting at the top.
**DO:** Pause on the headline "Real drug-safety signal, or false alarm?", then scroll slowly down to the five steps
(Detect → Validate → Challenge → Prove → Decide).
**SAY:**
> "Drug makers must watch patient reports for early warnings. Simple statistics give many false alarms, and checking each one is slow work. AugurRx is an AI agent that does this checking. A human makes the final decision."

### Scene 3: Open the real case and freeze time (0:37–0:55)
**SHOW:** the Home tab, on the "Try a real case" cards.
**DO:**
1. On **"Semaglutide & sudden vision loss (NAION)"**, click **"Open the real investigation (instant)"**.
2. On the run page, move the mouse over the badge **"Knowledge frozen at 30 Sep 2024"**.
**SAY:**
> "This is real FDA data, frozen on 30 September 2024. The agent can only see data up to that date."

### Scene 4: Statistics and evidence (0:55–1:25)
**SHOW:** the run page.
**DO:**
1. Point at the big verdict panel at the top: **Validated signal**, then the tiles **Reports 32** and **ROR 6.55**.
2. Scroll to **"Validator checklist (GVP Module IX validation)"** and move slowly down it.
3. Click one **E** chip, for example **E2** under "Labelled" (the label), so the evidence drawer opens. Hold it for 2 seconds, then
   close it.
**SAY:**
> "There are 32 reports, where about 5 were expected. The Validator agent checks the rules. Is it on the label? No. Are the cases serious? Yes. Every answer links to its evidence."

### Scene 5: The Skeptic attacks (1:25–1:50)
**SHOW:** the run page.
**DO:** Scroll to **"Skeptic's objections"** and hover over the first objection.
**SAY:**
> "Then the Skeptic agent attacks. It finds that reports jumped after a study in July 2024. The Validator agrees, but still says: this signal needs a full review."

### Scene 6: The grounding check (1:50–2:08)
**SHOW:** the run page.
**DO:** Scroll to the report, **"Signal assessment: semaglutide and optic ischaemic neuropathy"**, and point at the
green **"Grounding check passed"** line.
**SAY:**
> "Before anyone can approve, code checks every number against the evidence. Here, all 29 claims are traced. If one fails, approval is blocked."

### Scene 7: The human decides, then history is revealed (2:08–2:40)
**SHOW:** the run page.
**DO:**
1. Click **"Jump to decision ↓"**.
2. Type **Shehar Bano** in the name box.
3. Click **"Approve: I agree it's a real new risk to assess"**.
4. Click **"Reveal what regulators actually did →"**.
5. Point at the scorecard: the AugurRx tick, your tick and **8 months**.
**SAY:**
> "The agent drafts. The human decides. I approve. Now we reveal history: 8 months later, Europe confirmed it is a real, very rare side effect. The signal was already public, so this is checking, not early detection. But it was the right call."

### Scene 8: A false alarm it clears (2:40–3:00)
**SHOW:** the Home tab.
**DO:** Click **"Investigate"** in the top bar to go back Home. On **"Semaglutide & thyroid cancer"**, click **"Open the real investigation (instant)"**. Point at the
verdict, **"Not a new signal"**, then at the label evidence.
**SAY:**
> "Now a false alarm. Thyroid cancer looks strong in the numbers. But the warning is already on all three US labels. So: not a new signal."

### Scene 9: Proof on history, the backtest (3:00–3:30)
**SHOW:** the Backtest tab.
**DO:**
1. Start at the top: point at the four orange tiles (**4–6 of 6** false alarms cleared, **75–92%** specificity,
   **70–88%** of flags real, **58%** kept), each with "statistics: 50%" underneath.
2. Scroll quickly through **"Every evaluation we ran (nothing hidden)"**.
**SAY:**
> "One case is not enough. So we tested 24 cases, with data from 2012. On this set, statistics alone score 50 percent. AugurRx cleared 4 to 6 of 6 false alarms, and 70 to 88 percent of its alerts were real. The test is small, and we say so."

### Scene 10: Does the AI just remember? (3:30–3:45)
**SHOW:** the Backtest tab.
**DO:** Scroll to the blinded section with the cards **"Names visible"** and **"Names hidden (blinded)"**.
**SAY:**
> "Does the AI just remember the answers? We hid the drug names to test it. Too few cases to be sure, so we show the test openly."

### Scene 11: Built for other agents, on Wellknown (3:45–4:08)
**SHOW:** the saved terminal output of the discovery demo (`docs/wellknown_demo_output.txt`).
**DO:**
1. Point at the Wellknown search and check_status lines.
2. Scroll slowly through the saved output. Pause on the line **"Trust evidence from Wellknown: live, verified yes…"** and on
   **"Discovered endpoint: https://augurrx.vercel.app/api/mcp"**.
**SAY:**
> "Other AI agents can use AugurRx too. It is listed and verified on Wellknown. Here, another Claude agent finds it, checks it is live, and uses it."

### Scene 12: Business and close (4:08–4:30)
**SHOW:** the deck PDF at page 9 (business) for about 10 seconds, then `docs/video/02-end.png`.
**SAY:**
> "Every drug company must do this work. One check costs about 50 cents of AI. AugurRx: drug-safety signals, proven on history. Built by Shehar Bano."

**End:** hold the end card for 2 seconds of silence.

---

## C. Before you upload: checks

- [ ] The total length is **under 5:00** (aim for 4:20–4:40).
- [ ] No API key, `.env` file, dashboard or private tab is visible in any frame.
- [ ] The audio is clear throughout: listen to the first and last scenes with headphones.
- [ ] Export at 1080p: **QuickTime → File → Export As → 1080p**. The file must be under 300 MB.
- [ ] Upload the MP4 file **directly in the LabLab submission form** (the rules ask for an MP4/MOV upload, not a YouTube link).

## D. If something goes wrong while recording

- **A page is slow:** stop the clip, reload the page, and record that scene again.
- **You stumble on a line:** pause for 2 seconds and say the sentence again. Cut the mistake later in QuickTime
  (Edit → Trim), or just re-record that scene.
- **"Open the real investigation" gives an error:** reload the Home page and click it again. Each click makes your
  own fresh copy, so this is safe.
- **You run over 5:00:** cut scene 10 first. It is the least essential.
