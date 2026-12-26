#!/usr/bin/env python3
"""Check drafts/<lang>/curriculum.json. Usage: check_curriculum.py LANG [APP_REPO]"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEVELS = ("A1", "A2", "B1")
GENDERS = {"female", "male"}
AGES = {"child", "teen", "adult", "senior"}


def problems(plan, lang, notes, published):
    bad = []

    def need(ok, message):
        if not ok:
            bad.append(message)

    people = {c["name"]: c for c in plan["characters"]}
    need(len(people) == len(plan["characters"]), "duplicate character name")
    for c in plan["characters"]:
        need(c["gender"] in GENDERS and c["age"] in AGES and c["look"].strip(), f"character {c['name']}")
    units = plan["units"]
    need([u["id"] for u in units] == [f"{lang}.{lv.lower()}.u{n}" for lv in LEVELS for n in range(1, 11)],
         "units must be u1..u10 of A1, A2, B1 in order")
    ids, situations, earlier = [], [], {}
    for unit in units:
        level = unit["level"]
        need(unit["id"].split(".")[1] == level.lower() and unit["titleFr"].strip() and unit["titleFa"].strip(), unit["id"])
        need([x["order"] for x in unit["lessons"]] == [1, 2, 3], f"{unit['id']}: need 3 lessons ordered 1, 2, 3")
        for x in unit["lessons"]:
            lid = x["id"]
            need(lid.startswith(f"{lang}.{level.lower()}."), f"{lid}: id prefix")
            need(all(x[k].strip() for k in ("titleFr", "situation", "canDo", "canDoFa", "vocabularyField")), f"{lid}: blank field")
            need(2 <= len(x["speakers"]) <= (2 if level == "A1" else 3) and len(set(x["speakers"])) == len(x["speakers"]),
                 f"{lid}: speaker count")
            need(set(x["speakers"]) <= set(people), f"{lid}: speaker without a character entry")
            need(1 <= len(x["grammarNoteIds"]) <= 3, f"{lid}: 1 to 3 grammar notes")
            for n in x["grammarNoteIds"]:
                need(notes.get(n) == level, f"{lid}: grammar note {n} is {notes.get(n)}, not {level}")
            # The app looks reviewOf up inside the level's own pack.
            need(set(x["reviewOf"]) <= earlier.get(level, set()), f"{lid}: reviewOf must name earlier {level} lessons")
            ids.append(lid)
            situations.append(x["situation"].casefold())
            earlier.setdefault(level, set()).add(lid)
    for kind, values in (("id", ids), ("situation", situations)):
        need(not (dup := [v for v, n in Counter(values).items() if n > 1]), f"duplicate {kind}: {dup}")
    for unit in published["units"]:
        old = [(x["id"], x["order"]) for x in sorted(published["lessons"], key=lambda x: x["order"]) if x["unitId"] == unit["id"]]
        new = [(x["id"], x["order"]) for u in units if u["id"] == unit["id"] for x in u["lessons"]]
        need(new[:len(old)] == old, f"{unit['id']}: published lessons {old} must stay first, unchanged")
    return bad


def main():
    lang = sys.argv[1]
    app = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT.parent / "zabankhan"
    notes_file = app / f"composeApp/src/commonMain/composeResources/files/{lang}/grammar/notes.json"
    notes = {n["id"]: n["level"] for n in json.loads(notes_file.read_text(encoding="utf-8"))["notes"]}
    plan = json.loads((ROOT / f"drafts/{lang}/curriculum.json").read_text(encoding="utf-8"))
    published = json.loads((ROOT / f"packs/{lang}/a1-v1.json").read_text(encoding="utf-8"))
    bad = problems(plan, lang, notes, published)
    print("\n".join(bad) or f"OK {lang}: 30 units, 90 lessons, {len(plan['characters'])} characters")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
