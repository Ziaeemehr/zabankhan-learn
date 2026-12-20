#!/usr/bin/env python3
"""Render French grammar posters with Chrome and cwebp."""

import argparse
import html
import json
from pathlib import Path
import re
from string import Template
import struct
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "images/fr/infographics"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ORIGINALS = set("""
articles cause-consequence comparatif-superlatif depuis-pendant-il-y-a
interrogation negation passe-compose-vs-imparfait phrases-avec-si
pronoms-cod-coi qui-ou-que y-ou-en
""".split())

TEMPLATE = """<!doctype html>
<html lang="fr">
<meta charset="utf-8">
<style>
* { box-sizing: border-box }
body {
  margin: 0; width: 1080px; height: 1920px; padding: 72px 60px 86px;
  background: linear-gradient(155deg, #ddf0fb, #f3f9fc 55%, #e8f4fd);
  color: #14274b; font: 700 32px/1.2 Arial, system-ui, sans-serif;
  display: flex; flex-direction: column;
}
[lang=fa] { font-family: Vazirmatn, Arial, system-ui, sans-serif; text-align: right }
bdi { font-family: Arial, system-ui, sans-serif }
.top { display: flex; justify-content: space-between; align-items: center; height: 56px; margin: 0 3px 18px }
.level { border-radius: 22px; background: #d8e8fa; color: #203d83; padding: 12px 25px; font-size: 28px }
.brand { display: flex; align-items: center; gap: 12px; font-size: 28px }
.brand img { width: 54px; height: 54px }
h1, h2, p { margin: 0 }
h1 {
  margin: 0 3px; border-left: 10px solid #ffcc50; border-radius: 26px; padding: 17px 26px;
  background: #17346a; color: white; font-size: 64px; line-height: 1.18; letter-spacing: -1px;
}
.subtitle { color: #213e83; font-size: 34px; font-weight: 850; margin: 16px 14px 30px }
main { flex: 1; min-height: 0; display: grid; grid-auto-rows: minmax(0, 1fr); gap: 22px }
article {
  --ink: #15583b; --paper: #e7f5ea; --line: #addfbe; --chip: #c1eace;
  display: flex; flex-direction: column; justify-content: space-between;
  background: var(--paper); border: 2px solid var(--line); border-radius: 36px;
  padding: 20px 30px 24px;
}
article:nth-child(2) { --ink: #703e00; --paper: #fcf2d9; --line: #f2d184; --chip: #ffe3a1 }
article:nth-child(3) { --ink: #8d2053; --paper: #faeaf2; --line: #f3bfd4; --chip: #f8c9dd }
article:nth-child(4) { --ink: #304782; --paper: #e9effb; --line: #c1cdef; --chip: #d6e0fa }
.card-top { display: flex; align-items: center; gap: 20px; color: var(--ink) }
.tag {
  display: grid; place-items: center; min-width: 104px; min-height: 84px;
  padding: 0 12px; border-radius: 28px; background: var(--chip); font-size: 32px;
}
h2 { font-size: 40px; line-height: 1.1 }
.subline { margin-top: 5px; font-size: 29px }
.emoji {
  margin-left: auto; display: grid; place-items: center; flex: 0 0 94px; height: 94px;
  border: 6px solid var(--chip); border-radius: 50%; background: #ffffffc9;
  font: 44px/1 "Apple Color Emoji", system-ui, sans-serif;
}
.explanation { font-size: 30px; font-weight: 550; line-height: 1.4; margin: 8px 0 }
.example {
  background: #fff; border-left: 7px solid var(--line); border-radius: 24px;
  padding: 15px 20px; font-size: 32px; line-height: 1.25;
}
.example p + p { font-size: 28px; font-weight: 500; margin-top: 7px }
strong {
  font-weight: 850; background: var(--paper); border-radius: 4px;
  text-decoration: underline var(--ink) 2px; text-underline-offset: 4px;
}
footer {
  flex: 0 0 202px; margin-top: 22px; padding: 20px 34px;
  display: flex; flex-direction: column; justify-content: center;
  background: #17346a; border-top: 8px solid #ffcc50; border-radius: 36px; color: #ffda64;
  font-size: 36px;
}
footer p + p { color: white; font-size: 28px; font-weight: 550; margin-top: 9px }
</style>
<body>
<header>
  <div class="top">
    <span class="level">$level</span>
    <div class="brand"><span lang="fa" dir="rtl">زبان‌خوان</span> · Zabankhan
      <img src="$logo" alt=""></div>
  </div>
  <h1>$title_fr</h1>
  <p class="subtitle" lang="fa" dir="rtl">$title_fa</p>
</header>
<main>$cards</main>
<footer><p>$tip_fr</p><p lang="fa" dir="rtl">$tip_fa</p></footer>
</body>
"""

CARD = """
<article>
  <div class="card-top">
    <span class="tag">{tag}</span>
    <div><h2>{head}</h2><p class="subline">{sub}</p></div>
    <span class="emoji" aria-hidden="true">{emoji}</span>
  </div>
  <p class="explanation" lang="fa" dir="rtl">{fa}</p>
  <div class="example">
    <p dir="ltr">{example_fr}</p>
    <p lang="fa" dir="rtl">{example_fa}</p>
  </div>
</article>
"""


def persian(value):
    # Backticks mark an entire French phrase, including its punctuation if needed.
    return re.sub(r"`([^`]+)`", r'<bdi lang="fr" dir="ltr">\1</bdi>', html.escape(value))


def example(value):
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(value))


def validate(posters):
    def require_fields(data, fields, label):
        for field in fields.split():
            value = data.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{label}.{field} is missing or empty")

    seen = set()
    for poster in posters:
        require_fields(poster, "id level titleFr titleFa", "poster")
        poster_id = poster["id"]
        if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", poster_id)
                or poster_id in seen or poster_id in ORIGINALS):
            raise ValueError(f"Invalid, duplicate or protected poster ID: {poster_id}")
        seen.add(poster_id)
        if poster["level"] not in {"A1", "A2"} or len(poster["cards"]) not in {3, 4}:
            raise ValueError(f"Invalid level or card count: {poster_id}")
        for index, card in enumerate(poster["cards"], 1):
            label = f"{poster_id}.cards[{index}]"
            require_fields(card, "tag headFr subFr emoji fa exFr exFa", label)
            highlighted = re.findall(r"\*\*([^*]+)\*\*", card["exFr"])
            if not highlighted or any(not part.strip() for part in highlighted):
                raise ValueError(f"{label}.exFr needs highlight text inside **")
        require_fields(poster["footer"], "fr fa", f"{poster_id}.footer")


def build_html(poster):
    cards = [
        CARD.format(
            tag=html.escape(card["tag"]), head=html.escape(card["headFr"]),
            sub=html.escape(card["subFr"]), emoji=html.escape(card["emoji"]),
            fa=persian(card["fa"]), example_fr=example(card["exFr"]),
            example_fa=persian(card["exFa"]),
        )
        for card in poster["cards"]
    ]
    return Template(TEMPLATE).substitute(
        level=html.escape(poster["level"]), logo=(ROOT / "tools/logo.png").as_uri(),
        title_fr=html.escape(poster["titleFr"]), title_fa=persian(poster["titleFa"]),
        cards="".join(cards), tip_fr=html.escape(poster["footer"]["fr"]),
        tip_fa=persian(poster["footer"]["fa"]),
    )


def render(poster, scratch, destination):
    page = scratch / f'{poster["id"]}.html'
    png = page.with_suffix(".png")
    page.write_text(build_html(poster), encoding="utf-8")
    subprocess.run([
        CHROME, "--headless", f"--screenshot={png}", "--window-size=1080,1920",
        "--hide-scrollbars", "--force-device-scale-factor=1",
        f"--user-data-dir={scratch / 'chrome'}", page.as_uri(),
    ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    with png.open("rb") as file:
        header = file.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", header[16:24]) != (1080, 1920):
        raise ValueError(f"Unexpected screenshot dimensions: {png.name}")
    subprocess.run(["cwebp", "-quiet", "-q", "85", str(png), "-o", str(destination)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="poster IDs (default: all)")
    parser.add_argument("--check", action="store_true", help="validate data without rendering")
    args = parser.parse_args()
    try:
        posters = json.loads((HERE / "data.json").read_text(encoding="utf-8"))
        validate(posters)
        by_id = {poster["id"]: poster for poster in posters}
        selected = [by_id[poster_id] for poster_id in dict.fromkeys(args.ids)] if args.ids else posters
        if args.check:
            print(f"Validated {len(posters)} posters.")
            return

        OUTPUT.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as work, TemporaryDirectory(dir=OUTPUT) as staging:
            for poster in selected:
                target = OUTPUT / f'{poster["id"]}.webp'
                if target.exists():
                    print(f"Skipped existing {target.relative_to(ROOT)}")
                    continue
                encoded = Path(staging) / target.name
                render(poster, Path(work), encoded)
                try:
                    target.hardlink_to(encoded)
                except FileExistsError:
                    print(f"Skipped existing {target.relative_to(ROOT)}")
                else:
                    print(target.relative_to(ROOT))
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"{error}\n{(error.stderr or b'').decode(errors='replace')}")
    except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
