# Decisions

## What the page is for

- **Built around the four onboarding stages on Spine's startups page.** The engine fills in the facts for each stage, so the page shows those four stages and their day tags, and the rest of the screen is the message and what was found in it.
- **Only code writes to clients.** The one AI step reads a message and points at lines. Every follow-up is put together by code from fixed sentences, because in this field a loosely worded sentence can read as advice.
- **Every fact points at its line.** Code refuses any fact whose words are not on the line it names, word for word. A visitor can click a stage, then a fact, and see the message and the line it came from.
- **Plan questions go to a licensed broker untouched.** Which plan to pick, what a plan covers and who can join are a licensed person's calls. When the AI is unsure whether a question is one, it goes to the broker. The broker gets the question in the client's words, from the start of its sentence to its question mark.
- **Nothing moves without Approve.** The specialist approves each message's facts and each follow-up. Approve changes the page only.

## The rules

- **A stage turns green only when something happens.** Facts alone never finish a stage: the audit stage waits for call notes saying the audit call was held, and the letter stage waits for the signed letter, signed by the person on record.
- **Unsure facts wait.** "~14", "renews in Jan, I think" and a bare month wait to be confirmed, and the next follow-up asks to confirm them.
- **Two answers, nothing picked.** Two different firm answers are both kept until the client settles them. A correction replaces the earlier value and keeps both lines; a stated W-2 count that differs from the team list's rows stays as two answers, because the count is taken from the rows and the specialist should see both.
- **Counts come from rows.** Once a team list arrives, the W-2 count is counted from its rows by code, never taken from a number the AI gives. If the list has a line the AI returned no row for, or a row whose type is unclear, the count waits to be confirmed.
- **A team list is told by its shape.** Two or more lines, each with a person's name and at least one more short field set apart. Names mentioned in passing in an email are not a list, and two or three rows are not the team list when the client has said there are fourteen people.
- **Promised items are not chased as new.** When the client has said they will send something, the next two follow-ups say the specialist will watch for it instead of asking again as if it were new.
- **No amounts anywhere.** No prices, rates, contributions or plan names are read or shown.

## The AI step

- **One model, on a flat-rate plan.** No pay-per-call key; each call runs from an empty folder with no settings and no tools.
- **One revision on practice.** The instructions were changed once, from what a practice read showed, before anything was locked.
- **Keyword rules for comparison.** Plain rules written from the same labeling rules, without seeing any message, then given one practice revision of their own.

## The look

- **Spine's look, without its logo.** Measured from its public pages: the plum and cream colors, the warm off-white background with white rounded panels, the four-stage tracker with day tags and round checks, the found facts with a check each and an Approve button. Figtree stands in for its own fonts. The four stage names and day tags are quoted from its startups page, because the page is built around them, and the button keeps the word Approve. No logo, portraits, sample names or other panel words.
