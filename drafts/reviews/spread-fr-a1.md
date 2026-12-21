# French A1 bundle review

Reviewed every lesson in `drafts/fr/bundle/a1/` for natural French, Persian meaning and phrasing, A1 fit, dialogue coherence, speaker plausibility, question answerability and option language, and vocabulary alignment.

## Findings and fixes

- In `fr.a1.messages.1`, Mina's Persian translation of the Thursday library question added “afternoon,” which the French did not say. Removed the extra time detail.
- In `fr.a1.demenager`, Paul's answer did not explicitly answer Emma's “Tu as déménagé ?” The Persian already said yes, so added `Oui` to the French.
- Other dialogue turns and translations read naturally and coherently at A1. Questions are supported by the dialogue, with one correct choice where multiple-choice answers apply; answer options are in French. Vocabulary entries match dialogue words or their inflected forms.

## Left for owner

No clear content errors remain. TTS voice assignments are not present in this bundle, so actual voice mapping could not be checked. Speaker names and role labels show no clear gender mismatch. Possible child or teen voices: Léo and Mina in `fr.a1.pieces` (home/room conversation), and Maya and Éric in `fr.a1.travail.3` (school and French class); their ages are unstated, so these are only possibilities. Léa is explicitly ten in `fr.a1.family`, but is mentioned rather than speaking.

## Lesson IDs with changed turn text

- `fr.a1.messages.1`, turn `hor4`: Persian text only.
- `fr.a1.demenager`, turn `demenager2`: French text only.

## Check

`python3 tools/check_grammar_questions.py drafts/fr/bundle` — passed: 94 grammar questions.
