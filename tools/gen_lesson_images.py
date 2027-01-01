#!/usr/bin/env python3
"""Cover illustrations for the English A1 lessons, local Z-Image-Turbo, resumable.

Gender and age of the people drawn must match the voices in audio/en/a1.
  ~/envs/imggen/bin/python tools/gen_lesson_images.py [LESSON_ID ...]
Named lessons are re-rendered; without names only missing images are made.
A bad picture: raise its number in RETRY and name it. Writes images/en/a1/<id>.webp,
images/curriculum-illustrations-en-a1.json and each draft lesson's "cover".
"""
import hashlib
import io
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "images/en/a1"
MANIFEST = ROOT / "images/curriculum-illustrations-en-a1.json"

# One look per character. Gender follows the voice (synth_audio.FEMALE / MALE in the app repo).
CAST = {
    "Maya": "a young adult woman with long wavy black hair and a mustard yellow sweater",
    "Sam": "a young adult man with short brown hair, round glasses and a green shirt",
    "Nina": "an adult woman with an auburn bob haircut and a cream cardigan",
    "Ben": "an adult man with short black hair, a full beard and a navy blue sweater",
    "Zoe": "an adult woman with a blonde ponytail and a teal blouse",
    "Rob": "an adult man with short ginger hair and a gray jacket",
    "Ava": "an adult woman with curly dark brown hair and a coral pink top",
    "Leo": "an adult man with tousled sandy blond hair and a blue denim shirt",
    "Mia": "an adult woman with straight black hair and a red scarf",
    "Alex": "an adult man with short curly dark hair and an olive green jacket",
    "Server": "an adult woman cafe server with her hair in a bun and a brown apron",
    # en.a1.intro only: Ava is nine and Leo is ten, voiced as children.
    "AvaChild": "a nine year old little girl with curly dark brown hair and a coral pink dress",
    "LeoChild": "a ten year old little boy with tousled sandy blond hair and a blue t-shirt",
}

# lesson id -> (left, right, scene). "{L}" / "{R}" in the scene are not needed: people are placed by side.
SCENES = {
    "greeting": ("Maya", "Sam", "They meet for the first time and shake hands, smiling, in a bright community hall."),
    "intro": ("LeoChild", "AvaChild", "They sit at a small classroom table; the boy holds a stack of picture cards in both hands and shows the top card to the girl."),
    "family": ("Ben", "Nina", "They sit on a sofa; she shows him a framed photo of a family with a mother, a father and a girl in a park."),
    "u3.ordering": ("Alex", "Server", "At a cafe counter the man orders; a small coffee cup and one cookie are on the counter."),
    "u3.price": ("Mia", "Server", "At a shop counter the woman hands a banknote to the server, who holds coins as change."),
    "daily-routine-morning": ("Maya", "Sam", "Morning kitchen table with bread and a cup of tea, sunrise in the window, a bus passing outside."),
    "daily-routine-after-work": ("Sam", "Maya", "Evening living room, they chat on a sofa, a book and a football nearby, warm lamp light."),
    "what-time": ("Nina", "Ben", "On a morning street she asks him the time and he looks at his wristwatch."),
    "days-and-plans": ("Zoe", "Rob", "They stand in a green sunny park, chatting cheerfully and making weekend plans."),
    "food-and-cafe-favourites": ("Ava", "Ben", "Kitchen table with rice, chicken, tomato salad, apples and a jug of juice, both talking happily."),
    "food-prep-at-home": ("Maya", "Leo", "They cook together in a home kitchen with eggs, rice, tomatoes and a frying pan on the table."),
    "shopping-basics": ("Maya", "Sam", "At a fruit stall she buys one red apple and a bunch of bananas, holding a shopping bag; he serves her."),
    "shopping-choices": ("Ava", "Leo", "In a small clothes shop she looks at a shirt on a hanger while he shows her three hats."),
    "my-home": ("Nina", "Rob", "She welcomes him into her living room with a sofa, an open door to the dining room and stairs."),
    "in-my-room": ("Zoe", "Ben", "A tidy bedroom with a bed beside the window, a desk, a chair and books on a wall shelf."),
    "city-map": ("Maya", "Sam", "On a town square near a park and a museum with columns, she asks the way and he points straight ahead."),
    "find-the-cafe": ("Ava", "Leo", "On a town street he points towards a small cafe with outdoor tables opposite a supermarket."),
    "free-time.hobbies": ("Maya", "Sam", "He holds a sketchbook and pencils, headphones around his neck; they chat in a sunny room with books."),
    "free-time.abilities": ("Ava", "Leo", "They talk beside an outdoor swimming pool, with a bicycle and a football next to them."),
    "weather.today": ("a young adult woman with long wavy black hair wearing a summer dress",
                      "a young clean-shaven man with short brown hair and round glasses wearing a white shirt and blue jeans",
                      "They stand and chat in a green park on a warm sunny day, blue sky, bright sun."),
    "weather.rainy": ("an adult woman with curly dark brown hair wearing a yellow raincoat and boots",
                      "an adult man with tousled sandy blond hair wearing a warm knitted sweater",
                      "Indoors by a window on a rainy windy day; outside a woman in a hat walks with a red umbrella."),
    "work-study-jobs": ("Maya", "a young adult man doctor with short brown hair, round glasses, a white coat and a stethoscope",
                        "A hospital office with two desks; a nurse works in the background."),
    "work-study-classroom": ("Ava", "Ben", "Two adult students sit side by side at school desks, facing the viewer and chatting, an open book on the desk, a bare classroom wall behind."),
    "travel.ticket": ("Maya", "a young adult man ticket clerk with short brown hair, round glasses and a green uniform shirt, sitting behind a glass counter window",
                      "Train station ticket office; she stands as a customer and he hands her a paper ticket through the window."),
    "travel.bus": ("Ava", "Leo", "At a bus stop outside a hotel, a city bus arriving, she holds a small ticket."),
    "feelings-check-in": ("Maya", "Sam", "The woman on the left is healthy and hands a glass of water to the man. The man on the right is sick: he presses his own hand to his forehead and holds a tissue."),
    "feelings-at-home": ("Ava", "a young clean-shaven man in his twenties with tousled sandy blond hair and a blue denim shirt, a warm scarf around his neck",
                         "The man on the right is sick and rests on the sofa under a blanket. The healthy woman on the left brings him a glass of water."),
    "last-weekend-1": ("Maya", "Sam", "They chat on a bench by a quiet park lake with ducks on the water."),
    "last-weekend-2": ("Leo", "Ava", "They sit with cups of tea looking through an old photo album."),
}
STYLE = ("Warm hand-painted storybook illustration, gouache brush texture, muted sage green, cream and terracotta, "
         "soft golden light, natural proportions, correct hands. ")
END = " No text, no letters, no signs, no captions, no logos, no watermark, no signature."
RETRY: dict[str, int] = {"family": 1, "find-the-cafe": 5, "weather.today": 3, "work-study-classroom": 3, "in-my-room": 1, "city-map": 1}


def lesson_id(key: str) -> str:
    return f"en.a1.{key}"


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

    files = sorted((ROOT / "drafts/en/bundle/a1").glob("*.json"))
    units = {f: json.loads(f.read_text(encoding="utf-8")) for f in files}
    lessons = {l["id"]: l for u in units.values() for l in u["lessons"]}
    wanted = {lesson_id(k) for k in SCENES}
    unillustrated = {i for i, l in lessons.items() if "/" not in l["cover"]}
    assert wanted <= set(lessons), f"unknown lessons: {wanted - set(lessons)}"
    assert unillustrated <= wanted, f"no scene for: {unillustrated - wanted}"

    keys = [a.removeprefix("en.a1.") for a in sys.argv[1:]]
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
