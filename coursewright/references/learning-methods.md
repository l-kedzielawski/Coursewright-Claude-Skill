# Learning methods — the evidence and how this skill implements it

*Verified against the literature, meta-analyses preferred over single studies. The
user-facing version of this file is `how-to-study.md`, which `build_app.py` bakes into every course
app. Keep the two in sync: this file says **why** and **what's implemented**, that one says **what to do**.*

## The ranking (drive everything from this)

| Utility | Technique | Evidence | Status in this skill |
|---|---|---|---|
| **High** | **Retrieval practice** (testing) | Dunlosky et al. 2013 (high); Rowland 2014 g=0.50 vs restudy; Adesope et al. 2017 g=0.51; Yang et al. 2021 g=0.50 across 222 classroom studies — larger with feedback and repeated tests | ✅ quizzes, Learn 🎯 hooks, flashcards. Feedback always after the attempt. |
| **High** | **Spacing** | Latimier et al. 2021: spaced > massed retrieval g=0.74; expanding vs uniform intervals — no reliable difference; Cepeda et al. 2008: optimal gap ≈ 10–20 % of desired retention interval | ✅ FSRS on flashcards *and* individual questions; schedule entries spaced. |
| **High** | **Successive relearning** | Rawson & Dunlosky 2011 (d=1.5–4 vs single session); Janes et al. 2020 classroom d=0.54–1.10 (+10 exam points); Rawson & Dunlosky 2022 review. Protocol: recall to criterion, then relearn to 1 correct in ~3 spaced sessions | ✅ graduation = 3 correct answers on 3 separate days; any miss clears the record and resets. |
| Moderate–strong | Self-explanation / teaching | Bisra et al. 2018 g=0.55 (self-explanation prompts); Kobayashi 2019 g=0.35 preparing-to-teach, g=0.56 actually teaching | ✅ `explain` on every question; Socratic drills; **teach-back sessions** ("teach me X as a junior") — zero code, run by Claude. |
| Moderate | Active practice / labs | Freeman et al. 2014: active learning +0.47 SD over lecture; worked-example effect for novices, reversing with expertise (Kalyuga; expertise-reversal); Parsons problems = same learning in less time (Ericson et al. 2017) | ✅ one `lab` per chapter, scaffolded worked → faded → solo, hints opening by mastery. |
| Moderate (narrow) | Pretesting / prequestions | Pan & Sana 2021 (N=1,573); St. Hilaire & Chan 2023 and King-Shepard et al. 2025 meta-analyses: g≈0.5–0.6 on *prequestioned* content, ≈0 on the rest | ✅ **prequiz at ingest** (5–8 Tier-1 questions before reading) — run by Claude in chat, no app code. |
| Moderate (conditional) | Interleaving | Brunmair & Richter 2019: g=0.42 overall, g=0.67 for confusable categories, n.s. for expository text | ✅ flashcard queue mixes chapters. Rule: interleave **confusable clusters** (the three things the learner keeps swapping for each other), not random facts. |
| Moderate | Elaborative interrogation ("why is this true?") | Dunlosky 2013 moderate (lab, factual materials) | ✅ **Why:** lines on cards; Claude asks "why" after every correct answer. |
| Weak as *rating*, useful as *routing* | Confidence ratings / hypercorrection | Making judgments of learning barely helps by itself (Double et al. 2018 g=0.05); but **high-confidence errors get corrected best after feedback** (Butterfield & Metcalfe 2001; Butler et al. 2011) | ✅ `guess` flag (caps at 🟡) and a three-level confidence rating that routes confident-wrong items to an explain-back prompt. Not sold as a memory booster. ⬜ never shown back as a calibration read-out. |
| **Moderate** | Production vs recognition (short answer vs MCQ) | Equivalent **for retention** (Smith & Karpicke 2014; Adesope 2017 slightly favours MCQ) — but **not for transfer**: Pan & Rickard 2018 (*Psych. Bull.*) put transfer at d=0.40 overall, and **response congruency is the dominant moderator — d=0.28 without it, d=0.58 with**. Gonçalves et al. 2025: retrieval's edge is g=0.14 overall but **g=0.50 with feedback**, carried by free recall | ✅ MCQ stays the volume engine for retention. ✅ **`short/` items** — write-it-out questions with a rubric, 2 reserved slots per Today session, self-graded then checked by Claude on sync. ✅ Brain dump at chapter level. **This reverses the earlier "skip short answer" call**: it was right for retention and wrong for transfer, and the grading-cost objection died the moment an LLM was already in the loop. |
| **Low** | Re-reading, highlighting, summarising | Dunlosky 2013 low | Never scheduled alone. Learn tab = answer key after failed retrieval. *Reveal all* is gated behind a confirm. |
| **Moderate** | Adherence: context cue + lapse recovery | Implementation intentions d=.65 (Gollwitzer & Sheeran 2006) but only **g=0.31** in the 2025 registered-report meta-analysis (Breitwieser et al.); plan-making prompts in online courses are the *weakest* case (Kizilcec 2020 *PNAS*). What replicates at scale: **rewarding return after a missed session** was the winning arm of the 61,293-person gym megastudy (Milkman 2021 *Nature*); **context stability, not motivation**, is habit's active ingredient (Wood & Neal 2007) | ✅ **Comeback mode** — after a 2-day gap Today serves 4 previously-known questions, no new material, no scolding. ✅ `course.ritual.cue` rendered verbatim at the top of the dashboard. ✅ Both queues hard-capped so the cue always predicts the same cost. |
| Moderate | Closed-book structure building | Constructing concept maps > studying them (g=0.72 vs 0.43, Schroeder 2018), but only **g≈0.19–0.48** against other constructive tasks (Nesbit & Adesope 2006). Blunt & Karpicke 2014: **mapping *without the text present* is retrieval — that's the version that wins** | ✅ the chapter brain dump is now a **closed-book concept map** (6–10 concepts + the arrows); Claude diffs nodes and links separately against the cheatsheet cards. Wrong *links* are the diagnostic MCQ can't produce. |
| Moderate | Invention before instruction (productive failure) | Sinha & Kapur 2021 (*RER*, 53 studies): g=0.36, rising to 0.37–0.58 at high design fidelity; reverses for young learners and domain-general skills (neither applies). The active ingredient is **comparison, not failure**: contrasting cases gave 48% vs 19% transfer (Gentner 2003); Schwartz & Martin's invention groups showed their edge only on a *preparation-for-future-learning* test (60.8% vs 29.2%) | ⬜ `invent` field per chapter — a design problem with **two contrasting cases**, attempted cold before reading, with Claude refusing to teach during it. |
| Strong | Faded worked examples, with an expertise guard | Barbieri et al. 2023: g=0.48 (trim-and-fill 0.44) across 181 effects; past a knowledge threshold worked examples become **worse** than solving (Kalyuga 2003). Two surprises: **correct examples beat mixed correct/incorrect** (β=0.26) and **self-explanation prompts negatively moderated** the effect (β=−0.24) — don't stack the two | ✅ lab hints now open by mastery: 🔴 starts at the worked example, 🟡 at the partial solution, 🟢 solo with hints behind a confirm. ⚠️ Do **not** add self-explanation prompts to the labs. |
| Small but free | A second retrieval at session end | Feedback works in proportion to its information content (d=0.48, Wisniewski 2020, 435 studies). Immediate-vs-delayed feedback is genuinely unsettled: Kulik & Kulik 1988 favour immediate in classrooms; Butler et al. 2007 found **no difference once lag-to-test is controlled** | ✅ end-of-session **re-test of this session's misses** — a second retrieval attempt for ~90 seconds. Immediate explanations stay the default; the delayed-feedback case is too thin to degrade the main loop for. |
| Small | Sleep placement | *Pre-*learning sleep loss is the big effect (g=0.62) — much larger than post-learning consolidation (g=0.28, Newbury 2021, both with publication bias and ~14% mean power); overall sleep benefit for episodic memory g=0.44 (Berres & Erdfelder 2021) | ✅ one line in the guide: don't study tired, and put a night between a unit's first and second pass. FSRS's first interval is ≥1 day, so a review always crosses a sleep boundary. |
| **None** | Learning styles, Feynman-as-brand, decorative mind maps, Pomodoro-as-pedagogy, **streaks/points/badges**, interpolated testing, delayed-JOL calibration graphs | Pashler et al. 2008 (styles); no controlled trials of "Feynman"; concept maps help only when *constructed* (Schroeder 2018); Pomodoro affects focus, not learning (Biwer 2023). **Gamification**: the cognitive effect survives rigor restriction (g=0.49) but the **motivational (0.36) and behavioural (0.25) effects do not** (Sailer & Homner 2020), and breaking a streak *reduces* later engagement (Silverman & Barasch 2023). **Interpolated testing** failed to replicate (Welhaf 2022, BF₁₀=0.17 — evidence for the null; PET-adjusted g=−0.08). **Delayed JOLs** raise monitoring accuracy hugely (g=0.93) but did not improve exam scores (Miller & Geraci 2011) — monitoring without control | Not implemented, listed in the guide's "what not to do". Comeback mode is the deliberate alternative to streaks. |

> **Reading the numbers above.** Almost nothing here is a main effect. Concept mapping ranges from
> g=1.05 to g=0.29 depending on the control condition; worked examples reverse sign with expertise;
> problem-solving-before-instruction reverses for young learners; interleaving is g=−0.39 for word
> learning. Any effect size worth recording names its comparison condition — the ones above do.

## Scheduling rules

- **Quiz new material within ~48 h of ingest.**
- **Daily session, not weekly marathon**: 12–20 min. Kornell 2009: one spaced stack beat four massed stacks by 31 points while learners predicted the opposite. Allow partial quiz submission so no session is forced to 80 questions.
- **Retention target 0.85–0.90.** Above 0.90 review load climbs steeply (0.95→0.97 ≈ doubles reviews). Knowledge-per-minute peaks around 0.85–0.90.
- **Flashcards**: FSRS, 4 grades. **20 new/day, 60 reviews/sitting, and new cards only enter when there is room under the cap** — an ungated queue peaks near 233 cards/day during ramp-up (simulated over a 563-card deck), which is how a daily habit dies.
- **Questions**: ≤25/session, ≤10 new, new items gated on the due backlog the same way. Two slots are reserved for write-it-out items.
- **After a gap of ≥2 days**: comeback mode — 4 previously-known items, no new material. Never present a 200-item backlog to someone who just came back.
- **FSRS**: the open benchmark (~10k users, 350M+ reviews) shows FSRS-6 beats Anki-SM-2 on calibration for ~99.6 % of collections, and **default parameters are near-optimal for cold start** (optimising on small collections overfits). Implemented with default params and a 0.9 target; do **not** fit personal parameters before a few thousand reviews.
- **Retake below-target quizzes at +3–6 days, then +2 weeks** — mostly obsolete now that individual questions are scheduled; the daily queue handles it.
- **Gap rule** for long-horizon material: first review ≈ 10–20 % of the horizon (6-month horizon → 2–4 weeks after mastery).

## Feedback rules

- Explanations **after** answering, never before.
- Wrong answers: correct option **plus** the `explain` (elaborated feedback > correctness-only).
- Confident-and-wrong → explain now, ask the user to restate the why, shorten the interval.
- Interpret errors before drilling: inversion-question misses may be careless reading; distinguish "knows the idea, missed the book's term" from real gaps.
- Grade honestly: `guess`-flagged or self-corrected correct answers cap at 🟡 (fluency illusion — Bjork).

## Drill design for a weak cluster

1. Retrieval first: ask cold.
2. If missed: reveal the card → user **explains it back** in their own words → connect to their goals/projects.
3. Re-test the same concept next session (spacing), mixed with its **confusable neighbours** (interleaving that actually works).
4. If it's a mechanism, not a fact: assign the lab, not more questions.

## Implementation ledger (what's real vs planned vs rejected)

- ✅ Now: MCQ with feedback · Today queue (question-level FSRS) · successive-relearning graduation · flashcards (FSRS, capped) · **short-answer items with rubrics** · drag-to-order · confidence routing · explain-back + Claude's correction as a separate field · prequiz · labs with mastery-gated scaffolding · **comeback mode** · **ritual cue** · end-of-session re-test · staleness · unified sync · How-to-study tab.
- ⬜ Next: `invent` field (contrasting cases before each lab); a calibration read-out from the confidence data already being collected.
- ❌ Rejected: **short-answer *everywhere*** (MCQ is the cheaper volume engine — but see the corrected row above: a reserved minority of production items is now in); fitted FSRS parameters at cold start; expanding-vs-uniform interval tuning; streaks/points; interpolated testing; delayed-JOL graphs; anything from the "none" row.
