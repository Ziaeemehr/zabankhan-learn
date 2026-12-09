#!/usr/bin/env python3
"""Bundle each deck's card images into one zip and record it in the dataset manifest.

  python3 tools/pack_deck_images.py images/fr/decks packs/fr/dataset

Reads IMAGES_DIR/<deck>.json (from gen_deck_images.py), writes
DATASET/images/<deck>.zip (stored uncompressed: webp is already compressed) holding
flat <hash>.webp entries plus index.json {card "w" text: "<hash>.webp"}, and sets
imageFile/imageBytes/imageSha256 on that deck in DATASET/manifest.json.
The app keys cards by their "w" text (VocabEntry.word), so it looks images up via index.json.
"""
import hashlib
import json
import pathlib
import sys
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gen_deck_images import front

STAMP = (2026, 1, 1, 0, 0, 0)  # fixed timestamp keeps the zip byte-identical across rebuilds


def main() -> None:
    images_dir, dataset = map(pathlib.Path, sys.argv[1:3])
    manifest_path = dataset / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    (dataset / "images").mkdir(exist_ok=True)
    changed = False
    for deck in manifest["decks"]:
        meta = images_dir / f"{deck['id']}.json"
        if not meta.is_file():
            print("no images:", deck["id"])
            continue
        cards = json.loads((dataset / deck["file"]).read_text(encoding="utf-8"))
        index = {}
        for img in json.loads(meta.read_text(encoding="utf-8"))["images"]:
            card = cards[img["card"]]
            if front(card) != img["text"]:
                sys.exit(f"{deck['id']}: card {img['card']} changed since images were made; rerun gen_deck_images.py")
            word = card["w"]
            index.setdefault(word, pathlib.Path(img["file"]).name)
        if not index:
            print("empty:", deck["id"])
            continue
        rel = f"images/{deck['id']}.zip"
        tmp = dataset / (rel + ".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            for name in sorted(set(index.values())):
                z.writestr(zipfile.ZipInfo(name, STAMP), (images_dir / "img" / name).read_bytes())
            z.writestr(zipfile.ZipInfo("index.json", STAMP),
                       json.dumps(index, ensure_ascii=False, sort_keys=True).encode())
        tmp.replace(dataset / rel)
        data = (dataset / rel).read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        if deck.get("imageSha256") != sha:
            deck.update(imageFile=rel, imageBytes=len(data), imageSha256=sha)
            changed = True
        print(f"{deck['id']}: {len(index)} cards, {len(set(index.values()))} images, {len(data) / 1e6:.1f} MB")
    if changed:  # bump only on real change so clients don't refetch for nothing
        manifest["version"] += 1
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
