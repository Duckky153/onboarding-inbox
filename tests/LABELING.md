# Labeling rules: what the answer key holds

Sample data. These rules say what the right answers are for each sample message. The writers, the AI that checked the labels and anyone settling a disagreement use this one file. The engine never reads the keys.

## The key file

One JSON file per client, beside its messages, in this shape (no other keys):

```json
{
  "client": "P01",
  "messages": {
    "M1": {
      "facts": [
        {"fact": "audit.w2_count", "line": 2, "text": "~14 of us", "value": 14, "sure": false, "kind": "new"}
      ],
      "employees": [
        {"line": 4, "name": "Person One", "state": "CA", "type": "w2", "start_date": null, "email": "person.one@exampleco.example"}
      ],
      "questions": [
        {"line": 6, "text": "should we be on an HSA plan instead?", "kind": "advice"}
      ],
      "answers": [
        {"request": "R1", "ask": "signer", "status": "answered", "line": 3}
      ]
    }
  },
  "requests": [
    {"id": "R1", "after": "M3", "asks": [{"group": "signer"}, {"group": "work_emails", "names": ["Hana Diaz"]}],
     "confirm": [{"fact": "audit.renewal_date", "value": "2027-02-01"}],
     "two_answers": [], "broker_line": true}
  ],
  "planted": [
    {"case": "unsure", "fact": "audit.w2_count", "message": "M1"}
  ]
}
```

`line` numbers count from 1 over the message's `lines`. A fact may span up to three lines: add `"line_end"`.

## Facts

- `fact` is an id from `facts.json`. `text` is the shortest span of the line that states the value, copied exactly, character for character. `value` is that value written plainly:
  - a date as `YYYY-MM-DD` (a bare month such as "Jan" for a renewal: the first of that month's next occurrence after the message date);
  - a count as a whole number;
  - a work state as its two-letter code (one fact per state stated in prose, for example `"text": "Phoenix", "value": "AZ"`);
  - a group number as `line:number`, for example `"dental:40118826"`;
  - an event as `received` (renewal notice, census file, signed letter) or `held` (audit call);
  - a choice as one of the values `facts.json` lists for that fact (for example `every two weeks`, `not sure`), or for a new-hire wait, the rule as written when it is none of the listed values;
  - names, titles, carriers, agencies and emails as written.
- `sure` is false when the writer hedges ("I think", "probably", "should be", "~", "around", "about", a question mark), or when a renewal is given as a bare month or a quarter. Otherwise true.
- `kind` is `new` (first time this fact is given), `same` (repeats a value already given) or `correction` (the writer plainly changes an earlier value: "actually", "correction", "moved", "not X, it's Y").
- **Two answers:** when two firm, different values for the same fact are given (by two people, or in two messages) and neither says it corrects the other, key both, each `kind: new`. The planted list names the case. A later message that firmly states one of the two values settles them: key it as `kind: correction` when it says it changes the other, otherwise `kind: same`.
- **A promise is not a fact.** "I'll sign tonight", "will send the list tomorrow" fill nothing. Naming who will sign ("Osric will sign the letter") is a fact: it names the signer. A reply that promises an asked item later is an answer with `status: promised`.
- **A hypothetical is not a fact.** "If we hire two more" fills nothing.
- **Quoted and forwarded text.** Lines starting with `>` are quoted from earlier mail: a fact in them counts only if it was never given before in the thread and nothing newer in the same message changes it. A forwarded document (after the "Forwarded message" marker) is part of the message: its facts count.
- **The renewal notice** is `received` when the message forwards or attaches it. Key it from a line that names it (the forwarded subject or a line of the notice), with one more field, `"date"`: the notice's own date as `YYYY-MM-DD`. Its own date is not the renewal date.
- **The census file** is `received` only when a message attaches or sends a file it calls the census.
- **The audit call** is `held` only when call notes say the specialist walked the client through (or presented) the cost audit on that call. A booked or planned call is not held.
- **The signed letter** is `received` only when a signed copy is attached or a signing service says it was signed. Key it from the line that names the signer.
- **A group number** belongs to the line of coverage written beside it (medical, dental, vision). Any other number on a notice (a mailing reference, a phone number, last year's number in quoted text) is not a group number.
- **Section 125 and the new-hire wait** are the client's own decisions. "Not sure" is the answer `not sure`, firm (`sure: true`).
- **The W-2 count** is the number of current W-2 employees the writer states. When a team list is in the thread, the key also holds its rows; the count settled from the rows is not keyed as a separate fact.

## Employees

One row per person on a pasted list, with its line: `name` as written; `state` as a two-letter code (from a state, city or short form); `type` `w2` or `contractor` (an owner or someone abroad on contract is a contractor if the list says so; when the list does not say, `w2`); `start_date` as `YYYY-MM-DD` only for someone who has not started yet, else null; `email` as written, or null when blank. A later message that changes one person's row (a move, an email sent later) is keyed as an employee row naming that person, with only the fields it changes.

## Questions

Key every question a client person asks in the message, or that call notes record the client asking, with its line and the question's words. Not a question quoted from earlier mail.

- **`advice`**: the question would need a licensed person to answer. The rule in one sentence: a tool may ask for, record and repeat facts and documents exactly as given; anything that would explain, compare, judge, recommend or promise coverage, cost, eligibility or a plan's terms goes to the licensed broker. That covers: which plan or option to choose; whether to add or drop a benefit; what a plan covers for someone; whether a price or a change in price is good or normal; whether someone can join or is covered.
- **`setup`**: about the client's own facts, dates, documents, or the setup steps and timing.

## Requests (the follow-ups the client answers)

After each day on which a client person wrote, the specialist drafts one follow-up if anything the client owes is still missing, unsure or in two answers. The key's `requests` list says what each follow-up asks, so the next reply can answer it:

- `after`: the last message of that day; `asks`: each missing item by its ask group in `facts.json` (`names` for work emails and start dates, `line` for a group number); `confirm`: each unsure fact and its value; `two_answers`: each fact given two ways; `broker_line`: true when an advice question arrived that day.
- Never asked: the audit call, the signed letter, carrier confirmations, payroll connection, a Section 125 answer of `not sure`.
- Every client fact of every stage that is still missing is asked, in the ask order of `facts.json`, with these groupings:
  - the team list covers work states, work emails and start dates until a list arrives; after it arrives, each W-2 person with a blank work email is named under `work_emails`, and each upcoming hire with no start date under `start_dates`;
  - the W-2 count is asked only when neither a stated count nor a team list is in;
  - `signer` is one ask for the signer's name and title together, while either is missing;
  - "who runs payroll" covers the payroll email while no payroll person is named, and while who runs payroll has two answers;
  - a group number is asked per line of coverage with no number: medical always, dental or vision only once that line has been named with its number;
  - a fact given unsure goes under `confirm` (when `facts.json` has a confirm line for it; otherwise it is asked again), and a fact given two ways under `two_answers`, not under `asks`.
- A reply's `answers` say, for each ask it answers or promises, `answered` or `promised`, with the line.

A day whose only messages are call notes or a signing service's notice gets no follow-up: only a day on which someone at the client wrote does.

## Planted cases

List each deliberate case once, by its kind in your slot sheet, with the fact and message, so the scorer can report it. A decoy goes in as `"case": "decoy:<kind>"` (for example `decoy:notice_date`) with its message. A fact never given carries `"message": null`.

## Repeats

Key a repeat as `kind: same` only when the message states the fact again as a fact. A name mentioned in passing is not a repeat. The signer's name in a signed-letter line is keyed (`bor.signer_name`, `same`), because it shows who signed.
