# Adding a country

A country is one TOML file in `rules/`, named after its code: `rules/de.toml`,
`rules/fr.toml`. Rules from `core.toml` (subscriptions, contracts, printed
expiry dates) and, for EU members, `eu.toml` are inherited.

## Pack header

```toml
[pack]
id = "de"                 # same as the file name
name = "Deutschland"
extends = ["eu"]          # or ["core"] outside the EU
language = "de"

[pack.holidays]           # used to move deadlines off weekends and holidays
fixed = ["01-01", "05-01", "10-03", "12-25", "12-26"]
easter_monday = true
extra = [{ date = "10-31", since = 2017 }]
```

## A rule

```toml
[[rules]]
id = "de.vehicle.inspection"      # must start with the pack id
applies_to = "vehicle"            # item type(s), see references/facts.md
when = { vehicle_kind = ["car"] } # optional filters (list: value must be in it; bool: must match)
method = "periodic_month_end"     # one of the methods below
needs = ["registration_date", "last_inspection_date?"]   # documentation; ? = optional
lead_days = [30, 7]               # reminders, in days before
confidence = "high"               # high | medium (changes yearly) | check (local variations)
verified = 2026-12-01             # when you checked the sources
claims = []                       # fields this rule handles, so the generic expiry rule skips them
replaces = []                     # rule ids from parent packs that this rule replaces

[rules.params]
start = "registration_date"
last = "last_inspection_date"
first_years = 3
every_years = 2

[rules.title]                     # {label} = item label, {occurrence} = e.g. "first instalment"
de = "HU: {label}"
en = "Vehicle inspection: {label}"

[rules.summary]                   # shown in the event; optional [rules.notes] too
en = "Due by the end of this month."

[[rules.sources]]                 # at least one, https only, preferably official
title = "Official page title"
url = "https://…"
```

## Methods

| Method | Params | Computes |
|---|---|---|
| `field` | `field`, `offset_days`, `offset_months` | A date from the item, optionally moved |
| `fixed_once` | `date` | One fixed date set by law |
| `periodic_month_end` | `start`, `last`, `first_years`, `every_years` | First after N years, then every M; end of month |
| `annual_month_end_after` | `month_field`, `fallback_start`, `shift`, `region_month_shift` | End of the month after an expiry month, every year |
| `birthday_validity` | `printed`, `issue`, `bands`, `align_birthday`, `unlimited_from_age`, `unlimited_since` | Validity by age at issue, ending on the birthday if aligned |
| `fixed_dates` | `dates` (with optional `label`), `shift` | The same dates every year |
| `every_years_from` | `last`, `by`, `years`, `power_field`, `halve_above` | N years after the last check, N by item property |
| `every_months_from` | `last`, `interval_field`, `default_months` | Every N months after the last time |
| `recurring` | `anchor`, `period_field` | Subscription renewals |
| `notice` | `end`, `notice`, `renew_months` | Last day to cancel before automatic renewal |

`shift = true` moves a date to the next business day using the pack holidays.

## Checklist

1. Every rule has an official source and a `verified` date.
2. Add tests in `tests/` with at least one known example per rule.
3. `python3 skills/deadline-keeper/scripts/deadlines.py --check` and `python3 -m unittest discover -s tests` pass.
4. Add the country to the README table.
