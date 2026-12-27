# Progress of the lessons up to B1

Plan: `docs/LESSONS-B1-PLAN.md` in the app repository. No native speaker has read or listened to the content.
Units 1 to 3 had their second review from Luna, except es unit 2; that one and units 4 to 10 had it from Claude Haiku, with its edits checked by Claude Opus.

| Language | Level | Text | Review 1 | Review 2 | Audio | Pictures | Published |
|---|---|---|---|---|---|---|---|
| de | A1 | 10 units | done | done | 240 clips | 54 of 60 | v2, 2026-12-27 |
| es | A1 | 10 units | done | done | 240 clips | 54 of 60 | v2, 2026-12-27 |

A2 and B1 have a curriculum only (`drafts/<language>/curriculum.json`).

## Pictures still to make

- [ ] `de.a1.flohmarkt`, `de.a1.ausflug`, `de.a1.sonntag`
- [ ] `es.a1.metro`, `es.a1.autobus`, `es.a1.tren`

They wait for the Codex quota. `tools/lesson_pictures.py LANG A1` makes only the missing ones. The level is already published (`tools/publish_level.py LANG A1 --pictures-later`); commit the new pictures under the same names, no new pack version is needed.

Pictures with a small fault, good enough to keep: `es.a1.merienda` 1 (a cup in front of Dani, who dislikes hot chocolate), `es.a1.foto` 2 (the grandmother wears glasses only here).

## Audio to listen to

Whisper heard something else; several are only spelling: `de.a1.buchstabieren` t2, `de.a1.abholen` t3, `de.a1.fahrkarte` t4 and t7, `de.a1.ausflug` t4, `es.a1.apellido` t4, `es.a1.abuelos` t3, `es.a1.morning` t8.
