#!/usr/bin/env python3
"""Validate the Russian starter drafts against the English A1 conventions."""

from collections import Counter
import json
from pathlib import Path
import re
import runpy
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
GRAMMAR = HERE.parents[1] / "ru/grammar/syllabus.json"
def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_pairs(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate JSON object key")
    return result


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def check_fields(value, expected, where):
    require(set(value) == set(expected), f"{where}: unexpected or missing fields")


def check_reading(stories, deck):
    require(len(stories) == 3, "expected three stories")
    for story in stories:
        check_fields(story, {"key", "title", "body", "sourceUrl", "image"}, "story")
        match = re.fullmatch(r"dataset:starter:ru:([a-z0-9]+(?:-[a-z0-9]+)*)", story["key"])
        require(match, f"invalid story key: {story['key']}")
        require(story["image"] == f"images/starter/ru-{match[1]}.webp", "invalid story image")
        require(story["sourceUrl"] == "" and story["title"].strip(), "invalid story metadata")
        body = story["body"]
        text = re.sub(r"(?m)^[^:\n]+: ", "", body) if story is stories[1] else body
        words = [word for word in text.split() if re.search(r"\w", word)]
        require(120 <= len(words) <= 180, f"{story['key']}: expected 120–180 words")
    require(len({story["key"] for story in stories}) == 3, "duplicate story key")
    for story in (stories[0], stories[2]):
        paragraphs = story["body"].split("\n\n")
        require(len(paragraphs) > 1 and all(p.strip() and "\n" not in p for p in paragraphs),
                f"{story['key']}: separate paragraphs with blank lines")
    require(all(re.fullmatch(r"[^:\n]+: .+", line) for line in stories[1]["body"].split("\n\n")),
            "expected one Name: line per dialogue turn")

    require(len(deck) == 20, "expected twenty deck items")
    require(len({item["w"].casefold() for item in deck}) == 20,
            "duplicate deck word")
    story_text = "\n".join(story["body"].casefold() for story in stories)
    matches = set()
    for i, item in enumerate(deck):
        check_fields(item, {"w", "m", "s", "l", "st"}, "deck item")
        check_fields(item["st"], {"fa"}, item["w"])
        require(item["l"] == "", f"{item['w']}: wrong deck level")
        meanings = item["m"].split("\n")
        require(len(meanings) == 2 and meanings[0].strip() and re.search(r"[آ-ی]", meanings[1]),
                f"{item['w']}: expected meanings in English and Persian")
        require(item["w"].strip() and item["s"].strip() and item["st"]["fa"].strip(),
                "blank deck entry")
        lemma = item["w"].casefold()
        if re.search(rf"\b{re.escape(lemma)}\b", story_text):
            matches.add(lemma)
    require(len(matches) >= 6, "fewer than six deck words occur in the stories")


def check_bundle(units, bundles, reference, note_ids):
    english_checks = runpy.run_path(str(REPO / "tools/check_en_pilot.py"))
    check_question = english_checks["check_question"]
    check_options = english_checks["check_options"]
    check_text = english_checks["check_text"]
    template = reference["lessons"][0]
    unit_template = reference["units"][0]
    allowed_tags = {tag for lesson in reference["lessons"] for tag in lesson["resourceTags"]}
    require(len(units) == 2, "expected two units")
    ids = []
    earlier = set()
    for order, unit in enumerate(units, 1):
        unit_id = f"ru.a1.u{order}"
        check_fields(unit, unit_template, unit_id)
        require((unit["id"], unit["level"], unit["order"], unit["file"])
                == (unit_id, "A1", order, f"a1/{unit_id}.json"), f"{unit_id}: invalid unit metadata")
        ids.append(unit_id)
        bundle = bundles[unit["file"]]
        check_fields(bundle, {"lessons"}, unit_id)
        lessons = bundle["lessons"]
        require(len(lessons) == 2, f"{unit_id}: expected two lessons")
        unit_dialogue = set()
        for lesson_order, lesson in enumerate(lessons, 1):
            lesson_id = lesson["id"]
            ids.append(lesson_id)
            check_fields(lesson, template, lesson_id)
            require(re.fullmatch(r"ru\.a1\.[a-z0-9.-]+", lesson_id), f"invalid lesson ID: {lesson_id}")
            require((lesson["unitId"], lesson["order"], lesson["level"], lesson["status"],
                     lesson["targetLanguage"], lesson["generation"], lesson["cover"])
                    == (unit_id, lesson_order, "A1", "draft", "ru", "llm",
                        f"images/ru/a1/{lesson_id}.webp"), f"{lesson_id}: invalid lesson metadata")

            turns = lesson["turns"]
            require(6 <= len(turns) <= 8 and len({t["speaker"] for t in turns}) == 2,
                    f"{lesson_id}: expected 6–8 turns and two speakers")
            turn_ids = [t["id"] for t in turns]
            require(turn_ids == [f"t{i}" for i in range(1, len(turns) + 1)],
                    f"{lesson_id}: invalid local turn IDs")
            for turn in turns:
                check_fields(turn, template["turns"][0], lesson_id)
            lines = {turn["french"] for turn in turns}
            labelled = {f"{t['speaker']}: {t['french']}" for t in turns}
            unit_dialogue.update(labelled)
            require(len(lesson["vocabulary"]) == 5, f"{lesson_id}: expected five vocabulary items")
            for item in lesson["vocabulary"]:
                check_fields(item, template["vocabulary"][0], lesson_id)
            require(lesson["resourceTags"] and set(lesson["resourceTags"]) <= allowed_tags,
                    f"{lesson_id}: resource tags must come from the English A1 pack")
            notes = set(lesson["grammarNoteIds"])
            require(notes and notes <= note_ids and len(notes) == len(lesson["grammarNoteIds"]),
                    f"{lesson_id}: invalid grammar note IDs")
            require(len(lesson["grammarTips"]) == 2, f"{lesson_id}: expected two grammar tips")
            for tip in lesson["grammarTips"]:
                check_fields(tip, template["grammarTips"][0], lesson_id)
                require(tip["noteId"] in notes and tip["examplesFr"],
                        f"{lesson_id}: invalid grammar tip")

            questions = lesson["questions"]
            require(len(questions) == 6 and any("reorder" in q for q in questions),
                    f"{lesson_id}: expected six questions including reorder")
            for i, question in enumerate(questions, 1):
                require(question["id"] == f"{lesson_id}.q{i}", f"{lesson_id}: invalid question ID")
                check_question(question, ids)
                if "reorder" in question:
                    require(question["reorder"]["sentence"] in lines,
                            f"{question['id']}: reorder must be an exact dialogue turn")
                else:
                    check_stimulus(question, labelled, lines)

            study = lesson["study"]
            check_fields(study, template["study"], lesson_id)
            check_fields(study["production"], template["study"]["production"], lesson_id)
            require(study["canDoFr"] and study["goals"] and study["production"]["checklistFr"],
                    f"{lesson_id}: incomplete study activities")
            require(set(study["reviewOf"]) <= earlier, f"{lesson_id}: invalid study review references")
            listening = study["listening"]
            check_fields(listening, template["study"]["listening"], lesson_id)
            check_options(listening["options"], f"{lesson_id}.listening")
            require(listening["correctOptionId"] in listening["options"] and listening["turnIds"]
                    and set(listening["turnIds"]) <= set(turn_ids), f"{lesson_id}: invalid listening")
            earlier.add(lesson_id)

        for field in ("reviewQuestions", "assessmentQuestions"):
            require(len(unit[field]) == 1, f"{unit_id}: expected one {field} entry")
            for question in unit[field]:
                require(question["id"].startswith(f"{unit_id}."), f"{unit_id}: invalid review ID")
                check_question(question, ids)
                check_stimulus(question, unit_dialogue, set())
        check_text(unit, unit_id)
        check_text(bundle, unit_id)

    duplicates = sorted(item_id for item_id, count in Counter(ids).items() if count > 1)
    require(not duplicates, f"duplicate unit, lesson, or question IDs: {duplicates}")
    return earlier


def check_stimulus(question, labelled, lines):
    exercise = question["exercise"]
    question_id = question["id"]
    require((exercise["revision"], exercise["level"], exercise["targetLanguage"]) == (1, "A1", "ru"),
            f"{question_id}: invalid exercise metadata")
    stimulus = exercise["stimulus"]
    if "___" in stimulus:
        answer = exercise["options"][exercise["acceptedOptionIds"][0]]
        require(stimulus.count("___") == 1 and stimulus.replace("___", answer) in lines,
                f"{question_id}: completing the gap must restore an exact dialogue turn")
    else:
        require(set(stimulus.splitlines()) <= labelled,
                f"{question_id}: stimulus must consist of exact dialogue turns")


def main():
    files = {path.relative_to(HERE).as_posix(): read_json(path) for path in HERE.rglob("*.json")}
    stories, deck = files["stories.json"], files["deck.json"]
    index = files["bundle/index.json"]
    check_fields(index, {"units"}, "bundle index")
    check_reading(stories, deck)
    bundles = {name.removeprefix("bundle/"): value for name, value in files.items()
               if name.startswith("bundle/a1/")}
    require(set(bundles) == {"a1/ru.a1.u1.json", "a1/ru.a1.u2.json"}, "unexpected A1 unit files")
    reference_path = max((REPO / "packs/en").glob("a1-v*.json"),
                         key=lambda path: int(path.stem.removeprefix("a1-v")))
    def walk(x):
        if isinstance(x, dict):
            yield from ([x["id"]] if "id" in x else [])
            x = list(x.values())
        if isinstance(x, list):
            for v in x:
                yield from walk(v)
    note_ids = set(walk(read_json(GRAMMAR)))
    concepts = {k: v for k, v in read_json(HERE.parent / "img/concepts.json").items() if k.startswith("ru|")}
    cards = {v for k, v in read_json(HERE.parent / "img/concepts.json").items() if not k.startswith("ru|")}
    require(len(concepts) == 20 and set(concepts.values()) <= cards, "concepts.json must use existing cards")
    require(len({concepts[f"ru|{item['w']}"] for item in deck}) == 20, "concepts.json needs one picture per deck word")
    lesson_ids = check_bundle(index["units"], bundles, read_json(reference_path), note_ids)

    pictures = files["pictures.json"]
    wanted = {story["image"].removeprefix("images/starter/").removesuffix(".webp") for story in stories}
    check_fields(pictures, wanted | {f"lesson-{lesson_id}" for lesson_id in lesson_ids}, "pictures")
    # PNGs are untracked and may live only in a sibling worktree
    pngs = {path.stem for tree in REPO.parent.glob("*") for path in tree.glob("drafts/starter/img/*.png")}
    require(set(pictures.values()) <= pngs, "pictures.json names a missing PNG")
    prompts = files["image-prompts.json"]
    check_fields(prompts, {"stories", "deck", "lessons"}, "image prompts")
    expected = {"stories": {story["image"] for story in stories},
                "deck": {item["w"] for item in deck}, "lessons": lesson_ids}
    for group, keys in expected.items():
        check_fields(prompts[group], keys, f"image prompts: {group}")
        require(all(prompt.strip() for prompt in prompts[group].values()),
                f"empty image prompt in {group}")
    print(f"OK Russian starter: {len(files)} JSON files, 3 stories, 20 cards, "
          "27 image prompts, 2 units, 4 lessons, 28 questions.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        sys.exit(f"INVALID Russian starter: {error}")
