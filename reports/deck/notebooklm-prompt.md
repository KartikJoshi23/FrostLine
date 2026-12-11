# FrostLine: the prompt for NotebookLM's slide deck

Kartik, 11 December 2026: the final deck is made in NotebookLM from one source, `reports/deck/FrostLine-Presentation-Source.pdf` (list GS, item GS15). This file holds the prompt and the settings. A sample deck made without NotebookLM (GS16) is tried first; if it works, NotebookLM is not needed.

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

Create a 14-slide deck for a 15-minute university presentation in the course AI in Finance (MAIB AI 217). The audience is classmates and faculty who do not know the project. Use only the source "FrostLine Presentation Source" and follow its Part A: one slide for each of its sections S1 to S14, in that order. Copy every number, name, label and quote exactly as the source gives it, and never add a number, name or claim that is not in the source. Keep the words few: a short title, then at most four or five short lines, or one big number with one line. No paragraphs; the speaker says the rest.

Visual theme, the same on every slide: dark, modern and calm, "frost on the blockchain". A deep midnight-navy background, almost black. Ice-blue and cyan for accents and lines, frost-white for text, soft slate grey for smaller text, and amber only for freezes and warnings. Flat vector illustrations with a soft glow: frost crystals growing in from the slide edges, a chain of glowing blocks, a network of wallets in which one frozen wallet turns to ice, a timeline whose freeze moment crystallises into ice. A clean sans-serif typeface, large titles, generous empty space, and the same layout grid throughout. Flowcharts are clean rounded boxes with ice-blue arrows, numbered steps, read from left to right, with three or four words in each box. Charts are simple, with few lines and large labels. No company logos, no photographs of people, no wallet addresses, no clip art, no colour codes written on the slides.

Slide 1, title: "FrostLine" very large with a frost glow; under it, "Early Warning of Issuer Freezes of USDT Wallets on TRON". Then the four team members side by side, each name with its role in small letters underneath: Kartik Joshi, Project Lead, Solution Architect and Lead Developer; Prem Kukreja, Dashboard and DevOps; Samuel Alex, Research and Quality Assurance; Gagandeep Singh, Data Engineering. At the bottom, small: "AI in Finance (MAIB AI 217) · Master of Artificial Intelligence in Business · Group 2".

Slide 2, the problem (S2): what a freeze is and why it matters, why freezes come late, and why today's tools look better than they are. One striking number from S2, very large. An illustration of a wallet that turns to ice only after the money has moved on.

Slide 3, the research questions (S3): the five questions RQ1 to RQ5 as five numbered cards, one short line each, each with a small icon and the mark for where it stands that S3 gives.

Slide 4, the literature review (S4): the six themes of the reviewed works as six tiles around a centre, the number of works in the centre, and the gap FrostLine fills in one bold line underneath.

Slide 5, our solution (S5): the flowchart of S5, its steps from left to right, each box with an icon and three or four words, from public data to a warning list that is checked later.

Slide 6, what is new (S6): the new points of S6 as large cards, one line each. Below them, a small flowchart of how each day's list is sealed and stamped on Bitcoin before anyone can check it, as S6 draws it.

Slide 7, tech architecture (S7): the architecture flowchart of S7, in layers with labels: the data sources on the left, the processing, checks and models in the middle, and the sealed lists, the API and the dashboard on the right. Arrows show which way the data moves. Only the parts S7 names.

Slide 8, data and formulation (S8): on the left, the kinds of public data of S8 as icons with short labels. On the right, the timeline flowchart of S8: Learn, Tune, the analysis lock (a padlock), Test, the held-out days and the live lists. One line on what counts as the label: a freeze, which is the issuer's decision.

Slide 9, the verdict (S9): the Test step's answer as a large quote, "It is real, but no better than a checklist.", and the key numbers of S9 underneath, each with a short label.

Slide 10, insights (S10): the three findings of S10, each as one big number with one line and a small simple chart.

Slide 11, where it stands (S11): the progress timeline flowchart of S11, done, running and left, with the live lists' status exactly as S11 states it, days without a list included.

Slide 12, live demo (S12): the title "Live demo" and one line from S12, with a stylised illustration of a dark dashboard screen.

Slide 13, limits and fair use (S13): a freeze is the issuer's decision, not a finding of crime; no score is shown for any wallet that was never frozen; the main limits of S13, one short line each, with a calm amber accent.

Slide 14, the last slide: only the words "Thank You", very large and centred, in frost-white with an ice-blue glow, over soft frost crystals in the dark background. Nothing else on this slide: no names, no questions, no logo, no other words.

## Short prompt (only if the box refuses the full one)

Create a 14-slide deck for a 15-minute university talk, following Part A of the source "FrostLine Presentation Source" exactly: one slide for each of S1 to S14, in order, every number and name copied exactly, few words per slide. Theme: dark midnight navy, ice-blue and cyan accents, frost-white text, amber only for freezes; flat vector frost crystals, glowing blocks and wallet networks; clean sans-serif; flowcharts as rounded boxes with ice-blue arrows, left to right, wherever Part A has a flowchart (S5, S6, S7, S8, S11). Slide 1: "FrostLine", the title, the four names with their roles underneath, and the course. Slide 14: only "Thank You", large, with a frost glow; nothing else. No logos, no photos of people, no wallet addresses.

## After NotebookLM draws the deck

- Check every slide against the source: NotebookLM draws each slide as a picture, so a number or a name can come out wrong. Fix a slide with **Revise** and an instruction for that slide only (for example, "Slide 7: copy the boxes and their labels from S7 exactly"); each revision makes a new deck.
- Download the PowerPoint (.pptx) and the PDF. The deck is not put in git (the check on added files stops anything over 1 MB); it is kept on the master laptop and shared as Kartik decides.
- The final check and the last changes are made on the master laptop (list K, item K9).
