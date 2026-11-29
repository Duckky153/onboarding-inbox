# Writing rules for the sample messages

Sample data. Every company, person, carrier, agency, number and message in this folder is made up.

These rules say how the messages look and sound. They hold no list of tricky cases: each writer chooses how a message is messy, inside these rules.

## The situation

A small California startup (2 to 50 W-2 employees) already has group health plans through a carrier and a current broker. It is moving to a new benefits broker. The broker's onboarding has four stages, named as in `facts.json`. The client's people write to the broker's onboarding specialist: a kickoff email, forwarded documents, a pasted team list, replies, quick chat questions. The specialist writes short call notes after calls. A signing service sends a notice when the broker of record letter is signed.

Not in this sample: companies with no plans yet, companies leaving a PEO, life or disability plans.

## The client file

One JSON file per client, written in this shape (no other keys):

```json
{
  "client": "P01",
  "set": "practice",
  "note": "Sample data. Every company, person, number and message here is made up.",
  "company": "Example Co",
  "domain": "exampleco.example",
  "day0": "2026-10-05",
  "contact": "First Last",
  "specialist": "Lucy",
  "messages": [
    {
      "id": "M1",
      "kind": "kickoff",
      "channel": "email",
      "from_name": "First Last",
      "from_email": "first@exampleco.example",
      "role": "client",
      "to": "you",
      "cc": ["Second Person"],
      "date": "2026-10-05T09:40",
      "subject": "Getting started",
      "attachments": [],
      "lines": ["Hi there,", "..."]
    }
  ]
}
```

- `kind`: `kickoff`, `notice_forward`, `team_list`, `call_notes`, `reply`, `question`, `signed_letter`, or `other`.
- `channel`: `email`, `chat`, `call_notes` or `esign`.
- `role`: `client` (anyone at the client), `specialist` (the call notes only) or `service` (the signing service only).
- `to` is always `you` for client messages (the onboarding specialist). `cc` lists full names, or is empty.
- `date` is local Pacific time, `YYYY-MM-DDTHH:MM`. Messages are in time order.
- `lines` are the message body, one string per line, exactly as a person would see it. No header lines in `lines`.
- `attachments` lists file names only (for example `census-oct.xlsx`, `BOR-letter-signed.pdf`). Attachments are never opened or quoted.

The broker's follow-ups are not in this file. They are written later by code. A client reply answers the follow-up its writer was told to answer (in the key), in the client's own words, and never quotes the follow-up.

## How each kind looks

- **Kickoff email.** The contact (usually the CEO or a founder) writes a quick, messy first email: shorthand, half sentences, an aside, sometimes a question. Some kickoffs are forwards of an older internal thread, with the older text quoted below.
- **Forwarded renewal notice.** A client person forwards the notice their current broker or carrier sent. Use this marker line, then the forwarded header lines, then the notice's text, all inside `lines`:
  `---------- Forwarded message ---------`
  `From: ...` / `Date: ...` / `Subject: ...` / a blank line / the notice text.
  The notice names the client company's legal name, the carrier, each line of coverage the client has with its group number, the renewal date, and often the new-hire waiting rule. It may hold a mailing reference, a service phone and the old broker's signature. It never holds prices, rates, percentages or plan product names; where a real notice would show figures, it says only that the details are in the attached renewal.
- **Pasted team list.** Pasted into an email or chat by whoever runs HR or ops. One row per person. Separators vary: tabs, commas, pipes, dashes or spaces. Columns vary and may be out of order: name, state or city, W-2 or contractor (or "1099", "employee", "FT"), start date for people who have not started, work email. Blanks happen. Contractors, people abroad and owners may appear. Never dates of birth, home addresses, salaries or ID numbers.
- **Call notes.** The specialist's own shorthand after a call: dashes, abbreviations, who said what. A question the client asked on the call is written down the way they asked it. If the specialist walked the client through the cost audit on the call, the notes say so in plain words, with no figures of any kind. If the broker of record letter was sent for e-signature, the notes say so.
- **Reply.** Short. Answers some of what the follow-up asked, sometimes all, sometimes promises the rest later, sometimes changes an earlier fact. Replies may quote earlier mail with `>` lines below the new text.
- **Chat question.** One or two lines from someone at the client.
- **Signed letter.** From `Signing service <no-reply@sign.example>`, channel `esign`, subject `Completed: Broker of record letter`, lines like `All parties have signed.`, `Signed by {full name} on {date}.`, `The signed copy is attached.` Attachment `BOR-letter-signed.pdf`. Or a client reply with the signed copy attached.

## Dates

Write dates the way people do, and vary them: `3/1/27`, `03/01/2027`, `March 1st`, `1 Mar 2027`, `2027-03-01`, `Mar 1`, `first of March`, `next Friday`, `the 1st`. A renewal date is always the first of a month. Every message is dated between 2026-09-08 and 2026-11-24, on a weekday, never on 2026-11-26. A forwarded notice is dated at least 60 days before the renewal date it names.

## Names, numbers and places

- Made-up people, companies, carriers, agencies and signing services only. Check that a name you invent is not a famous person or a real company you know of.
- Emails and websites end in `.example` (for example `name@company.example`). Phones are 555-0100 to 555-0199.
- Group numbers are made up: 6 to 12 letters or digits, one per line of coverage. A dental or vision line is named only on the notice, together with its group number. Medical is always a line.
- The client's payroll tool may be named as the client's own tool: Gusto, Rippling, Deel or ADP. It never writes a message and is never "connected".
- Most W-2 staff work in California, and the main office is in California. Out-of-state staff never work in New York or Texas.

## Never

- Any amount, price, rate, percentage, "%", "$", "savings", "discount" or "cost" figure. No plan product names (no "Gold PPO 500").
- Medical details, dates of birth, Social Security or tax numbers, member ID numbers, home addresses, salaries.
- Anyone on the broker's side giving advice about plans, coverage, prices or who can join.
- Saying a company is subject to COBRA or Cal-COBRA, or is a large employer.
- Em dashes. En dashes. Use a plain hyphen or a comma.
- British spellings (write "organize", "enroll", "color").
- A few status words the page itself must not use (the exact list is checked by `check_sample.py`).
- Any comment on the broker's own team or how it works.
- A real company, insurer, broker, payroll service other than the four named above, e-signature brand, school or famous person.

## Length

- Every message: at most 40 lines; at most 90 characters a line. A team list is always sent whole, in one message: at most 60 lines, rows at most 110 characters.
- A demo client message: at most 16 lines of at most 62 characters (the team list at most 18 rows).
