#!/usr/bin/env python3
"""Build a new pack version of a finished level and add it to catalog.json. Usage: publish_level.py LANG LEVEL [--pictures-later]

Stops when the lesson check, the audio manifest or a picture is not complete. With --pictures-later missing pictures are only listed: the app tries
them again, so they can be added under the same names without a new pack version. Published packs never change. Does not use git.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 950_000_000  # GitHub Pages allows 1 GB


def main():
    lang, level = sys.argv[1], sys.argv[2].upper()
    low = level.lower()
    if subprocess.run([sys.executable, ROOT / "tools/check_lessons.py", lang, level]).returncode:
        return 1
    course = json.loads((ROOT / f"drafts/{lang}/curriculum.json").read_text(encoding="utf-8"))
    units, lessons = [], []
    for plan in course["units"]:
        if plan["level"] == level:
            data = json.loads((ROOT / f"drafts/{lang}/{low}/{plan['id']}.json").read_text(encoding="utf-8"))
            units.append(data["unit"])
            lessons += [{k: v for k, v in x.items() if k != "speakers"} for x in data["lessons"]]
    bad = []
    clips = json.loads((ROOT / f"audio/{lang}/{low}/manifest.json").read_text(encoding="utf-8"))["clips"]
    made = json.loads((ROOT / f"drafts/{lang}/audio-{low}.json").read_text(encoding="utf-8"))
    turns = {(x["id"], t["id"]): t["french"] for x in lessons for t in x["turns"]}
    if [(c["lesson"], c["turn"]) for c in clips] != list(turns):
        bad.append("the audio manifest does not match the turns")
    for c in clips:
        path, key = ROOT / f"audio/{lang}/{low}/{c['file']}", f"{c['lesson']}.{c['turn']}"
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != c["sha256"] or path.stat().st_size != c["bytes"]:
            bad.append(f"clip {c['file']}")
        if made[key]["made"]["text"] != turns.get((c["lesson"], c["turn"])) or made[key]["sha256"] != c["sha256"]:
            bad.append(f"{key}: the clip speaks an older text")
    for x in lessons:
        for image in [x["cover"], *(t["image"] for t in x["turns"] if "image" in t)]:
            if not (ROOT / image).exists():
                if "--pictures-later" in sys.argv:
                    print(f"no picture yet: {image}")
                else:
                    bad.append(f"no picture {image}")
    size = sum(p.stat().st_size for p in ROOT.rglob("*") if p.is_file() and not {".git", ".logs"} & set(p.relative_to(ROOT).parts))
    if size > LIMIT:
        bad.append(f"the site would hold {size / 1e6:.0f} MB")
    if bad:
        print("\n".join(bad))
        return 1
    catalog_path = ROOT / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    mine = [p for p in catalog["packs"] if p.get("language") == lang and p["level"] == level]
    body = json.dumps({"units": units, "lessons": lessons}, ensure_ascii=False, indent=2).encode()
    sha = hashlib.sha256(body).hexdigest()
    if any(p["sha256"] == sha for p in mine):
        print("already in the catalog")
        return 0
    version = max((p["version"] for p in mine), default=0) + 1
    name = f"packs/{lang}/{low}-v{version}.json"
    if (ROOT / name).exists():
        sys.exit(f"{name} exists but is not in the catalog")
    (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / name).write_bytes(body)
    last = max((i for i, p in enumerate(catalog["packs"]) if p.get("language") == lang), default=len(catalog["packs"]) - 1)
    catalog["packs"].insert(last + 1, {"level": level, "version": version, "file": name, "sha256": sha, "bytes": len(body), "units": len(units),
                                       "lessons": len(lessons), "language": lang, "audioBytes": sum(c["bytes"] for c in clips)})
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{name}: {len(lessons)} lessons, {len(clips)} clips, site {size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
