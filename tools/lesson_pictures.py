#!/usr/bin/env python3
"""Make the two pictures of each lesson with Codex. Usage: lesson_pictures.py LANG LEVEL [UNIT_NUMBER ...]

  uv run --with pillow tools/lesson_pictures.py it A1

One Codex run per lesson, so the second picture shows the same people as the first. Resumable: finished lessons are skipped;
delete a WebP to make that lesson again. Writes images/<lang>/<level>/*.webp and contact sheets in .logs/sheets/.
"""
import json
import shutil
import sys
from pathlib import Path

from author_lessons import ROOT, codex
from lesson_audio import draft_path

SIZE = (768, 512)


def good(path):
    from PIL import Image
    try:
        with Image.open(path) as image:
            image.load()
            return image.format == "WEBP" and image.size == SIZE and path.stat().st_size > 15_000
    except OSError:
        return False


def convert(source, target):
    from PIL import Image, ImageOps
    with Image.open(source) as image:
        if image.width < SIZE[0] or image.height < SIZE[1] or not 1.4 < image.width / image.height < 1.6:
            raise ValueError(f"unexpected size {image.size}")
        target.parent.mkdir(parents=True, exist_ok=True)
        ImageOps.fit(image.convert("RGB"), SIZE, Image.LANCZOS).save(target, "WEBP", quality=82, method=6)


def prompt(x, plan, cast, folder):
    people = "\n".join(f"- {n}: {cast[n]['age']} {cast[n]['gender']}. {cast[n]['look']}" for n in plan["speakers"])
    turn = next(i for i, t in enumerate(x["turns"]) if "image" in t)

    def lines(part):
        return "\n".join(f"  {t['speaker']}: {t['french']}" for t in part)

    return f"""Use your built-in image_gen tool to make two pictures for one language lesson and save them in the current directory as {folder}/1.png and {folder}/2.png. Do not draw with code, do not change any other file, do not use git.

Style of both: 3D cartoon, soft rounded characters, warm light, landscape 3:2, detailed real place. No readable text, letters, numbers or logos anywhere: signs, screens, papers and clocks stay blank or turned away. No real people. Natural hands with five fingers.

Scene: {plan['situation']}
People, and nobody else in the foreground. Keep age, gender, hair and clothes exactly:
{people}

Picture 1, the opening of the scene:
{lines(x['turns'][:2])}
Picture 2, the turning point, the same people in the same clothes, seen from another angle:
{lines(x['turns'][max(0, turn - 1):turn + 1])}

Make picture 1 first. Then make picture 2 with picture 1 as the reference image, so the people match. Look at both; if someone has the wrong age, gender or clothes, extra fingers, or there is readable text, make that picture once more."""


def sheet(files, target):
    from PIL import Image, ImageDraw
    page = Image.new("RGB", (5 * 384, 4 * 280), "white")
    for i, path in enumerate(files):
        x, y = i % 5 * 384, i // 5 * 280
        with Image.open(path) as image:
            page.paste(image.convert("RGB").resize((384, 256)), (x, y))
        ImageDraw.Draw(page).text((x + 6, y + 260), path.stem, fill="black", font_size=15)
    target.parent.mkdir(parents=True, exist_ok=True)
    page.save(target)


def main():
    lang, level = sys.argv[1], sys.argv[2].upper()
    wanted = {int(n) for n in sys.argv[3:]}
    course = json.loads((ROOT / f"drafts/{lang}/curriculum.json").read_text(encoding="utf-8"))
    cast = {c["name"]: c for c in course["characters"]}
    images, failed, files = ROOT / f"images/{lang}/{level.lower()}", [], []
    for unit in course["units"]:
        path = draft_path(unit)
        if unit["level"] != level or wanted and unit["order"] not in wanted or not path.exists():
            continue
        for x, plan in zip(json.loads(path.read_text(encoding="utf-8"))["lessons"], unit["lessons"]):
            targets = [images / f"{x['id']}.webp", images / f"{x['id']}-2.webp"]
            # The starter covers have another style: a cover counts only together with its second picture.
            if not all(good(t) for t in targets):
                folder = ROOT / ".logs/pictures" / x["id"]
                shutil.rmtree(folder, ignore_errors=True)
                folder.mkdir(parents=True)
                code = codex(prompt(x, plan, cast, folder.relative_to(ROOT)), ROOT / f".logs/{x['id']}.pictures.log", "gpt-6-luna")
                try:
                    for n, target in enumerate(targets, 1):
                        convert(folder / f"{n}.png", target)
                    print(x["id"], "OK", flush=True)
                except (OSError, ValueError) as error:
                    print(x["id"], "FAILED exit", code, error, flush=True)
                    failed.append(x["id"])
                    continue
            files += targets
    for n in range(0, len(files), 20):
        sheet(files[n:n + 20], ROOT / f".logs/sheets/{lang}-{level.lower()}-{n // 20 + 1}.png")
    print(f"{lang} {level}: {len(files)} pictures, failed: {failed or 'none'}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
