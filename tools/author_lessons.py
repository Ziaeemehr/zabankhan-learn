#!/usr/bin/env python3
"""Write and review lesson drafts with Codex, one unit at a time. Usage: author_lessons.py LANG LEVEL [UNIT_NUMBER ...]

Per unit: author, then a review in a fresh context that records its findings and fixes them. The second review is done by Claude
Haiku outside this script (the owner's choice, 2026-12-26): its task is written to .logs/<unit>.r2.task.md.
Resumable: finished steps are skipped. Run one process per language, at most four together.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT.parent / "zabankhan"
NAMES = {"de": "German", "es": "Spanish", "it": "Italian", "ru": "Russian"}
SHAPE = {"A1": ("6 to 8 (prefer 8)", "exactly 5", "3-12"), "A2": ("10 to 12", "6 to 8", "5-20"), "B1": ("12 to 14", "6 to 8", "8-30")}


def quota():
    """Wait while the 5-hour window is above 85%; stop when the week is nearly used up."""
    while True:
        logs = sorted((Path.home() / ".codex/sessions").glob("*/*/*/*.jsonl"), key=lambda p: p.stat().st_mtime)[-8:]
        for log in reversed(logs):
            found = [line for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if '"rate_limits":{' in line]
            if found:
                break
        else:
            return
        text = found[-1]
        limits = json.JSONDecoder().raw_decode(text[text.index('"rate_limits":') + len('"rate_limits":'):])[0]
        now = time.time()
        week, window = limits.get("secondary"), limits.get("primary")
        if week and week["used_percent"] >= 95 and week["resets_at"] > now:
            sys.exit(f"weekly Codex quota at {week['used_percent']}%, resets at {time.ctime(week['resets_at'])}")
        if not window or window["used_percent"] < 85 or window["resets_at"] <= now:
            return
        print("waiting for the quota reset at", time.ctime(window["resets_at"]), flush=True)
        time.sleep(window["resets_at"] - now + 60)


def codex(prompt, log, model="gpt-6.2-sol"):
    quota()
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as out:
        try:
            return subprocess.run([APP / "scripts/codex-run.sh", "low", prompt], stdout=out, stderr=subprocess.STDOUT,
                                  env={**os.environ, "CODEX_DIR": str(ROOT), "CODEX_MODEL": model}, timeout=3600).returncode
        except subprocess.TimeoutExpired:
            return 1


def fill_in(path, plan, people):
    """The fields that follow from the plan are set here, not written by a model."""
    data = json.loads(path.read_text(encoding="utf-8"))
    lang, level = plan["id"].split(".")[0], plan["level"]
    data["unit"] |= {"id": plan["id"], "level": level, "order": plan["order"], "file": f"{level.lower()}/{plan['id']}.json",
                     "titleFr": plan["titleFr"], "titleFa": plan["titleFa"]}
    for x, p in zip(data["lessons"], plan["lessons"]):
        x |= {"id": p["id"], "targetLanguage": lang, "level": level, "unitId": plan["id"], "order": p["order"], "generation": "llm",
              "status": "draft", "cover": f"images/{lang}/{level.lower()}/{p['id']}.webp",
              "speakers": {s: {k: people[s][k] for k in ("gender", "age", "look")} for s in p["speakers"]}}
        for t in x["turns"]:
            if "image" in t:
                t["image"] = f"images/{lang}/{level.lower()}/{p['id']}-2.webp"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def check(path, plan, people):
    try:
        fill_in(path, plan, people)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return f"{type(error).__name__}: {error}"
    lang = plan["id"].split(".")[0]
    done = subprocess.run([sys.executable, ROOT / "tools/check_lessons.py", lang, plan["level"], str(plan["order"])],
                          capture_output=True, text=True)
    return "" if done.returncode == 0 else done.stdout + done.stderr


def rules(lang, level):
    turns, words, length = SHAPE[level]
    name = NAMES[lang]
    stress = " Write Russian without stress marks, as the published pack does." if lang == "ru" else ""
    return f"""Rules for {name} {level} lessons for Persian speakers:
- {turns} turns with ids t1, t2, ...; about {length} words each; natural speech of real people, not a question-and-answer drill. The lesson follows its situation, speakers, canDo, grammarNoteIds and reviewOf in the curriculum exactly.{stress}
- Vocabulary: {words} useful chunks from the dialogue, nouns with their article where the language has one. usageNoteFa: a short, correct Persian note about usage or custom.
- grammarNoteIds as in the curriculum; 1 to 3 grammarTips, each with a noteId from that list and examplesFr that are correct.
- 6 questions with ids <lesson id>.q1 to q6: at least one choice, one gap (stimulus is one dialogue line with ___, skill "grammar") and one reorder (3 to 9 words, taken from the dialogue, with only one sensible order). A choice stimulus is one or more whole turns as "Name: line", joined by newlines; evidence is copied from the stimulus. Exactly one option is correct, also for a picky native speaker; wrong options are plausible. In a gap no other option may be grammatical. Vary the position of the right option. distractorFeedback covers exactly the wrong options.
- study: canDoFr, goals (snake_case English), reviewOf from the curriculum, production (promptFr, promptFa, sampleAnswer, checklistFr with 2 to 4 items), listening (turnIds, promptFr, options, correctOptionId).
- unit.reviewQuestions and unit.assessmentQuestions: one choice exercise each, ids <unit id>.review.application and <unit id>.assessment.application, on turns of this unit.
- One turn near the middle, at the turning point, gets "image": "images/{lang}/{level.lower()}/<lesson id>-2.webp". No other turn has an image; the first and last turn never do.
- resourceTags: 1 to 3 short lower-case English topics, reusing tags of packs/{lang}/a1-v1.json or common ones (food, shopping, travel, work, health, housing, family, school, weather, hobbies, transport, time, news, culture, environment, media, plans, opinions).
- Keys such as french, titleFr and fr are legacy names and hold {name}. All Persian is natural, correct Persian with the right formality (tu/Sie, tú/usted, tu/Lei, ты/вы) and uses the Persian letters ی and ک. No Persian inside {name} fields. No quotation marks in {name} fields unless the language needs them."""


def main():
    lang, level = sys.argv[1], sys.argv[2].upper()
    course = json.loads((ROOT / f"drafts/{lang}/curriculum.json").read_text(encoding="utf-8"))
    people = {c["name"]: c for c in course["characters"]}
    wanted = {int(n) for n in sys.argv[3:]}
    failed = []
    for plan in course["units"]:
        if plan["level"] != level or wanted and plan["order"] not in wanted:
            continue
        uid = plan["id"]
        path = ROOT / f"drafts/{lang}/{level.lower()}/{uid}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        reviews = ROOT / f"drafts/{lang}/reviews"
        reviews.mkdir(exist_ok=True)
        rel, logs = path.relative_to(ROOT), ROOT / ".logs"
        only = f"Change only {rel}. No other files, no git, no scripts left behind."
        steps = []
        if not path.exists():
            published = (f" The first two lessons are already published in packs/{lang}/a1-v1.json: copy their dialogue, Persian and ids"
                         " unchanged and change other fields only where a rule below requires it.") if level == "A1" and plan["order"] <= 2 else ""
            steps.append(("author", f"""Write {rel}: unit {uid} of drafts/{lang}/curriculum.json (read it, with the look and age of the speakers) as {{"unit": {{...}}, "lessons": [three lessons]}}. Use the exact field structure of the units and lessons in packs/{lang}/a1-v1.json.{published} {only}
{rules(lang, level)}
Finish with: python3 tools/check_lessons.py {lang} {level} {plan['order']}  and fix what it reports, except lesson and unit metadata, speakers and cover, which a script fills in later."""))
        for n in (1, 2):
            report = reviews / f"{uid}.r{n}.json"
            if not report.exists():
                steps.append((f"r{n}", f"""You are a strict native {NAMES[lang]} editor and language teacher who is also fluent in Persian. You did not write {rel}. Review every string of its three lessons and the unit questions: grammar, spelling, naturalness, logic of the scene, level {level}, facts about the country, grammar tips, exactly one defensible answer per question (solve each before looking at the key), feedback that matches, and Persian meaning, tone and spelling. Fix every real problem directly in the file with the smallest change; when a dialogue line changes, update every place that quotes it. Do not rewrite what is already good.{' Dialogue lines of the first two lessons are published with audio: change them only for a real error.' if level == 'A1' and plan['order'] <= 2 else ''}
{rules(lang, level)}
Then write {report.relative_to(ROOT)}: {{"unit": "{uid}", "round": {n}, "findings": [{{"id": "lesson, turn or question id", "severity": "blocker|major|minor", "problem": "English", "fix": "English", "open": false}}]}}. "open" is true for a doubt you could not settle. Change only these two files. No git.
Finish with: python3 tools/check_lessons.py {lang} {level} {plan['order']}"""))
        logs.mkdir(exist_ok=True)
        for step, prompt in steps:
            if step == "r2":
                (logs / f"{uid}.r2.task.md").write_text(prompt + "\n", encoding="utf-8")
                print(uid, "waits for review 2", flush=True)
                continue
            model = "gpt-6.2-sol"  # the owner's choice, at low effort
            code = codex(prompt, logs / f"{uid}.{step}.log", model)
            errors = check(path, plan, people)
            if errors:
                codex(f"{rel} fails tools/check_lessons.py. Fix exactly these problems, keeping the language correct. {only}\n{errors}\n\n{rules(lang, level)}",
                      logs / f"{uid}.{step}-fix.log", model)
                errors = check(path, plan, people)
            missing = step != "author" and not (reviews / f"{uid}.{step}.json").exists()
            print(uid, step, model, "exit", code, "OK" if not errors and not missing else f"FAILED {errors or 'no report'}", flush=True)
            if errors or missing or code:
                failed.append(uid)
                break
    print("failed:", failed or "none")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
