#!/usr/bin/env python3
"""Synthesize French flashcard audio with XTTS-v2, resumable.

For every card in each deck JSON, speaks the French front (``w``, or the first
line of ``m`` when ``w`` is Persian) and the example sentence ``s``. Clips are
content-addressed (hash of voice + text), so a rerun skips finished clips and an
interrupted run resumes where it stopped. Writes one manifest per deck:

  OUT/clips/<hash>.mp3
  OUT/<deck-id>.json   {"deck", "voice", "clips": [{"card", "field", "text", "file", "bytes", "sha256"}]}

Usage (env: ~/envs/xtts):
  python synth_deck_audio.py DECKS_DIR OUT_DIR [--limit N] [--deck ID ...]
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time

VOICE = "Ana Florence"
PERSIAN = re.compile("[؀-ۿ]")
CLIP_NAME = re.compile(r"^[0-9a-f]{20}\.mp3$")


def french_texts(card: dict) -> list[tuple[str, str]]:
    """(field, text) pairs to speak; Persian or empty text is skipped."""
    out = []
    front = card.get("w", "")
    if fa := PERSIAN.search(front):
        # French text before a Persian note ("le participe présent ... فعل ..."); else fa→fr card: French is m's first line.
        head = front[: fa.start()].strip()
        front = head if re.search("[A-Za-zÀ-ÿ]", head) else next((l for l in card.get("m", "").splitlines() if l.strip()), "")
    for field, text in (("w", front), ("s", card.get("s", ""))):
        text = " ".join(text.replace("→", ",").split())
        if text and not PERSIAN.search(text):
            out.append((field, text))
    return out


QUOTES = re.compile("[«»“”„\"]")


def speakable(text: str) -> str:
    """Text sent to the TTS: quote marks removed (XTTS reads guillemets aloud). The clip name still hashes the raw text."""
    return " ".join(QUOTES.sub(" ", text).split())


def clip_name(text: str) -> str:
    return hashlib.sha1(f"{VOICE}\n{text}".encode()).hexdigest()[:20] + ".mp3"


def to_mp3(samples) -> bytes:
    import numpy as np
    pcm = (np.clip(np.asarray(samples, dtype=np.float32), -1, 1) * 32767).astype("<i2").tobytes()
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
         "-i", "pipe:0", "-c:a", "libmp3lame", "-b:a", "48k", "-f", "mp3", "pipe:1"],
        input=pcm, capture_output=True, check=True)
    return p.stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("decks_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--limit", type=int, default=0, help="max cards per deck (test runs)")
    ap.add_argument("--deck", action="append", default=[])
    args = ap.parse_args()

    decks = sorted(pathlib.Path(args.decks_dir).glob("*.json"))
    if args.deck:
        decks = [d for d in decks if d.stem in args.deck]
    if not decks:
        sys.exit("no decks found")
    out = pathlib.Path(args.out_dir)
    clips_dir = out / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    plan = []  # (deck, [(card, field, text)])
    for d in decks:
        cards = json.loads(d.read_text(encoding="utf-8"))
        if args.limit:
            cards = cards[: args.limit]
        plan.append((d.stem, [(i, f, t) for i, c in enumerate(cards) for f, t in french_texts(c)]))
    todo = sorted({t for _, items in plan for _, _, t in items if not (clips_dir / clip_name(t)).is_file()})
    total = sum(len(items) for _, items in plan)
    print(f"{len(decks)} decks, {total} clips, {len(todo)} to synthesize", flush=True)

    if todo:
        os.environ.setdefault("COQUI_TOS_AGREED", "1")
        import torch
        from TTS.api import TTS
        tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cuda" if torch.cuda.is_available() else "cpu")
        failed, t0 = 0, time.time()
        for n, text in enumerate(todo, 1):
            dest = clips_dir / clip_name(text)
            try:
                data = to_mp3(tts.tts(text=speakable(text), speaker=VOICE, language="fr"))
                if not data:
                    raise RuntimeError("empty mp3")
                tmp = dest.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(dest)  # atomic: a killed run never leaves a half clip
            except Exception as e:  # one bad text must not stop the night run
                failed += 1
                print(f"FAIL {text!r}: {e}", flush=True)
            if n % 50 == 0 or n == len(todo):
                rate = n / (time.time() - t0)
                print(f"{n}/{len(todo)} done, {failed} failed, {rate:.2f}/s, eta {(len(todo) - n) / rate / 60:.0f} min", flush=True)

    missing = 0
    for deck, items in plan:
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
        (out / f"{deck}.json").write_text(json.dumps({"deck": deck, "voice": VOICE, "clips": clips},
                                                     ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"manifest {deck}: {len(clips)}/{len(items)}", flush=True)
    print(f"DONE missing={missing}", flush=True)
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
