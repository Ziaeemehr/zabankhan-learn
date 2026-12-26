#!/usr/bin/env python3
"""Assemble the starter content of every language from drafts/starter.

  python3 tools/build_starter.py

Reads drafts/starter/<lang>/{stories,deck}.json and drafts/starter/img/*.png (needs cwebp), writes the starter deck,
stories and pictures into packs/<lang>/dataset, lists them in its manifest.json as "starter", and writes lesson
covers to images/<lang>/a1. Run pack_deck_audio.py and pack_deck_images.py afterwards; both bump the version.
"""
import hashlib
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
DRAFTS = ROOT / "drafts/starter"
IMG = DRAFTS / "img"
NAMES = {
    "de": ("Erste Wörter A1", "Erste Texte A1", "Leichte Geschichten", "Lektion"),
    "es": ("Primeras palabras A1", "Primeros textos A1", "Historias por nivel", "Lección"),
    "it": ("Prime parole A1", "Primi testi A1", "Storie per livello", "Lezione"),
    "ru": ("Первые слова A1", "Первые тексты A1", "Рассказы по уровням", "Урок"),
    "en": ("First words A1", "First texts A1", "Graded stories", "Lesson"),
    "fr": ("Premiers mots A1", "Premiers textes A1", "Histoires graduées", "Leçon"),
}


def webp(name, dest, width):
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cwebp", "-quiet", "-q", "78", "-resize", str(width), "0", str(IMG / f"{name}.png"), "-o", str(dest)], check=True)


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def put(rows, row):
    """Replace the row with this id, keeping its audio and picture fields, or add it first."""
    for old in rows:
        if old["id"] == row["id"]:
            old.update(row)
            return
    rows.insert(0, row)


concepts = json.loads((IMG / "concepts.json").read_text(encoding="utf-8"))
for lang, (words, texts, folder, label) in NAMES.items():
    dataset = ROOT / "packs" / lang / "dataset"
    path = dataset / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "version": 0, "decks": [], "stories": [], "lessonLabel": label, "meaningLanguage": "fa",
        "gradedStoriesFolder": folder, "starterDeckIds": [], "starterStoryIds": []}
    before = json.dumps(manifest)

    deck = json.loads((DRAFTS / lang / "deck.json").read_text(encoding="utf-8"))
    deck_id = f"starter-{lang}-words"
    dump(dataset / f"decks/{deck_id}.json", deck)
    put(manifest["decks"], {"id": deck_id, "name": words, "level": "A1", "kind": "words", "file": f"decks/{deck_id}.json",
                            "count": len(deck), "starter": True, "sizeBytes": (dataset / f"decks/{deck_id}.json").stat().st_size})
    # Same shape as gen_deck_images.py, so pack_deck_images.py works unchanged.
    out = ROOT / "images" / lang / "starter"
    images = []
    for i, card in enumerate(deck):
        concept = concepts[f"{lang}|{card['w']}"]
        name = hashlib.sha1(concept.encode()).hexdigest()[:20] + ".webp"
        webp(concept, out / "img" / name, 480)
        images.append({"card": i, "text": card["w"], "file": f"img/{name}"})
    dump(out / f"{deck_id}.json", {"deck": deck_id, "images": images})

    stories = json.loads((DRAFTS / lang / "stories.json").read_text(encoding="utf-8"))
    story_id = f"starter-{lang}-texts"
    for story in stories:
        webp(pathlib.PurePath(story["image"]).stem, dataset / story["image"], 960)
    dump(dataset / f"stories/{story_id}.json", stories)
    put(manifest["stories"], {"id": story_id, "name": texts, "level": "A1", "source": "Zabankhan", "file": f"stories/{story_id}.json",
                              "count": len(stories), "starter": True, "sizeBytes": (dataset / f"stories/{story_id}.json").stat().st_size})
    if json.dumps(manifest) != before:
        manifest["version"] += 1
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    for cover in sorted(IMG.glob(f"lesson-{lang}.*.png")):
        webp(cover.stem, ROOT / "images" / lang / "a1" / f"{cover.stem.removeprefix('lesson-')}.webp", 960)
    print(lang, "version", manifest["version"], len(deck), "cards", len(stories), "texts")
