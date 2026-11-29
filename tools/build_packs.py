#!/usr/bin/env python3
"""Build level packs and catalog.json for the Zabankhan app.

Input: a bundle directory with index.json and unit files (same layout as
zabankhan composeResources/files/learning). Output: packs/<level>-v<N>.json
(immutable per version) and catalog.json (the only mutable file).
"""
import hashlib
import json
import pathlib
import sys

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]


def build(bundle: pathlib.Path, out: pathlib.Path, version: int) -> None:
    index = json.loads((bundle / "index.json").read_text(encoding="utf-8"))
    units = index["units"]
    lessons = []
    for unit in units:
        lessons.extend(json.loads((bundle / unit["file"]).read_text(encoding="utf-8"))["lessons"])
    catalog_path = out / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"schemaVersion": 1, "packs": []}
    for level in sorted({u["level"] for u in units}):
        level_units = [u for u in units if u["level"] == level]
        level_ids = {u["id"] for u in level_units}
        level_lessons = [l for l in lessons if l["unitId"] in level_ids]
        for u in level_units:
            u.pop("file", None)
        body = json.dumps({"units": level_units, "lessons": level_lessons}, ensure_ascii=False, indent=2).encode("utf-8")
        name = f"packs/{level.lower()}-v{version}.json"
        (out / name).write_bytes(body)
        entry = {
            "level": level,
            "version": version,
            "file": name,
            "sha256": hashlib.sha256(body).hexdigest(),
            "bytes": len(body),
            "units": len(level_units),
            "lessons": len(level_lessons),
        }
        catalog["packs"] = [p for p in catalog["packs"] if not (p["level"] == level and p["version"] == version)]
        catalog["packs"].append(entry)
    catalog["packs"].sort(key=lambda p: (LEVELS.index(p["level"]), p["version"]))
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: build_packs.py <bundle_dir> <repo_root> <version>")
    build(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), int(sys.argv[3]))
