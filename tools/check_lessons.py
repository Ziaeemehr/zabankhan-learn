#!/usr/bin/env python3
"""Check lesson drafts of de, es, it and ru. Usage: check_lessons.py LANG LEVEL [UNIT_NUMBER ...]

Reads drafts/<lang>/curriculum.json and drafts/<lang>/<level>/<unit id>.json, each {"unit": {...}, "lessons": [...]}.
The app rejects a whole pack for one wrong lesson, so this covers the rules of DialoguePreview.kt and more.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TURNS = {"A1": (6, 8), "A2": (10, 12), "B1": (12, 14)}
VOCABULARY = {"A1": (5, 5), "A2": (6, 8), "B1": (6, 8)}
PERSIAN = re.compile(r"[آ-ی]")
PERSIAN_KEYS = {"fa", "persian", "titleFa", "tipFa", "usageNoteFa", "promptFa", "hintFa", "distractorFeedback"}
OTHER_TEXT = {"french", "titleFr", "objectiveFr", "sampleAnswer", "promptFr", "checklistFr", "canDoFr", "examplesFr",
              "fr", "sentence", "tokens", "stimulus", "options", "evidence"}


class Checker:
    def __init__(self):
        self.bad = []

    def need(self, ok, message):
        if not ok:
            self.bad.append(message)
        return ok

    def text(self, value, where, kind=None):
        """Every string is filled in, Persian fields hold Persian, the others none."""
        if isinstance(value, str):
            self.need(value.strip() == value and value, f"{where}: blank or padded text")
            if kind == "fa":
                self.need(PERSIAN.search(value), f"{where}: no Persian")
            elif kind == "other":
                self.need(not PERSIAN.search(value), f"{where}: Persian in a target-language field")
        elif isinstance(value, (list, dict)):
            items = value.items() if isinstance(value, dict) else enumerate(value)
            for key, item in items:
                self.text(item, f"{where}.{key}", "fa" if key in PERSIAN_KEYS else "other" if key in OTHER_TEXT else kind)

    def question(self, q, level, lang, lines, labelled, ids):
        qid = q["id"]
        ids.append(qid)
        if not self.need(("exercise" in q) != ("reorder" in q), f"{qid}: exactly one of exercise and reorder"):
            return None
        self.need("noteId" not in q or q.get("skill") == "grammar", f"{qid}: noteId needs skill grammar")
        if "reorder" in q:
            r = q["reorder"]
            words = r["sentence"].split(" ")
            self.need(r["id"] == qid and r["prompt"]["fa"], f"{qid}: reorder id or prompt")
            self.need(any(r["sentence"] in line for line in lines), f"{qid}: reorder sentence is not in the dialogue")
            self.need(3 <= len(words) <= 9, f"{qid}: reorder needs 3 to 9 words")
            self.need(sorted(r["tokens"]) == sorted(words) and r["tokens"] != words, f"{qid}: tokens must be the shuffled words")
            return "reorder"
        x = q["exercise"]
        options, accepted, stimulus = x["options"], x["acceptedOptionIds"], x["stimulus"]
        self.need((x["id"], x["revision"], x["level"], x["targetLanguage"]) == (qid, 1, level, lang), f"{qid}: exercise metadata")
        self.options(options, qid)
        if not self.need(len(accepted) == 1 and accepted[0] in options, f"{qid}: need one accepted option"):
            return None
        self.need(set(x["distractorFeedback"]) == set(options) - set(accepted), f"{qid}: feedback for exactly the wrong options")
        self.need(x["evidence"] and x["evidence"] in stimulus, f"{qid}: evidence is not in the stimulus")
        self.need(x["objective"]["fa"] and x["prompt"]["fr"] and x["prompt"]["fa"] and x["feedback"]["fa"], f"{qid}: texts")
        if "___" in stimulus:
            full = stimulus.replace("___", options[accepted[0]])
            self.need(stimulus.count("___") == 1 and any(full in line for line in lines), f"{qid}: filled gap is not a dialogue line")
            return "fill"
        self.need(set(stimulus.split("\n")) <= labelled, f"{qid}: stimulus must be whole 'Name: line' turns")
        return "choice"

    def options(self, options, where):
        self.need(2 <= len(options) <= 4 and len({v.strip().casefold() for v in options.values()}) == len(options),
                  f"{where}: 2 to 4 different options")

    def lesson(self, x, unit, plan, people, notes, earlier, ids):
        lid, level, lang = x["id"], unit["level"], unit["id"].split(".")[0]
        ids.append(lid)
        need = self.need
        need((x["unitId"], x["order"], x["level"], x["targetLanguage"], x["generation"], x["status"], x["cover"])
             == (unit["id"], plan["order"], level, lang, "llm", "draft", f"images/{lang}/{level.lower()}/{lid}.webp"),
             f"{lid}: metadata")
        turns = x["turns"]
        low, high = TURNS[level]
        need(low <= len(turns) <= high, f"{lid}: {len(turns)} turns, want {low} to {high}")
        need([t["id"] for t in turns] == [f"t{i}" for i in range(1, len(turns) + 1)], f"{lid}: turn ids")
        need({t["speaker"] for t in turns} == set(plan["speakers"]) == set(x["speakers"]), f"{lid}: speakers differ from the plan")
        for s in x["speakers"]:
            need(x["speakers"][s] == {k: people[s][k] for k in ("gender", "age", "look")}, f"{lid}: speaker {s} differs from the cast")
        images = [t["image"] for t in turns if "image" in t]
        need(images == [f"images/{lang}/{level.lower()}/{lid}-2.webp"], f"{lid}: one turn needs the second image")
        need("image" not in turns[0] and "image" not in turns[-1], f"{lid}: the second image belongs near the middle")
        low, high = VOCABULARY[level]
        need(low <= len(x["vocabulary"]) <= high, f"{lid}: {len(x['vocabulary'])} vocabulary items, want {low} to {high}")
        need(len({v["french"].casefold() for v in x["vocabulary"]}) == len(x["vocabulary"]), f"{lid}: repeated vocabulary")
        used = x["grammarNoteIds"]
        need(used and len(set(used)) == len(used) and all(notes.get(n) == level for n in used), f"{lid}: grammar notes {used}")
        need(1 <= len(x["grammarTips"]) <= 3 and all(t["noteId"] in used and t["examplesFr"] for t in x["grammarTips"]), f"{lid}: tips")
        need(x["resourceTags"], f"{lid}: resourceTags is empty")
        lines = [t["french"] for t in turns]
        labelled = {f"{t['speaker']}: {t['french']}" for t in turns}
        kinds = [self.question(q, level, lang, lines, labelled, ids) for q in x["questions"]]
        need([q["id"] for q in x["questions"]] == [f"{lid}.q{i}" for i in range(1, len(kinds) + 1)], f"{lid}: question ids")
        need(5 <= len(kinds) <= 6 and {"choice", "fill", "reorder"} <= set(kinds), f"{lid}: questions {kinds}")
        study = x["study"]
        need(study["canDoFr"] and study["goals"], f"{lid}: study goals")
        need(set(study["reviewOf"]) <= earlier, f"{lid}: reviewOf {study['reviewOf']} is not earlier in {level}")
        for task in filter(None, (study["production"], study.get("speaking"))):
            need(2 <= len(task["checklistFr"]) <= 4 and all(task[k] for k in ("promptFr", "promptFa", "sampleAnswer")), f"{lid}: production")
        listening = study["listening"]
        self.options(listening["options"], f"{lid}.listening")
        chosen = listening["turnIds"]
        need(chosen and len(set(chosen)) == len(chosen) and set(chosen) <= {t["id"] for t in turns}
             and listening["correctOptionId"] in listening["options"], f"{lid}: listening")
        self.text({k: v for k, v in x.items() if k != "speakers"}, lid)
        return labelled, lines

    def unit(self, data, plan, people, notes, earlier, ids):
        unit, uid = data["unit"], plan["id"]
        ids.append(uid)
        self.need((unit["id"], unit["level"], unit["order"], unit["file"])
                  == (uid, plan["level"], plan["order"], f"{plan['level'].lower()}/{uid}.json"), f"{uid}: metadata")
        self.need([x["id"] for x in data["lessons"]] == [p["id"] for p in plan["lessons"]], f"{uid}: lessons differ from the plan")
        labelled, lines = set(), []
        for x, p in zip(data["lessons"], plan["lessons"]):
            a, b = self.lesson(x, plan, p, people, notes, earlier, ids)
            labelled |= a
            lines += b
            earlier.add(x["id"])
        for field in ("reviewQuestions", "assessmentQuestions"):
            self.need(len(unit[field]) == 1 and "exercise" in unit[field][0], f"{uid}: {field} needs one reading exercise")
            for q in unit[field]:
                self.need(q["id"].startswith(uid + "."), f"{q['id']}: id prefix")
                self.question(q, plan["level"], uid.split(".")[0], lines, labelled, ids)
        self.text(unit, uid)


def main():
    lang, level = sys.argv[1], sys.argv[2].upper()
    app = ROOT.parent / f"zabankhan/composeApp/src/commonMain/composeResources/files/{lang}/grammar/notes.json"
    notes = {n["id"]: n["level"] for n in json.loads(app.read_text(encoding="utf-8"))["notes"]}
    course = json.loads((ROOT / f"drafts/{lang}/curriculum.json").read_text(encoding="utf-8"))
    people = {c["name"]: c for c in course["characters"]}
    units = [u for u in course["units"] if u["level"] == level]
    wanted = {int(n) for n in sys.argv[3:]} or {u["order"] for u in units}
    checker, ids, earlier, count = Checker(), [], set(), 0
    for plan in units:
        if plan["order"] in wanted:
            path = ROOT / f"drafts/{lang}/{level.lower()}/{plan['id']}.json"
            try:
                checker.unit(json.loads(path.read_text(encoding="utf-8")), plan, people, notes, earlier, ids)
                count += len(plan["lessons"])
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                checker.bad.append(f"{plan['id']}: {type(error).__name__}: {error}")
        earlier |= {p["id"] for p in plan["lessons"]}
    checker.need(not (dup := [i for i, n in Counter(ids).items() if n > 1]), f"duplicate ids {dup}")
    print("\n".join(checker.bad) or f"OK {lang} {level}: {count} lessons, {len(ids)} ids")
    return bool(checker.bad)


if __name__ == "__main__":
    sys.exit(main())
