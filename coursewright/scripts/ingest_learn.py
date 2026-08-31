#!/usr/bin/env python3
"""Derive Learn + Vocab data for one chapter from the course cheatsheet (house format).

Usage: python3 ingest_learn.py <course-dir> <heading-match> [--id <slug>]
e.g.   python3 ingest_learn.py courses/my-book "Chapter 3"
       python3 ingest_learn.py courses/my-wargame "Level 7" --id level7

Content-agnostic: a "chapter" is any `## ` heading in the cheatsheet — "Chapter 3", "Level 7",
"Episode 12", "Module 2", "Part B". The unit is the text from that heading to the next `## `.
The learn id defaults to the heading's first word + number, lowercased and abbreviated
("Chapter 6b" → ch6b, "Level 7" → level7, "Episode 12" → ep12); override with --id.

Parses the unit whose `## ` heading contains the match string:
TL;DR, numbered concept sections (cards = blank-line-separated blocks), 🔑 Key terms
(vocab: 'term — definition' pairs split on ' · '), 🎯 Quiz Hooks ('- Q: … → A: …').
Writes <course-dir>/learn/<slug>.json and registers it in course.json.learn.
Prints a parse report — check counts look sane; fix the cheatsheet markdown if not.
"""
import json, re, sys
from typing import NoReturn
from pathlib import Path


def die(msg) -> NoReturn:
    print(f"INGEST FAILED: {msg}", file=sys.stderr)
    sys.exit(1)


ABBREV = {"chapter": "ch", "episode": "ep", "lecture": "lec", "lesson": "les", "section": "sec", "module": "mod", "week": "wk"}


def unit_slug(title):
    """'Chapter 6b — …' → 'ch6b'; 'Level 7 — …' → 'level7'; 'Talk: Foo' → 'talk-foo'."""
    m = re.match(r"\s*([A-Za-z]+)\s+([0-9]+[A-Za-z]?|[A-Z])\b", title)
    if m:
        word = m.group(1).lower()
        return ABBREV.get(word, word) + m.group(2).lower()
    return re.sub(r"[^0-9a-z]+", "-", title.lower()).strip("-")[:40] or "unit"


def main():
    args = sys.argv[1:]
    forced_id = None
    if "--id" in args:
        i = args.index("--id")
        if i + 1 >= len(args):
            die("--id needs a value")
        forced_id = args[i + 1]
        del args[i:i + 2]
    if len(args) != 2:
        die("usage: ingest_learn.py <course-dir> <heading-match> [--id <slug>]")
    course_dir = Path(args[0])
    match = args[1]
    course = json.loads((course_dir / "course.json").read_text())
    sheet = (course_dir / course["cheatsheet"]).resolve()
    if not sheet.exists():
        die(f"cheatsheet not found: {sheet}")
    text = sheet.read_text()

    # isolate the chapter
    heads = [(m.start(), m.group(1).strip()) for m in re.finditer(r"^## (.+)$", text, re.M)
             if not m.group(1).strip().upper().startswith("OVERVIEW")]
    hits = [(i, t) for i, (_s, t) in enumerate(heads) if match.lower() in t.lower()]
    if len(hits) != 1:
        die(f"heading match {match!r} found {len(hits)} times: {[t for _, t in hits]}")
    idx = hits[0][0]
    start = heads[idx][0]
    end = heads[idx + 1][0] if idx + 1 < len(heads) else len(text)
    chap = text[start:end]
    title = heads[idx][1]

    m = re.search(r"^\*\*TL;DR:\*\*\s*(.+?)(?=\n\n|\n###)", chap, re.M | re.S)
    tldr = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""

    # split into ### sections
    parts = re.split(r"^### ", chap, flags=re.M)[1:]
    sections, hooks, vocab = [], [], []
    for part in parts:
        name, _, body = part.partition("\n")
        name = name.strip()
        body = body.strip()
        if name.startswith("🎯"):
            for qm in re.finditer(r"^- Q:\s*(.+?)\s*(?:→|->)\s*A:\s*(.+?)(?=\n- Q:|\Z)", body, re.M | re.S):
                hooks.append({"q": re.sub(r"\s+", " ", qm.group(1)).strip(),
                              "a": re.sub(r"\s+", " ", qm.group(2)).strip()})
        elif name.startswith("🔑"):
            blob = re.sub(r"\s+", " ", body)
            for item in blob.split(" · "):
                term, sep, definition = item.partition(" — ")
                if sep and 0 < len(term.strip()) < 120:
                    vocab.append({"term": term.strip().rstrip("."), "def": definition.strip().rstrip(".")})
        else:
            name = re.sub(r"^\d+\.\s*", "", name)
            cards = []
            for block in re.split(r"\n\s*\n", body):
                block = block.strip()
                if not block:
                    continue
                lines = [ln.rstrip() for ln in block.split("\n") if ln.strip()]
                tm = re.match(r"\*\*(.+?)\*\*", lines[0])
                cards.append({"term": tm.group(1).strip() if tm else None, "lines": lines})
            if cards:
                sections.append({"name": name, "cards": cards})

    # attach card pointers to vocab where a card term matches
    def norm(s):
        return re.sub(r"[^a-z0-9]+", "", s.lower())
    card_terms = {}
    for si, s in enumerate(sections):
        for ci, c in enumerate(s["cards"]):
            if c["term"]:
                card_terms[norm(c["term"])] = [si, ci]
    for v in vocab:
        nv = norm(v["term"])
        hit = card_terms.get(nv) or next((loc for t, loc in card_terms.items() if nv and (nv in t or t in nv)), None)
        if hit:
            v["card"] = hit

    slug = forced_id or unit_slug(title)
    out = {"id": slug, "title": title, "tldr": tldr, "sections": sections, "hooks": hooks, "vocab": vocab}
    (course_dir / "learn").mkdir(exist_ok=True)
    outf = course_dir / "learn" / f"{slug}.json"
    outf.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")

    learn = course.setdefault("learn", [])
    entry = next((e for e in learn if e["id"] == slug), None)
    if entry:
        entry["file"] = f"learn/{slug}.json"
    else:
        learn.append({"id": slug, "file": f"learn/{slug}.json"})
    learn.sort(key=lambda e: e["id"])
    (course_dir / "course.json").write_text(json.dumps(course, indent=1, ensure_ascii=False) + "\n")

    print(f"OK: {outf.name} — '{title}': {len(sections)} sections, "
          f"{sum(len(s['cards']) for s in sections)} cards, {len(hooks)} hooks, {len(vocab)} vocab "
          f"({sum(1 for v in vocab if 'card' in v)} linked to cards)")


if __name__ == "__main__":
    main()
