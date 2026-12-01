#!/usr/bin/env python3
"""Bundle each deck's XTTS clips into one zip and record it in the dataset manifest.

  python3 tools/pack_deck_audio.py audio/fr/decks packs/fr/dataset

Reads AUDIO_DIR/<deck>.json (from synth_deck_audio.py), writes
DATASET/audio/<deck>.zip (flat <hash>.mp3 entries, stored uncompressed) and sets
audioFile/audioBytes/audioSha256 on that deck in DATASET/manifest.json.
The app plays a clip when sha1("<voice>\\n<text>")[:20] matches the spoken text.
"""
import hashlib
import json
import pathlib
import sys
import zipfile


def main() -> None:
    audio_dir, dataset = map(pathlib.Path, sys.argv[1:3])
    manifest_path = dataset / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    (dataset / "audio").mkdir(exist_ok=True)
    for deck in manifest["decks"]:
        index = audio_dir / f"{deck['id']}.json"
        if not index.is_file():
            print("no audio:", deck["id"])
            continue
        clips = json.loads(index.read_text(encoding="utf-8"))["clips"]
        names = sorted({c["file"] for c in clips})
        rel = f"audio/{deck['id']}.zip"
        tmp = dataset / (rel + ".tmp")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
            for name in names:
                src = audio_dir / name
                # Fixed timestamp keeps the zip byte-identical across rebuilds.
                info = zipfile.ZipInfo(pathlib.Path(name).name, (2026, 1, 1, 0, 0, 0))
                z.writestr(info, src.read_bytes())
        tmp.replace(dataset / rel)
        data = (dataset / rel).read_bytes()
        deck.update(audioFile=rel, audioBytes=len(data), audioSha256=hashlib.sha256(data).hexdigest())
        print(f"{deck['id']}: {len(names)} clips, {len(data) / 1e6:.1f} MB")
    manifest["version"] += 1
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
