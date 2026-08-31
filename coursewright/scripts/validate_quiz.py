#!/usr/bin/env python3
"""Validate one quiz JSON file against references/quiz-format.md (same rules build_app.py enforces,
plus authoring lint). Usage: python3 validate_quiz.py <quiz.json> [...]  — exits 1 on any failure."""
import json, sys, collections
from pathlib import Path

LETTERS = ("a", "b", "c", "d")


def check(path):
    errs, warns = [], []
    try:
        qz = json.loads(Path(path).read_text())
    except Exception as e:
        return [f"not valid JSON: {e}"], []
    for f in ("id", "title", "sections", "questions"):
        if f not in qz: errs.append(f"missing '{f}'")
    if errs: return errs, warns
    if any(not s.get("id") for s in qz["sections"]):
        errs.append("a section has no 'id'")
    sec_ids = {s.get("id") for s in qz["sections"]}
    for s in qz["sections"]:
        if s.get("tier") not in (1, 2): errs.append(f"section {s.get('id')} tier must be 1 or 2")
    seen, used, letters = set(), set(), collections.Counter()
    for q in qz["questions"]:
        n = q.get("n")
        if n in seen: errs.append(f"duplicate n={n}")
        seen.add(n)
        if q.get("section") not in sec_ids: errs.append(f"Q{n}: unknown section {q.get('section')!r}")
        used.add(q.get("section"))
        if q.get("type") == "order":
            items = q.get("items") or []
            if not 3 <= len(items) <= 8: errs.append(f"Q{n}: order question needs 3–8 items")
            if "options" in q or "answer" in q: errs.append(f"Q{n}: order question must not have options/answer")
        else:
            if len(q.get("options", [])) != 4: errs.append(f"Q{n}: {len(q.get('options', []))} options (need 4)")
            if q.get("answer") not in LETTERS: errs.append(f"Q{n}: answer {q.get('answer')!r} not in a-d")
            else: letters[q["answer"]] += 1
        if q.get("tier") not in (1, 2): errs.append(f"Q{n}: tier must be 1 or 2")
        sec = next((s for s in qz["sections"] if s["id"] == q.get("section")), None)
        if sec and q.get("tier") != sec.get("tier"): errs.append(f"Q{n}: tier {q.get('tier')} != section {sec['id']} tier {sec['tier']}")
        if not (q.get("explain") or "").strip(): errs.append(f"Q{n}: missing explain")
        if not (q.get("q") or "").strip(): errs.append(f"Q{n}: empty question")
        opts = q.get("options", []) if q.get("type") != "order" else q.get("items", [])
        if len(set(str(o).strip().lower() for o in opts)) != len(opts): errs.append(f"Q{n}: duplicate options/items")
    if seen and seen != set(range(1, len(seen) + 1)): errs.append("question numbers not contiguous from 1")
    if used != sec_ids: errs.append(f"sections with no questions: {sorted(sec_ids - used)}")
    total = sum(letters.values())
    if total >= 12:
        for L in LETTERS:
            share = letters[L] / total
            if share > 0.40 or share < 0.12:
                warns.append(f"answer letter '{L}' used {letters[L]}/{total} ({share:.0%}) — spread a–d more evenly")
    # length-cue leak: a longer key is a giveaway — "pick the longest option" must not beat chance
    mcq = [q for q in qz["questions"] if q.get("type") != "order" and len(q.get("options", [])) == 4
           and q.get("answer") in LETTERS]
    if mcq:
        longest, wide = [], []
        for q in mcq:
            opts = [str(o) for o in q["options"]]
            kl = len(opts[LETTERS.index(q["answer"])])
            others = [len(o) for i, o in enumerate(opts) if i != LETTERS.index(q["answer"])]
            if kl > max(others): longest.append(q["n"])   # strict: a tie leaks nothing
            if kl - (sum(others) / len(others)) > 40: wide.append(q["n"])
        share = len(longest) / len(mcq)
        if share > 0.45:
            errs.append(f"LENGTH LEAK: key is the longest option in {len(longest)}/{len(mcq)} "
                        f"({share:.0%}) — 'pick the longest' scores {share:.0%} vs 25% chance. "
                        f"Lengthen distractors to match the key's specificity.")
        elif share > 0.35:
            warns.append(f"key is the longest option in {len(longest)}/{len(mcq)} ({share:.0%}) — aim under 35%")
        elif share < 0.10 and len(mcq) >= 20:
            # Over-correcting is its own tell: if the key is NEVER the longest, eliminating the
            # longest option lifts a blind guess from 25% to 33%. Aim for roughly chance (~25%).
            warns.append(f"INVERSE tell: key is the longest in only {len(longest)}/{len(mcq)} "
                         f"({share:.0%}) — 'eliminate the longest' now gives 33%. Let the key be "
                         f"longest on ~25% of items (a small margin is fine).")
        if wide:
            (errs if len(wide) > len(mcq) * 0.25 else warns).append(
                f"key exceeds mean distractor length by >40 chars on {len(wide)} items: {wide[:15]}"
                + (" …" if len(wide) > 15 else ""))
    import re as _re
    damage = []
    for q in qz["questions"]:
        strings = [("q", q.get("q") or ""), ("explain", q.get("explain") or "")]
        strings += [(LETTERS[i] if i < 4 else str(i), str(o)) for i, o in enumerate(q.get("options") or q.get("items") or [])]
        for where, s in strings:
            if _re.search(r"\s[-:;]\s*$", s): damage.append(f"Q{q['n']} {where}: trailing punctuation {s[-12:]!r}")
            m = _re.search(r"[a-z]:[a-z]{1,2}\b", s)
            if m: damage.append(f"Q{q['n']} {where}: colon inside a word {m.group(0)!r}")
    if damage:
        errs.append("TEXT DAMAGE (careless bulk edit?): " + "; ".join(damage[:8])
                    + (f" … +{len(damage)-8} more" if len(damage) > 8 else ""))

    inv = [q["n"] for q in qz["questions"] if any(w in (q.get("q") or "") for w in ("NOT", "EXCEPT", "not**", "except**"))]
    listed = set((qz.get("notes") or {}).get("inversions") or [])
    miss = [n for n in inv if n not in listed]
    if miss: warns.append(f"possible inversion questions not listed in notes.inversions: {miss}")
    return errs, warns


def main():
    if len(sys.argv) < 2:
        print("usage: validate_quiz.py <quiz.json> [...]", file=sys.stderr); sys.exit(2)
    bad = False
    for p in sys.argv[1:]:
        errs, warns = check(p)
        qz = None
        try: qz = json.loads(Path(p).read_text())
        except Exception: pass
        n = len(qz["questions"]) if qz and "questions" in qz else 0
        print(f"{p}: {'FAIL' if errs else 'OK'} ({n} questions)")
        for e in errs: print("  ERROR:", e)
        for w in warns: print("  warn: ", w)
        bad = bad or bool(errs)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
