# Label checks (counts)

Two checks of the answer keys, both made before the lock and the one scored read. Each was done by an AI that had only `LABELING.md` and the messages, never the keys. A field is one part of one label: a fact's line, words, value, sure flag or kind; a row's state, type, start date or email; an answer's ask and status. A label found by only one side counts as one field that does not agree.

## 1. Twenty messages drawn at random from the keyed clients

| Message | Fields agreeing | Fields compared |
|---|---|---|
| D01 M3 | 114 | 120 |
| S01 M4 | 3 | 7 |
| S01 M5 | 38 | 50 |
| S02 M1 | 44 | 57 |
| S03 M3 | 129 | 140 |
| S04 M1 | 35 | 42 |
| S05 M1 | 44 | 51 |
| S05 M3 | 160 | 184 |
| S06 M4 | 22 | 24 |
| S08 M2 | 58 | 76 |
| S09 M4 | 59 | 71 |
| S09 M5 | 6 | 10 |
| S10 M5 | 30 | 33 |
| S14 M2 | 31 | 56 |
| S18 M5 | 12 | 12 |
| S19 M5 | 12 | 12 |
| S20 M5 | 40 | 41 |
| S21 M4 | 55 | 65 |
| S22 M1 | 17 | 25 |
| S22 M3 | 173 | 182 |
| **Total** | **1,082** | **1,258** |

The 176 fields that did not agree came from 61 labels that differed (one differing label, such as a fact one side left out, can hold several fields). Each of the 61 was judged from `LABELING.md` alone, with the two labels shown in a shuffled order so the judge did not know which was the key:

- the key was wrong: 3 (the Section 125 quote in S06 M4, S01 M5 and S22 M3 took more words than needed to state the answer; fixed, logged in `key-changes-before-lock.md`);
- the other AI was wrong: 49;
- the rule did not say: 9 (the key was left as it was; the four points are how much of a group-number line to quote, which words show a census arrived, which line answers a team-list ask, and whether call notes that pass on a client's promise count as an answer).

## 2. The eight clients written by another company's AI (O01 to O08)

Their keys were written by that AI. A separate AI then labeled the same clients again from `LABELING.md`, without seeing those keys. Agreement before any difference was resolved:

| Client | Fields agreeing | Fields compared |
|---|---|---|
| O01 | 138 | 173 |
| O02 | 134 | 204 |
| O03 | 176 | 284 |
| O04 | 175 | 218 |
| O05 | 225 | 258 |
| O06 | 227 | 270 |
| O07 | 194 | 290 |
| O08 | 217 | 256 |
| **Total** | **1,486** | **1,953** |

Each difference was then resolved from `LABELING.md`, and the resolved keys are the ones in `tests/keys/scored/`.
