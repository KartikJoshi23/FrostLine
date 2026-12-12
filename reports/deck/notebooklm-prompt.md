# FrostLine: the prompt for NotebookLM's slide deck

Kartik, 11 December 2026: the final deck is made in NotebookLM from one source, `reports/deck/FrostLine-Presentation-Source.pdf` (list GS, item GS15). This file holds the prompt and the settings. A sample deck made without NotebookLM (GS16) is tried first; if it works, NotebookLM is not needed.

Updated on Gagandeep's laptop, 11 and 12 December 2026, after an audit of the deck: the source has a new slide order (the solution right after the problem; the literature review and the research questions just before the results), fewer numbers on the slides, and a new architecture slide. The prompt below follows the new source.

## Settings in NotebookLM

1. A new notebook with one source only: `FrostLine-Presentation-Source.pdf`.
2. Studio, Slide Deck, the pencil (customise):
   - Format: **Presenter Slides** (clean, visual slides with key talking points; the talk is spoken, not read).
   - Language: English.
   - Length: Default.
   - Prompt: the text below, from "Create a 14-slide deck" to the end of slide 14, pasted as it is.
3. Before the final deck is drawn, read the outline NotebookLM offers and check that it has the 14 slides in this order.

Google's help page for slide decks (support.google.com/notebooklm/answer/16757456) describes the outline check, the **Revise** button for single slides, and the PDF and PowerPoint downloads; 9to5Google (6 February 2026) names the two formats, Detailed Deck and Presenter Slides. Neither gives a length limit for the prompt (read 11 December 2026). If the box refuses the full prompt, paste the short prompt at the end instead: the slide plan is also in the source itself (its Part A).

## The prompt

Create a 14-slide deck for a 15-minute university presentation in the course AI in Finance (MAIB AI 217). The audience is classmates and faculty who do not know the project. Use only the source "FrostLine Presentation Source" and follow its Part A: one slide for each of its sections S1 to S14, in that order. Put on each slide only what that section's "On the slide" list gives; its "Numbers" and its "Say" stay off the slides. Copy every number, name, label and quote exactly as the source gives it, and never add a number, name or claim that is not in the source. Keep the words few: a short title, then at most four or five short lines, or one big number with one line. No paragraphs; the speaker says the rest.

Visual theme, the same on every slide: dark, modern and calm, "frost on the blockchain". A deep midnight-navy background, almost black. Ice-blue and cyan for accents and lines, frost-white for text, soft slate grey for smaller text, and amber only for freezes and warnings. Flat vector illustrations with a soft glow: frost crystals growing in from the slide edges, a chain of glowing blocks, a network of wallets in which one frozen wallet turns to ice, a timeline whose freeze moment crystallises into ice. A clean sans-serif typeface, large titles, generous empty space, and the same layout grid throughout. Flowcharts are clean rounded boxes with ice-blue arrows, numbered steps, read from left to right, each box with an icon, a short name and at most one short line. Charts are simple, with few lines and large labels. No company logos, no photographs of people, no wallet addresses, no clip art, no colour codes written on the slides.

Slide 1, title (S1): "FrostLine" very large with a frost glow; under it, "Early Warning of Issuer Freezes of USDT Wallets on TRON". Then the four team members side by side, each name with its role in small letters underneath: Kartik Joshi, Project Lead, Solution Architect and Lead Developer; Prem Kukreja, Dashboard and DevOps; Samuel Alex, Research and Quality Assurance; Gagandeep Singh, Data Engineering. At the bottom, small: "AI in Finance (MAIB AI 217) · Master of Artificial Intelligence in Business · Group 2".

Slide 2, the problem (S2): the title of S2; its big number, "US$721M of US$808M", very large, with its line underneath; the one line on what a freeze is and the public vote; and the question in a card at the bottom. The picture S2 describes: a wallet whose money leaves for other wallets, the same wallet later, turned to ice, and the small timeline under it.

Slide 3, our solution (S3): the title of S3 and its flowchart: six numbered steps from left to right, from public data to a daily sealed list whose warnings are checked 30 days later. Nothing else on the slide.

Slide 4, what is new (S4): the three cards of S4, one line each; under them, the one number "0.965 → 0.871", large, with its caption and the line beside it; at the bottom, the small flowchart of S4: how each day's list is sealed and stamped on Bitcoin before the outcome is known, in six steps.

Slide 5, tech architecture (S5): the architecture diagram of S5, drawn as a layered system diagram: five labelled panels from left to right (Data sources; Ingest and store; Pipeline; Lock and lists; Serve and show), each panel holding its four component boxes, each box with its name in bold and, underneath, the tool that runs it. Arrows lead from each layer to the next. Under the panels, a dashed arrow runs from layer 2 to layer 5 with the words S5 gives for the live path. At the bottom, one bar: "Checks on every change", with the five checks S5 names. Copy every box and label exactly, and add no part that S5 does not name.

Slide 6, data and formulation (S6): the five kinds of public data of S6 as five small cards with icons. Under them, the timeline of S6 as one bar from left to right: Learn, Tune, Test, the held-out days and the live lists, each with its dates underneath. The analysis lock (a padlock) is marked on 5 December 2026, where the held-out days end and the live lists begin. Two brackets under the bar carry the words S6 gives: one under Learn and Tune, one under Test and the held-out days. At the bottom, the one line of S6 on the label.

Slide 7, the literature review (S7): "37 works" in the centre, the six strands of S7 as six tiles around it, and the gap FrostLine fills in one bold line underneath.

Slide 8, the research questions (S8): five numbered cards, RQ1 to RQ5, each with a small icon, its question in one short line and its short answer: the answer's first word large (Different, Early, Partly, Little, Unclear) and the rest in one small line.

Slide 9, the verdict (S9): the title of S9; the verdict as a large quote, "It is real, but no better than a checklist."; the line under it; and four cards, one for each check (Real, Better, Useful, Strong), each marked passed or not passed, with the number or the words and the short label S9 gives it.

Slide 10, insights (S10): the title of S10 and three columns, each with one big number, its line and one simple chart: two bars, 57.5% against 24.2%; one bar split into 75.0% and 25.0%; 61 dots with 2 of them lit.

Slide 11, where it stands (S11): the title of S11 and its progress flowchart, six steps from left to right, each marked Done, Running or To do; under it, the two lines of S11, on the live lists (the days without a list included) and on the rerun from raw.

Slide 12, live demo (S12): "Live demo" in small letters above the title "The dashboard, live on TRON", and the six pages of the dashboard as six numbered tiles in two rows, each with an icon, the page's name and its one line from S12.

Slide 13, limits and fair use (S13): the title "What FrostLine does not claim"; under "Fair use", the two lines of S13; under "Limits", its four lines, one short line each, with a calm amber accent.

Slide 14, the last slide: only the words "Thank You", very large and centred, in frost-white with an ice-blue glow, over soft frost crystals in the dark background. Nothing else on this slide: no names, no questions, no logo, no other words.

## Short prompt (only if the box refuses the full one)

Create a 14-slide deck for a 15-minute university talk, following Part A of the source "FrostLine Presentation Source" exactly: one slide for each of S1 to S14, in order, with only what each section's "On the slide" list gives, every number and name copied exactly, few words per slide. Theme: dark midnight navy, ice-blue and cyan accents, frost-white text, amber only for freezes; flat vector frost crystals, glowing blocks and wallet networks; clean sans-serif; flowcharts as rounded boxes with ice-blue arrows, left to right, wherever Part A has a flowchart (S3, S4, S6, S11); the architecture of S5 as five labelled layers of four boxes each, with arrows between them, a dashed live path underneath and a bar of checks at the bottom. Slide 1: "FrostLine", the title, the four names with their roles underneath, and the course. Slide 14: only "Thank You", large, with a frost glow; nothing else. No logos, no photos of people, no wallet addresses.

## After NotebookLM draws the deck

- Check every slide against the source: NotebookLM draws each slide as a picture, so a number or a name can come out wrong. Fix a slide with **Revise** and an instruction for that slide only (for example, "Slide 5: copy the five layers, their boxes and their labels from S5 exactly"); each revision makes a new deck.
- Download the PowerPoint (.pptx) and the PDF. The deck is not put in git (the check on added files stops anything over 1 MB); it is kept on the master laptop and shared as Kartik decides.
- The final check and the last changes are made on the master laptop (list K, item K9).
