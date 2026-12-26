#!/usr/bin/env python3
"""Record lesson turns with Edge TTS and check them with Whisper. Usage: lesson_audio.py LANG LEVEL [UNIT_NUMBER ...]

  uv run --with edge-tts,faster-whisper,num2words,imageio-ffmpeg,nvidia-cublas-cu12,nvidia-cudnn-cu12,'av<17' tools/lesson_audio.py it A1

Writes audio/<lang>/<level>/*.mp3 and manifest.json, and drafts/<lang>/audio-<level>.json (what each clip was made from, its
score and the clips to listen to). Resumable: a clip is made again only when its text, voice, pitch or rate changes.
"""
import asyncio
import ctypes
import difflib
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_RATE = {"A1": -10, "A2": -5, "B1": 0}
# Extra voices per language passed a 20-sentence Whisper test on 2026-12-26 (it, ru); Ava and Andrew failed it in Italian.
VOICES = {
    "de": {"female": ["de-DE-Tanja", "de-AT-Ingrid", "de-CH-Leni"], "male": ["de-DE-Christoph", "de-AT-Jonas", "de-CH-Jan"]},
    "es": {"female": ["es-ES-Elvira", "es-ES-Ximena"], "male": ["es-ES-Alvaro"]},
    "it": {"female": ["it-IT-Isabella", "en-US-EmmaMultilingual"], "male": ["it-IT-Diego", "en-AU-WilliamMultilingual", "en-US-BrianMultilingual"]},
    "ru": {"female": ["ru-RU-Svetlana", "en-US-EmmaMultilingual", "en-US-AvaMultilingual"],
           "male": ["ru-RU-Dmitry", "en-AU-WilliamMultilingual", "en-US-BrianMultilingual"]},
}
VOICES["en"] = {"female": [f"en-US-{n}" for n in ("Ava", "Emma", "Aria", "Jenny", "Michelle")],
                "male": [f"en-US-{n}" for n in ("Andrew", "Brian", "Guy", "Eric", "Roger")]}
MEXICAN = {"female": ["es-MX-Dalia"], "male": ["es-MX-Jorge"]}
# (pitch in Hz, rate offset in %) per age; only English has a child voice, so children use a raised female voice.
TUNING = {"adult": [(0, 0), (-15, -5), (15, 5)], "senior": [(-20, -8), (-10, -8)], "teen": [(15, 4), (25, 4)]}
CHILD = {"female": [(40, 0), (55, 0)], "male": [(25, 0), (30, 4)]}


def cast(course, lang):
    """One fixed voice per character; people who meet in a lesson never share a setting, and a voice only if unavoidable."""
    people = {c["name"]: c for c in course["characters"]}
    meets = {name: set() for name in people}
    for unit in course["units"]:
        for x in unit["lessons"]:
            for s in x["speakers"]:
                meets[s] |= set(x["speakers"]) - {s}
    chosen = {}
    for name in sorted(people, key=lambda n: (-len(meets[n]), n)):
        c = people[name]
        pool = MEXICAN if lang == "es" and re.search("mexic", c["look"], re.I) else VOICES[lang]
        child = c["age"] == "child"
        tunings = CHILD[c["gender"]] if child else TUNING[c["age"]]
        options = [(v, *t) for t in tunings for v in (pool["female"][:2] if child else pool[c["gender"]])]
        near = [chosen[n] for n in meets[name] if n in chosen]
        used = list(chosen.values())
        free = [o for o in options if o not in near]
        if not free:
            sys.exit(f"no free voice for {name}")
        chosen[name] = min(free, key=lambda o: (sum(o[0] == n[0] for n in near), used.count(o), options.index(o)))
    return chosen


def draft_path(unit):
    lang, low = unit["id"].split(".")[0], unit["level"].lower()
    folder = f"bundle-{low}/{low}" if lang == "en" else low  # English drafts are older and keep their own layout
    return ROOT / f"drafts/{lang}/{folder}/{unit['id']}.json"


def plain(text, lang):
    from num2words import num2words
    text = re.sub(r"\d+", lambda m: f" {num2words(int(m[0]), lang=lang)} ", unicodedata.normalize("NFC", text).casefold())
    return re.sub(r"\W+", "", text.replace("ё", "е"))  # no spaces: numbers are joined in some languages, split in others


def polish(data):
    """Trim silence and level the volume; returns the MP3 and its length. Same steps as tools/alphabet/build.py in the app."""
    from imageio_ffmpeg import get_ffmpeg_exe
    tool = get_ffmpeg_exe()
    trim = "silenceremove=start_periods=1:start_threshold=-55dB:start_silence=%s"

    def run(source, *args):
        return subprocess.run([tool, "-hide_banner", "-i", "pipe:0", *args], input=source, check=True, capture_output=True)

    speech = run(data, "-af", f"{trim % 0.12},areverse,{trim % 0.2},areverse,apad=pad_dur=0.05", "-ac", "1", "-ar", "24000",
                 "-f", "s16le", "pipe:1").stdout
    raw = ("-f", "s16le", "-ar", "24000", "-ac", "1")
    if len(speech) < 4800:
        raise ValueError("empty audio")
    levels = subprocess.run([tool, *raw, "-i", "pipe:0", "-af", "volumedetect", "-f", "null", "-"], input=speech, check=True,
                            capture_output=True).stderr.decode()
    mean, peak = (float(re.search(rf"{key}_volume: (\S+) dB", levels)[1]) for key in ("mean", "max"))
    mp3 = subprocess.run([tool, "-v", "error", *raw, "-i", "pipe:0", "-af", f"volume={min(-20 - mean, -1 - peak):.1f}dB",
                          "-b:a", "48k", "-map_metadata", "-1", "-f", "mp3", "pipe:1"], input=speech, check=True,
                         capture_output=True).stdout
    return mp3, len(speech) // 48


async def record(job, gate):
    import edge_tts

    async def speak():
        talk = edge_tts.Communicate(job["text"], job["voice"], rate=f"{job['rate']:+d}%", pitch=f"{job['pitch']:+d}Hz")
        return b"".join([c["data"] async for c in talk.stream() if c["type"] == "audio"])

    async with gate:
        for attempt in range(8):
            try:
                return await asyncio.to_thread(polish, await asyncio.wait_for(speak(), 20))
            except (edge_tts.exceptions.EdgeTTSException, OSError, ValueError, asyncio.TimeoutError):
                await asyncio.sleep(1 + 2 * attempt)  # the service drops or stalls connections now and then
    return None


def whisper():
    import nvidia
    for folder in ("cublas", "cudnn"):
        for lib in sorted(Path(list(nvidia.__path__)[0]).glob(f"{folder}/lib/*.so*")):
            try:
                ctypes.CDLL(str(lib), mode=ctypes.RTLD_GLOBAL)
            except OSError:
                pass
    from faster_whisper import WhisperModel
    return WhisperModel("large-v3", device="cuda", compute_type="int8_float16")


def problem(model, path, job, ms):
    """Why a clip is not good enough, with what was heard; an empty string when it is."""
    segments, _ = model.transcribe(str(path), language=job["lang"], beam_size=1, condition_on_previous_text=False)
    heard = "".join(s.text for s in segments).strip()
    want, got = plain(job["text"], job["lang"]), plain(heard, job["lang"])
    score = difflib.SequenceMatcher(None, want, got, autojunk=False).ratio()
    speed = len(want) / (ms / 1000)
    why = []
    if score < 0.92:
        why.append(f"similarity {score:.2f}")
    if not 3 <= speed <= 28:
        why.append(f"{speed:.0f} letters per second")
    if len(job["text"].split()) >= 5:  # shorter lines confuse the detector even with native voices
        detected = model.transcribe(str(path), beam_size=1)[1].language
        if detected != job["lang"]:
            why.append(f"sounds like {detected}")
    return ", ".join(why), heard, round(score, 3)


def main():
    lang, level = sys.argv[1], sys.argv[2].upper()
    course = json.loads((ROOT / f"drafts/{lang}/curriculum.json").read_text(encoding="utf-8"))
    voices = cast(course, lang)
    wanted = {int(n) for n in sys.argv[3:]}
    out = ROOT / f"audio/{lang}/{level.lower()}"
    out.mkdir(parents=True, exist_ok=True)
    state_path = ROOT / f"drafts/{lang}/audio-{level.lower()}.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    jobs, missing_units = {}, []
    for unit in course["units"]:
        path = draft_path(unit)
        if unit["level"] != level or wanted and unit["order"] not in wanted:
            continue
        if not path.exists():
            missing_units.append(unit["id"])
            continue
        for x in json.loads(path.read_text(encoding="utf-8"))["lessons"]:
            for t in x["turns"]:
                voice, pitch, offset = voices[t["speaker"]]
                jobs[f"{x['id']}.{t['id']}"] = {"lang": lang, "unit": unit["id"], "lesson": x["id"], "turn": t["id"], "speaker": t["speaker"],
                                                "text": t["french"], "voice": voice + "Neural", "pitch": pitch, "rate": BASE_RATE[level] + offset}

    def done(key):
        old = state.get(key)
        return old and old["made"] == jobs[key] and (out / old["file"]).exists() and (not old["problem"] or old["tries"] >= 3)

    model = None
    for _ in range(3):
        todo = [k for k in jobs if not done(k)]
        if not todo:
            break
        model = model or whisper()
        print(f"{lang} {level}: {len(todo)} clips to make", flush=True)
        for start in range(0, len(todo), 40):
            part = todo[start:start + 40]

            async def batch():
                gate = asyncio.Semaphore(4)
                return await asyncio.gather(*(record(jobs[k], gate) for k in part))

            for key, clip in zip(part, asyncio.run(batch())):
                if clip is None:
                    print("no audio:", key, flush=True)
                    continue
                job, (mp3, ms) = jobs[key], clip
                sha = hashlib.sha256(mp3).hexdigest()
                name = f"{key}.{sha[:16]}.mp3"
                (out / name).write_bytes(mp3)
                why, heard, score = problem(model, out / name, job, ms)
                old = state.get(key)
                same = old and old["made"] == job and (out / old["file"]).exists()
                tries = old["tries"] + 1 if same else 1
                new = {"made": job, "file": name, "bytes": len(mp3), "sha256": sha, "durationMs": ms, "score": score,
                       "problem": why, "heard": heard if why else "", "tries": tries}
                if same and why and old["score"] > score:  # keep the better take
                    new = old | {"tries": tries}
                state[key] = new
            state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    lacking = [k for k in jobs if not (k in state and state[k]["made"] == jobs[k] and (out / state[k]["file"]).exists())]
    review = {k: state[k] for k in jobs if k not in lacking and state[k]["problem"]}
    print(f"{lang} {level}: {len(jobs) - len(lacking)} clips, {len(lacking)} missing, {len(review)} to listen to")
    for k, v in review.items():
        print(" ", k, v["problem"], "|", v["made"]["text"], "|", v["heard"])
    if not wanted and not missing_units and not lacking:
        clips = [{"lesson": j["lesson"], "turn": j["turn"], "speaker": j["speaker"], "voice": j["voice"], "file": state[k]["file"],
                  "bytes": state[k]["bytes"], "sha256": state[k]["sha256"], "durationMs": state[k]["durationMs"], "unit": j["unit"]}
                 for k, j in jobs.items()]
        (out / "manifest.json").write_text(json.dumps({"level": level, "clips": clips}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        state_path.write_text(json.dumps({k: state[k] for k in jobs}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("manifest written")
    elif missing_units:
        print("units without a draft:", missing_units)
    return bool(lacking)


if __name__ == "__main__":
    sys.exit(main())
