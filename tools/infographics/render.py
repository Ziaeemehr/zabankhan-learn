#!/usr/bin/env python3
"""Render French, English, German, Spanish, Italian and Russian grammar posters (style A, 1080x1920) with Chrome and cwebp.

Markup in every text field: {a|text} colors text with role a; `text` marks learning-language text
inside Persian (wrapped in <bdi>). Roles (same meaning on every poster):
  a teal   = base form / background / usual / form A
  b orange = event / form B / exception / result
  c violet = third form / future / subjunctive / extra element
  d rose   = negation / warning / hypothesis
  n navy   = neutral structure word
"""

import argparse
import html
import json
import re
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

VIOLATIONS = {}
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
W, H = 1080, 1920
ROLES = "abcdn"
LEVELS = {"A1", "A2", "B1", "B2"}
DIAGRAMS = {"timeline", "tree", "split", "grid", "strip", "scale"}

CSS = """
* { box-sizing: border-box }
:root {
  --a:#0c8f7d; --a-t:#d3eee8; --b:#ee5f12; --b-t:#fde1cf; --c:#6a4bd0; --c-t:#e4dcf8;
  --d:#d02c68; --d-t:#fadbe7; --n:#14274b; --n-t:#e3e8f2;
}
body { margin:0; width:1080px; height:1920px; padding:52px 44px 56px; background:#fdfcf8;
  color:#14274b; font:700 32px/1.2 Arial, "Helvetica Neue", system-ui, sans-serif;
  display:flex; flex-direction:column; justify-content:space-between; gap:24px }
[lang=fa] { font-family:Vazirmatn, Arial, system-ui, sans-serif; font-weight:600 }
bdi { font-family:Arial, system-ui, sans-serif; font-weight:700 }
p, h1 { margin:0 }
.a{color:var(--a)} .b{color:var(--b)} .c{color:var(--c)} .d{color:var(--d)} .n{color:var(--n)}
.top { display:flex; justify-content:space-between; align-items:center; height:52px }
.brand { display:flex; align-items:center; gap:12px; font-size:28px; direction:ltr }
.brand img { width:48px; height:48px; border-radius:12px }
.level { border:3px solid #14274b; border-radius:26px; padding:3px 18px; font-size:28px; font-weight:800 }
.head { padding:0 6px }
h1 { font-size:74px; line-height:1.08; letter-spacing:-1.5px; white-space:nowrap; direction:ltr; color:#14274b }
.sub { font-size:32px; color:#5a6783; margin-top:4px; text-align:left }
.card { border-radius:34px; padding:24px 30px; display:flex; flex-direction:column; justify-content:center }
.dia { background:#e8f0fb; flex:0 0 auto; padding:48px 28px 40px }
.hd { display:flex; flex-direction:column; gap:16px }
.dia .stage { flex:0 0 auto; padding:0; display:flex; flex-direction:column; justify-content:center; min-height:0 }
.formula { text-align:center; font-size:52px; font-weight:800; padding-top:14px; border-top:3px solid #c9d7ee;
  margin-top:20px; white-space:nowrap; direction:ltr }
.ex { background:#fff3dc; flex:0 0 auto; gap:22px; padding:30px }
.exi { background:#fff; border-radius:26px; padding:42px 30px; border-left:8px solid #f3d9a6 }
.exi p:first-child { font-size:44px; line-height:1.25; direction:ltr }
.exi p+p { font-size:34px; color:#4a5670; margin-top:4px; text-align:right }
.ex b, .formula b { font-weight:850 }
.ex .hl, .hl { font-weight:850 }
.bot { background:#ece7fa; flex:0 0 auto; min-height:230px; padding:22px 32px }
.cols { display:flex; gap:28px; flex-wrap:wrap }
.cols > div { flex:1 }
.cols h3 { margin:0 0 6px; font-size:36px; text-align:start }
.cols .fa { font-size:30px }
.cols p { font-size:34px; font-weight:600; line-height:1.25; text-align:left }
.cols p.fa { text-align:right }
.note p:first-child { font-size:38px; direction:ltr }
.note p+p { font-size:30px; color:#4a5670; margin-top:6px; text-align:right }
/* timeline */
.tl { display:flex; align-items:flex-start; direction:ltr; position:relative }
.trk { position:absolute; left:0; right:0; top:130px; height:120px; border-radius:60px; background:var(--tk) }
.tl .cell { display:flex; flex-direction:column; align-items:center; text-align:center; min-width:0 }
.tl .g { height:250px; width:100%; display:flex; flex-direction:column; justify-content:flex-end; position:relative }
.tl .lab { font-size:40px; font-weight:800; line-height:1.1; position:absolute; bottom:196px; left:50%; transform:translateX(-50%); white-space:nowrap }
.tl .bar { height:120px; display:flex; align-items:center; justify-content:center; font-size:44px; font-weight:800 }
.tl .bar.f { border-radius:42px 0 0 42px } .tl .bar.l { border-radius:0 42px 42px 0 } .tl .bar.f.l { border-radius:42px }
.tl .pt { height:120px; position:relative; display:flex; align-items:center; justify-content:center }
.tl.track .cell { z-index:1 }
.tl.track .bar { background:transparent !important; border-radius:0 }
.tl.track .pt::before { display:none }
.tl .pt::before { content:""; position:absolute; left:0; right:0; top:57px; height:6px; background:#b9c6dc }
.tl .pt i { position:relative; width:30px; height:30px; border-radius:50%; z-index:1 }
.tl .flag { align-self:center; margin-bottom:-2px; width:46px; height:62px; position:relative }
.tl .flag::before { content:""; position:absolute; left:6px; top:0; width:5px; height:62px; background:currentColor }
.tl .flag::after { content:""; position:absolute; left:11px; top:0; width:30px; height:22px; background:currentColor; clip-path:polygon(0 0,100% 0,70% 50%,100% 100%,0 100%) }
.tl .now { height:110px; border-left:5px dashed #14274b; align-self:flex-end }
.tl .cap { font-size:34px; line-height:1.25; margin-top:12px; min-height:76px; padding:0 4px; white-space:nowrap }
.tl .cap-l { border-top:4px solid; width:60%; margin-top:10px; padding-top:8px }
/* tree */
.tree { display:flex; flex-direction:column; align-items:center }
.root { max-width:100%; background:#14274b; color:#fff; border-radius:30px; padding:22px 42px; font-size:60px; font-weight:800; text-align:center }
.stem { width:4px; height:34px; background:#9fb0d0 }
.kids { display:flex; gap:16px; width:100%; direction:ltr }
.kid { flex:1; display:flex; flex-direction:column; align-items:center; position:relative; padding-top:34px; min-width:0 }
.kid::before { content:""; position:absolute; top:0; left:50%; width:4px; height:34px; background:#9fb0d0; margin-left:-2px }
.kid::after { content:""; position:absolute; top:0; left:-8px; right:-8px; height:4px; background:#9fb0d0 }
.kid:first-child::after { left:50% } .kid:last-child::after { right:50% } .kid:only-child::after { display:none }
.leaf { width:100%; flex:0 0 auto; border-radius:26px; padding:64px 14px 66px; text-align:center; display:flex; flex-direction:column; gap:8px; justify-content:center }
.leaf .cond { font-size:34px; line-height:1.25; color:#14274b }
.leaf .ans { font-size:64px; font-weight:850; line-height:1 }
/* split */
.split { display:flex; gap:16px; align-items:stretch; direction:ltr }
.panel { flex:1; border-radius:28px; padding:84px 18px; text-align:center; display:flex; flex-direction:column; justify-content:center; gap:10px; min-width:0 }
.panel .big { font-size:64px; font-weight:850; line-height:1.05 }
.panel .s { font-size:40px; line-height:1.3; color:#14274b }
.panel .s.fa { font-size:34px }
.mid { align-self:center; width:62px; height:62px; flex:0 0 62px; border-radius:50%; background:#14274b; color:#fff; display:grid; place-items:center; font-size:34px; margin:0 -6px; z-index:1 }
/* grid */
.gwrap { display:flex; flex-direction:column; gap:14px; align-items:center }
.gverb { background:#14274b; color:#fff; border-radius:24px; padding:6px 30px; font-size:40px }
.grid { display:grid; gap:14px; width:100%; direction:ltr }
.gc { background:#fff; border-radius:24px; padding:38px 10px; text-align:center }
.gc small { display:block; font-size:32px; color:#5a6783; font-weight:600 }
.gc > span { display:block; font-size:56px; font-weight:850; white-space:nowrap }
/* strip */
.rows { display:flex; flex-direction:column; gap:22px }
.rows.tight .sb > b { padding:34px 8px }
.rl { font-size:34px; color:#5a6783; margin-bottom:10px }
.strip { display:flex; gap:10px; direction:ltr; align-items:flex-start }
.sb { flex:auto; text-align:center; min-width:0 }
.sb > b { display:block; border-radius:20px; padding:66px 8px; font-size:64px; font-weight:850; white-space:nowrap }
.sb small { display:block; font-size:34px; font-weight:600; margin-top:6px; line-height:1.2; color:#4a5670 }
/* scale */
.scale { display:flex; align-items:flex-end; gap:14px; direction:ltr }
.st { flex:1; text-align:center; min-width:0 }
.st b { display:flex; align-items:center; justify-content:center; border-radius:22px 22px 0 0; font-size:56px; font-weight:850; padding:0 6px }
.st small { display:block; font-size:34px; font-weight:600; margin-top:8px; color:#4a5670 }
.axis { height:8px; background:#14274b; border-radius:4px; margin-top:10px; position:relative }
.axis::after { content:""; position:absolute; right:-4px; top:-12px; border:16px solid transparent; border-left:26px solid #14274b; border-right:0 }
.axl { display:flex; justify-content:space-between; font-size:34px; color:#5a6783; margin-top:10px; direction:ltr }
"""

JS = """
const AR = /[\u0600-\u06FF]/;
const fitText = (el, avail) => {
  let s = parseFloat(getComputedStyle(el).fontSize);
  while (s > 30 && el.scrollWidth > avail()) { s -= 1; el.style.fontSize = s + 'px'; }
};
for (const el of document.querySelectorAll('[data-fit]')) {
  const inner = document.createElement('span');
  inner.style.cssText = 'display:inline-block;white-space:nowrap';
  while (el.firstChild) inner.appendChild(el.firstChild);
  el.appendChild(inner);
  const cs = getComputedStyle(el);
  const avail = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  let s = parseFloat(cs.fontSize);
  while (s > 30 && inner.offsetWidth > avail) { s -= 1; el.style.fontSize = s + 'px'; }
}
// Learning-language block text must not overflow its box (wrap at spaces only; shrink long words).
for (const el of document.querySelectorAll('body *')) {
  if (el.clientWidth > 0 && !AR.test(el.textContent) && el.scrollWidth > el.clientWidth + 1) fitText(el, () => el.clientWidth + 1);
}
const viol = [];
const cards = [...document.querySelectorAll('.card')];
for (const el of document.querySelectorAll('body *')) {
  const own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('');
  if (!own.trim()) continue;
  const fs = parseFloat(getComputedStyle(el).fontSize), r = el.getBoundingClientRect();
  const tag = (el.className || el.tagName) + ': ' + own.trim().slice(0, 24);
  if (AR.test(own) && fs > 36) viol.push('persian-size ' + fs + ' ' + tag);
  if (el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1) viol.push('overflow-x ' + tag);
  const card = el.closest('.card');
  if (card) { const c = card.getBoundingClientRect(); if (r.right > c.right + 1 || r.left < c.left - 1 || r.bottom > c.bottom + 1 || r.top < c.top - 1) viol.push('outside-card ' + tag); }
  else if (r.right > 1081 || r.bottom > 1921) viol.push('outside-page ' + tag);
}
if (document.body.scrollHeight > 1920) viol.push('page-overflow ' + document.body.scrollHeight);
const out = document.createElement('pre');
out.id = 'viol'; out.textContent = JSON.stringify(viol);
out.style.display = 'none';
document.body.appendChild(out);
"""


def esc(value):
    return html.escape(str(value), quote=False)


def mk(value):
    """Escape, then apply {r|text} role spans and backticked bdi runs."""
    text = esc(value)
    text = re.sub(r"\{([a-dn])\|([^{}]+)\}", r'<span class="\1 hl">\2</span>', text)
    return re.sub(r"`([^`]+)`", r'<bdi lang="fr" dir="ltr">\1</bdi>', text)


def fa(value, cls=""):
    return f'<p lang="fa" dir="rtl" class="{cls}">{mk(value)}</p>'


def role(item):
    r = item.get("r", "n")
    return r if r in ROLES else "n"


def tint(r):
    return f"background:var(--{r}-t)"


def timeline(d):
    items, total = d["items"], sum(i.get("w", 1) for i in d["items"])
    cells = []
    for n, it in enumerate(items):
        r, kind = role(it), it.get("k", "span")
        w = f'flex:{it.get("w", 1)} 1 0'
        cap = f'<div class="cap {r}" lang="fa" dir="rtl">{mk(it["fa"])}</div>' if it.get("fa") else '<div class="cap"></div>'
        if kind == "now":
            body = '<div class="g"><div class="now" style="align-self:center"></div></div>'
            cells.append(f'<div class="cell" style="flex:0 0 {it.get("w", 70)}px">{body}{cap}</div>')
            continue
        if kind == "point":
            body = (f'<div class="g"><div class="lab {r}">{mk(it["label"])}</div><div class="flag {r}"></div>'
                    f'<div class="pt"><i style="background:var(--{r})"></i></div></div>')
        else:
            first = n == 0 or items[n - 1].get("k") == "now"
            last = n == len(items) - 1 or items[n + 1].get("k") == "now"
            edge = ("f " if first else "") + ("l" if last else "")
            body = f'<div class="g"><div class="bar {edge} {r}" style="{tint(r)}">{mk(it["label"])}</div></div>'
        cells.append(f'<div class="cell" style="{w}">{body}{cap}</div>')
    tk = f' track" style="--tk:var(--{d["track"]}-t)' if d.get("track") else ""
    trk = '<div class="trk"></div>' if d.get("track") else ""
    return f'<div class="tl{tk}">{trk}{"".join(cells)}</div>'


def tree(d):
    kids = "".join(
        f'<div class="kid"><div class="leaf" style="{tint(role(k))}"><div class="cond" lang="{k.get("lang", "fa")}" dir="{"ltr" if k.get("lang", "fa") != "fa" else "rtl"}">{mk(k["cond"])}</div>'
        f'<div class="ans {role(k)}" data-fit>{mk(k["ans"])}</div></div></div>'
        for k in d["branches"]
    )
    return f'<div class="tree"><div class="root">{mk(d["q"])}</div><div class="stem"></div><div class="kids">{kids}</div></div>'


def split(d):
    out = []
    for n, p in enumerate(d["panels"]):
        r = role(p)
        sub = f'<div class="s fa" lang="fa" dir="rtl">{mk(p["fa"])}</div>' if p.get("fa") else ""
        ex = f'<div class="s" dir="ltr">{mk(p["ex"])}</div>' if p.get("ex") else ""
        out.append(f'<div class="panel" style="{tint(r)}"><div class="big {r}" data-fit>{mk(p["head"])}</div>{ex}{sub}</div>')
        if n < len(d["panels"]) - 1 and len(d["panels"]) == 2 and d.get("mid", "≠") in ("≠", "=", "↔"):
            out.append(f'<div class="mid">{mk(d.get("mid", "≠"))}</div>')
    return f'<div class="split">{"".join(out)}</div>'


def grid(d):
    cols = d.get("cols", 3)
    cells = "".join(
        f'<div class="gc"><small>{mk(c["p"])}</small><span class="{"n" if "{" in c["f"] else role(c)}" data-fit>{mk(c["f"])}</span></div>'
        for c in d["cells"]
    )
    verb = f'<div class="gverb">{mk(d["verb"])}</div>' if d.get("verb") else ""
    return f'<div class="gwrap">{verb}<div class="grid" style="grid-template-columns:repeat({cols},minmax(0,1fr))">{cells}</div></div>'


def strip(d):
    rows = d.get("rows") or [{"parts": d["parts"]}]
    out = []
    for row in rows:
        parts = "".join(
            f'<div class="sb" style="flex:{p.get("w", 1)} 1 0" data-box><b class="{role(p)}" style="{tint(role(p))}" data-fit>{mk(p["t"]).replace("|", "<br>")}</b>'
            + (f'<small lang="fa" dir="rtl">{mk(p["fa"])}</small>' if p.get("fa") else "") + "</div>"
            for p in row["parts"]
        )
        lab = f'<div class="rl" lang="fa" dir="rtl">{mk(row["label"])}</div>' if row.get("label") else ""
        out.append(f'<div>{lab}<div class="strip">{parts}</div></div>')
    return f'<div class="rows{" tight" if len(rows) > 1 else ""}">{"".join(out)}</div>'


def scale(d):
    steps = d["steps"]
    cols = "".join(
        f'<div class="st"><b class="{role(s)}" style="{tint(role(s))};height:{150 + 280 * n // max(1, len(steps) - 1)}px" data-fit>{mk(s["t"])}</b>'
        + (f'<small lang="fa" dir="rtl">{mk(s["fa"])}</small>' if s.get("fa") else "") + "</div>"
        for n, s in enumerate(steps)
    )
    ends = d.get("ends")
    axl = f'<div class="axl"><span lang="fa" dir="rtl">{mk(ends[0])}</span><span lang="fa" dir="rtl">{mk(ends[1])}</span></div>' if ends else ""
    return f'<div class="scale">{cols}</div><div class="axis"></div>{axl}'


COMPONENTS = {"timeline": timeline, "tree": tree, "split": split, "grid": grid, "strip": strip, "scale": scale}


def trig(text):
    return ' lang="fa" dir="rtl" class="fa"' if re.search(r"[\u0600-\u06FF]", text) else ' dir="ltr"'


def bottom(b, lang):
    if b["type"] == "triggers":
        cols = "".join(
            f'<div><h3 dir="auto" class="{role(c)}">{mk(c["label"])}</h3><p{trig(c["items"])}>{mk(c["items"])}</p></div>' for c in b["cols"]
        )
        return f'<div class="card bot"><div class="cols">{cols}</div></div>'
    return f'<div class="card bot note"><p>{mk(b[lang])}</p>{fa(b["fa"])}</div>'


def build_html(poster, lang):
    d = poster["diagram"]
    examples = "".join(
        f'<div class="exi"><p>{mk(e[lang])}</p>{fa(e["fa"])}</div>' for e in poster["examples"]
    )
    page = f"""<!doctype html><html lang="{lang}"><meta charset="utf-8"><style>{CSS}</style><body>
<div class="hd"><div class="top"><div class="brand"><img src="{(ROOT / "tools/logo.png").as_uri()}" alt="">Zabankhan · <span lang="fa" dir="rtl">زبان‌خوان</span></div>
<span class="level">{esc(poster["level"])}</span></div>
<div class="head"><h1 data-fit>{mk(poster[f"title{lang.title()}"])}</h1>{fa(poster["titleFa"], "sub")}</div></div>
<div class="card dia"><div class="stage">{COMPONENTS[d["type"]](d)}</div><div class="formula" data-fit>{mk(poster["formula"])}</div></div>
<div class="card ex">{examples}</div>
{bottom(poster["bottom"], lang)}
<script>{JS}</script></body></html>"""
    return page.replace('<bdi lang="fr"', f'<bdi lang="{lang}"')


def validate(posters, lang):
    seen = set()
    for p in posters:
        pid = p.get("id", "?")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", pid) or pid in seen:
            raise ValueError(f"bad or duplicate id: {pid}")
        seen.add(pid)
        for f in ("level", f"title{lang.title()}", "titleFa", "formula"):
            if not str(p.get(f, "")).strip():
                raise ValueError(f"{pid}.{f} missing")
        if p["level"] not in LEVELS or p.get("diagram", {}).get("type") not in DIAGRAMS:
            raise ValueError(f"{pid}: bad level or diagram type")
        if len(p.get("examples", [])) != 2 or any(not e.get(lang) or not e.get("fa") for e in p["examples"]):
            raise ValueError(f"{pid}: need exactly 2 examples with {lang} and fa")
        if not any("{" in e[lang] for e in p["examples"]):
            raise ValueError(f"{pid}: examples need {{role|form}} highlights")
        if p.get("bottom", {}).get("type") not in {"triggers", "note"}:
            raise ValueError(f"{pid}: bad bottom")


def render(poster, scratch, destination, lang):
    page = scratch / f'{poster["id"]}.html'
    png = page.with_suffix(".png")
    page.write_text(build_html(poster, lang), encoding="utf-8")
    dom = subprocess.run([
        CHROME, "--headless", "--dump-dom", f"--window-size={W},{H}", "--virtual-time-budget=2000",
        f"--user-data-dir={scratch / 'chrome'}", page.as_uri(),
    ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60).stdout.decode()
    found = re.search(r'<pre id="viol"[^>]*>(.*?)</pre>', dom, re.S)
    problems = json.loads(html.unescape(found.group(1))) if found else ["check did not run"]
    VIOLATIONS[poster["id"]] = problems
    subprocess.run([
        CHROME, "--headless", f"--screenshot={png}", f"--window-size={W},{H}",
        "--hide-scrollbars", "--force-device-scale-factor=1", "--virtual-time-budget=2000",
        f"--user-data-dir={scratch / 'chrome'}", page.as_uri(),
    ], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    header = png.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", header[16:24]) != (W, H):
        raise ValueError(f"Unexpected screenshot dimensions: {png.name}")
    subprocess.run(["cwebp", "-quiet", "-q", "88", str(png), "-o", str(destination)], check=True)
    return png


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="poster IDs (default: all)")
    parser.add_argument("--lang", choices=("fr", "en", "de", "es", "it", "ru"), default="fr", help="poster language (default: fr)")
    parser.add_argument("--check", action="store_true", help="validate data without rendering")
    parser.add_argument("--png-dir", help="also keep PNGs here (for review)")
    args = parser.parse_args()
    lang = args.lang
    data_file = "data.json" if lang == "fr" else f"data-{lang}.json"
    output = ROOT / "images" / lang / "infographics"
    try:
        posters = json.loads((HERE / data_file).read_text(encoding="utf-8"))
        validate(posters, lang)
        by_id = {p["id"]: p for p in posters}
        selected = [by_id[i] for i in dict.fromkeys(args.ids)] if args.ids else posters
        if args.check:
            print(f"Validated {len(posters)} posters.")
            return
        output.mkdir(parents=True, exist_ok=True)
        keep = Path(args.png_dir) if args.png_dir else None
        if keep:
            keep.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory() as work:
            for p in selected:
                target = output / f'{p["id"]}.webp'
                png = render(p, Path(work), target, lang)
                if keep:
                    (keep / f'{p["id"]}.png').write_bytes(png.read_bytes())
                print(target.relative_to(ROOT), "VIOLATIONS: " + "; ".join(VIOLATIONS[p["id"]]) if VIOLATIONS[p["id"]] else "ok")
    except subprocess.CalledProcessError as e:
        parser.exit(1, f"{e}\n{(e.stderr or b'').decode(errors='replace')}")
    except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as e:
        parser.exit(1, f"{type(e).__name__}: {e}\n")


if __name__ == "__main__":
    main()
