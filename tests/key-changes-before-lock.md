# Key changes before the lock

Every change to a key after its writer finished, before any AI read, with why. Keys never change after the scored read.

- 2026-11-25, demo D01, M1 question: the keyed question text started mid-sentence; widened to the whole question as written on its line (the label is the client's words, and the page shows it). No other field changed.
- 2026-11-25, practice P08, R2 and R3: the payroll email ask removed, by the rule now in LABELING.md (while who runs payroll has two answers, the two-answer question covers the payroll email). Practice key only.
- 2026-11-28, practice P10: the contact's last name Haverkamp renamed Trevaskis everywhere in the client and key (a real public figure shares the full name; found by the web name search). No label changed.
- 2026-11-28, demo D01: the payroll lead's last name Shah renamed Sadeghpour everywhere in the client and key (the exact full name belongs to a well-known writer; found by the web name search). No label changed.
- 2026-11-28, scored S06 M4, S01 M5 and S22 M3: the Section 125 fact's quoted words cut to the shortest span that states the answer ("yes", "no", "yes"), as `LABELING.md` asks. Found by the label check of 20 messages (`tests/label-checks.md`). The value did not change.
- 2026-11-28, scored O02, O03, O05 and O08: one made-up company or carrier name in each renamed everywhere in the client and its key, because a web search found a real company of that name. No label changed.
