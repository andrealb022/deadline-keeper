---
name: deadline-keeper
description: Turns personal documents (ID, licence, car papers, bills, receipts, subscriptions) into a calendar file of deadlines with reminders, computing implicit dates from official rules.
license: MIT
compatibility: Requires Python 3.11+ (standard library only, no network access).
---

# Deadline Keeper

Read the person's documents, collect the dates and facts in them, and turn
them into an `.ics` calendar with a reminder before every deadline. The
engine also works out deadlines that are not printed anywhere, such as the
next vehicle inspection or an ID card that expires on a birthday, from rule
packs with official sources.

Use it when someone wants to keep track of renewals, expiry dates, tax dates,
subscriptions or contract notice periods, or shares documents and asks
"when does this expire?" or "what do I need to remember?".

## What you work with

- `scripts/deadlines.py`: the engine (Python 3.11+, standard library only,
  no network). Run it from this skill's folder.
- `rules/`: rule packs. `core` works everywhere, `eu` adds EU rules, `it`
  is a full pack for Italy. Run `python3 scripts/deadlines.py --check` to list them.
- `references/facts.md`: the input format. **Read it before writing facts.**
- `references/adding-a-country.md`: only if someone wants to add a country.

## Workflow

### 1. Collect the documents

Read every file the person shared (PDFs, photos, screenshots, pasted emails).
If they shared nothing, ask what they want to track and offer a short list:
ID and passport, driving licence, vehicle, home and taxes, subscriptions,
contracts, recent purchases.

Settle the country first: it decides the rule pack. Infer it from the
documents. Ask only if they are mixed or unclear. For vehicles in Italy you
also need the region.

### 2. Write the facts file

Write `facts.json` in the working folder, following `references/facts.md`.

- Copy dates exactly as printed. Convert to `YYYY-MM-DD`.
- Use a short, human `label` for each item ("Fiat Panda", "Passport").
- **Never write plates, document numbers, tax codes, IBANs, card or policy
  numbers**, not even in labels or notes. The engine masks them as a safety
  net, but the rule is yours to keep.
- Yes/no facts (`pays_imu`, `files_730`, `rai_exemption`) come from the
  person, not from guesses.

To see which facts each rule uses, run
`python3 scripts/deadlines.py --needs IT` (or another country code).

### 3. Run the engine

```bash
python3 scripts/deadlines.py facts.json --out deadlines.ics
```

Add `--lang en` (or another language) if the person writes in a different
language from the country's. The JSON report on stdout contains:

- `deadlines`: every date, with `status` (`upcoming`/`overdue`),
  `days_left`, `confidence`, notes and sources
- `missing_facts`: rules that apply but need a fact you don't have
- `warnings`: items no rule handles, dropped sensitive fields, bad dates

### 4. Fill the gaps in one message

If `missing_facts` is not empty, ask for all of them in **one** message,
grouped by item, most important first, and say what each answer unlocks
("your birth date lets me compute when your ID card expires"). Make clear
that "I don't know" is fine. Update the file and run the engine again. Don't
ask twice for something the person skipped.

### 5. Present the result

Lead with what needs attention:

1. **Overdue** items first, clearly flagged (they are not in the calendar).
2. A table of the next deadlines: date, what, days left. Mark `medium`
   confidence with "check the date" and `check` with "local rules may
   differ".
3. Further deadlines briefly, or "and N more in the calendar".

Then deliver `deadlines.ics` and say in one line how to import it: Google
Calendar → Settings → Import; Apple Calendar → File → Import; Outlook →
Add calendar → Upload from file. Suggest a dedicated calendar ("Deadlines")
so it can be removed or replaced in one go. Re-running with new documents
keeps the same event IDs, so calendars that support updates replace events
instead of duplicating them.

Keep sources available but out of the way: they are inside every event's
description. Mention them when the person asks how a date was computed.

## Rules of thumb

- A printed date always beats a computed one. Computed dates are for what
  is not printed anywhere.
- Never present a `medium` or `check` date as certain.
- Don't give legal or tax advice beyond the date and the rule. For anything
  else, point to the official source in the event.
- If the person's country has no pack, use `EU` (for EU members) or `core`.
  Say which deadlines that leaves out, and offer to add rules for their
  country with them (see `references/adding-a-country.md`).
