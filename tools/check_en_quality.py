#!/usr/bin/env python3
"""Content-quality gate for English drafts: catches placeholder Persian, truncated lines, vocabulary not used in the dialogue.
Usage: python3 tools/check_en_quality.py drafts/en/bundle-b1 [--min-unit N]"""
import json, re, sys
from collections import Counter
from pathlib import Path

PLACEHOLDER = re.compile(r"این موضوع را در گفت‌وگو مطرح می‌کند")


def lessons(bundle):
    index = json.loads((Path(bundle) / "index.json").read_text(encoding="utf-8"))
    for u in index["units"]:
        for l in json.loads((Path(bundle) / u["file"]).read_text(encoding="utf-8"))["lessons"]:
            yield u, l


def problems(unit, lesson):
    out = []
    turns = lesson["turns"]
    fa = [t["persian"].strip() for t in turns]
    if any(PLACEHOLDER.search(x) for x in fa): out.append("placeholder Persian")
    if any(len(x) < 6 or x[-1] not in ".؟!?…»" for x in fa): out.append("truncated Persian")
    if len(set(fa)) < len(fa): out.append("duplicate Persian lines")
    text = " ".join(t["french"] for t in turns).lower()
    missing = [v["french"] for v in lesson["vocabulary"] if not any(w[:max(4, len(w) - 3)] in text for w in re.findall(r"[a-z']+", v["french"].lower()) if len(w) > 3)]
    if len(missing) > 1: out.append("vocabulary not in dialogue: " + ", ".join(missing[:4]))
    return out


def main():
    bundle = sys.argv[1]
    min_unit = int(sys.argv[sys.argv.index("--min-unit") + 1]) if "--min-unit" in sys.argv else 1
    bad = {}
    allvocab = Counter()
    for u, l in lessons(bundle):
        if int(u["id"].rsplit("u", 1)[1]) < min_unit: continue
        allvocab[tuple(sorted(v["french"] for v in l["vocabulary"]))] += 1
        p = problems(u, l)
        if p: bad[l["id"]] = p
    dupvocab = sum(c for c in allvocab.values() if c > 1)
    for k, v in bad.items(): print(k, "|", "; ".join(v))
    print(f"{len(bad)} lessons with problems; {dupvocab} lessons share an identical vocabulary list")
    sys.exit(1 if bad or dupvocab else 0)


main()
