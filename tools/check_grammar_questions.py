#!/usr/bin/env python3
"""Check adaptive-practice standard section 4 on a bundle: python3 tools/check_grammar_questions.py <bundle_dir>
Per lesson: >=3 skill=grammar questions; each has noteId in the lesson's grammarNoteIds, feedback.fa, a distractorFeedback.fa for every wrong option; every grammarNoteId covered.
Options are never Persian (target language only); Persian lives in feedback and the prompt's fa field."""
import json, pathlib, re, sys

PERSIAN = re.compile("[\u0600-\u06FF]")
bundle = pathlib.Path(sys.argv[1])
errs, total = [], 0
for u in json.loads((bundle / "index.json").read_text(encoding="utf-8"))["units"]:
    f = bundle / u.get("bundleFile", u["file"])
    for l in json.loads(f.read_text(encoding="utf-8"))["lessons"]:
        notes, seen, n = set(l.get("grammarNoteIds", [])), set(), 0
        ids = set()
        for q in l["questions"]:
            if "exercise" not in q: continue  # reorder question
            e = q["exercise"]
            if q["id"] in ids: errs.append(f"{l['id']}: duplicate question id {q['id']}")
            ids.add(q["id"])
            if any(PERSIAN.search(o) for o in e["options"].values()): errs.append(f"{q['id']}: Persian option text")
            if q.get("skill") != "grammar": continue
            n += 1; total += 1
            nid = q.get("noteId")
            if nid not in notes: errs.append(f"{q['id']}: noteId {nid!r} not in grammarNoteIds {sorted(notes)}")
            seen.add(nid)
            if not e["feedback"].get("fa", "").strip(): errs.append(f"{q['id']}: no feedback.fa")
            for o in e["options"]:
                if o not in e["acceptedOptionIds"] and not e["distractorFeedback"].get(o, "").strip():
                    errs.append(f"{q['id']}: no distractorFeedback for {o}")
        if n < 3: errs.append(f"{l['id']}: only {n} grammar questions")
        if notes - seen: errs.append(f"{l['id']}: notes without a question {sorted(notes - seen)}")
print("\n".join(errs) or f"OK {total} grammar questions")
sys.exit(1 if errs else 0)
