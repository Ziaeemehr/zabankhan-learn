#!/usr/bin/env python3
"""Validate drafts/de/grammar/parts, write tools/infographics/data-de.json and the app's grammar-de-*.json.

    python3 tools/merge_de_grammar.py APP_REPO
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
G = ROOT / "drafts/de/grammar"
app = Path(sys.argv[1]) / "composeApp/src"
out = app / "androidDebug/assets/pilot"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


parts = range(4)
notes = [n for p in parts for n in load(G / f"parts/notes-{p}.json")["notes"]]
exercises = {k: v for p in parts for k, v in load(G / f"parts/exercises-{p}.json")["exercises"].items()}
posters = [x for p in parts for x in load(G / f"parts/posters-{p}.json")]
ids = [s["id"] for s in load(G / "syllabus.json")]
if not ([n["id"] for n in notes] == list(exercises) == [p["id"] for p in posters] == ids):
    sys.exit("ids or order differ from syllabus.json")
for n in notes:
    if not set(n["related"]) <= set(ids):
        sys.exit(f"{n['id']}: unknown related id")
    for b in n["blocks"]:
        for i in b["items"] if b["type"] == "examples" else []:
            if any(not (0 <= a < z <= len(i["de"]) and i["de"][a:z].strip()) for a, z in i["highlights"]):
                sys.exit(f"{n['id']}.{i['id']}: bad highlight")
for k, v in exercises.items():
    if len(v) != 5 or any(not 0 <= e["answer"] < len(e["options"]) == len(set(e["options"])) for e in v):
        sys.exit(f"{k}: bad exercises")

(ROOT / "tools/infographics/data-de.json").write_text(json.dumps(posters, ensure_ascii=False, indent=1), encoding="utf-8")
out.mkdir(parents=True, exist_ok=True)
data = {
    "notes": {"version": 1, "notes": notes},
    "exercises": {"version": 1, "exercises": exercises},
    "posters": {"version": 1, "posters": [
        {"id": p["id"], "titleDe": p["titleDe"], "titleFa": p["titleFa"],
         "file": f"images/de/infographics/{p['id']}.webp", "notes": [p["id"]]} for p in posters]},
    "index": load(G / "index.json"),
    "labels": load(app / "androidMain/assets/pilot/grammar-en-labels.json"),
}
for name, value in data.items():
    (out / f"grammar-de-{name}.json").write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
# Git-ignored copy in the app, so debug builds show the posters before they are published.
shutil.copytree(ROOT / "images/de/infographics", out / "images/de/infographics", dirs_exist_ok=True)
print(len(notes), "notes,", sum(map(len, exercises.values())), "exercises,", len(posters), "posters")
