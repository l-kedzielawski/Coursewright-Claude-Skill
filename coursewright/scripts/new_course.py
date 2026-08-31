#!/usr/bin/env python3
"""Scaffold a new course folder for the Coursewright skill.

Usage: python3 new_course.py <courses-root> <slug> --title "…" [--source PATH] [--cheatsheet PATH]
                            [--goals "…"] [--units "Chapter" ]

Creates courses/<slug>/{course.json, quizzes/, learn/, short/, results/, prequiz/, labs/, app/} and, unless
--cheatsheet points at an existing file, a cheatsheet skeleton at courses/<slug>/CHEATSHEET.md in the
house format (see references/cheatsheet-format.md). Idempotent: refuses to overwrite an existing course.json.
"""
import argparse, json, datetime, sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="courses root folder, e.g. courses")
    ap.add_argument("slug")
    ap.add_argument("--title", required=True)
    ap.add_argument("--source", default="", help="path/URL of the book, playlist, transcript folder …")
    ap.add_argument("--cheatsheet", default="", help="existing cheatsheet path (relative to the course folder or absolute)")
    ap.add_argument("--goals", default="", help="one line: what the learner optimizes for — drives Tier assignment")
    ap.add_argument("--units", default="Chapter", help="what a content unit is called: Chapter, Level, Episode, Module …")
    a = ap.parse_args()

    course_dir = Path(a.root) / a.slug
    cj = course_dir / "course.json"
    if cj.exists():
        print(f"refusing to overwrite existing {cj}", file=sys.stderr); sys.exit(1)
    for sub in ("quizzes", "learn", "short", "results", "prequiz", "labs", "app"):
        (course_dir / sub).mkdir(parents=True, exist_ok=True)

    sheet_rel = a.cheatsheet or "CHEATSHEET.md"
    sheet = (course_dir / sheet_rel) if not Path(sheet_rel).is_absolute() else Path(sheet_rel)
    if not sheet.exists():
        sheet.write_text(f"""# {a.title}

# OVERVIEW
**Thesis:** one paragraph — the central claim of this material.
**Everything hangs off these ideas:**
- …

---

## {a.units} 1 — Title

**TL;DR:** one paragraph.

### 1. Concept group
**Term** — one-line definition.
- **Why:** …
- **How:** …
- **e.g.** …
- **vs.** …

### 🔑 Key terms
term — definition · term — definition

### 🎯 Quiz Hooks
- Q: … → A: …
""")
    course = {
        "course": a.slug, "title": a.title, "source": a.source, "cheatsheet": sheet_rel,
        "unitName": a.units,
        "created": datetime.date.today().isoformat(), "goals": a.goals,
        "chapters": [], "quizzes": [], "results": [], "mastery": {}, "schedule": [],
        "log": [{"date": datetime.date.today().isoformat(), "event": "Course created."}], "learn": [],
    }
    cj.write_text(json.dumps(course, indent=1, ensure_ascii=False) + "\n")
    print(f"OK: {course_dir} created (cheatsheet: {sheet}). Next: write the first {a.units.lower()} into the "
          f"cheatsheet, run ingest_learn.py, author quizzes/<id>.json, then build_app.py.")


if __name__ == "__main__":
    main()
