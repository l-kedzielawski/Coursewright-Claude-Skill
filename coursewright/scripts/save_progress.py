#!/usr/bin/env python3
"""Save the app's exported progress into course.json so a browser wipe can't erase it.

Usage: python3 save_progress.py <course-dir> <export.json | ->

Accepts two export kinds from the app:
  kind "sync"  — the dashboard's *Sync to Claude* block: flashcard SRS state, question SRS state
                 (Today sessions + quiz attempts), session logs, prequiz results, lab status,
                 explain-back texts. This is the normal case.
  kind "srs"   — the legacy flashcards-only block (older builds).

Every map is MERGED per key, keeping whichever copy was reviewed most recently (`last`/`date`);
newer local work is never overwritten. Rebuild the app afterwards so the snapshot is baked in.
"""
import json, sys
from typing import NoReturn
from pathlib import Path


def die(msg) -> NoReturn:
    print(f"SAVE FAILED: {msg}", file=sys.stderr)
    sys.exit(1)


def merge_by_last(existing, incoming, key="last", label="record"):
    added = updated = kept = 0
    merged = dict(existing)
    for k, rec in incoming.items():
        if not isinstance(rec, dict):
            die(f"{label} {k!r} is malformed — re-copy from the app")
        old = existing.get(k)
        if old is None:
            merged[k] = rec; added += 1
        elif (rec.get(key) or "") >= (old.get(key) or ""):
            if rec != old: updated += 1
            else: kept += 1
            merged[k] = rec
        else:
            kept += 1
    return merged, added, updated, kept


def main():
    if len(sys.argv) != 3:
        die("usage: save_progress.py <course-dir> <export.json | ->")
    course_dir = Path(sys.argv[1])
    cj_path = course_dir / "course.json"
    if not cj_path.exists():
        die(f"{cj_path} not found")
    course = json.loads(cj_path.read_text(encoding="utf-8"))

    raw = sys.stdin.read() if sys.argv[2] == "-" else Path(sys.argv[2]).read_text(encoding="utf-8")
    try:
        exp = json.loads(raw)
    except json.JSONDecodeError as e:
        die(f"not valid JSON ({e}) — ask the user to re-copy from the app dashboard")

    kind = exp.get("kind")
    if kind not in ("sync", "srs"):
        die(f"expected kind 'sync' (or legacy 'srs'), got {kind!r} — a quiz results block goes to record_results.py")
    if exp.get("course") != course.get("course"):
        die(f"export is for course {exp.get('course')!r}, this folder is {course.get('course')!r}")
    date = (exp.get("date") or "")[:10]
    report = []

    # flashcards
    cards_in = exp.get("srs") if kind == "sync" else exp.get("cards")
    cards_in = cards_in or {}
    if cards_in:
        snap = course.get("srsSnapshot") or {}
        merged, a, u, k = merge_by_last(snap.get("cards") or {}, cards_in, label="card")
        course["srsSnapshot"] = {"date": date, "cards": merged}
        report.append(f"flashcards: {len(merged)} on disk ({a} new, {u} updated)")
        lapsed = sorted((kk for kk, c in merged.items() if (c.get("lapses") or 0) >= 2), key=lambda kk: -(merged[kk].get("lapses") or 0))
        if lapsed:
            report.append("  repeatedly failed terms: " + ", ".join(f"{kk.split('::',1)[-1]} ×{merged[kk].get('lapses')}" for kk in lapsed[:12]))

    if kind == "sync":
        # question-level SRS
        items_in = exp.get("qsrs") or {}
        if items_in:
            snap = course.get("qsrsSnapshot") or {}
            merged, a, u, k = merge_by_last(snap.get("items") or {}, items_in, label="question item")
            course["qsrsSnapshot"] = {"date": date, "items": merged}
            grad = sum(1 for v in merged.values() if v.get("grad"))
            report.append(f"questions: {len(merged)} scheduled ({a} new, {u} updated) · {grad} graduated (3 correct days)")
            hard = sorted((kk for kk, v in merged.items() if (v.get("lapses") or 0) >= 2), key=lambda kk: -(merged[kk].get("lapses") or 0))
            if hard:
                report.append("  repeatedly missed questions: " + ", ".join(f"{kk} ×{merged[kk].get('lapses')}" for kk in hard[:15]))

        # sessions (append, dedupe by id)
        sessions = course.setdefault("sessions", [])
        have = {s.get("id") for s in sessions}
        new_sessions = [s for s in (exp.get("sessions") or []) if s.get("id") and s["id"] not in have]
        for s in new_sessions:
            sessions.append(s)
        if new_sessions:
            n_items = sum(len(s.get("items") or []) for s in new_sessions)
            n_ok = sum(1 for s in new_sessions for it in (s.get("items") or []) if it.get("correct"))
            cw = [(it["quiz"], it["n"]) for s in new_sessions for it in (s.get("items") or []) if not it.get("correct") and it.get("confidence") == 3]
            report.append(f"sessions: {len(new_sessions)} new ({n_ok}/{n_items} correct)")
            if cw:
                report.append("  confident-and-wrong: " + ", ".join(f"{q}::Q{n}" for q, n in cw[:15]))
            eb = [(it["quiz"], it["n"], it["explainBack"]) for s in new_sessions for it in (s.get("items") or []) if it.get("explainBack")]
            if eb:
                report.append(f"  {len(eb)} explain-back texts to check (see below)")
                for q, n, t in eb[:10]:
                    report.append(f"    {q}::Q{n}: {t[:160]}")

        # prequiz results → course.prequizResults + chapters[].prequiz
        pq_in = exp.get("prequiz") or {}
        if pq_in:
            store = course.setdefault("prequizResults", {})
            merged, a, u, k = merge_by_last(store, pq_in, key="date", label="prequiz")
            course["prequizResults"] = merged
            report.append(f"prequizzes: {a} new, {u} updated")
            for pid, rec in pq_in.items():
                report.append(f"  {pid}: {rec.get('hits')}/{rec.get('total')} hit, {rec.get('partial', 0)} partial — misses are the first drill after reading")

        # labs
        labs_in = exp.get("labs") or {}
        if labs_in:
            store = course.setdefault("labs", {})
            merged, a, u, k = merge_by_last(store, labs_in, key="date", label="lab")
            course["labs"] = merged
            done = [kk for kk, v in merged.items() if v.get("status") == "done"]
            report.append(f"labs: {len(done)} done ({', '.join(done) or '—'})")

        # finished quiz attempts that were never handed over separately
        att_in = exp.get("attempts") or {}
        if att_in:
            report.append(f"quiz attempts in this block: {', '.join(sorted(att_in))} — "
                          f"run record_results.py on each (they are NOT recorded by this script)")
            adir = course_dir / "results"
            adir.mkdir(exist_ok=True)
            for qid, att in att_in.items():
                f = adir / f"attempt-{qid}-{(att.get('date') or date)}.json"
                f.write_text(json.dumps(att, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                report.append(f"  saved {f.name}")

        # written short answers (production-format retrieval) — Claude checks these against the rubric
        sa_in = exp.get("shortAnswers") or {}
        if sa_in:
            store_sa = course.setdefault("shortAnswers", {})
            merged, a, u, k = merge_by_last(store_sa, sa_in, key="date", label="short answer")
            course["shortAnswers"] = merged
            to_check = [(kk, v) for kk, v in sa_in.items() if (v.get("text") or "").strip()]
            report.append(f"written answers: {a} new, {u} updated — {len(to_check)} to check against the rubric")
            for kk, v in to_check[:10]:
                report.append(f"    {kk} [self: {v.get('self')}]: {(v.get('text') or '')[:200]}")

        # explain-back texts (from Review)
        eb_in = exp.get("explainBack") or {}
        if eb_in:
            store = course.setdefault("explainBack", {})
            n = 0

            def _rec(v):
                return v if isinstance(v, dict) else {"text": v or "", "date": ""}

            for qid, m in eb_in.items():
                dst = store.setdefault(qid, {})
                for qn, val in m.items():
                    new, old = _rec(val), _rec(dst.get(qn)) if qn in dst else None
                    # newest wins; Claude's corrections live in course["explainFeedback"] and are never touched here
                    if old is None or (new.get("date") or "") > (old.get("date") or "") or (
                            not old.get("date") and new.get("text") != old.get("text")):
                        dst[qn] = new
                        n += 1
            if n:
                report.append(f"explanations: {n} new/changed — read them; put any correction in "
                              f"course.json['explainFeedback'] (never edit explainBack, the app owns it)")
                for qid, m in eb_in.items():
                    for qn, val in list(m.items())[:6]:
                        report.append(f"    {qid}::Q{qn}: {(_rec(val).get('text') or '')[:160]}")

    if not report:
        die("export contained nothing to save")

    course.setdefault("log", []).append({"date": date, "event": "Progress synced from the app: " + "; ".join(r.strip() for r in report if not r.startswith("  "))})
    cj_path.write_text(json.dumps(course, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("SAVED into course.json:")
    for r in report:
        print("  " + r)
    print("Now: rebuild the app (build_app.py) so the snapshot is baked in; use the repeatedly-missed and "
          "confident-and-wrong lists as drill candidates; and for any wrong explain-back text write the "
          "correction into course.json['explainFeedback'][<quiz>][<n>] = {verdict, note, date} — that field is "
          "yours, never overwritten by a sync, and shows up under the answer in Review.")
    if (exp.get("attempts") or {}):
        print("Also: run record_results.py on each saved attempt-*.json listed above.")


if __name__ == "__main__":
    main()
