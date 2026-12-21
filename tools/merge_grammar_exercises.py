#!/usr/bin/env python3
"""Merge drafts/<lang>/grammar/exercises-part*.json into exercises.json and validate against notes.json."""
import glob, json, sys
from pathlib import Path

NOTES = {"en": "drafts/en/grammar/notes.json",
         "fr": "../zabankhan/composeApp/src/commonMain/composeResources/files/fr/grammar/notes.json"}

def main():
    ok = True
    for lang, notes_path in NOTES.items():
        raw = json.load(open(notes_path))
        ids = [n["id"] for n in (raw if isinstance(raw, list) else raw.get("notes", raw))]
        merged = {}
        for f in sorted(glob.glob(f"drafts/{lang}/grammar/exercises-part*.json")):
            merged.update(json.load(open(f))["exercises"])
        errs = []
        for nid in ids:
            ex = merged.get(nid)
            if not ex or len(ex) != 5:
                errs.append(f"{nid}: need 5 exercises"); continue
            seen = set()
            for e in ex:
                o = e["options"]
                if e["id"] in seen or not 3 <= len(o) <= 4 or len(set(o)) != len(o) \
                        or not isinstance(e["answer"], int) or not 0 <= e["answer"] < len(o) \
                        or not e["prompt"].strip() or not e["explanationFa"].strip():
                    errs.append(f"{e['id']}: invalid")
                seen.add(e["id"])
        errs += [f"{k}: unknown note" for k in merged if k not in ids]
        print(lang, len(merged), "notes", "ERRORS" if errs else "OK", *errs[:10], sep="\n  " if errs else " ")
        ok &= not errs
        if not errs:
            Path(f"drafts/{lang}/grammar/exercises.json").write_text(
                json.dumps({"version": 1, "exercises": {i: merged[i] for i in ids}}, ensure_ascii=False, indent=1))
    sys.exit(0 if ok else 1)

main()
