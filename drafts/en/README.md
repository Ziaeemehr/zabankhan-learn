# English A1 pilot (units 1-2) - pipeline

Status: Android Debug pilot. Units 1–2 are in English A1 v2 with lesson images. Review records live in `reviews/`. Publication and owner approval are pending.

1. French reference: packs/a1-v12.json = {units, lessons}. A unit has id, level, titleFr/titleFa, order, cover,
   file, 1 reviewQuestion, 1 assessmentQuestion. fr.a1.u1 and u2 have 2 lessons each.
2. Lesson shape: id, targetLanguage, titleFr, objectiveFr, 6-8 turns (id, speaker, french, persian, optional image),
   4-5 vocabulary (french, persian), usageNoteFa, 4 questions (3 choice with exercise{...}, 1 reorder),
   generation/status draft, unitId, order, cover, grammarNoteIds, grammarTips, resourceTags, study.
3. Key names stay French-named (titleFr, french, canDoFr) because the Kotlin loader and
   tools/learning/validate_dialogues.py read them; `french` holds the target-language (English) text.
   targetLanguage is "en"; ids are en.a1.*. Persian (fa) is meaning-only; no English meanings yet.
4. Source: bundle dir drafts/en/bundle/{index.json, a1/en.a1.u1.json, a1/en.a1.u2.json} (same layout as
   the app resource folder files/learning).
5. Build: python3 tools/build_packs.py drafts/en/bundle . 2 en  -> packs/en/a1-v2.json + catalog-en.json
   (sha256, bytes, units, lessons, language "en"). catalog.json (French) is never read or written for en.
6. Check: python3 tools/check_en_pilot.py (unique ids, answers in options, no empty fields, reorder tokens).
7. Audio: none yet. Per-turn mp3 clips named like French (audio/en/a1/<unit>/<lesson>.<turn>.mp3);
   images: see ASSETS-NEEDED.md. Pack carries no audioBytes until generated.
8. Next: three independent reviews on the final content hash, then owner approval, then publish to catalog.

## Next unit draft

[At a Café](en.a1.u3.draft.json) contains two lessons on ordering and paying.
The revised unit passed the Python validator and the app's Android pack decoder
in a temporary three-unit A1 v3 pack. The [review record](reviews/en.a1.u3-review.md)
includes the final hashes and reviewer findings. External source checks and owner
approval are pending. The Debug bundle still contains units 1–2 and audio is deferred.

## Draft batch after the café unit

- [Unit 4 — Time and Daily Routines](en.a1.u4.draft.json) covers asking the time and describing a weekday morning.
- [Unit 5 — Directions and Getting Around](en.a1.u5.draft.json) covers finding the library and taking the bus.

Luna drafted both units in separate low-effort runs. After edits, a temporary
A1 v4 pack combining the pilot and drafts passed the Python validator and the app's Android
pack decoder (5 units, 10 lessons, 50 exercises, 65 dialogue turns). Units 4–5
await content review. Both reuse existing covers. Audio generation is deferred.
