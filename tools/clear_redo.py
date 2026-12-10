#!/usr/bin/env python3
"""Delete cached outputs so the resumable generators redo them.

Images: every style's webp for the French fronts in tools/redo-couple-cards.json.
Audio: every clip whose text contains quote marks (now stripped before TTS; the name still hashes the raw text).
Usage: python tools/clear_redo.py [--dry-run]
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gen_deck_images import DECK_STYLES, image_name
from synth_deck_audio import QUOTES, clip_name, french_texts

root = pathlib.Path(__file__).resolve().parent.parent
dry = "--dry-run" in sys.argv
fronts = json.loads((root / "tools/redo-couple-cards.json").read_text(encoding="utf-8"))
targets = [root / "images/fr/decks/img" / image_name(s, t) for s in set(DECK_STYLES.values()) for t in fronts]
for deck in (root / "packs/fr/dataset/decks").glob("*.json"):
    data = json.loads(deck.read_text(encoding="utf-8"))
    cards = data if isinstance(data, list) else data.get("cards", [])
    targets += [root / "audio/fr/decks/clips" / clip_name(t) for c in cards for _, t in french_texts(c) if QUOTES.search(t)]
gone = [p for p in targets if p.is_file()]
for p in gone:
    if not dry:
        p.unlink()
print(f"{'would delete' if dry else 'deleted'} {sum(p.suffix == '.webp' for p in gone)} images, {sum(p.suffix == '.mp3' for p in gone)} clips")
