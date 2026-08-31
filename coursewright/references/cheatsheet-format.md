# Cheatsheet format

One markdown file per course/book. Chapters appear **in book order** — insert new chapters between their neighbors, never append out of order (if forced to, add an italic note explaining what's missing).

## File skeleton

```markdown
# <Book Title> — <Author>

# OVERVIEW
**Thesis:** one paragraph — the book's central claim.
**Everything hangs off these ideas:**
- 3–5 bullets: the load-bearing ideas of the whole book.

---

## Chapter N — <Title>

**TL;DR:** one paragraph. What the chapter covers, its organizing split, and the single most important takeaway — bold the key terms.

### 1. <Concept-group name>
### 2. <Concept-group name>
...

### 🔑 Key terms
### 🎯 Quiz Hooks
```

## Concept cards

Each numbered `###` section holds one or more concept cards:

```markdown
**Term or claim** — one-line definition.
- **Why:** why it matters / what problem it solves.
- **How:** mechanism, formula, or procedure.
- **e.g.** concrete example, with the book's actual numbers/names.
- **vs.** contrast with the thing it's confused with.
```

Not every card needs all four lines — use the ones that carry weight. Other allowed line labels: **Gotcha:**, **Intuition:**, **Origin:**, ⚠️ **Warning:**, 💡 **Tip:**. Keep the book's specific numbers, benchmark names, and citations — those are what quizzes are made from.

## 🔑 Key terms

Terse `term — definition` pairs, separated by ` · `, one long paragraph. Every bolded term from the cards should appear.

## 🎯 Quiz Hooks

`- Q: … → A: …` pairs. These are the ready-made oral-quiz questions and the seed set for the diagnostic quiz. Aim for 15–40 per chapter. Answers must be self-contained (a reader who missed the chapter learns the fact from the A alone).
