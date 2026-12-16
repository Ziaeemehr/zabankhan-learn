# English A1 unit 3 review — At a Café

Date 2026-12-15. Status: machine-validated draft for owner review.

- Unit SHA-256 `55894feddc10eac3fb2901213f36e9659a3a8988d0757e02e1bb6777adb906ca`.
- Temporary three-unit pack SHA-256 `35ea3fe0951489104842398a82c3a9dde3f347a132787a29ea7cb3268671b44c`.
- Draft and reviews used GPT-6 Luna with low reasoning effort. The three roles ran in separate contexts. These are same-family model reviews.
- The development pack contains 3 units, 6 lessons, 30 exercises and 6 listening activities. Both the Python validator and Android unit tests using the app's pack decoder passed. The published catalog and Android Debug v2 bundle remain on units 1–2.

## Blind correctness

All 12 solved answers match the key. After feedback-only polishing, the blinded JSON was byte-for-byte identical to what the reviewer received. The reviewer marked its own output task blocked because it expected to save a file, but the complete answer set was returned and verified against the draft.

Review quiz: **b — Coffee and a cookie**  
Assessment quiz: **b — Six dollars**

Ordering lesson: q1 **b**, q2 **a**, q3 **a**  
Reorder q4: **Can I have a coffee, please?**  
Listening: **a — A small coffee and a cookie**

Price lesson: q1 **b**, q2 **a**, q3 **b**  
Reorder q4: **How much is it?**  
Listening: **a — Six dollars; she gives ten.**

**BLOCK** — I read the full `unit.json` and solved all 12 items, but found no execution tool or answer-file format in this workspace, so I couldn’t save the answers.

## Adversarial review

Earlier rounds identified the wrong name in the payment feedback, the underspecified question about Alex's order and the price question's missing quoted evidence. These were fixed and rechecked. The final reviewer flagged a possible loss of serving nuance. In the actual order, «یک قهوه» preserves the singular order, and the explicit serving explanation appears in the grammar tip and article feedback; «قهوه» on its own is the vocabulary gloss for the uncountable noun.

BLOCK: `coffee` maps to the uncountable coffee as a drink, so “a coffee” means a cup or serving of coffee. The exercise feedback says it means “a cup or serving,” but the vocabulary and dialogue translate it simply as “قهوه,” which omits that serving meaning. The intended meaning is clear in context; the translation is incomplete.

No other factual errors, valid alternatives, or demonstrable mistranslations found. I read the full `unit.json` and saved no files.

## Pedagogical review

The cited `be-verb` link resolves to an existing A1 grammar note; the question with “That is six dollars” practices the linked point. The ordering audio selection includes `t3`, which says “And a cookie.” The payment selection includes both `t2` and `t3`, which state six dollars and ten dollars respectively. The change turn is outside that listening excerpt and the question does not ask about change. Legacy `Fr` JSON keys carry target-language English under the existing pack schema.

## BLOCK — required corrections

- **[unit.json](/tmp/zk-en-a1-u3-review.2m1Kmb/r7-pedagogy/unit.json): broken grammar link.** The price lesson links to `be-verb`, but its grammar tips include only `wh-questions`. Add the missing `be-verb` tip or remove the link; as written, learners may be sent to a topic that is not explained here.
- **[unit.json](/tmp/zk-en-a1-u3-review.2m1Kmb/r7-pedagogy/unit.json): price listening isn’t fully grounded.** It asks how much cash Mia hands over, but the selected listening turns are `t1`–`t3`, which omit the server’s change response. The answer “she gives ten” is inferable from those turns, but the dialogue’s explanation of the transaction is cut off. Include the relevant remaining turn(s) or keep the question to the price and payment amount explicitly stated.
- **[unit.json](/tmp/zk-en-a1-u3-review.2m1Kmb/r7-pedagogy/unit.json): ordering dialogue is incomplete for its listening prompt.** The prompt asks what Alex orders, but the selected turns stop before Alex finishes ordering; they include the coffee and size, not the cookie. Include `t3` in the listening turns.

## Optional improvements

- `titleFr`, `objectiveFr`, `promptFr`, `canDoFr`, and checklist fields contain English. That may be intentional for English-learning instructions, but the unit’s metadata consistently calls these fields `Fr`; verify the intended display language.
- The production prompts are understandable in Persian and the sample answers use expressions taught in the unit. Adding a simple price to the price-production sample could make the requested payment exchange easier to model for beginners.

Reviewed the complete `unit.json`. No files were changed.

## Pending

The language checks above are documented with adjudication against the exact content. The external source check and owner approval remain pending. The dialogues are original. No audio was produced. Do not publish this unit until the content review gate is closed.
