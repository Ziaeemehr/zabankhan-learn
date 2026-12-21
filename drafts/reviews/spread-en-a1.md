# English A1 bundle review

Reviewed all 30 lessons in `drafts/en/bundle/a1` for English naturalness and A1 fit, Persian meaning/register, dialogue coherence, questions and answer options, vocabulary coverage, and speaker plausibility. The bundle-wide grammar-question checker passes.

## Issues found and fixed

- `en.a1.family`: q1’s excerpt started with an unrelated father exchange and then used “Her” without establishing its referent. Replaced the excerpt with Ben’s question about Nina’s sister and Nina’s complete answer. The keyed answer remains Ella.
- `en.a1.weather.rainy`: t2’s Persian translation of “it is windy too” («هوا باد هم دارد») was unnatural. Changed it to «هوا بادی هم هست».

## Changed turn text

- `en.a1.weather.rainy`, t2: Persian translation only. No English turn text changed.

## Possible child speakers and TTS voices

- `en.a1.intro`: Leo (10) and Ava (9) are explicitly children. Their manifest voices are Andrew Chipper+3 and Sofia Hellen+3.5, respectively.
- `en.a1.work-study-classroom`: Ava and Ben are likely children because they discuss their English class and teacher. The assigned voices are Daisy Studious and Andrew Chipper.
- `en.a1.free-time.hobbies`: Maya and Sam may be children; they discuss activities after school and playing with a sibling. Their assigned voices are Ana Florence and Damien Black.

The named speakers’ voices in the available English A1 audio manifests match their apparent genders; no clear gender mismatch found. The classroom and after-school lessons may need child-voice review by the audio owner.

## Left for owner

- Confirm whether the classroom and after-school speakers should use child voices; the text suggests children, but does not state their ages.
- `en.a1.objects.q2` repeats selected dialogue excerpts and asks about ownership. Its answer is clear, but the stimulus is clumsy and could be shortened by the owner.

## Proof

`python3 tools/check_grammar_questions.py drafts/en/bundle` → `OK 123 grammar questions`.
