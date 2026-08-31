# How to study with this app

*Shipped with the Coursewright skill and baked into every course build (`build_app.py`). The first `## ` section
becomes the dashboard card, so keep it a checklist. A course can append its own sections in
`courses/<slug>/how-to-study.md`.*

## Today — about 15 minutes, every day

1. **Flashcards first** — Vocab tab → *Start review*. Say the answer out loud or type it *before* flipping. Grade honestly: *Again* if you hesitated on the core idea.
2. **Self-test one chapter** — Learn tab → scroll to 🎯 *Test yourself*. Attempt each question cold, then reveal. Read the card **only** for what you missed.
3. **One quiz block or one lab** — 15–25 questions of a pending quiz (you can stop mid-way; drafts are kept), **or** 20 minutes on the chapter's lab. Labs beat questions for anything that is a *mechanism* rather than a fact.
4. **Close the loop with Claude** — dashboard → *Copy for Claude* (flashcards) or the results block (quiz) → paste it and say **"save my progress"** / **"grade my answers"**. Without this step nothing you did survives a cleared browser and the schedule can't adapt.

> Small and daily beats long and weekly — even when the marathon *feels* more productive. That feeling is the fluency illusion; the calendar is the fix.

Today only asks about chapters you've been through: a chapter's questions stay **locked** until you
take its quiz, and locked chapters keep their progress while they wait. If you've read a chapter but
don't want to sit its full quiz yet, unlock it by hand — dashboard → Quizzes → the 🔒 button.

Both queues are capped (25 questions, 60 flashcards a sitting) so a session can't balloon, and new
material is only introduced once the backlog is clear. If you miss a few days you'll see a bigger
*due* number on the dashboard than the session actually serves — that's deliberate. Just do today's
and let the scheduler catch up; never try to clear a deck to zero.

## If you've been away

Open it anyway. After a two-day gap the app switches to **comeback mode**: four questions you already
knew, nothing new, no backlog thrown at you. Finishing that is the whole goal for the day — the point
is to make returning cheap, because returning is the thing that actually predicts whether any of this
works. The scheduler catches up on its own from there.

## The three rules

- **Retrieve before you read.** Never open a card, chapter or explanation until you have tried to produce the answer. A wrong guess followed by feedback teaches more than a clean read-through.
- **Space it.** The scheduler decides when a card comes back. Don't "catch up" by cramming a deck; do the due cards and stop.
- **Something is learned when you've produced it correctly on three separate days** — not when you recognised it once. That is what 🟢 means here. One miss sends it back to 🟡.

## What each tab is for

| Tab | Use it for | Don't use it for |
|---|---|---|
| **Dashboard** | today's checklist, due counts, schedule, mastery map, backups to Claude | — |
| **Learn** | the *answer key* after a failed self-test; the 🎯 hooks at the bottom are the actual study tool | reading top-to-bottom like a textbook. *Reveal all* asks for confirmation for a reason. |
| **Vocab** | daily spaced review; 20 new cards/day max | binge-learning a whole chapter's terms in one sitting |
| **Quiz** | closed-book diagnostic. Flag guesses honestly — a flagged-correct answer counts as 🟡, and that is the *right* outcome | open-book "let me check" runs — they poison the mastery data |
| **Review** | read the 💡 explanation on **every** miss, then say in one sentence *why* the right answer is right before moving on | skimming the score |

## Around a new chapter

1. **Prequiz (5 min, before reading).** Ask Claude: *"prequiz me on chapter N"*. You'll get 5–8 questions on the chapter's Tier-1 ideas. You will mostly fail — that's the point; the failed attempt makes the reading stick. (Effect is real but narrow: it helps the *asked* concepts, so the prequestions target what matters most.)
2. **Read the chapter** — actively, one pass. No highlighting, no re-reading. If you want to mark something, write a question in the margin instead of underlining the answer.
3. **Brain dump (5 min, right after).** Blank text file, timer, *"write everything I remember from chapter N"*. Then tell Claude *"I read chapter N, here's my dump"* — the ingest step compares it with the cheatsheet and the gaps become your first drill.
4. **Quiz within 48 hours** of ingest. Then the daily loop takes over.
5. **Do the lab** before calling the chapter done. A chapter is finished when the lab runs, not when the quiz is passed.

## Sessions with Claude — what to say

- **"where are we at"** — status from `course.json`: chapters, quizzes, mastery, next scheduled item.
- **"quiz me"** / **"drill the red zone"** — Socratic drill on weak clusters: Claude asks, you answer, smallest hint only when stuck, then you explain it back in your own words.
- **"teach me X as if I'm a junior engineer"** — role-flip. You explain, Claude plays the confused junior and grades the *explanation*, not the recall. Hardest test there is; do it once per chapter on the topic you feel most sure about.
- **"prequiz me on chapter N"**, **"I read chapter N"**, **"grade my answers"**, **"save my flashcard progress"** — pipeline steps (see above).
- **"design a lab for X"** — Claude gives the goal and the check, not the code. You write the 30 lines.
- **"confident and wrong: Q…"** — mention it when a miss surprised you. Confident errors are the most fixable ones *and* the sign of a broken model, so they get an explanation now and a shorter interval.

## Write-it-out questions

Some items in the daily queue have no options — you type the answer, then see the points it should
have covered and score yourself. Picking the right answer from four and producing it from nothing are
about equally good for *remembering*; producing it is much better for *using* it on a new problem,
which is the actual goal. Two of these land in every session.

Write something even when you're not sure. A half-answer you then compare against the rubric teaches
more than skipping to the rubric. Claude re-checks what you wrote when you sync.

## Labs — the part that actually moves the needle

Facts stick with cards. **Mechanisms stick only when you run them.** Each chapter should have one small lab (30 lines of Python or one deliberate break-and-fix):

- a protocol → hand-type one request over a raw socket, then break one required part and read the error
- a data format → write it by hand, feed it to a real parser, and make the parser reject it on purpose
- a scoring rule → implement it in 20 lines and check it against your own grading of 10 examples
- a pipeline → run it three ways on the same input and compare what each stage hands the next

Scaffolding shrinks as you get better: first a worked example to trace, then a version with steps missing, then solo. If Claude is still handing you full solutions on the third lab, say so.

## Two things outside the app that matter

- **Don't study tired.** Being short of sleep *before* you learn something costs far more than losing
  sleep after it. A bad night is a good reason to do the flashcards and skip the new chapter.
- **Put a night between a unit's first and second pass.** The scheduler already does this — its
  shortest interval is a day, never "later today" — so just don't fight it by cramming a re-read in.

## What not to do (it feels like studying; it isn't)

- **Re-reading and highlighting** — lowest-utility techniques in every review of the literature. Turn the urge into a self-test instead.
- **Reveal all / open-book quizzes** — recognition masquerading as recall. You will be wrong about "yeah I knew that" roughly a third of the time.
- **Cramming a deck to zero** — the scheduler already knows what you need; overdoing today only inflates tomorrow.
- **Learning-styles, mind-map art, Feynman-as-a-brand, Pomodoro-as-pedagogy** — no learning-outcome evidence. Timers are fine for focus; a *self-built* concept map is fine (that's generative work); neither replaces retrieval.
- **Chasing a streak.** There deliberately isn't one. Streaks work until you break one, and then they actively push you away — which is the opposite of what you need on day three of not opening the app.
- **Re-planning instead of doing.** If the plan is on the dashboard, the next action is the first checkbox, not a new plan.

## Why this works (the evidence, briefly)

Retrieval practice and spaced practice are the only two techniques rated *high utility* by Dunlosky et al. (2013), and every meta-analysis since agrees: retrieval beats restudy by about half a standard deviation (Rowland 2014; Adesope et al. 2017; Yang et al. 2021, 222 classroom studies), spaced retrieval beats massed by more (Latimier et al. 2021). **Successive relearning** — recall correctly, then relearn to one correct recall in ~3 spaced sessions — is the best-supported protocol for durable knowledge (Rawson & Dunlosky 2011, 2022; Janes et al. 2020: +10 exam points), which is why "3 correct on 3 days" is the mastery rule here. Multiple-choice with feedback captures most of the retrieval benefit (Smith & Karpicke 2014; McDermott et al. 2014), so MCQ stays the volume engine and free recall is used at chapter level. Self-explanation (Bisra et al. 2018, g≈0.55) and teaching (Kobayashi 2019, g≈0.56) are why Claude asks *why* and flips roles. Prequestions help the concepts they ask about (g≈0.5–0.6) and little else (Pan & Sana 2021; St. Hilaire & Chan 2023) — so they are short and aimed at Tier 1. Interleaving helps when items are confusable (Brunmair & Richter 2019), so the app mixes *clusters*, not the whole book. Active practice beats passive exposure by ~0.5 SD (Freeman et al. 2014) — the labs. Details and citations: `references/learning-methods.md` in the Coursewright skill.
