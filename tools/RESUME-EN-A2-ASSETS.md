# Resume: English A2 audio and cover images (RTX 5070 box)

State: text is done. `drafts/en/bundle-a2` holds 20 units / 40 lessons / 394 turns, reviewed (`drafts/en/reviews/a2-r1.json`, `a2-r2.json`) and valid. The text pack `packs/en/a2-v1.json` is built and listed in `catalog-en.json`. Missing: turn audio and cover images (`images/en/a2/<lesson>.webp`, referenced by every lesson's `cover`, none exist yet).

Run from the repo root of `zabankhan-learn` after `git pull`. Needs `~/envs/xtts` and `~/envs/imggen`, plus the app repo `zabankhan` next to it.

## 0. Check the text

```bash
python3 tools/check_en_level.py drafts/en/bundle-a2 A2
```

Expect `OK English A2 draft: 20 units, 40 lessons`. (`check_en_a2.py` still expects 10/20 and is outdated.)

## 1. Voices (blocker to fix first)

`synth_audio.py` fails on a speaker name it does not know. List the A2 speakers and add any missing ones to the female/male voice lists in `zabankhan/tools/learning/synth_audio.py`. A character who is a child needs an entry in `CHILDREN` in `synth_english.py`, as `en.a1.intro` has.

```bash
python3 - <<'E'
import json, glob
print(sorted({t["speaker"] for f in glob.glob("drafts/en/bundle-a2/a2/*.json") for l in json.load(open(f))["lessons"] for t in l["turns"]}))
E
```

## 2. Audio (XTTS plus Whisper check, resumable)

```bash
~/envs/xtts/bin/python ../zabankhan/tools/learning/synth_english.py packs/en/a2-v1.json audio/en/a2 --level A2 --rate-percent -3 --server-dir <path to xtts_server on this box>
```

Clips that still fail the Whisper check are listed in `audio/en/a2/review.json`. Listen to those and re-run. The clip names carry a content hash, so edited text gets new clips.

## 3. Cover images

`tools/gen_lesson_images.py` is hard-wired to A1 (its output folder, manifest and cast). Copy it to an A2 version: output `images/en/a2/<lesson id>.webp`, manifest `images/curriculum-illustrations-en-a2.json`, and a look for every A2 speaker. Then:

```bash
~/envs/imggen/bin/python tools/gen_lesson_images.py   # A2 copy, only missing images
```

Rule from the owner: do not spot-check images by eye in chat (token cost). Only confirm that all 40 files exist and are non-empty.

## 4. Pack and publish

Unknown, check before relying on it: how `audioBytes` and the audio manifest reach `catalog-en.json` for A1 (`pack_deck_audio.py` does it for decks; `build_packs.py` does not). Follow what `audio/en/a1` plus `catalog-en.json` did for A1 v6, then rebuild with `python3 tools/build_packs.py drafts/en/bundle-a2 . 2 en`.

English is served only through the app's Debug pilot (`composeApp/src/androidMain/assets/pilot`), not the live `catalog.json`. Putting English in the live catalog is the owner's decision; do not do it without asking.

```bash
git add -A && git commit -m "content(en): A2 audio and covers" && git push
```
