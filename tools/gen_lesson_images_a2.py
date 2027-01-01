#!/usr/bin/env python3
"""Cover illustrations for the English A2 lessons, local Z-Image-Turbo, resumable.

Gender and age of the people drawn must match the voices in audio/en/a2.
  ~/envs/imggen/bin/python tools/gen_lesson_images.py [LESSON_ID ...]
Named lessons are re-rendered; without names only missing images are made.
A bad picture: raise its number in RETRY and name it. Writes images/en/a2/<id>.webp,
images/curriculum-illustrations-en-a2.json and each draft lesson's "cover".
"""
import hashlib
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "images/en/a2"
MANIFEST = ROOT / "images/curriculum-illustrations-en-a2.json"

# One look per character. Gender follows the voice (synth_audio.FEMALE / MALE in the app repo).
CAST = {
    "Nora": "a young adult woman with a dark braid and a purple cardigan",
    "NoraChild": "a nine year old girl with a dark braid and a purple dress",
    "Ben": "an adult man with short black hair, a full beard and a navy blue sweater",
    "BenChild": "an eleven year old boy with short black hair and a navy blue hoodie",
    "Mina": "a girl of twelve with straight black hair and a red jacket",
    "Leo": "a boy of twelve with tousled sandy blond hair and a blue t-shirt",
    "Kate": "an adult woman with a short brown bob and a green blouse",
    "Omar": "an adult man with short dark hair and a gray polo shirt",
    "Lina": "an adult woman with long dark hair and a yellow top",
    "Maya": "a young adult woman with long wavy black hair and a mustard yellow sweater",
    "Ethan": "a young adult man with short brown hair and a denim jacket",
    "Sofia": "an adult woman with shoulder-length wavy auburn hair and a teal sweater",
    "Daniel": "an adult man with short gray-streaked hair and a brown jacket",
    "Luis": "an adult man with short black curly hair and a white shirt",
    "Nina": "an adult woman with an auburn bob haircut and a cream cardigan",
    "Eric": "an adult man with a red cap and an olive work apron",
    "Jordan": "a young adult man with short blond hair and a charcoal sweater",
    "Noah": "a young adult man with short dark hair and a light blue shirt",
    "Priya": "an adult woman with long black hair and a coral pink blouse",
    "Rosa": "an adult woman with curly dark hair and a white blouse",
    "Evan": "an adult man with short brown hair and a black vest",
    "Marcus": "an adult man with a shaved head and a maroon sweater",
    "Eli": "a young adult man with messy brown hair and a green hoodie",
    "EliChild": "a ten year old boy with messy brown hair and a green hoodie",
    "Mark": "an adult man with short gray hair and glasses",
    "Lena": "a young adult woman with a blonde ponytail and a light blue jacket",
    "Mia": "an adult woman with straight black hair and a red scarf",
    "Arman": "an adult man with short black hair and a dark blue jacket",
    "Dr Patel": "an adult woman doctor with her hair in a bun, a white coat and a stethoscope",
    "Sara": "an adult woman with a ponytail and a pale pink top",
    "Dan": "an adult man with short brown hair and a plaid shirt",
    "Adam": "an adult man with short dark hair and a gray sweater",
    "Ella": "a young adult woman restaurant server with her hair in a bun and a black apron",
    "David": "an adult man with short dark hair and a gray jacket",
    "Alex": "a teenage boy with short curly dark hair and an olive green jacket",
    "MiaTeen": "a teenage girl with straight black hair and a red scarf",
    "Martin": "an adult man with short brown hair and a beige sweater",
    "Anna": "a young adult woman with a long brown braid and a floral blouse",
    "Sam": "a young adult man with short brown hair, round glasses and a green shirt",
    "Lily": "a seven year old girl with a blonde braid and a yellow dress",
    "Rose": "an elderly grandmother with short white hair, glasses and a lavender cardigan",
}

SCENES = {
    "last-week-trip": ("Nora", "BenChild", "In a school corridor she listens as the boy shows photos of a school trip on a paper print, smiling."),
    "what-happened": ("Mina", "Leo", "After school on a sports field they talk, a football on the grass and school bags at their feet."),
    "school-rules": ("Kate", "BenChild", "At a kitchen table in the morning the boy holds a phone and asks his mother, who shakes her head kindly."),
    "a-busy-morning": ("Omar", "Lina", "She hurries into an office hall with a coffee cup and a bag while he looks at his wristwatch."),
    "u11.l1": ("Maya", "Ethan", "In front of a small apartment building near a bus stop she holds a flat listing sheet and he points at the door."),
    "u11.l2": ("Sofia", "Daniel", "In a new flat full of cardboard boxes they look at a desk that is too large for the room beside a bed frame."),
    "u12.l1": ("Maya", "Luis", "A hotel front desk with a keyboard and brass keys; he stands behind the desk and she talks with him."),
    "u12.l2": ("Nina", "Eric", "Inside a bike shop with bicycles and tools on the wall he repairs a bicycle wheel while she watches."),
    "u13.l1": ("Nina", "Omar", "They stand at a window and look at dark rain clouds gathering over a city, a phone showing a cloud icon in her hand."),
    "u13.l2": ("Maya", "Leo", "They wear scarves and jackets outside on a cold gray day, looking at the sky, with a small umbrella in her hand."),
    "u14.l1": ("Maya", "Luis", "In a community center hall with a climbing wall in the background she shows him a leaflet and he looks interested."),
    "u14.l2": ("Nina", "Jordan", "On a river path with trees, each holds a bicycle and they smile at each other."),
    "u15.l1": ("Maya", "Jordan", "At a hotel reception desk she carries a small suitcase and he checks a computer screen."),
    "u15.l2": ("Noah", "Priya", "At a hotel reception desk he carries a suitcase and she hands him a room key card."),
    "u16.l1": ("Jordan", "Rosa", "At a restaurant entrance with a small reservation desk, she welcomes him and points to a table by the window."),
    "u16.l2": ("Priya", "Evan", "At a restaurant table she asks the waiter, who stands beside her holding a small paper bill, ready to go."),
    "u17.l1": ("Sofia", "Marcus", "At a picnic table in a park they look at a phone showing a screenshot, with a basket of food nearby."),
    "u17.l2": ("Nora", "Eli", "In front of a school building she shows a printed class photo to a student and both smile."),
    "u18.l1": ("Rosa", "Mark", "In an electronics shop she holds up two pairs of headphones to compare and he stands beside her."),
    "u18.l2": ("Lena", "Omar", "On a city street with a large science museum with columns behind them he points at the entrance and she holds a map."),
    "u19.l1": ("Maya", "Noah", "At a park picnic blanket with a basket of food and a cloudy sky, he looks up and she holds a phone."),
    "u19.l2": ("Ethan", "Priya", "On a wet soccer field with puddles they stand under one umbrella and look at the sky."),
    "phone-call": ("Ben", "Mia", "He talks into a phone at a desk in an apartment while she, on a sofa, holds a phone to her ear, a split-room scene."),
    "make-appointment": ("Nora", "Omar", "In a clinic office she sits behind a reception desk with a calendar on the wall and he stands in front of it."),
    "u20.l1": ("Nora", "Luis", "In a quiet town street she holds a library book and asks him the way, and he points to an old bus stop."),
    "u20.l2": ("Mina", "Arman", "On a park trail with a wooden signpost she and a man look around at the changed park."),
    "at-the-doctor": ("Dr Patel", "Ben", "In a bright doctor's office the doctor listens to his chest with a stethoscope while he sits on the exam table."),
    "pharmacy-advice": ("Sara", "Nina", "At a pharmacy counter with shelves of medicine boxes behind it, the pharmacist holds a nasal spray box and she listens."),
    "clothes-sizes": ("Nina", "Ben", "In a clothes shop she holds a medium jacket on a hanger and he waits near a mirror and fitting room."),
    "choosing-a-gift": ("EliChild", "Dan", "In a gift shop the boy holds a blue bag in his hands while his father looks at another gift."),
    "recipe-shopping": ("NoraChild", "Adam", "In a grocery store with tomatoes and onions the girl holds a basket while her father reads a shopping list."),
    "at-the-restaurant": ("Ella", "Mia", "In a cafe restaurant the server holds a small notepad and she looks at the menu."),
    "asking-directions": ("Ben", "Nora", "On a town street with a library visible in the distance, she points the way and he holds a map."),
    "bus-and-train-times": ("Sara", "David", "At a bus station information desk he points at a timetable board with times on it."),
    "weekend-plans": ("Nora", "Ben", "They sit on a bench in a green park on a sunny day and look at a calendar page."),
    "invitation": ("MiaTeen", "Alex", "After school in a gym with a basketball hoop, the girl holds a basketball and invites the boy."),
    "my-friend": ("NoraChild", "Martin", "In a living room the girl asks her father something, with a school bag on the floor."),
    "my-city": ("Anna", "Sam", "On a hill overlooking a small town with a river and old buildings, they chat and he points to his home town."),
    "have-you-ever": ("Lily", "Rose", "In a train museum with an old steam train behind them the little girl talks to her grandmother."),
    "travel-experiences": ("Nora", "Ben", "At a cafe table with a travel book and photos of a cathedral city on it, they chat happily."),
}
STYLE = ("Warm hand-painted storybook illustration, gouache brush texture, muted sage green, cream and terracotta, "
         "soft golden light, natural proportions, correct hands. ")
END = " No text, no letters, no signs, no captions, no logos, no watermark, no signature."
RETRY: dict[str, int] = {}


def lesson_id(key: str) -> str:
    return f"en.a2.{key}"


def prompt(key: str) -> str:
    left, right, scene = SCENES[key]
    left, right = CAST.get(left, left), CAST.get(right, right)
    return f"{STYLE}On the left, {left}. On the right, {right}. {scene}{END}"


def path_of(key: str) -> pathlib.Path:
    return OUT / f"{lesson_id(key)}.webp"


def main() -> None:
    from PIL import Image
    sys.path.insert(0, str(ROOT / "tools"))
    from gen_deck_images import ZIMAGE, ZImage

    files = sorted((ROOT / "drafts/en/bundle-a2/a2").glob("*.json"))
    units = {f: json.loads(f.read_text(encoding="utf-8")) for f in files}
    lessons = {l["id"]: l for u in units.values() for l in u["lessons"]}
    wanted = {lesson_id(k) for k in SCENES}
    unillustrated = {i for i, l in lessons.items() if "/" not in l["cover"]}
    assert wanted <= set(lessons), f"unknown lessons: {wanted - set(lessons)}"
    assert unillustrated <= wanted, f"no scene for: {unillustrated - wanted}"

    keys = [a.removeprefix("en.a2.") for a in sys.argv[1:]]
    todo = keys or [k for k in SCENES if not path_of(k).is_file()]
    if todo:
        engine = ZImage()
        engine.prepare([prompt(k) for k in todo])
    OUT.mkdir(parents=True, exist_ok=True)
    for n, key in enumerate(todo, 1):
        seed = int(hashlib.sha1(f"{key}{RETRY.get(key, 0)}".encode()).hexdigest()[:8], 16)
        image = engine.render(prompt(key), seed, width=768, height=432)
        small = image.convert("RGB").crop((16, 9, 752, 423)).resize((640, 360), Image.LANCZOS)  # crop: fake corner signatures
        buf = io.BytesIO()
        small.save(buf, "WEBP", quality=75, method=6)
        path_of(key).write_bytes(buf.getvalue())
        print(f"{n}/{len(todo)} {key}", flush=True)

    old = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.is_file() else {"generator": ZIMAGE, "images": []}
    made = {m["lessonId"]: (m["prompt"], m.get("generator", old["generator"])) for m in old["images"]}
    made |= {lesson_id(k): (prompt(k), ZIMAGE) for k in todo}  # prompt and model that made the file
    images = []
    for key in SCENES:
        if not path_of(key).is_file():
            continue
        data = path_of(key).read_bytes()
        rel = path_of(key).relative_to(ROOT).as_posix()
        lessons[lesson_id(key)]["cover"] = rel
        text, generator = made.get(lesson_id(key), (prompt(key), old["generator"]))
        images.append({"lessonId": lesson_id(key), "path": rel, "prompt": text, "generator": generator,
                       "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    MANIFEST.write_text(json.dumps({"generator": old["generator"], "export": {"format": "webp", "width": 640, "height": 360, "quality": 75},
                                    "images": images}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f, unit in units.items():
        if json.loads(f.read_text(encoding="utf-8")) != unit:
            f.write_text(json.dumps(unit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"DONE {len(images)}/{len(SCENES)}")


if __name__ == "__main__":
    main()
