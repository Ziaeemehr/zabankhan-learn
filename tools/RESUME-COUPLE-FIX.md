# Resume: family-safe couple images and quote-free deck audio (RTX 5070 box)

Prompts for 82 romance/couple cards are already rewritten in `images/fr/decks/prompts.json`
(list: `tools/redo-couple-cards.json`, old vs new: `tools/redo-couple-cards.md`).
`tools/synth_deck_audio.py` now strips « » “ ” " before TTS; clip names still hash the raw text.

Run on the Linux box from the repo root, after `git pull`:

```bash
# 1. Delete the old images of those cards and the clips whose text has quote marks
~/envs/imggen/bin/python tools/clear_redo.py

# 2. Re-render only the missing images (prompts are cached, so no LLM needed)
~/envs/imggen/bin/python tools/gen_deck_images.py packs/fr/dataset/decks images/fr/decks --phase images

# 3. Re-synthesize the missing clips (XTTS)
~/envs/xtts/bin/python tools/synth_deck_audio.py packs/fr/dataset/decks audio/fr/decks

# 4. Repack zips and update the manifest
python3 tools/pack_deck_images.py images/fr/decks packs/fr/dataset
python3 tools/pack_deck_audio.py audio/fr/decks packs/fr/dataset

# 5. Publish
git add -A && git commit -m "Re-render couple cards family-safe; drop quote marks from deck audio" && git push
```

Step 1 must run once only, before step 2. If step 2 or 3 stops, rerun it: both skip finished files.
