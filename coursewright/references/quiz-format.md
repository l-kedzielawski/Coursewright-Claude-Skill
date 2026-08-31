# Quiz format — authoring rules and JSON schema

## Question-writing rules

- **Source of truth:** the chapter's actual text / the cheatsheet built from it. Never quiz on facts you can't point to in the source.
- **Multiple choice, exactly 4 options (a–d), exactly one correct.**
- **Distractors must be plausible-but-wrong**: real terms attached to the wrong mechanism, right numbers on the wrong concept, the common misconception. No filler options.
- **Length parity — the key must not be the longest option.** A detailed key beside three stub distractors leaks the answer: the learner scores well by picking the longest string and the quiz measures nothing. Every option gets the same length and the same grain of specificity (aim within ~±40 chars of the others, and let a *distractor* be the longest more often than not). Fix by **lengthening the distractors** into fully-specified wrong beliefs, never by trimming detail out of the key — if the key needs a clause the distractors can't match, move that clause into `explain`.
  *This is not hypothetical.* One course's eleven banks were authored with ~127-character keys against
  ~48-character distractors. The key was the longest option in 531 of 610 questions, so "always pick the
  longest" scored 87 % against a 25 % chance baseline — one chapter went 59/60. The learner spotted it
  before any check did. `validate_quiz.py` now hard-fails above 45 %. Repairing every bank brought the
  same measure to **159/626 (25.4 %), exactly chance**, with the mean key-minus-distractor delta down
  from +49.6 to +16.8 characters.
  Aim for **~25 %, not 0 %**: if the key is *never* the longest, "eliminate the longest" lifts a blind guess
  from 25 % to 33 %, so the validator warns below 10 % too. The cheap repair loop is to lengthen distractors
  into fully-specified wrong beliefs until one clearly exceeds the key, then raise the shortest one so the
  *mean* delta stays under 40. `build_app.py` prints the leak table on every build.
- **Shuffle the correct answer's position while authoring** — spread a/b/c/d roughly evenly across the quiz. Option order is frozen once written.
- **Tiering:** group questions into lettered sections by topic; each section is Tier 1 (core, double-weighted) or Tier 2 (light). Tier assignment follows what load-bears for the learner's stated goals.
- **Inversions** ("which is NOT…", "all of these EXCEPT…"): use sparingly, bold the negation, and list them in `notes` so grading can distinguish careless reading from knowledge gaps.
- **Include a short `explain` per question** — one sentence on why the right answer is right; shown by the app after submission.
- Sizing: ~0.7–1 question per cheatsheet quiz hook; a dense chapter is typically 40–80 questions.

## Drag-to-order questions (`type: "order"`)

For sequences (pipelines, ordered steps) that learn badly as multiple choice, use an order question instead:

```json
{"n": 61, "section": "Z", "tier": 1, "type": "order",
 "q": "Order the parts of a raw HTTP request as they appear on the wire.",
 "items": ["Request line — method, target, version", "Header block — one pair per line",
           "Blank line — terminates the headers", "Body — the optional payload"],
 "explain": "Request line, headers, the blank line that ends them, then the optional body."}
```

- `items` are listed **in the correct order**; the app shuffles them for the learner and grades an exact match.
- 3–8 items. No `options`/`answer` (the ordered `items` *are* the key).
- `tier` still equals the section's tier; `explain` still required. Put them in a dedicated section (e.g. `Z — Sequences`).
- Confidence, guess-flagging and scoring work exactly as for MCQs.

## Taking conventions (encoded in the app)

- Closed book. One answer per question. A per-question **guess flag** (`?`) marks lucky guesses — they score as correct but are excluded from 🟢 mastery.
- Pushback is welcome: the app has a per-question note field; objections travel in the results block.

## Quiz JSON schema (`quizzes/<id>.json`)

```json
{
  "id": "ch3",
  "title": "Ch 3 — <Chapter title> Diagnostic",
  "chapters": "3",
  "sections": [
    {"id": "A", "name": "<Topic of this section>", "tier": 1}
  ],
  "questions": [
    {
      "n": 1,
      "section": "A",
      "tier": 1,
      "q": "Question text (markdown-lite: **bold**, *italic*, `code`).",
      "options": ["…", "…", "…", "…"],
      "answer": "c",
      "explain": "One-line why."
    }
  ],
  "notes": {"inversions": [5], "authoring": "anything grading should know"}
}
```

Constraints (enforced by `build_app.py`): `n` unique and contiguous from 1; every `section` referenced exists; exactly 4 options; `answer` ∈ a–d; every section has ≥1 question.

## Scoring (computed by the app and re-computed by `record_results.py`)

- Raw score = correct / total.
- Weighted score = per-question points (Tier 1 = 2, Tier 2 = 1) summed over correct answers ÷ total possible.
- Per-section: correct/total + percentage.
- Flags (`guess`, `self-corrected`) score as correct but are reported separately and cap that concept at 🟡.
