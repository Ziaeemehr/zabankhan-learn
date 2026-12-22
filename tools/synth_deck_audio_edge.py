#!/usr/bin/env python3
"""Synthesize one deck's French clips with a Microsoft neural voice (edge-tts), resumable.

Same output layout as synth_deck_audio.py, so pack_deck_audio.py works unchanged:
  OUT/clips/<hash>.mp3, OUT/<deck-id>.json
Clip names keep the "Ana Florence" hash key from synth_deck_audio.clip_name, because the
app looks clips up by that key (content/DeckAudio.kt); only the sound changes. Use a
separate OUT dir so other decks keep their XTTS clips.

Usage (needs `pip install edge-tts`):
  python tools/synth_deck_audio_edge.py packs/fr/dataset/decks audio/fr/decks-henri \
      --deck comm-diag-a2b1-fa-fr [--voice fr-FR-HenriNeural] [--limit N]
"""
import argparse
import asyncio
import hashlib
import json
import pathlib
import sys

import edge_tts

from synth_deck_audio import CLIP_NAME, clip_name, french_texts, speakable


async def synth(text: str, voice: str) -> bytes:
    out = bytearray()
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            out += chunk["data"]
    return bytes(out)


async def run(todo: list[str], clips_dir: pathlib.Path, voice: str, jobs: int = 4) -> int:
    failed = done = 0
    sem = asyncio.Semaphore(jobs)

    async def one(text: str) -> None:
        nonlocal failed, done
        async with sem:
            failed += not await clip(text, clips_dir, voice)
            done += 1
            if done % 100 == 0 or done == len(todo):
                print(f"{done}/{len(todo)} done, {failed} failed", flush=True)

    await asyncio.gather(*(one(t) for t in todo))
    return failed


async def clip(text: str, clips_dir: pathlib.Path, voice: str) -> bool:
    dest = clips_dir / clip_name(text)
    for attempt in range(4):
        try:
            data = await synth(speakable(text), voice)
            if len(data) < 1000:
                raise RuntimeError("empty audio")
            tmp = dest.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(dest)  # atomic: a killed run never leaves a half clip
            return True
        except Exception as e:  # network hiccups: retry, then move on
            if attempt == 3:
                print(f"FAIL {text!r}: {e}", flush=True)
                return False
            await asyncio.sleep(2 * (attempt + 1))
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("decks_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--deck", action="append", required=True)
    ap.add_argument("--voice", default="fr-FR-HenriNeural")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=4, help="parallel requests; keep low, the endpoint throttles")
    args = ap.parse_args()

    out = pathlib.Path(args.out_dir)
    clips_dir = out / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    missing = 0
    for deck in args.deck:
        cards = json.loads((pathlib.Path(args.decks_dir) / f"{deck}.json").read_text(encoding="utf-8"))
        if args.limit:
            cards = cards[: args.limit]
        items = [(i, f, t) for i, c in enumerate(cards) for f, t in french_texts(c)]
        todo = sorted({t for _, _, t in items if not (clips_dir / clip_name(t)).is_file()})
        print(f"{deck}: {len(items)} clips, {len(todo)} to synthesize", flush=True)
        asyncio.run(run(todo, clips_dir, args.voice, args.jobs))
        clips = []
        for card, field, text in items:
            path = clips_dir / clip_name(text)
            if not path.is_file():
                missing += 1
                continue
            data = path.read_bytes()
            clips.append({"card": card, "field": field, "text": text, "file": f"clips/{path.name}",
                          "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        assert all(CLIP_NAME.match(c["file"][6:]) for c in clips)
        (out / f"{deck}.json").write_text(json.dumps({"deck": deck, "voice": args.voice, "clips": clips},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"manifest {deck}: {len(clips)}/{len(items)}", flush=True)
    print(f"DONE missing={missing}", flush=True)
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
