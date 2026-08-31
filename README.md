# Coursewright — a Claude Code skill that turns what you read into a course

**Turns anything you're studying into a course that makes it stick.**

You read a chapter, feel like you understood it, and three weeks later almost none of it is left.
That gap, between *understood* and *retained*, is what this closes. Coursewright turns any learning
material into a cheatsheet, a question bank, flashcards, and a short daily session that keeps
bringing things back just before you would forget them.

It runs as a [Claude Code](https://claude.com/claude-code) skill plus one self-contained HTML file
you open in your browser. No server, no account, no network calls. Your progress lives in the
browser and gets written back to disk when you paste one block of text to Claude.

![The dashboard](example/ai-engineering/screenshots/01-dashboard.png)

---

## Contents

- [Why this exists](#why-this-exists)
- [Try it in 30 seconds](#try-it-in-30-seconds)
- [Install and start your own course](#install-and-start-your-own-course)
- [The daily ritual (read this one)](#the-daily-ritual)
- [Coming back after a break](#coming-back-after-a-break)
- [A tour of the app](#a-tour-of-the-app)
- [The full cycle around a new chapter](#the-full-cycle-around-a-new-chapter)
- [Things to say to Claude](#things-to-say-to-claude)
- [Five rules that make it work](#five-rules-that-make-it-work)
- [Why it works: the evidence](#why-it-works-the-evidence)
- [Under the hood](#under-the-hood)
- [What is not built yet](#what-is-not-built-yet)
- [Gotchas](#gotchas)
- [Licence](#licence)

---

## Why this exists

Most study tools measure what you know. Exams are good at that and bad at building anything. You
sit one twice a month, feel bad about the score, and change nothing.

Coursewright is built around the two techniques that decades of research agree on: **testing yourself**
and **spreading it out over time**. Everything in the app is one of those two, or a way of making
you keep doing them.

The practical difference: instead of an 82 question exam every other week, you get **15 to 25 mixed
questions a day**, chosen because you are about to forget them.

**Nothing in the skill knows what you are studying.** No script has a special case for any book,
subject or format. A "chapter" is any `## ` heading in a cheatsheet, so a book, a video series, a
set of lecture notes and a hacking wargame all run through the same seven scripts. Install it, say
*"new course"*, and it starts on your material. [`example/nanogpt/`](example/nanogpt/) is that claim
made concrete: a four-part, 96-question course whose only source is one four-hour talk on YouTube.

It is in daily use on a ten chapter technical book: 10 question banks, 614 questions, 563
flashcards, plus a pre-reading quiz and a hands-on lab per chapter. Every screenshot below comes
from that course, and [`example/ai-engineering/`](example/ai-engineering/) writes it up with the
real figures and the real scores. A second course on a level-based security wargame was built from
an existing cheatsheet with no code changes, which is what proves the point above.

---

## Try it in 30 seconds

This repo ships a small demo course on HTTP, already built. You do not need Claude Code, a book, or
an install to look at it:

```bash
# from the root of this repo
xdg-open example/http-basics/app/index.html    # or: open, or just double-click the file
```

Two chapters, 26 questions, 39 flashcards, 12 write-it-out items, 2 prequizzes and 2 labs. Chapter 1
is marked as taken and Chapter 2 is not, so the dashboard shows the locking behaviour described
below rather than an empty screen.

The demo is also the test fixture. `node coursewright/scripts/test_gate.js` runs 12 assertions against it
and should print 12 passes.

There are three examples in this repo, and [`example/README.md`](example/README.md) explains all
of them: `http-basics/` is this one, complete and committed. `nanogpt/` is a four-part course built
from a single four-hour YouTube talk, which is what "any material" looks like in practice.
`ai-engineering/` is the real course the screenshots come from, shipped as a case study with figures
rather than content.

---

## Install and start your own course

You need [Claude Code](https://claude.com/claude-code) and Python 3. The scripts use the standard
library only, so there is nothing to `pip install`. Node is optional and only used by the
regression test.

```bash
# 1. Put the skill where Claude can find it.
#    Either location works; the skill resolves its own path at runtime.
cp -r coursewright ~/.claude/skills/coursewright   # available in every project
cp -r coursewright .claude/skills/coursewright     # or scoped to one project

# 2. Scaffold a course
python3 ~/.claude/skills/coursewright/scripts/new_course.py courses my-book \
  --title "The Book, by Author" \
  --source "/path/to/book.pdf" \
  --goals "what you are optimizing for: this decides which topics count double"

# 3. Tell Claude: "I read chapter 1"
#    It reads the source, writes the cheatsheet section, then builds the quiz,
#    the flashcards, a pre-reading quiz and a hands-on lab, and rebuilds the app.

# 4. Open it
xdg-open courses/my-book/app/index.html
```

From then on you talk to Claude in plain English. *"Quiz me"*, *"I read chapter 4"*, *"save my
progress"*, and it runs the right step.

---

## The daily ritual

**This is the whole thing. About fifteen minutes. If you only read one section, read this one.**

### 1. Open the app and hit **Today's session**

![A question in Today mode](example/ai-engineering/screenshots/02-today-question.png)

You get up to 25 questions, mixed from every chapter you have studied, weighted toward the material
you are worst at. *Studied* is literal: a chapter's questions stay locked until you take its quiz,
so Today never asks about a chapter you have not read. If you have read one but do not want to sit
the full quiz, unlock it by hand on the dashboard.

Both queues are capped, 25 questions and 60 cards, and new material only appears once you are on top
of the old. A session cannot snowball into an hour after a week away. Answer, then rate how sure you
were: **guess / fairly sure / certain**.

Rate honestly. The confidence rating is not for your ego, it is a router. See the next step.

### 2. When you get one wrong, do not just nod at the answer

![Feedback on a miss](example/ai-engineering/screenshots/03-today-feedback.png)

Being **certain and wrong** is the most useful thing that can happen in a study session. It means
your mental model is broken rather than merely incomplete, and broken models are the ones that
survive re-reading. The app flags those in orange and asks you to write, in your own words, why the
right answer is right.

Type something. It travels to Claude with your next sync, and Claude corrects it if it is off.
Reading an explanation is passive. Producing one is what rewires the model.

### 3. Some questions have no options at all

![A write-it-out question](example/ai-engineering/screenshots/12-short-answer.png)

Two questions a session are **write-it-out**: no choices, you type the answer from nothing. Then you
see the points it should have covered and score yourself.

![The rubric and self-grade](example/ai-engineering/screenshots/13-short-rubric.png)

Why bother, when picking from four options is quicker? Because recognising an answer and producing
one are about equally good for *remembering*, but only production reliably transfers to a new
problem, which is the entire reason you are studying the material. Claude re-checks what you wrote
when you sync.

Write something even when you are unsure. A wrong half-answer compared against the rubric teaches
far more than skipping straight to the rubric.

### 4. Some questions ask you to put things in order

![A drag-to-order question](example/ai-engineering/screenshots/04-order-question.png)

Pipelines and sequences learn badly as multiple choice, because you can recognise the right answer
without being able to produce the order. So you drag them instead.

### 5. Then the flashcards

![A flashcard, flipped](example/ai-engineering/screenshots/05-flashcard.png)

Say the definition out loud, or type it in the box, **before** you flip. Then grade yourself
honestly: **Again** if you hesitated on the core idea, not only if you blanked completely.

The intervals under each button are real. The scheduler works out when you are likely to be on the
edge of forgetting and brings the card back then. Grading everything "Good" because it feels nice
destroys the schedule.

`1/3 days` at the top means: correct once, on one day. A card counts as learned here only after
**three correct answers on three different days**. One miss sends it back to zero.

### 6. Sync, the step people skip

![The sync block](example/ai-engineering/screenshots/09-sync.png)

The browser cannot write to your disk. Everything you just did, reviews, sessions, lab progress,
your written explanations, lives only in that browser until you copy this block and tell Claude
**"save my progress"**.

Do it at the end of every session. It takes five seconds. If you skip it and clear your browser, it
is gone.

### 7. Before you leave: re-test what you missed

The end of a session offers one more pass at the items you got wrong, with no explanation shown
first. It takes about ninety seconds. A second attempt at retrieval is worth considerably more than
re-reading answers you were shown a minute ago.

---

## Coming back after a break

![Comeback mode](example/ai-engineering/screenshots/14-comeback.png)

Miss a few days and most study apps greet you with a backlog and a broken streak. Both make you less
likely to come back. That is the research finding, not a hunch.

So this one does the opposite. After a two day gap the app switches to **comeback mode**: four
questions you already knew, nothing new, no pile. Finishing that is the whole goal for the day. The
scheduler catches up quietly from there.

There is deliberately no streak counter. Streaks work right up until you break one, and then they
push you away exactly when you need to return.

**The one setup step worth doing:** tell Claude your cue, for example *"my cue is: after the first
coffee, at the kitchen table, before I open email"*. It gets printed at the top of the dashboard. A
fixed trigger and a fixed, small session is what makes something a habit. Deciding to be more
disciplined is not.

---

## A tour of the app

### Learn: the answer key, not the textbook

![The Learn tab](example/ai-engineering/screenshots/06-learn.png)

Every chapter becomes concept cards (*Why / How / e.g. / vs.*) plus a set of self-test questions at
the bottom.

**Use it backwards from how it looks.** Scroll to the 🎯 self-test questions first, try to answer
each one cold, and only then read the cards you got wrong. Reading it top to bottom like a textbook
is the least effective thing you can do with it, which is why "Reveal all" asks whether you are
sure.

### Prequiz: the quiz you take *before* you read

![The prequiz view](example/ai-engineering/screenshots/07-prequiz.png)

Seven or eight open questions on a chapter you have not read yet. You will get most of them wrong.
**That is the point.** A failed attempt primes the reading: the ideas land differently when you have
already gone looking for them and come up empty.

Takes five minutes and it is the cheapest win in the whole system.

### Labs: the part that moves the needle

![Labs on the dashboard](example/ai-engineering/screenshots/08-labs.png)

Facts stick from flashcards. **Mechanisms only stick when you run them.** Every chapter gets one
small lab, thirty lines of code or one deliberate break-and-fix, with a goal, a way to check you got
it, and three hints that go from a worked example down to a nudge.

Open Hint 1 if you are stuck at the start. By your third lab, try not to open any.

> A chapter is not finished when its quiz is passed. It is finished when its lab runs.

### Review: after a full quiz

![The review screen](example/ai-engineering/screenshots/11-review.png)

Section by section breakdown, every explanation, and a box under each miss for your own version of
the answer. The export block at the top goes to Claude with *"grade my answers"*. Claude clusters
your misses into themes, updates the mastery map, and rewrites your schedule.

### How to study: the method, built in

![The How to study tab](example/ai-engineering/screenshots/10-howto.png)

The same guide, generated into every course you build, so the method travels with the material
instead of living in a file you never open. Its first section is also the checklist on your
dashboard.

---

## The full cycle around a new chapter

```
   1. PREQUIZ ......... 5 min, before reading. You will fail. Good.

   2. READ ............ one pass, actively. No highlighting.

   3. BRAIN DUMP ...... 5 min, blank page: "everything I remember."
                        Paste it to Claude. The gaps become your first drill.

   4. INGEST .......... "I read chapter N" produces the cheatsheet, quiz,
                        flashcards and lab.

   5. QUIZ ............ within 48 hours, closed book.

   6. LAB ............. the chapter is not done until this runs.

   7. DAILY ........... from here it is just Today mode, forever.
```

Steps 1 to 6 happen once per chapter. Step 7 is the one that decides whether any of it lasts.

---

## Things to say to Claude

You do not need to remember commands. Say these:

| Say this | What happens |
|---|---|
| **"where are we at"** | Status: chapters done, quiz scores, your weak spots, what is next |
| **"prequiz me on chapter 6"** | Seven or eight open questions before you read it |
| **"I read chapter 6"** | Reads the source, writes the cheatsheet, builds quiz, flashcards and lab |
| **"quiz me"** or **"drill the red zone"** | A Socratic drill on your weak clusters. Claude asks, you answer, smallest hint only when you are stuck |
| **"grade my answers"** (paste the quiz block) | Re-scores it, groups misses into themes, updates mastery and schedule |
| **"save my progress"** (paste the sync block) | Writes everything to disk, and flags your repeatedly missed items |
| **"teach me X as if I am a junior engineer"** | Role reversal: you explain, Claude plays confused and grades the *explanation* |
| **"design a lab for X"** | You get the goal and the check, not the code. You write the thirty lines |
| **"my cue is ..."** | Saves your study ritual. It shows at the top of the dashboard |
| **"new course"** | Scaffolds a whole new subject |

The one worth doing that nobody does is **teach-back**. Pick the topic you feel most confident about
and try to teach it. That is the fastest way to find out you do not actually understand it.

---

## Five rules that make it work

1. **Try before you look.** Never open a card, a chapter or an explanation before attempting to
   produce the answer. A wrong guess followed by feedback teaches more than a clean read.
2. **Grade honestly.** Flag your guesses. Hit *Again* when you hesitated. The system is only as good
   as the data you give it, and flattering yourself only means it schedules badly.
3. **Small and daily beats long and weekly**, even though the marathon *feels* more productive. That
   feeling is the fluency illusion. The calendar is the fix. Miss a few days and the *due* number
   will look alarming. Do today's session and let the scheduler catch up.
4. **Three days, not one.** Getting something right once means nothing. The app agrees with you only
   after three correct answers on three separate days.
5. **Sync before you close the tab.**

And the anti-rule: **stop re-planning and open the app.** A study system you are still improving is a
study system you are not using.

---

## Why it works: the evidence

The design follows the utility ranking in Dunlosky et al. (2013) and the meta-analyses since:

| What the app does | Evidence |
|---|---|
| Testing yourself instead of re-reading | Retrieval practice beats restudy by about half a standard deviation. Rowland 2014 (g=0.50), Adesope 2017 (g=0.51), Yang et al. 2021 across 222 classroom studies (g=0.50) |
| Spacing reviews with FSRS | Spaced beats massed retrieval, g=0.74 (Latimier 2021). Optimal gap is roughly 10 to 20% of how long you want to remember it (Cepeda 2008) |
| Three correct days before "learned" | Successive relearning, the best supported protocol there is. Classroom effect: +10 exam points, d=0.54 to 1.10 (Rawson & Dunlosky 2011, 2022; Janes 2020) |
| Writing why the answer is right | Self-explanation, g=0.55 (Bisra 2018) |
| Teach-back sessions | Learning by teaching, g=0.56 (Kobayashi 2019) |
| Prequizzes before reading | Helps the concepts you asked about, g about 0.5 to 0.6 (Pan & Sana 2021; St. Hilaire & Chan 2023) |
| Confidence ratings | Not for memory. High confidence errors get corrected best after feedback (Butterfield & Metcalfe 2001) |
| Labs instead of more questions | Active practice beats passive exposure by about 0.5 SD (Freeman et al. 2014) |
| Multiple choice as the volume engine | MCQ with feedback is about equal to short answer *for retention* (Smith & Karpicke 2014), and it is cheap |
| Write-it-out items on top of it | But **not for transfer**. Producing the answer rather than picking it moves transfer from d=0.28 to **d=0.58** (Pan & Rickard 2018) |
| Comeback mode instead of streaks | Rewarding return after a lapse won the 61,293 person gym megastudy (Milkman 2021). Breaking a streak *reduces* later engagement (Silverman & Barasch 2023) |
| Lab hints that open by mastery | Worked examples help novices (g=0.48) and **hurt** experts past a knowledge threshold (Kalyuga 2003) |

Deliberately left out, because the evidence does not support them: learning styles, mind-map art, the
Feynman technique as a branded ritual, Pomodoro as a *learning* method, highlighting, re-reading, and
streaks, points and badges, whose motivational and behavioural effects do not survive a rigour
restriction (Sailer & Homner 2020).

One caveat worth carrying. Almost nothing in this literature is a main effect. Concept mapping ranges
from g=1.05 to g=0.29 depending only on what it is compared against. Worked examples reverse sign
with expertise. An effect size without its comparison condition is not worth much.

Full write-up with citations: [`coursewright/references/learning-methods.md`](coursewright/references/learning-methods.md).

---

## Under the hood

```
.
├── README.md
├── coursewright/                 # the skill: copy this into ~/.claude/skills/
│   ├── SKILL.md                  # what Claude reads: routing plus every workflow
│   ├── references/
│   │   ├── learning-methods.md   # the evidence, and what is implemented vs rejected
│   │   ├── how-to-study.md       # the learner-facing guide, baked into every app build
│   │   ├── cheatsheet-format.md  # the house format the parser expects
│   │   ├── quiz-format.md        # question-writing rules plus JSON schema
│   │   └── app-spec.md           # course.json schema, app views, sync contract
│   ├── scripts/
│   │   ├── new_course.py         # scaffold a course
│   │   ├── ingest_learn.py       # cheatsheet section to concept cards and flashcards
│   │   ├── validate_quiz.py      # lint a quiz before it ships, including answer-length leaks
│   │   ├── build_app.py          # everything to one self-contained index.html
│   │   ├── record_results.py     # score a quiz attempt into course.json
│   │   ├── save_progress.py      # merge the sync block back to disk
│   │   └── test_gate.js          # 12 assertions on the Today gate
│   └── assets/
│       └── quiz-app-template.html
└── example/                      # three example courses, see example/README.md
    ├── http-basics/              # a 2-chapter demo, built and ready to open
    ├── nanogpt/                  # a 4-part course built from one YouTube transcript
    └── ai-engineering/           # a real 10-chapter course, as a case study
```

A course looks like this:

```
courses/<slug>/
├── course.json    # single source of truth: chapters, quizzes, results, mastery, schedule
├── CHEATSHEET.md  # the notes, in the house format the parser reads
├── quizzes/       # questions plus answer keys
├── learn/         # concept cards and vocabulary, generated from the cheatsheet
├── prequiz/       # pre-reading questions
├── short/         # write-it-out questions with rubrics
├── labs/          # one exercise per chapter
├── results/       # exported blocks
└── app/index.html # generated, never hand-edit
```

**Scheduling** is [FSRS](https://github.com/open-spaced-repetition/srs-benchmark) with the published
default weights and a 0.9 retention target, applied to flashcards *and* to individual questions. The
defaults are used on purpose: fitting personal parameters needs thousands of reviews and overfits
before that.

**State ownership.** The disk owns the content, the browser owns your progress, and the sync block is
the bridge. Merges always keep whichever copy was reviewed most recently, so opening a stale build
can never clobber newer work. Your writing and Claude's corrections live in separate fields,
`explainBack` against `explainFeedback`, so neither can overwrite the other.

**Session sizes are capped on purpose:** 25 questions, 60 cards, and new material only enters when
there is room. Simulated over the 1,177 item bank of the book course, an ungated queue peaks near 233
reviews in a single day about a month in. That is how a daily habit dies, so the cap is the feature.

**The quiz linter earns its place.** One course's eleven question banks were authored with keys
averaging 127 characters against 48 character distractors. The key was the longest option in 531 of
610 questions, so "always pick the longest" scored 87% against a 25% chance baseline. `validate_quiz.py`
now hard-fails above 45% and warns below 10%, because a key that is *never* the longest leaks the
answer in the other direction.

---

## What is not built yet

Evidence-backed things still missing, highest payoff first:

- **Invention before instruction.** One design problem per chapter with *two contrasting cases*,
  attempted cold before reading, where Claude refuses to teach. Comparison, not failure, is the
  active ingredient (Gentner 2003: 48% against 19% transfer).
- **Calibration read-out.** Confidence data is collected and used for routing, but never shown back
  as "when you say *certain*, you are right N% of the time."

---

## Add your own course

The pipeline does not care what the material is: a book, a video series, lecture notes, a hacking
wargame. A "chapter" is any `## ` heading in the cheatsheet.

```bash
python3 coursewright/scripts/new_course.py courses natas \
  --title "OverTheWire Natas, web security" \
  --units Level \
  --goals "recognise the vuln class and know the defender's fix"
```

`--units` is just what you call a chunk: *Chapter*, *Level*, *Episode*, *Module*. Then write one unit
into the cheatsheet in the house format and run:

```bash
python3 coursewright/scripts/ingest_learn.py courses/natas "Level 7"
python3 coursewright/scripts/build_app.py courses/natas
```

The formats are documented in [`coursewright/references/cheatsheet-format.md`](coursewright/references/cheatsheet-format.md)
and [`coursewright/references/quiz-format.md`](coursewright/references/quiz-format.md). `example/http-basics/` is a
working two-chapter example of both, and `example/nanogpt/` is a larger one built from a video.

---

## Gotchas

- **Progress lives in the browser until you sync.** A different browser, or cleared site data, means
  it is gone. Sync at the end of every session.
- **Do not hand-edit `app/index.html`.** It is generated. Change the source and run `build_app.py`.
- **The quiz app holds the answer keys client-side.** It is an honour system. Open the devtools and
  you can cheat yourself. Closed book means closed book.
- **`file://` is fine**, no server needed. Flashcard state is per browser profile.
- **If a build fails**, it names the quiz file and question that is wrong. Fix the JSON, never the
  generated HTML.

---

## Licence

MIT. See [LICENSE](LICENSE).

The learning-science citations point at published work by their authors. The method is the point. The
code is what makes the method happen every day.
