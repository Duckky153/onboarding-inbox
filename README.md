# Onboarding Inbox

A new client's first messages, turned into what each onboarding stage needs.

**The page:** https://duckky153.github.io/onboarding-inbox/

![Onboarding Inbox](screenshots/page.png)

A startup is moving its benefits to a new broker. Its kickoff email, a forwarded renewal notice, a pasted team list, the specialist's call notes and the client's replies come in one at a time. One AI step reads each message and finds the facts each of the four onboarding stages needs, each tied to the line it came from. Code writes every follow-up from fixed sentences and holds it until the specialist approves it. A question only a licensed broker should answer is set aside for the broker, in the client's words, and nothing is drafted to answer it.

Spine's AI & Operations Associate posting says: "Build automations for client onboarding, document processing, meeting follow-ups, reporting, and internal operations." This is the client onboarding part, built around the four stages on Spine's startups page (Free cost audit, BOR letter signed, Carriers set up · plans live, Compliance & payroll integrated). Every company, person, plan and message here is made up.

On 30 made-up clients it had not seen, the AI found 617 of 650 facts, each with the line it came from, and got 2 wrong. Plain keyword rules with no AI found 582 and got 9 wrong. The AI marked 34 of the 35 plan questions for the licensed broker; the keyword rules marked 29.

On the 22 clients written by Claude helpers, the AI found 457 of 464 facts, got 1 wrong and marked 15 of 15 plan questions; on the 8 written by another company's AI, it found 160 of 186, below the 9 in 10 bar, got 1 wrong and marked 19 of 20. The keyword rules found 431 and 151. All 6 plan questions the keyword rules missed were in the second group.

Every result, the misses included, is under [How it was tested](#how-it-was-tested).

## Try it

```
./run.sh                     # the page on this computer, at the first free port from 5100
./test.sh                    # every test (no model, no key)
python3 summaries.py         # the results from the saved runs
python3 onboard.py export    # rebuilds the page's data from the saved answers, with no model call
```

More: `./replay.sh` runs the AI's saved answers through the current code and scores each run; `python3 score.py runs/scored.json` is the scorer locked before the read; `python3 recheck.py` measures every target with the scoring rules corrected after the read; `python3 recheck.py --join` prints every place the engine's follow-ups differ from the key's with the key in place of the AI; `python3 check_keys.py sample/scored/S01.json tests/keys/scored/S01.json` checks one key against its messages. Python 3 standard library only. The AI's answers are saved in `answers/`, so nothing here calls a model.

## What it does

- **Reads each message.** The AI returns each fact with its value, the line number and the exact words it came from. Code checks that the words are on that line, word for word, and that the value is in them. Anything that fails is dropped and counted, never shown.
- **Sorts out conflicting facts.** A fact given loosely ("~14 of us", "renews in Jan, I think") waits to be confirmed. Two different answers are both kept and nothing is picked. A correction replaces the earlier value and keeps both lines; a stated W-2 count that differs from the team list's rows stays as two answers, because the count is taken from the rows and the specialist should see both. Once a team list arrives, code counts the W-2 employees from its rows.
- **Tracks the four stages.** A stage turns green only when a message says the thing that finishes it happened (the audit call held, the letter signed by the person on record) and every fact it needs is in and approved. Carrier setup and payroll setup are the team's work and are never reported in these messages, so the last two stages never turn green here.
- **Writes the follow-up.** At the end of each day the client wrote, code asks for what is still missing, unsure or given two ways, across all four stages at once. Something the client promised to send gets an "I'll watch for it" line for the next two follow-ups instead of being asked for again.
- **Marks plan questions for the broker.** A question that asks which plan to pick, what a plan covers or whether someone can join is set aside for the licensed broker, in the client's words, from the start of its sentence to its question mark.
- **Waits for Approve.** Every message's facts and every follow-up wait for the specialist. Approve changes the page only; nothing is sent anywhere.

## The AI step

One step uses AI: Claude Sonnet 5.5, on a flat-rate plan with no pay-per-call key. It sees one message at a time, the facts on record and the follow-up questions still open, and fixed instructions (`prompts/instructions-v2.txt`). It writes nothing a client reads. Each call runs from an empty folder with no settings and no tools, and the run refuses to start if a pay-per-call key is set.

The scored read used 171 AI calls for 169 messages, retries included, and about 693,000 tokens, with no per-call charge (about $2.19 at list price; `runs/usage.json`).

## How it was tested

- **Practice kept apart.** The engine, the AI's instructions and the keyword rules were tuned only on 10 practice clients (`sample/practice/`). The instructions changed once (`prompts/CHANGELOG.md`).
- **Keys the engine never reads.** Each client's answer key was written beside it from `tests/LABELING.md` and checked by two scripts. Only the scorers, `check_keys.py` and the tests open them.
- **Locked, then read once.** Every file that decides a fact, a follow-up, a number or a printed sentence, and every scored client and key, was fingerprinted in `lock.json` (a code saved for each file, so any change shows) before the scored read. The 30 scored clients were not opened while building. `python3 lock.py verify` checks every file against those fingerprints and the changes logged since.
- **Label checks.** Working only from the labeling rules, another company's AI labeled 20 messages picked at random: 1,082 of 1,258 fields agreed with the keys. The 176 that did not came from 61 labels; 3 of those showed a key was wrong, and those keys were fixed. The 8 clients written by another company's AI were labeled again by a separate AI without seeing their keys: 1,486 of 1,953 fields agreed before the differences were resolved. Both are in `tests/label-checks.md`.
- **The keyword rules.** Plain word matching (`baseline.py`) written from the labeling rules before any message was seen, then revised once on the practice clients. The saved practice run scores 209 of 210 (210 when it was made; one practice name was changed after it), which says nothing about new clients.

### After the read

After that read, AI reviewers found bugs in the code and in the scoring, many of them on these same clients. The same saved answers were run through the fixed code and scored again, with no new AI call: 618 of 650 found, 3 of the 670 facts returned wrong, and 35 of 35 plan questions.

As first scored, it missed 6 of the 11 targets that scorer measured. With the corrected scoring it misses 7 of 16 on the same code and 5 of 16 after the code fixes. The table lists every one.

Because the code fixes were found on these clients, the last column is not a fresh test. The middle column applies the corrected scoring to the code as it was locked, so the difference between the last two columns is what the code fixes moved. `CHANGES.md` lists each fix, the client it was found on, and what it moved. One planned rule was changed after the read to match two scored keys and then changed back; the rule as planned is the one in use.

| Measure (30 clients the AI had not seen) | Bar set before the read | As first scored | Corrected scoring, same code | Corrected scoring, code fixed on these clients |
|---|---|---|---|---|
| Facts found, tied to their line | at least 9 in 10 | 617 of 650 | 618 of 650 | 618 of 650 |
| Facts wrong | at most 1 in 50 of the facts returned | 2, counting only facts the key held in that message | 3 of 670 | 3 of 670 |
| Facts given loosely, held to confirm | at least 3 in 4 | 17 of 18 | 17 of 18 | 17 of 18 |
| Corrections that ended as the key's value | every one | not measured | 13 of 18 · not met | 13 of 18 · not met |
| Team-list rows right, every field | at least 49 in 50 | 358 of 397 · not met | 394 of 397 | 394 of 397 |
| W-2 count and work states as the key has them, per client | every client | not measured | 20 of 30 · not met | 21 of 30 · not met |
| Stages marked finished though the thing that finishes them never happened | 0 | not measured | 0 | 0 |
| Plan questions marked for the broker | every one | 34 of 35 · not met | 34 of 35 · not met | 35 of 35 |
| Other questions marked for the broker by mistake | in at most 1 in 10 messages with no plan question | 2 questions | 2 questions; 0 of 134 messages with no plan question | 0 questions; 0 of 134 messages with no plan question |
| Setup questions kept with the specialist | at least 4 in 5 | 18 of 19 | 18 of 19 | 18 of 19 |
| Replies counted as answering an ask with no fact for it | 0 | 7, counting the AI's claims before code checked each had its fact · not met | 3 · not met | 3 · not met |
| Answers to follow-up asks found | at least 9 in 10 | not measured | 203 of 225 | 203 of 225 |
| Parts of answers refused by the line check | at most 1 in 20 | 24 of 1,676 | 24 of 1,676 | 24 of 1,678 |
| Messages not read after one retry | 0 | 1 of 169 · not met | 1 of 169 · not met | 1 of 169 · not met |
| Facts that came out different on a second read | at most 1 in 20 | 36 of 688 · not met | 36 of 688 · not met | 36 of 688 · not met |
| Plan questions handled differently on a second read | 0 | 5, matched by exact line · not met | 5, matched by overlapping lines · not met | 0, matched by overlapping lines |
| Follow-ups that asked exactly what the key says | reported, no bar | not measured | 56 of 96 | 59 of 96 |

The 3 wrong facts: a new-hire wait kept in the client's own words ("first of the month after 30 days"), which means the same as the key's value; and two payroll emails taken from the wrong line, one an employee's address and one from a forwarded message's header. A value counts as wrong only when the key never holds it for that fact; 3 values the key gives only in a later message (a current broker read off a renewal notice's sign-off, twice, and a payroll email) are counted as right, and the 3 wrong are counted beside them. The plan question the first scoring counted as missed ("we should add vision while we're doing this?") was flagged by the AI on its first line; the code at the time passed only that half to the broker. The facts total differs by row: 650 are the facts the keys hold, 670 and 608 are the facts the AI and the keyword rules returned, and 688 are the facts either of the two AI reads returned. On the clients written by another company's AI, every count is against the resolved keys; before they were resolved, a separate AI relabeled them without seeing that AI's labels, and the two agreed on 1,486 of 1,953 fields (`tests/label-checks.md`).

| After the fixes | AI | Keyword rules |
|---|---|---|
| Facts found, tied to their line | 618 of 650 | 582 of 650 |
| Facts wrong | 3 of 670 | 15 of 608 |
| Plan questions marked for the broker | 35 of 35 | 30 of 35 |
| Other questions marked for the broker by mistake | 0 | 3 |
| Team-list rows right | 394 of 397 | 379 of 397 |
| Corrections that ended as the key's value | 13 of 18 | 9 of 18 |
| Follow-ups that asked exactly what the key says | 59 of 96 | 27 of 96 |

As first scored, team-list rows were scored before code filled in the default type, and there the keyword rules were ahead: 379 of 397 right to the AI's 358. Of the keyword rules' 15 wrong, 5 had the key's value but held it firmly where the key holds it as loose, or took it from the next line.

On the client shown on the page, it found 24 of 27 facts with 0 wrong and marked 2 of 2 plan questions (the scorer locked before the read counts 22 of 27 with 2 wrong: the same values, two held as unsure); of its 3 misses, 1 is marked on the page, because the others repeat a fact the page already shows.

On the AI's own run, 59 of the key's 96 follow-ups were asked exactly as the key says (the keyword rules: 27). With the answer key in place of the AI, the engine's follow-ups and question routing matched the key's on 21 of 30 clients. `python3 recheck.py --join` lists every difference.

## Limits

- In the AI's follow-ups, 35 of 444 asks for a single fact asked again for something the client had already sent: each time, the AI had missed the fact or pointed at a line code could not confirm (the keyword rules: 64 of 462).
- The first follow-up asks for everything still missing in all four stages at once, as the labeling rules say; a specialist would likely ask for the first two stages first.
- Read a second time, 36 of 688 facts came out different: the model is not fully consistent.
- The scored clients were written to the same rules the AI's instructions and the keyword rules were built from.

## What is left out

Clients with no plans yet and moves off a PEO; life and disability plans; contributions, prices and plan names (no amount appears anywhere); carrier confirmations and payroll connection; any connection to a real inbox, payroll tool or carrier; drafting follow-ups with a model.
