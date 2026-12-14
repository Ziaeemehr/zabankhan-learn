#!/usr/bin/env python3
"""Check the generated English A1 pilot pack and its catalog entry."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PACK_FILE = "packs/en/a1-v1.json"
PERSIAN_KEYS = {"fa", "persian", "titleFa", "tipFa", "usageNoteFa", "promptFa", "distractorFeedback"}
QUOTES = re.compile(r"""["«»‹›“”„‟‘‚‛「」『』]|(?<!\w)['’]|['’](?!\w)""")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_text(value, path, persian=False):
    if isinstance(value, str):
        require(value.strip(), f"{path}: blank string")
        require(persian or not QUOTES.search(value), f"{path}: quotation mark in English text")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            check_text(item, f"{path}[{index}]", persian)
    elif isinstance(value, dict):
        for key, item in value.items():
            require(key.strip(), f"{path}: blank key")
            check_text(item, f"{path}.{key}", persian or key in PERSIAN_KEYS)


def check_options(options, where):
    require(2 <= len(options) <= 3, f"{where}: expected 2–3 options")
    require(len({text.strip().casefold() for text in options.values()}) == len(options),
            f"{where}: duplicate option text")


def check_question(question, ids):
    question_id = question["id"]
    ids.append(question_id)
    if "exercise" in question:
        exercise = question["exercise"]
        options = exercise["options"]
        accepted = exercise["acceptedOptionIds"]
        require(exercise["id"] == question_id, f"{question_id}: exercise ID mismatch")
        check_options(options, question_id)
        require(len(accepted) == 1 and accepted[0] in options, f"{question_id}: invalid accepted option")
        require(set(exercise["distractorFeedback"]) == set(options) - set(accepted),
                f"{question_id}: feedback must cover exactly the wrong options")
    else:
        reorder = question["reorder"]
        sentence_tokens = reorder["sentence"].split()
        require(reorder["id"] == question_id, f"{question_id}: reorder ID mismatch")
        require(Counter(reorder["tokens"]) == Counter(sentence_tokens),
                f"{question_id}: reorder tokens do not match sentence")
        require(reorder["tokens"] != sentence_tokens, f"{question_id}: reorder tokens are not shuffled")


def main():
    body = (ROOT / PACK_FILE).read_bytes()
    pack = json.loads(body)
    catalog = json.loads((ROOT / "catalog-en.json").read_text(encoding="utf-8"))
    check_text(pack, "pack")
    check_text(catalog, "catalog")
    entries = [p for p in catalog["packs"] if (p["language"], p["level"], p["version"]) == ("en", "A1", 1)]
    require(len(entries) == 1, "catalog: expected exactly one English A1 v1 entry")
    entry = entries[0]
    require(entry["file"] == PACK_FILE, "catalog: incorrect pack path")
    require(entry["sha256"] == hashlib.sha256(body).hexdigest(), "catalog: SHA-256 mismatch")
    require(entry["bytes"] == len(body), "catalog: byte count mismatch")
    units, lessons = pack["units"], pack["lessons"]
    require((entry["units"], entry["lessons"]) == (len(units), len(lessons)), "catalog: content count mismatch")

    ids = [item["id"] for item in units + lessons]
    question_count = turn_count = 0
    for unit in units:
        for key in ("reviewQuestions", "assessmentQuestions"):
            for question in unit[key]:
                check_question(question, ids)
                question_count += 1
    for lesson in lessons:
        for question in lesson["questions"]:
            check_question(question, ids)
            question_count += 1
        listening = lesson["study"]["listening"]
        turn_ids = {turn["id"] for turn in lesson["turns"]}
        turn_count += len(lesson["turns"])
        require(len(turn_ids) == len(lesson["turns"]), f"{lesson['id']}: duplicate turn ID")
        check_options(listening["options"], f"{lesson['id']}.listening")
        require(listening["correctOptionId"] in listening["options"], f"{lesson['id']}: invalid listening answer")
        require(listening["turnIds"] and set(listening["turnIds"]) <= turn_ids,
                f"{lesson['id']}: invalid listening turn IDs")
    duplicates = sorted(item_id for item_id, count in Counter(ids).items() if count > 1)
    require(not duplicates, f"duplicate unit, lesson, or exercise IDs: {duplicates}")

    print(f"OK English A1 v1: {len(units)} units, {len(lessons)} lessons, {question_count} exercises, "
          f"{turn_count} turns, {len(lessons)} listening activities, {len(body)} bytes (SHA-256 verified)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"INVALID English A1 pilot: {error}")
