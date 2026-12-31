#!/usr/bin/env python3
"""Illustrate French flashcards locally, resumable.

Two phases, both cached so a rerun skips finished work:
 1. prompts: a local LLM (Gemma 4 on llama-server, see run_deck_images.sh) turns each card into a short English
    scene description -> OUT/prompts.json {French text: prompt}
 2. images: FLUX.1-schnell (4-bit NF4, fits 12 GB VRAM) renders each prompt
    -> OUT/img/<hash>.webp
Images are content-addressed by the card's French front (same text the audio
uses), so cards shared by several decks get one image. Writes per deck:

  OUT/<deck-id>.json  {"deck", "model", "images": [{"card", "text", "prompt", "file", "bytes", "sha256"}]}

Usage (env: ~/envs/imggen; the prompts phase needs an OpenAI-compatible server at LLM_URL):
  python gen_deck_images.py DECKS_DIR OUT_DIR [--limit N] [--deck ID ...] [--phase prompts|images|all]
"""
import argparse
import gc
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import time
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from synth_deck_audio import PERSIAN, french_texts  # same front text as the audio

MODEL = "black-forest-labs/FLUX.1-schnell"
ZIMAGE, ZIMAGE_REV = "Tongyi-MAI/Z-Image-Turbo", "f332072aa78be7aecdf3ee76d5c247082da564a6"
DECK_MODELS = {"comm-ess-a2-fa-fr": ZIMAGE, "comm-diag-a2b1-fa-fr": ZIMAGE}  # other decks use MODEL; in comm-diag only the repaired pictures are Z-Image
LLM_URL = os.environ.get("LLM_URL", "http://localhost:8091/v1/chat/completions")
SIZE, OUT_SIZE, QUALITY, MAX_BYTES = 768, 384, 72, 15_000  # 768 costs ~10% more than 512 here; offload dominates
# One fixed cartoon style per deck, so a deck looks consistent; change a deck's style and its images re-render.
CARTOON = ("2D cartoon animation style, bold clean outlines, flat bright colors, expressive friendly adult characters, "
           "correct anatomy, complete bodies, two arms, two legs, five-fingered hands")
ANIM3D = "3D animated film style, soft studio lighting, rounded stylized characters, warm colors"
STORYBOOK = "storybook cartoon, soft watercolor textures, gentle pastel colors, cute stylized characters"
RETRO = ("mid-century retro cartoon, 1960s UPA animation style, flat geometric shapes, limited palette of mustard, teal and orange, visible paper grain texture")
CEL = ("Japanese anime style, cel shading, large expressive eyes, crisp line art, soft pastel sky-blue and pink palette, hand-painted anime background")
FELT = ("Handmade needle-felted wool miniature, fuzzy wool texture, yarn hair, bead eyes, felt props, soft pastel colors, "
        "simple uncluttered background, clear facial expression")
DECK_STYLES = {
    "comm-diag-a2b1-fa-fr": CARTOON, "comm-dial-a2b1-phrases": CARTOON,
    "comm-ess-a1-fa-fr": ANIM3D, "comm-ess-a1-phrases": ANIM3D, "comm-ess-a2-fa-fr": FELT, "comm-ess-a2-phrases": ANIM3D,
    "gram-dial-a1-vocab": STORYBOOK, "gram-dial-b1-phrases": STORYBOOK, "gram-dial-b1-vocab": STORYBOOK,
    "voc-dial-a1-vocab": RETRO,
    "voc-prog-a2b1-phrases": CEL, "voc-prog-a2b1-vocab": CEL,
}
LOGO, LOGO_SIZE, LOGO_MARGIN, LOGO_ALPHA = pathlib.Path(__file__).with_name("logo.png"), 28, 8, 0.85
NO_TEXT = "Clear readable composition, one main subject, high detail, no text, no letters, no signs, no captions, no watermark."
IMG_NAME = re.compile(r"^[0-9a-f]{20}\.webp$")
INSTRUCTIONS = """You write prompts for an image generator that illustrates French vocabulary flashcards.
Given a card, describe ONE concrete, simple scene that makes the meaning obvious to a learner.
Rules: English only; at most 35 words; one scene; show people, objects or actions, never written words,
signs, speech bubbles, letters, clocks showing times or anything to read; never quote words; for abstract phrases or grammar, show an everyday situation where the
phrase would be said.
Family-safe: when the scene involves a romantic couple, spouses or love, depict a man and a woman, modest and family-friendly, no kissing, no bed.
No blackboard writing, street or shop signs, open book pages or brand logos; devices are plain and unbranded.
Keep characters' hands and limbs simple and clearly visible; uncluttered scene with few people.
Reply with the scene description only."""


def front(card: dict) -> str:
    """French text the card is about: its spoken front, else its example sentence."""
    texts = dict(french_texts(card))
    return texts.get("w") or texts.get("s", "")


def image_name(style: str, text: str) -> str:
    return hashlib.sha1(f"img\n{style}\n{text}".encode()).hexdigest()[:20] + ".webp"


def card_brief(card: dict, text: str) -> str:
    meaning = " / ".join(l.strip() for l in (card.get("m", "") + "\n" + card.get("w", "")).splitlines()
                         if l.strip() and l.strip() != text and not l.startswith("Unité"))
    lines = [f"French: {text}", f"Meaning (English/Persian): {meaning}"]
    if (s := card.get("s", "")) and s != text and not PERSIAN.search(s):
        lines.append(f"Example sentence: {s}")
    return "\n".join(lines)


def ask_llm(brief: str) -> str:
    body = json.dumps({"temperature": 0.3, "max_tokens": 120, "chat_template_kwargs": {"enable_thinking": False},
                       "messages": [{"role": "system", "content": INSTRUCTIONS},
                                    {"role": "user", "content": brief}]}).encode()
    req = urllib.request.Request(LLM_URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        text = json.load(r)["choices"][0]["message"]["content"]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = " ".join(re.sub(r'["“”«»][^"“”«»]*["“”«»]', "", text).split())  # quoted words become rendered text
    if not text:
        raise RuntimeError("empty reply")
    return text


def save_json(path: pathlib.Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)  # atomic: a killed run never leaves a half file


def make_prompts(todo: dict, prompts: dict, path: pathlib.Path) -> int:
    failed, t0 = 0, time.time()
    for n, (name, brief) in enumerate(todo.items(), 1):
        try:
            prompts[name] = ask_llm(brief)
        except Exception as e:  # one bad card must not stop the night run
            failed += 1
            print(f"FAIL prompt {brief.splitlines()[0]!r}: {e}", flush=True)
        if n % 25 == 0 or n == len(todo):
            save_json(path, prompts)
            rate = n / (time.time() - t0)
            print(f"prompts {n}/{len(todo)}, {failed} failed, {rate:.2f}/s, eta {(len(todo) - n) / rate / 60:.0f} min", flush=True)
    return failed


def load_flux():
    import torch
    from diffusers import BitsAndBytesConfig as DiffusersBnb, FluxPipeline, FluxTransformer2DModel
    from transformers import BitsAndBytesConfig as TransformersBnb, T5EncoderModel
    from huggingface_hub import try_to_load_from_cache
    # Local snapshot dir: diffusers' shard check ignores HF_HUB_OFFLINE, and snapshot_download wants the unused single-file weights.
    model = str(pathlib.Path(try_to_load_from_cache(MODEL, "model_index.json")).parent)
    nf4 = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
    transformer = FluxTransformer2DModel.from_pretrained(
        model, subfolder="transformer", quantization_config=DiffusersBnb(**nf4), torch_dtype=torch.bfloat16)
    t5 = T5EncoderModel.from_pretrained(
        model, subfolder="text_encoder_2", quantization_config=TransformersBnb(**nf4), torch_dtype=torch.bfloat16)
    pipe = FluxPipeline.from_pretrained(model, transformer=transformer, text_encoder_2=t5, torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    pipe.set_progress_bar_config(disable=True)
    return pipe


class MlxFlux:
    """Apple-silicon backend (mflux, 4-bit FLUX.1-schnell); env: ~/envs/imggen-mac."""
    def __init__(self):
        import mlx.core as mx
        from mflux.models.flux.variants.txt2img.flux import Flux1
        mx.set_cache_limit(2 * 1024**3)  # without a cap the buffer cache grows past 17 GB and the Mac swaps
        # FLUX_MLX_PATH: local pre-quantized 4-bit schnell (madroid/flux.1-schnell-mflux-4bit; the official repo is gated now).
        path = os.environ.get("FLUX_MLX_PATH", str(pathlib.Path.home() / "envs/imggen-mac/flux-schnell-4bit"))
        self.model = Flux1(model_path=path) if pathlib.Path(path).is_dir() else Flux1(quantize=4)  # default config is schnell

    def render(self, prompt: str, seed: int):
        return self.model.generate_image(seed=seed, prompt=prompt, num_inference_steps=4, height=SIZE, width=SIZE, guidance=0.0).image


class CudaFlux:
    def __init__(self):
        self.pipe, self.embeds = load_flux(), {}

    def prepare(self, prompts: list) -> None:
        """Encode all prompts, then keep only the image model on the GPU: moving models per image left it idle over half the time."""
        import torch
        with torch.no_grad():
            for p in prompts:
                embeds, pooled, _ = self.pipe.encode_prompt(p, None, max_sequence_length=256)
                self.embeds[p] = embeds.cpu(), pooled.cpu()
        self.pipe.remove_all_hooks()
        self.pipe.text_encoder = self.pipe.text_encoder_2 = None
        gc.collect()
        torch.cuda.empty_cache()
        self.pipe.transformer.to("cuda")
        self.pipe.vae.to("cuda")

    def render(self, prompt: str, seed: int):
        import torch
        if prompt in self.embeds:
            embeds, pooled = (e.to("cuda") for e in self.embeds[prompt])
            text = {"prompt_embeds": embeds, "pooled_prompt_embeds": pooled}
        else:
            text = {"prompt": prompt, "max_sequence_length": 256}
        return self.pipe(**text, height=SIZE, width=SIZE, num_inference_steps=4, guidance_scale=0.0,
                         generator=torch.Generator("cpu").manual_seed(seed)).images[0]


class ZImage:
    def __init__(self):
        os.environ["USE_HUB_KERNELS"] = "NO"  # the hub kernels compile C code at run time and need python3-dev
        import torch
        from diffusers import BitsAndBytesConfig as DiffusersBnb, ZImagePipeline, ZImageTransformer2DModel
        from huggingface_hub import snapshot_download
        from transformers import AutoModel, BitsAndBytesConfig as TransformersBnb
        model = snapshot_download(ZIMAGE, revision=ZIMAGE_REV, allow_patterns=["*.json", "*.safetensors", "*.txt"])
        nf4 = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
        transformer = ZImageTransformer2DModel.from_pretrained(
            model, subfolder="transformer", quantization_config=DiffusersBnb(**nf4), torch_dtype=torch.bfloat16)
        encoder = AutoModel.from_pretrained(
            model, subfolder="text_encoder", quantization_config=TransformersBnb(**nf4), dtype=torch.bfloat16)
        self.pipe = ZImagePipeline.from_pretrained(model, transformer=transformer, text_encoder=encoder, torch_dtype=torch.bfloat16)
        self.pipe.enable_model_cpu_offload()
        self.pipe.set_progress_bar_config(disable=True)

    def prepare(self, prompts: list) -> None:
        import torch
        with torch.no_grad():
            self.embeds = {p: self.pipe.encode_prompt(p, do_classifier_free_guidance=False)[0][0].cpu() for p in prompts}
        self.pipe.remove_all_hooks()
        self.pipe.text_encoder = None
        gc.collect()
        torch.cuda.empty_cache()
        self.pipe.transformer.to("cuda")
        self.pipe.vae.to("cuda")

    def render(self, prompt: str, seed: int):
        import torch
        return self.pipe(prompt=None, prompt_embeds=[self.embeds[prompt].to("cuda")], height=SIZE, width=SIZE,
                         num_inference_steps=9, guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(seed)).images[0]


def pick_backend(name: str) -> str:
    if name != "auto":
        return name
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "mlx"
    except ImportError:
        return "mlx"  # the Mac env has no torch


def trim_bars(image):
    """Cut the black letterbox bars the model sometimes draws, then crop to a centred square."""
    box = image.convert("L").point(lambda v: 255 if v > 16 else 0).getbbox()
    if not box or box == (0, 0, *image.size):
        return image
    w, h = box[2] - box[0], box[3] - box[1]
    side = min(w, h)
    if side < min(image.size) // 2:  # a dark scene, not bars
        return image
    x, y = box[0] + (w - side) // 2, box[1] + (h - side) // 2
    return image.crop((x, y, x + side, y + side))


def make_images(todo: list, prompts: dict, styles: dict, names: dict, img_dir: pathlib.Path, backend: str = "auto", model: str = MODEL) -> int:
    from PIL import Image
    logo = Image.open(LOGO).convert("RGBA").resize((LOGO_SIZE, LOGO_SIZE), Image.LANCZOS)
    logo.putalpha(logo.getchannel("A").point(lambda a: int(a * LOGO_ALPHA)))
    engine = ZImage() if model == ZIMAGE else MlxFlux() if pick_backend(backend) == "mlx" else CudaFlux()
    scene = {name: f"{styles[name]}. {prompts[names[name][1]]} {NO_TEXT}" for name in todo}
    if hasattr(engine, "prepare"):
        engine.prepare(list(scene.values()))
    failed, t0 = 0, time.time()
    for n, name in enumerate(todo, 1):
        try:
            seed = int(name[:8], 16)  # fixed per card: a rerun reproduces the same picture
            image = engine.render(scene[name], seed).convert("RGB")
            image = trim_bars(image).resize((OUT_SIZE, OUT_SIZE), Image.LANCZOS)
            corner = OUT_SIZE - LOGO_SIZE - LOGO_MARGIN
            image.paste(logo, (corner, corner), logo)  # small app logo, bottom-right
            for quality in range(QUALITY, 0, -6):  # detailed scenes need a lower quality to stay under the cap
                buf = io.BytesIO()
                image.save(buf, "WEBP", quality=quality, method=6)
                if buf.tell() <= MAX_BYTES:
                    break
            else:
                raise RuntimeError(f"still over {MAX_BYTES} bytes")
            dest = img_dir / name
            tmp = dest.with_suffix(".tmp")
            tmp.write_bytes(buf.getvalue())
            tmp.replace(dest)
        except Exception as e:
            failed += 1
            print(f"FAIL image {name} {names[name][1]!r}: {e}", flush=True)
        if n % 20 == 0 or n == len(todo):
            rate = n / (time.time() - t0)
            print(f"images {n}/{len(todo)}, {failed} failed, {rate:.2f}/s, eta {(len(todo) - n) / rate / 60:.0f} min", flush=True)
    return failed


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("decks_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--limit", type=int, default=0, help="max cards per deck (test runs)")
    ap.add_argument("--deck", action="append", default=[])
    ap.add_argument("--phase", choices=["prompts", "images", "all"], default="all")
    ap.add_argument("--backend", choices=["auto", "cuda", "mlx"], default="auto", help="auto: CUDA if available, else MLX (Mac)")
    args = ap.parse_args()

    decks = sorted(pathlib.Path(args.decks_dir).glob("*.json"))
    if args.deck:
        decks = [d for d in decks if d.stem in args.deck]
    if not decks:
        sys.exit("no decks found")
    out = pathlib.Path(args.out_dir)
    img_dir = out / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    prompts_path = out / "prompts.json"
    prompts = json.loads(prompts_path.read_text(encoding="utf-8")) if prompts_path.is_file() else {}

    plan, briefs, styles = [], {}, {}  # plan: (deck, [(card index, text, name)])
    for d in decks:
        cards = json.loads(d.read_text(encoding="utf-8"))
        if args.limit:
            cards = cards[: args.limit]
        items, style = [], DECK_STYLES.get(d.stem, CARTOON)
        for i, c in enumerate(cards):
            if text := front(c):
                name = image_name(style, text)
                styles[name] = style
                items.append((i, text, name))
                briefs.setdefault(text, card_brief(c, text))
        plan.append((d.stem, items))
    print(f"{len(decks)} decks, {sum(len(i) for _, i in plan)} cards, {len(briefs)} unique images", flush=True)

    failed = 0
    if args.phase in ("prompts", "all"):
        todo = {n: b for n, b in briefs.items() if n not in prompts}
        print(f"{len(todo)} prompts to write", flush=True)
        if todo:
            failed += make_prompts(todo, prompts, prompts_path)
    names = {n: it for _, items in plan for it in items for n in [it[2]]}
    if args.phase in ("images", "all"):
        todo = sorted(n for n, (_, t, _) in names.items() if t in prompts and not (img_dir / n).is_file())
        print(f"{len(todo)} images to render", flush=True)
        zimage = {it[2] for deck, items in plan if DECK_MODELS.get(deck) == ZIMAGE for it in items}
        for model, part in ((MODEL, [n for n in todo if n not in zimage]), (ZIMAGE, [n for n in todo if n in zimage])):
            if part:
                failed += make_images(part, prompts, styles, names, img_dir, args.backend, model)

    missing = 0
    for deck, items in plan:
        images = []
        for card, text, name in items:
            path = img_dir / name
            if not path.is_file():
                missing += 1
                continue
            data = path.read_bytes()
            images.append({"card": card, "text": text, "style": styles[name], "prompt": prompts.get(text, ""), "file": f"img/{name}",
                           "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        assert all(IMG_NAME.match(i["file"][4:]) for i in images)
        save_json(out / f"{deck}.json", {"deck": deck, "model": DECK_MODELS.get(deck, MODEL), "style": DECK_STYLES.get(deck, CARTOON), "images": images})
        print(f"manifest {deck}: {len(images)}/{len(items)}", flush=True)
    print(f"DONE missing={missing} failed={failed}", flush=True)
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
