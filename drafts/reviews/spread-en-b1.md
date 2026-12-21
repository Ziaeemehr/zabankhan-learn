# English B1 bundle review

- **Issues found:** One dialogue contradiction in `en.b1.bank-question-2`: the first turn said the card payment was declined, while the next turn said it was pending, not declined.
- **Fixed:** Changed the first turn to say the card reader showed the payment as pending and updated its Persian translation to match.
- **Left for owner:** No clear issues requiring follow-up. Speaker ages are not stated, but the reviewed dialogues present adult contexts; no possible child speakers identified.
- **Lesson IDs with turn text changed:** `en.b1.bank-question-2` (turn `t1`; English and Persian text).
- **Possible child speakers:** None identified.
- **Validation:** `python3 tools/check_grammar_questions.py drafts/en/bundle-b1` — `OK 149 grammar questions`. The checker requires the bundle directory argument; running it without one exits with an `IndexError`.
