#!/usr/bin/env python3
"""Build level packs and a catalog for the Zabankhan app.

Input: a bundle directory with index.json and unit files (same layout as
zabankhan composeResources/files/learning). Output: packs/<level>-v<N>.json
(immutable per version) and catalog.json (the only mutable file).
With a language, use packs/<language>/ and catalog-<language>.json.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]


def build(bundle: pathlib.Path, out: pathlib.Path, version: int, language: str | None = None) -> None:
    if language is not None and not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", language):
        sys.exit(f"invalid language tag: {language!r}")
    index = json.loads((bundle / "index.json").read_text(encoding="utf-8"))
    # bundleFile: where the unit's lessons live in the bundle when "file" is a sentinel (e.g. "remote-pack").
    units = [{k: v for k, v in u.items() if k != "bundleFile"} for u in index["units"]]
    bundle_files = {u["id"]: u.get("bundleFile", u["file"]) for u in index["units"]}
    lessons = []
    for unit in units:
        lessons.extend(json.loads((bundle / bundle_files[unit["id"]]).read_text(encoding="utf-8"))["lessons"])
    catalog_path = out / (f"catalog-{language}.json" if language else "catalog.json")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"schemaVersion": 1, "packs": []}
    pack_dir = pathlib.Path("packs")
    if language:
        pack_dir /= language
        (out / pack_dir).mkdir(parents=True, exist_ok=True)
    for level in sorted({u["level"] for u in units}):
        level_units = [u for u in units if u["level"] == level]
        level_ids = {u["id"] for u in level_units}
        level_lessons = [l for l in lessons if l["unitId"] in level_ids]
        body = json.dumps({"units": level_units, "lessons": level_lessons}, ensure_ascii=False, indent=2).encode("utf-8")
        name = (pack_dir / f"{level.lower()}-v{version}.json").as_posix()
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
        if language:
            entry["language"] = language
        catalog["packs"] = [
            p for p in catalog["packs"]
            if not (p["level"] == level and p["version"] == version
                    and (language is None or p.get("language") == language))
        ]
        catalog["packs"].append(entry)
    catalog["packs"].sort(key=lambda p: (LEVELS.index(p["level"]), p["version"]))
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        sys.exit("usage: build_packs.py <bundle_dir> <repo_root> <version> [language]")
    build(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), int(sys.argv[3]), *sys.argv[4:])
