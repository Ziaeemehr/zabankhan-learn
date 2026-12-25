#!/usr/bin/env python3
"""Validate the German starter drafts against the English bundle and German notes."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parent
ENGLISH = BASE.parents[1] / "en" / "bundle"
GRAMMAR = Path("/Users/ziaee/git/zabankhan/composeApp/src/commonMain/composeResources/files/de/grammar")
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"


def require(condition, where, message):
    if not condition:
        raise ValueError(f"{where}: {message}")


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "JSON object", "duplicate key")
    return result


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error


def fields(obj, names, where):
    require(set(obj) == set(names.split()), where, "unexpected or missing fields")


def check_text(obj, where):
    if isinstance(obj, str):
        require(bool(obj.strip()) or where.endswith(".l"), where, "empty text")
    elif isinstance(obj, dict):
        for key, value in obj.items():
            check_text(value, f"{where}.{key}")
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            check_text(value, f"{where}[{index}]")


def check_options(options, answer, where):
    require(len(options) in (2, 3) and set(options) == set("abc"[:len(options)]),
            where, "expected options a, b and optionally c")
    require(len({value.strip().casefold() for value in options.values()}) == len(options),
            where, "duplicate option text")
    require(answer in options, where, "answer is not an option")


def check_question(question, dialogues, ids):
    qid = question["id"]
    ids.append(qid)
    variant = "reorder" if "reorder" in question else "exercise"
    fields(question, f"id {variant}" + (" skill" if "skill" in question else ""), qid)
    content = question[variant]
    require(content["id"] == qid, qid, "nested ID does not match")
    fields(content["prompt"], "fr fa", qid)
    if variant == "reorder":
        fields(content, "id sentence tokens prompt", qid)
        sentence = content["sentence"]
        require(any(sentence == turn["french"] for turns in dialogues for turn in turns),
                qid, "reorder sentence must be a complete dialogue turn")
        tokens = sentence.split()
        require(Counter(content["tokens"]) == Counter(tokens) and content["tokens"] != tokens,
                qid, "tokens must be a shuffled copy of the sentence")
        return

    fields(content, "id revision level targetLanguage objective stimulus prompt options "
           "acceptedOptionIds evidence feedback distractorFeedback", qid)
    require((content["revision"], content["level"], content["targetLanguage"]) == (1, "A1", "de"),
            qid, "incorrect exercise metadata")
    fields(content["objective"], "fa", qid)
    fields(content["feedback"], "fa", qid)
    stimulus = content["stimulus"]
    require(content["evidence"] and content["evidence"] in stimulus, qid, "evidence is absent from stimulus")
    accepted = content["acceptedOptionIds"]
    require(isinstance(accepted, list) and len(accepted) == 1, qid, "expected one accepted option")
    check_options(content["options"], accepted[0], qid)
    require(set(content["distractorFeedback"]) == set(content["options"]) - set(accepted),
            qid, "feedback must cover exactly the wrong options")
    excerpts = stimulus.splitlines()
    for turns in dialogues:
        lines = [f"{turn['speaker']}: {turn['french']}" for turn in turns]
        if all(line in lines for line in excerpts):
            positions = [lines.index(line) for line in excerpts]
            if positions == sorted(set(positions)):
                return
    raise ValueError(f"{qid}: stimulus must quote dialogue turns in order")


def check_lesson(lesson, unit_id, order, prior, tags, note_ids, ids):
    lid = lesson["id"]
    ids.append(lid)
    fields(lesson, "id targetLanguage titleFr objectiveFr turns vocabulary usageNoteFa questions "
           "generation status level cover grammarNoteIds unitId order grammarTips resourceTags study", lid)
    require((lesson["targetLanguage"], lesson["generation"], lesson["status"], lesson["level"],
             lesson["unitId"], lesson["order"]) == ("de", "llm", "draft", "A1", unit_id, order),
            lid, "incorrect lesson metadata")
    require(lesson["cover"] == f"images/de/a1/{lid}.webp", lid, "incorrect cover path")
    check_text(lesson, lid)
    turns = lesson["turns"]
    require(6 <= len(turns) <= 8 and len({turn["speaker"] for turn in turns}) == 2,
            lid, "expected 6–8 turns between two speakers")
    turn_ids = []
    for index, turn in enumerate(turns, 1):
        fields(turn, "id speaker french persian", lid)
        require(turn["id"] == f"t{index}", lid, "incorrect turn ID")
        turn_ids.append(turn["id"])
    require(len(lesson["vocabulary"]) == 5, lid, "expected five vocabulary items")
    for word in lesson["vocabulary"]:
        fields(word, "french persian", lid)
    declared = lesson["grammarNoteIds"]
    require(bool(declared) and len(set(declared)) == len(declared) and set(declared) <= note_ids,
            lid, "unknown or duplicate grammar note")
    require(len(lesson["grammarTips"]) == 2, lid, "expected two grammar tips")
    for tip in lesson["grammarTips"]:
        fields(tip, "tipFa examplesFr noteId", lid)
        require(tip["noteId"] in declared and bool(tip["examplesFr"]),
                lid, "grammar tip must have a declared note and examples")
    require(bool(lesson["resourceTags"]) and set(lesson["resourceTags"]) <= tags, lid, "unknown resource tag")
    questions = lesson["questions"]
    require(len(questions) == 6 and any("reorder" in q for q in questions), lid, "expected six questions including reorder")
    for index, question in enumerate(questions, 1):
        require(question["id"] == f"{lid}.q{index}", lid, "incorrect question ID")
        check_question(question, [turns], ids)

    study = lesson["study"]
    fields(study, "canDoFr goals reviewOf production listening", lid)
    require(study["canDoFr"] and study["goals"] and set(study["reviewOf"]) <= prior, lid, "invalid study goals or review references")
    production = study["production"]
    fields(production, "promptFr promptFa sampleAnswer checklistFr", lid)
    require(bool(production["checklistFr"]), lid, "missing production checklist")
    listening = study["listening"]
    fields(listening, "turnIds promptFr options correctOptionId", lid)
    refs = listening["turnIds"]
    require(bool(refs) and refs == [turn_id for turn_id in turn_ids if turn_id in refs],
            lid, "listening turn IDs must be unique dialogue turns in order")
    check_options(listening["options"], listening["correctOptionId"], lid)


def check_readings(stories, deck, prompts, lessons):
    require(len(stories) == 3, "stories", "expected three readings")
    story_images = {}
    reading_words = set()
    for index, story in enumerate(stories):
        key = story["key"]
        fields(story, "key title body sourceUrl image", key)
        slug = key.removeprefix("dataset:starter:de:")
        require(key == f"dataset:starter:de:{slug}" and re.fullmatch(SLUG, slug), key, "invalid key")
        image = f"images/starter/de-{slug}.webp"
        require(story["image"] == image and image not in story_images, key, "incorrect or duplicate image path")
        require(story["sourceUrl"] == "", key, "source URL must be empty")
        check_text(story["title"], key)
        body = story["body"]
        if index == 1:
            lines = body.split("\n\n")
            require(all(re.fullmatch(r"[^:\n]+: \S.*", line) for line in lines), key, "expected named dialogue turns")
            body = " ".join(line.split(": ", 1)[1] for line in lines)
        else:
            require("\n\n" in body and "\n" not in body.replace("\n\n", ""), key, "expected blank lines between paragraphs")
        words = re.findall(r"[^\W\d_]+", body.casefold())
        require(120 <= len(words) <= 180, key, f"expected 120–180 words, found {len(words)}")
        reading_words.update(words)
        story_images[image] = len(words)

    require(len(deck) == 20, "deck", "expected twenty cards")
    entries = set()
    overlap = set()
    for i, card in enumerate(deck):
        word = card["w"]
        fields(card, "w m s l st", word)
        fields(card["st"], "fa", word)
        check_text(card, word)
        meanings = card["m"].split("\n")
        require(len(meanings) == 2 and all(value.strip() for value in meanings)
                and re.search(r"[A-Za-z]", meanings[0]) and re.search(r"[\u0600-\u06ff]", meanings[1]),
                word, "expected English and Persian meanings on separate lines")
        article, space, noun = word.partition(" ")
        if article in {"der", "die", "das"}:
            require(space and noun[:1].isupper(), word, "expected capitalized noun after article")
            headword = noun
        else:
            require(word[:1].islower(), word, "noun is missing its definite article")
            headword = word
        headword = headword.casefold()
        require(headword not in entries, word, "duplicate word")
        entries.add(headword)
        if headword in reading_words:
            overlap.add(headword)
        require(card["l"] == "", word, "incorrect deck level")
    require(len(overlap) >= 6, "deck", f"only {len(overlap)} headwords appear in the readings")
    fields(prompts, "stories deck lessons", "image-prompts")
    for section, keys in (("stories", set(story_images)), ("deck", {c["w"] for c in deck}), ("lessons", lessons)):
        require(set(prompts[section]) == keys, section, "image prompt keys do not match content")
        for key, prompt in prompts[section].items():
            require(isinstance(prompt, str) and bool(prompt.strip()), key, "image prompt must be nonempty text")
    return list(story_images.values()), len(overlap)


def main():
    english_index = read_json(ENGLISH / "index.json")
    english_units = [read_json(ENGLISH / unit["file"]) for unit in english_index["units"]]
    tags = {tag for unit in english_units for lesson in unit["lessons"] for tag in lesson["resourceTags"]}
    covers = {unit["cover"] for unit in english_index["units"]}
    note_ids = {note["id"] for note in read_json(GRAMMAR / "notes.json")["notes"]}

    contents = {path.relative_to(BASE).as_posix(): read_json(path) for path in BASE.rglob("*.json")}
    index = contents["bundle/index.json"]
    fields(index, "units", "bundle index")
    units = index["units"]
    require(len(units) == 2, "bundle index", "expected two units")
    ids = []
    lessons_seen = set()
    for order, unit in enumerate(units, 1):
        uid = f"de.a1.u{order}"
        require(unit["id"] == uid and unit["order"] == order and unit["level"] == "A1", uid, "incorrect unit metadata")
        fields(unit, "id level titleFr titleFa order cover file reviewQuestions assessmentQuestions", uid)
        check_text(unit, uid)
        require(unit["cover"] in covers, uid, "unknown unit cover")
        require(unit["file"] == f"a1/{uid}.json", uid, "invalid unit path")
        ids.append(uid)
        unit_data = contents[f"bundle/{unit['file']}"]
        fields(unit_data, "lessons", uid)
        lessons = unit_data["lessons"]
        require(len(lessons) == 2, uid, "expected two lessons")
        for lesson_order, lesson in enumerate(lessons, 1):
            check_lesson(lesson, uid, lesson_order, lessons_seen, tags, note_ids, ids)
            lessons_seen.add(lesson["id"])
        for section in ("reviewQuestions", "assessmentQuestions"):
            require(len(unit[section]) == 1, uid, f"expected one question in {section}")
            check_question(unit[section][0], [lesson["turns"] for lesson in lessons], ids)

    require(all(re.fullmatch(r"de\.a1\." + SLUG + r"(?:\." + SLUG + r")*", item) for item in ids),
            "bundle", "invalid ID")
    duplicates = [item for item, count in Counter(ids).items() if count > 1]
    require(not duplicates, "bundle", f"duplicate IDs: {duplicates}")
    lengths, overlap = check_readings(contents["stories.json"], contents["deck.json"],
                                      contents["image-prompts.json"], lessons_seen)
    print(f"OK German starter: {len(contents)} JSON files, 2 units, 4 lessons, 28 questions, "
          f"3 readings ({', '.join(map(str, lengths))} words), 20 cards ({overlap} in readings), 27 prompts")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"INVALID German starter: {error}")
