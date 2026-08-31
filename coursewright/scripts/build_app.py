#!/usr/bin/env python3
"""Build the Coursewright quiz app: inject course.json + all quizzes into the HTML template.

Usage: python3 build_app.py <course-dir>
Writes <course-dir>/app/index.html. Validates quiz files first and fails loudly.
"""
import json, re, sys, datetime
from typing import NoReturn
from pathlib import Path

LETTERS = ("a", "b", "c", "d")
SKILL_DIR = Path(__file__).resolve().parent.parent


def _inline(t):
    """Minimal inline markdown → HTML (escape first, then bold/italic/code/links)."""
    t = (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?![*\w])", r"<i>\1</i>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)
    return t


def _unitize(text, unit):
    """Rewrite the guide's generic word "chapter" to the course's own unit name (Level, Episode…).

    Case-preserving, word-boundary only. A no-op for Chapter-based courses.
    """
    if not unit or unit.strip().lower() == "chapter":
        return text
    u = unit.strip()

    def sub(m):
        w = m.group(0)
        rep = u + "s" if w.lower().endswith("s") else u
        if w[0].isupper():
            return rep[0].upper() + rep[1:]
        return rep[0].lower() + rep[1:]

    return re.sub(r"\bchapters?\b", sub, text, flags=re.I)


def render_howto(md_text):
    """Split a how-to-study markdown file into `## ` sections and render each to HTML.

    Supports: ## / ### headings, paragraphs, - bullets (one level of nesting by 2-space
    indent), 1. numbered lists, > quotes, | tables |, **bold**, *italic*, `code`, [links]().
    Deliberately tiny — the guide is prose, not a document format.
    """
    sections, cur = [], None
    lines = md_text.splitlines()
    i = 0

    def flush_para(buf, out):
        if buf:
            out.append("<p>" + _inline(" ".join(x.strip() for x in buf)) + "</p>")
            buf.clear()

    para = []
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("## "):
            if cur: flush_para(para, cur["html"]); sections.append(cur)
            cur = {"title": ln[3:].strip(), "html": []}
            i += 1; continue
        if cur is None:               # text before the first ## (a # title, blurb) is skipped
            i += 1; continue
        out = cur["html"]
        if not ln.strip():
            flush_para(para, out); i += 1; continue
        if ln.startswith("### "):
            flush_para(para, out); out.append("<h3>" + _inline(ln[4:].strip()) + "</h3>"); i += 1; continue
        if ln.startswith(">"):
            flush_para(para, out); q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i].lstrip("> ").rstrip()); i += 1
            out.append("<blockquote>" + _inline(" ".join(q)) + "</blockquote>"); continue
        if ln.startswith("|"):
            flush_para(para, out); rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
            if not rows:
                continue
            h = "<table><thead><tr>" + "".join("<th>" + _inline(c) + "</th>" for c in rows[0]) + "</tr></thead><tbody>"
            for r in rows[1:]:
                h += "<tr>" + "".join("<td>" + _inline(c) + "</td>" for c in r) + "</tr>"
            out.append(h + "</tbody></table>"); continue
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", ln)
        if m:
            flush_para(para, out)
            ordered = m.group(2)[0].isdigit()
            tag = "ol" if ordered else "ul"
            h = "<" + tag + ">"; open_sub = False
            while i < len(lines):
                m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", lines[i])
                if not m: break
                indent, text = len(m.group(1)), m.group(3)
                # continuation lines (indented, no bullet) belong to the previous item
                j = i + 1
                while j < len(lines) and lines[j].startswith("  ") and not re.match(r"^\s*([-*]|\d+\.)\s+", lines[j]):
                    text += " " + lines[j].strip(); j += 1
                if indent >= 2:
                    if not open_sub: h = h[:-5] + "<ul>" if h.endswith("</li>") else h + "<li><ul>"; open_sub = True
                    h += "<li>" + _inline(text) + "</li>"
                else:
                    if open_sub: h += "</ul></li>"; open_sub = False
                    h += "<li>" + _inline(text) + "</li>"
                i = j
            if open_sub: h += "</ul></li>"
            out.append(h + "</" + tag + ">"); continue
        para.append(ln); i += 1
    if cur: flush_para(para, cur["html"]); sections.append(cur)
    return [{"title": s_["title"], "html": "".join(s_["html"])} for s_ in sections]


def die(msg) -> NoReturn:
    print(f"BUILD FAILED: {msg}", file=sys.stderr)
    sys.exit(1)


def validate_question(q, fname, sec_tiers):
    n = q.get("n")
    if q.get("section") not in sec_tiers:
        die(f"{fname}: Q{n} references unknown section {q.get('section')!r}")
    if q.get("tier") not in (1, 2):
        die(f"{fname}: Q{n} tier must be 1 or 2")
    if q.get("tier") != sec_tiers[q["section"]]:
        die(f"{fname}: Q{n} tier {q.get('tier')} differs from its section's tier {sec_tiers[q['section']]}")
    if not (q.get("q") or "").strip():
        die(f"{fname}: Q{n} has empty question text")
    if not (q.get("explain") or "").strip():
        die(f"{fname}: Q{n} has no 'explain' — it is the feedback shown after a miss, and is required")
    if q.get("type") == "order":
        items = q.get("items") or []
        if not 3 <= len(items) <= 8:
            die(f"{fname}: Q{n} (order) needs 3–8 items, has {len(items)}")
        if "options" in q or "answer" in q:
            die(f"{fname}: Q{n} (order) must not have options/answer — 'items' in correct order is the key")
    else:
        if len(q.get("options", [])) != 4:
            die(f"{fname}: Q{n} has {len(q.get('options', []))} options (need 4)")
        if q.get("answer") not in LETTERS:
            die(f"{fname}: Q{n} answer {q.get('answer')!r} not in a-d")


def validate_quiz(qz, fname):
    for field in ("id", "title", "sections", "questions"):
        if field not in qz:
            die(f"{fname}: missing '{field}'")
    sec_tiers = {}
    for s in qz["sections"]:
        if not s.get("id"):
            die(f"{fname}: a section has no 'id'")
        if s.get("tier") not in (1, 2):
            die(f"{fname}: section {s['id']} tier must be 1 or 2")
        sec_tiers[s["id"]] = s["tier"]
    seen = set()
    for q in qz["questions"]:
        n = q.get("n")
        if n in seen:
            die(f"{fname}: duplicate question n={n}")
        seen.add(n)
        validate_question(q, fname, sec_tiers)
    if seen != set(range(1, len(seen) + 1)):
        die(f"{fname}: question numbers not contiguous from 1")
    used = {q["section"] for q in qz["questions"]}
    if used != set(sec_tiers):
        die(f"{fname}: sections with no questions: {set(sec_tiers) - used}")


def load_dir(course_dir, sub, required):
    """Load every *.json in <course>/<sub>/ keyed by its 'id' (falls back to the file stem)."""
    out = {}
    d = course_dir / sub
    if not d.exists():
        return out
    for f in sorted(d.glob("*.json")):
        try:
            obj = json.loads(f.read_text())
        except json.JSONDecodeError as e:
            die(f"{f}: invalid JSON ({e})")
        for field in required:
            if field not in obj:
                die(f"{f}: missing '{field}'")
        key = obj.get("id") or f.stem
        if key in out:
            die(f"{f}: duplicate id {key!r} in {sub}/ — it would silently replace another entry")
        out[key] = obj
    return out


def main():
    if len(sys.argv) != 2:
        die("usage: build_app.py <course-dir>")
    course_dir = Path(sys.argv[1])
    cj_path = course_dir / "course.json"
    if not cj_path.exists():
        die(f"{cj_path} not found")
    course = json.loads(cj_path.read_text())

    quizzes = {}
    for entry in course.get("quizzes", []):
        qf = course_dir / entry["file"]
        if not qf.exists():
            die(f"quiz file missing: {qf}")
        qz = json.loads(qf.read_text())
        validate_quiz(qz, qf.name)
        if qz["id"] != entry["id"]:
            die(f"{qf.name}: id {qz['id']!r} != course.json entry {entry['id']!r}")
        quizzes[qz["id"]] = qz

    learn = {}
    for entry in course.get("learn", []):
        lf = course_dir / entry["file"]
        if not lf.exists():
            die(f"learn file missing: {lf}")
        lj = json.loads(lf.read_text())
        for field in ("id", "title", "sections", "hooks", "vocab"):
            if field not in lj:
                die(f"{lf.name}: missing '{field}'")
        learn[lj["id"]] = lj

    prequiz = load_dir(course_dir, "prequiz", ("chapter", "title", "questions"))
    for pid, pq in prequiz.items():
        for i, q in enumerate(pq["questions"]):
            if not q.get("q") or not q.get("a"):
                die(f"prequiz/{pid}.json: question {i} needs 'q' and 'a'")
    short = load_dir(course_dir, "short", ("chapter", "title", "questions"))
    for sid, sq in short.items():
        seen = set()
        for q in sq["questions"]:
            if q.get("n") in seen:
                die(f"short/{sid}.json: duplicate n={q.get('n')}")
            seen.add(q.get("n"))
            if not (q.get("q") or "").strip():
                die(f"short/{sid}.json: question {q.get('n')} has no 'q'")
            if not q.get("rubric"):
                die(f"short/{sid}.json: question {q.get('n')} needs a 'rubric' (the points the answer must cover)")
    labs = load_dir(course_dir, "labs", ("chapter", "title", "goal", "check"))
    lab_status = course.get("labs") or {}          # {lab-id: {status, date}} — written by save_progress.py
    for lid, lab in labs.items():
        if lid in lab_status:
            lab["status"] = lab_status[lid].get("status", lab.get("status", "pending"))

    # "How to study" guide: the skill's reference is always included; a course may append
    # its own how-to-study.md (e.g. lab instructions specific to that book).
    howto_path = SKILL_DIR / "references" / "how-to-study.md"
    if not howto_path.exists():
        die(f"{howto_path} missing — the study guide ships with the skill and must be present")
    unit = course.get("unitName") or "Chapter"
    howto = render_howto(_unitize(howto_path.read_text(), unit))
    extra = course_dir / "how-to-study.md"
    if extra.exists():
        howto += render_howto(_unitize(extra.read_text(), unit))
    if not howto:
        die("how-to-study.md rendered to zero sections — it needs '## ' headings")

    # Authoring leak that is invisible in the app and fatal to the whole point of the quiz:
    # if the key is reliably the longest option, "pick the longest" beats knowing the material.
    # Reported on every build (never fatal — a broken bank must still be openable while it is fixed).
    leaks = []
    for qid, qz in quizzes.items():
        mcq = [q for q in qz["questions"] if q.get("type") != "order" and len(q.get("options", [])) == 4]
        if not mcq:
            continue
        longest = 0
        for q in mcq:
            opts = [str(o) for o in q["options"]]
            ki = LETTERS.index(q["answer"])
            if len(opts[ki]) > max(len(o) for i, o in enumerate(opts) if i != ki):   # strict, as in validate_quiz.py
                longest += 1
        share = longest / len(mcq)
        if share > 0.35:
            leaks.append((share, qid, longest, len(mcq)))
    if leaks:
        leaks.sort(reverse=True)
        print("WARNING: answer-length leak — 'pick the longest option' scores well above 25% chance:",
              file=sys.stderr)
        for share, qid, longest, n in leaks:
            print(f"  {qid}: key is longest in {longest}/{n} ({share:.0%})", file=sys.stderr)
        print("  Fix by lengthening distractors to the key's specificity, then re-run "
              "validate_quiz.py until it passes.", file=sys.stderr)

    template = (SKILL_DIR / "assets" / "quiz-app-template.html").read_text()
    placeholder = "/*__COURSE_DATA__*/null"
    if placeholder not in template:
        die("placeholder not found in template")

    payload = {
        "course": course,
        "quizzes": quizzes,
        "learn": learn,
        "results": course.get("results", []),
        "mastery": course.get("mastery", {}),
        "srs": course.get("srsSnapshot") or {},
        "qsrs": course.get("qsrsSnapshot") or {},
        "prequiz": prequiz,
        "short": short,
        "labs": labs,
        "progress": {
            "prequiz": course.get("prequizResults") or {},
            "labs": lab_status,
            "explainBack": course.get("explainBack") or {},
            "explainFeedback": course.get("explainFeedback") or {},
            "shortAnswers": course.get("shortAnswers") or {},
        },
        "syncedSessions": [s_["id"] for s_ in (course.get("sessions") or []) if s_.get("id")],
        "howto": howto,
        "builtAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    html = template.replace(placeholder, json.dumps(payload, ensure_ascii=False)
                            .replace("</", "<\\/"))  # keep </script> sequences inert
    out = course_dir / "app" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(html)
    print(f"OK: {out} ({out.stat().st_size:,} bytes; {len(quizzes)} quizzes / "
          f"{sum(len(q['questions']) for q in quizzes.values())} questions; {len(learn)} learn chapters / "
          f"{sum(len(l['vocab']) for l in learn.values())} vocab terms; "
          f"srs snapshot: {len((course.get('srsSnapshot') or {}).get('cards', {}))} cards; "
          f"question srs: {len((course.get('qsrsSnapshot') or {}).get('items', {}))} items; "
          f"prequizzes: {len(prequiz)}; short-answer sets: {len(short)} "
          f"({sum(len(x['questions']) for x in short.values())} items); "
          f"labs: {len(labs)}; how-to-study: {len(howto)} sections)")


if __name__ == "__main__":
    main()
