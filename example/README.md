# Examples

Three courses, for three different questions.

| | **`http-basics/`** | **`nanogpt/`** | **`ai-engineering/`** |
|---|---|---|---|
| Question it answers | "What does this thing look like?" | "Does it really work on any material?" | "Does anyone actually use it?" |
| Source material | Public documentation | One four-hour YouTube talk | A commercial technical book |
| Size | 2 chapters, 26 questions | 4 parts, 96 questions | 10 chapters, 614 questions |
| Ships in this repo | Everything, including the built app | Everything, including the built app | Screenshots and figures only, see below |
| Written by | Written for this repo | Built for this repo from the transcript | Real daily study, ongoing |

## `http-basics/`: open it now

A two chapter course on HTTP, run through the real pipeline and committed with its app already
built. Nothing to install:

```bash
xdg-open example/http-basics/app/index.html    # or open, or double-click the file
```

Contents: 26 questions across 9 sections, 39 flashcards, 12 write-it-out items with rubrics, 2
pre-reading quizzes, 2 labs, and one drag-to-order question. Chapter 1 is recorded as taken and
Chapter 2 is not, so the dashboard shows the Today gate holding Chapter 2 back rather than an empty
screen.

It is also the test fixture:

```bash
node ../coursewright/scripts/test_gate.js example/http-basics   # 12 assertions, from the repo root
python3 ../coursewright/scripts/validate_quiz.py example/http-basics/quizzes/*.json
```

Use it as a reference when you write your own material. `CHEATSHEET.md` is the house format the
parser expects, and `quizzes/ch1.json` is a quiz that passes the linter, including the answer-length
parity rule.

## `nanogpt/`: a course out of a video

```bash
xdg-open example/nanogpt/app/index.html
```

The skill's central claim is that a "chapter" is any unit of content, not a chapter of a book. This
course is that claim tested on the least book-like source available: **one four-hour talk** —
Andrej Karpathy's *Let's reproduce GPT-2 (124M)* — and nothing else.

The video is already divided into four sections by its own author, so those became the four parts.
The pipeline itself was unchanged; only step 1 of ingest differed, and it took two commands:

```bash
yt-dlp --skip-download --write-auto-subs --sub-langs "en.*" --sub-format vtt -o vid "$URL"
# then de-duplicate the rolling VTT captions into flat timestamped text and read it
```

Contents: **96 questions** across 26 sections, 95 vocabulary terms, 31 write-it-out items with
rubrics, 4 pre-reading quizzes, 4 labs and 4 drag-to-order questions. Parts 1 and 2 are recorded as
taken (82.1 % and 78.0 % tier-weighted); Parts 3 and 4 are ready but untaken, so the gate holds them
back. The mastery map has no green in it, which is correct — 🟢 requires three clean days, and this
course has had one pass.

Two things in here are worth copying:

- **Tiering follows the stated goal**, which for this course is *"read a training script and know
  which knob to turn and why"*. So precision formats, gradient accumulation and DDP are Tier 1,
  while the provenance of the tanh GELU approximation and Nvidia's data-sheet asterisks are Tier 2.
  Same material, different learner, different tiers.
- **The labs are the video's own claims, made falsifiable.** Part 3's lab reproduces the
  gradient-accumulation normalization bug on sixteen numbers and fixes it with one division. Part
  4's lab scores a real benchmark two wrong ways to show what the masking is doing.

It also passes the same checks as the demo:

```bash
node ../coursewright/scripts/test_gate.js example/nanogpt
python3 ../coursewright/scripts/validate_quiz.py example/nanogpt/quizzes/*.json
```

The source is a freely available talk, and the cheatsheet is study notes written from it — concepts,
mechanisms and figures — not a transcript. If you want the material itself, watch the video; it is
linked in `course.json`.

## `ai-engineering/`: what it looks like in real use

Every screenshot in the top-level README comes from this course: a ten chapter technical book,
studied daily. It is here as a case study, with the real numbers and the real scores, including a 64.5% first attempt.

See [`ai-engineering/README.md`](ai-engineering/README.md).

The course's own content is not in this repo. The cheatsheet, the 614 questions and the 563
flashcards are all derived from a copyrighted book, and republishing a chapter by chapter
summary of a commercial book is not something this repo should do. The screenshots show the app; the write-up gives the figures; the
material stays private.

## None of them is the skill

All three are ordinary courses that the skill produced. Nothing in `coursewright/` knows about HTTP, about
GPT-2 or about AI engineering, and no script has a special case for any of them. To start your own,
install the skill and say *"new course"*. The top-level README has the four commands.
