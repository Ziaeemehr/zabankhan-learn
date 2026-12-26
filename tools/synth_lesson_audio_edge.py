#!/usr/bin/env python3
"""Lesson turn audio with Microsoft neural voices (edge-tts), one voice per gender.

  python tools/synth_lesson_audio_edge.py packs/de/a1-v1.json audio/de/a1

XTTS adds babble to short German and Spanish lines, so these languages use neural voices.
Writes OUT/<lesson>.<turn>.<sha>.mp3 and OUT/manifest.json (read by the app's LessonAudio.kt).
Needs `pip install edge-tts` and ffprobe.
"""
import asyncio
import hashlib
import json
import pathlib
import subprocess
import sys

import edge_tts

VOICES = {"de": ("de-DE-KatjaNeural", "de-DE-ConradNeural"), "es": ("es-ES-ElviraNeural", "es-ES-AlvaroNeural"),
          "it": ("it-IT-IsabellaNeural", "it-IT-DiegoNeural"),
          "ru": ("ru-RU-SvetlanaNeural", "ru-RU-DmitryNeural")}
WOMEN = {"Anna", "Clara", "Eva", "Nina", "Lucía", "Carmen", "Elena", "Nuria", "Giulia", "Chiara", "Sofia",
         "Анна", "Мария", "Ольга", "Катя"}
MEN = {"Jonas", "Martin", "Thomas", "Felix", "Álvaro", "Diego", "Javier", "Sergio", "Marco", "Luca", "Matteo", "Paolo",
       "Иван", "Максим", "Дмитрий", "Андрей"}


async def speak(text, voice):
    for attempt in range(8):
        data = b""
        try:
            async for chunk in edge_tts.Communicate(text, voice, rate="-5%").stream():
                if chunk["type"] == "audio":
                    data += chunk["data"]
        except edge_tts.exceptions.EdgeTTSException as error:  # the service drops connections now and then
            print(f"retry {attempt + 1}: {error!s:.60}", file=sys.stderr)
            await asyncio.sleep(2 + 2 * attempt)
            continue
        if len(data) >= 1000:
            return data
    raise RuntimeError(f"no audio: {text!r}")


async def main():
    pack, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    clips = []
    for lesson in json.loads(pack.read_text(encoding="utf-8"))["lessons"]:
        for turn in lesson["turns"]:
            speaker = turn["speaker"]
            if speaker not in WOMEN | MEN:
                sys.exit(f"unknown speaker gender: {speaker}")
            voice = VOICES[lesson["targetLanguage"]][speaker in MEN]
            data = await speak(turn["french"], voice)
            sha = hashlib.sha256(data).hexdigest()
            path = out / f"{lesson['id']}.{turn['id']}.{sha[:16]}.mp3"
            path.write_bytes(data)
            seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                           capture_output=True, text=True, check=True).stdout)
            clips.append({"lesson": lesson["id"], "turn": turn["id"], "speaker": speaker, "voice": voice, "file": path.name,
                          "bytes": len(data), "sha256": sha, "durationMs": round(seconds * 1000), "unit": lesson["unitId"]})
    for old in {p.name for p in out.glob("*.mp3")} - {c["file"] for c in clips}:
        (out / old).unlink()
    (out / "manifest.json").write_text(json.dumps({"level": lesson["level"], "clips": clips}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{out}: {len(clips)} clips, {sum(c['bytes'] for c in clips)} bytes")


asyncio.run(main())
