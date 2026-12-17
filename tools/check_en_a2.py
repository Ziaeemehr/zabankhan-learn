#!/usr/bin/env python3
"""Check the English A2 draft bundle (drafts/en/bundle-a2). Reuses check_en_pilot helpers."""
from collections import Counter
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from check_en_pilot import check_options, check_question, check_text, require

ROOT = Path(__file__).resolve().parents[1]
A2 = ROOT / "drafts/en/bundle-a2"
A1 = ROOT / "drafts/en/bundle"


def load(bundle):
    index = json.loads((bundle / "index.json").read_text(encoding="utf-8"))
    lessons = []
    for u in index["units"]:
        lessons += json.loads((bundle / u["file"]).read_text(encoding="utf-8"))["lessons"]
    return index["units"], lessons


def main():
    units, lessons = load(A2)
    notes = {n["id"] for n in json.loads((ROOT / "drafts/en/grammar/notes.json").read_text(encoding="utf-8"))["notes"]}
    check_text({"units": units, "lessons": lessons}, "bundle")
    require(len(units) == 10 and len(lessons) == 20, "expected 10 units / 20 lessons")
    known = set()  # app decoder resolves reviewOf inside the same pack only: earlier A2 lessons
    ids = []
    for unit in units:
        require(unit["level"] == "A2" and len(unit["reviewQuestions"]) == 1 and len(unit["assessmentQuestions"]) == 1, unit["id"])
        for key in ("reviewQuestions", "assessmentQuestions"):
            for q in unit[key]:
                check_question(q, ids)
        ids.append(unit["id"])
    for unit in units:
        ul = [l for l in lessons if l["unitId"] == unit["id"]]
        require([l["order"] for l in ul] == [1, 2], f"{unit['id']}: need 2 lessons ordered 1,2")
        for lesson in ul:
            lid = lesson["id"]
            ids.append(lid)
            require(lid.startswith("en.a2.") and lesson["level"] == "A2" and lesson["status"] == "draft", lid)
            require(6 <= len(lesson["turns"]) <= 8 and 4 <= len(lesson["vocabulary"]) <= 5, f"{lid}: turns/vocab count")
            require(len(lesson["questions"]) == 4, f"{lid}: need 4 questions")
            require(set(lesson["grammarNoteIds"]) <= notes, f"{lid}: unknown grammar note")
            require({t["noteId"] for t in lesson["grammarTips"]} <= set(lesson["grammarNoteIds"]), f"{lid}: tip note id")
            turns = {t["id"]: t for t in lesson["turns"]}
            require(len(turns) == len(lesson["turns"]), f"{lid}: duplicate turn id")
            text = " ".join(t["french"] for t in lesson["turns"])
            lines = {f"{t['speaker']}: {t['french']}" for t in lesson["turns"]}
            kinds = []
            for q in lesson["questions"]:
                check_question(q, ids)
                if "reorder" in q:
                    kinds.append("reorder")
                    require(q["reorder"]["sentence"] in text, f"{q['id']}: reorder sentence not in turns")
                    continue
                ex = q["exercise"]
                st = ex["stimulus"]
                if "___" in st:
                    kinds.append("fill")
                    line = st.replace("___", ex["options"][ex["acceptedOptionIds"][0]])
                    require(any(line in t["french"] for t in lesson["turns"]), f"{q['id']}: completed line not in turns")
                else:
                    kinds.append("choice")
                    for s in st.split("\n"):
                        require(s in lines, f"{q['id']}: stimulus line not a turn: {s}")
            require(Counter(kinds) == Counter(["choice", "choice", "fill", "reorder"]), f"{lid}: question kinds {kinds}")
            for r in lesson["study"]["reviewOf"]:
                require(r in known, f"{lid}: reviewOf target missing: {r}")
            L = lesson["study"]["listening"]
            check_options(L["options"], f"{lid}.listening")
            require(L["correctOptionId"] in L["options"] and L["turnIds"] and set(L["turnIds"]) <= set(turns), f"{lid}: listening")
            known.add(lid)
    dup = [i for i, c in Counter(ids).items() if c > 1]
    require(not dup, f"duplicate ids {dup}")
    print(f"OK English A2 draft: {len(units)} units, {len(lessons)} lessons, {len(ids)} ids")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f"INVALID English A2 draft: {e}")
