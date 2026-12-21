# Resume: re-synthesize audio after the spread review (RTX box, XTTS)

XTTS is not installed on the Mac. Turn text changed in these lessons (see `drafts/reviews/spread-*.md`):

- `en.a2.u11.l2` (misplaced line), `en.a2.u17.l1` (neighbors chat), `en.b1.bank-question-2` t1
- `fr.a2.pilot.visite` t3, `fr.a1.demenager` t `demenager2`

Steps, from the repo root after `git pull`:

1. Rebuild the affected packs with `tools/build_packs.py` as new versions. Do not change a published version in place.
2. Re-run `synth_english.py` (en) or `synth_audio.py` (fr) per level. Clip names carry a content hash, so only changed turns get new clips; Whisper failures land in `review.json`.
3. Child voices: the reviews found no new child speakers. `CHILDREN` in `zabankhan/tools/learning/synth_english.py` stays as is.
