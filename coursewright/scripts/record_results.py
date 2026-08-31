#!/usr/bin/env python3
"""Record a quiz attempt into course.json, re-scoring from the quiz file.

Usage: python3 record_results.py <course-dir> <results-file.json | ->
Reads the results block (file, or stdin with '-'), ignores any client-computed
scores, recomputes raw / tier-weighted / per-section scores, appends to
course.json results, updates quiz status + suggested mastery, prints a summary.
"""
import json, sys
from typing import NoReturn
from pathlib import Path

LETTERS = ("a", "b", "c", "d")


def die(msg) -> NoReturn:
    print(f"RECORD FAILED: {msg}", file=sys.stderr)
    sys.exit(1)


def is_correct(q, a):
    if q.get("type") == "order":
        return isinstance(a, list) and a == list(range(len(q["items"])))
    return a == q.get("answer")


def main():
    if len(sys.argv) != 3:
        die("usage: record_results.py <course-dir> <results.json | ->")
    course_dir = Path(sys.argv[1])
    course = json.loads((course_dir / "course.json").read_text())

    raw_in = sys.stdin.read() if sys.argv[2] == "-" else Path(sys.argv[2]).read_text()
    try:
        res = json.loads(raw_in)
    except json.JSONDecodeError as e:
        die(f"results block is not valid JSON ({e}) — ask the user to re-export from the app")

    qid = res.get("quiz")
    entry = next((q for q in course.get("quizzes", []) if q["id"] == qid), None)
    if not entry:
        die(f"unknown quiz id {qid!r}; known: {[q['id'] for q in course.get('quizzes', [])]}")
    quiz = json.loads((course_dir / entry["file"]).read_text())

    answers = {str(k): v for k, v in (res.get("answers") or {}).items()}
    flags = {str(k): v for k, v in (res.get("flags") or {}).items()}
    notes = {str(k): v for k, v in (res.get("notes") or {}).items()}
    confidence = {str(k): v for k, v in (res.get("confidence") or {}).items()}
    explain_back = {str(k): v for k, v in (res.get("explainBack") or {}).items()}
    by_n = {str(q["n"]): q for q in quiz["questions"]}
    unknown = [n for n in answers if n not in by_n]
    if unknown:
        die(f"answers for questions that don't exist in {qid}: {unknown}")
    missing = [q["n"] for q in quiz["questions"] if str(q["n"]) not in answers]
    if not answers:
        die("results block has no answers")
    bad = {}
    for n, a in answers.items():
        q = by_n[n]
        if q.get("type") == "order":
            if not (isinstance(a, list) and sorted(a) == list(range(len(q["items"])))):
                bad[n] = a
        elif a not in LETTERS:
            bad[n] = a
    if bad:
        die(f"invalid answers: {bad}")


    # re-score
    secs = {s["id"]: [0, 0] for s in quiz["sections"]}
    raw_ok = w_pts = w_max = 0
    wrong, flagged_ok = [], []
    for q in quiz["questions"]:
        n = str(q["n"])
        w = 2 if q["tier"] == 1 else 1
        w_max += w
        secs[q["section"]][1] += 1
        if n in answers and is_correct(q, answers[n]):
            raw_ok += 1
            w_pts += w
            secs[q["section"]][0] += 1
            if n in flags or confidence.get(n) == 1:
                flagged_ok.append(q["n"])
        else:
            key = "order" if q.get("type") == "order" else q["answer"]
            wrong.append((q["n"], answers.get(n, "—"), key, q["section"]))

    attempt = 1 + sum(1 for r in course.get("results", []) if r["quiz"] == qid)
    record = {
        "quiz": qid, "date": res.get("date"), "attempt": attempt,
        "answers": answers, "flags": flags, "notes": notes,
        "confidence": confidence, "explainBack": explain_back,
        "partial": [len(answers), len(quiz["questions"])] if missing else None,
        "score": {
            "raw": [raw_ok, len(quiz["questions"])],
            "weightedPct": round(w_pts / w_max * 1000) / 10,
            "sections": secs,
        },
    }
    course.setdefault("results", []).append(record)
    entry["status"] = "taken"
    best = entry.get("best") or {}
    if not best or record["score"]["weightedPct"] > float(str(best.get("weighted", "0")).rstrip("%")):
        entry["best"] = {"raw": f"{raw_ok}/{len(quiz['questions'])}",
                         "weighted": f"{record['score']['weightedPct']}%"}
    # suggested per-section mastery (Claude refines into clusters afterwards)
    sugg = {}
    for s in quiz["sections"]:
        ok, tot = secs[s["id"]]
        sec_flagged = any((str(q["n"]) in flags or confidence.get(str(q["n"])) == 1)
                          and str(q["n"]) in answers and is_correct(q, answers[str(q["n"])])
                          for q in quiz["questions"] if q["section"] == s["id"])
        pct = ok / tot
        sugg[s["id"]] = "green" if pct == 1 and not sec_flagged else ("yellow" if pct >= 0.7 else "red")

    (course_dir / "course.json").write_text(json.dumps(course, indent=1, ensure_ascii=False) + "\n")

    print(f"RECORDED: {qid} attempt {attempt} — {raw_ok}/{len(quiz['questions'])} raw, "
          f"{record['score']['weightedPct']}% tier-weighted"
          + (f" — PARTIAL: {len(missing)} unanswered (scored wrong): {missing}" if missing else ""))
    for s in quiz["sections"]:
        ok, tot = secs[s["id"]]
        t = "×2" if s["tier"] == 1 else "  "
        print(f"  {s['id']} {t} {ok:>3}/{tot:<3} {round(ok/tot*100):>3}%  [{sugg[s['id']]}]  {s['name']}")
    if flagged_ok:
        print(f"  correct-but-flagged (not eligible for green): {flagged_ok}")
    if wrong:
        print("  wrong: " + ", ".join(f"Q{n} ({a}→{k}, sec {s})" for n, a, k, s in wrong))
    cw = [q["n"] for q in quiz["questions"] if confidence.get(str(q["n"])) == 3
          and str(q["n"]) in answers and not is_correct(q, answers[str(q["n"])])]
    if cw:
        print(f"  CONFIDENT-AND-WRONG (broken model, highest priority): {cw}")
    if explain_back:
        print("  explain-back texts to check:")
        for n, t in list(explain_back.items())[:12]:
            print(f"    Q{n}: {str(t)[:160]}")
    inv = (quiz.get("notes") or {}).get("inversions") or []
    winv = [n for n, *_ in wrong if n in inv]
    if winv:
        print(f"  note: {winv} are inversion questions — check for careless reading before calling them gaps")
    print("Now: cluster the wrong answers, report the mastery map + drill plan, correct any wrong "
          "explain-back texts, update course.json mastery/schedule, and rebuild the app. "
          "(Mastery 🟢 needs 3 correct days — a single clean pass is 🟡.)")


if __name__ == "__main__":
    main()
