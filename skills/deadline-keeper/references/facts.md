# Facts file format

The engine reads one JSON file. Write only what you actually read in the
documents or what the person told you. Leave a field out rather than guess:
the engine reports what is missing.

```json
{
  "country": "IT",
  "region": "Lombardia",
  "language": "it",
  "person": { "birth_date": "1994-05-20" },
  "items": [ { "type": "vehicle", "label": "Fiat Panda", "registration_date": "2019-03-12" } ]
}
```

| Top-level key | Meaning |
|---|---|
| `country` | Rule pack to use: `IT`, `EU` (any EU country without its own pack) or `core` (anywhere). Run `--check` to list packs. |
| `region` | Region or state, when a rule depends on it (Italian car tax). |
| `language` | Language for titles and notes (`it`, `en`). Defaults to the country's language. |
| `person.birth_date` | Needed for documents that expire on a birthday. Ask for it once. |

## Common fields (any item)

| Field | Meaning |
|---|---|
| `type` | One of the types below. **Required.** |
| `label` | Short human name: "Fiat Panda", "Netflix", "Passport". No document numbers or plates. |
| `id` | Optional stable key if two items share a label. |
| `lead_days` | Override reminder days, e.g. `[10, 2]`. |
| `price` | Amount shown in the event, e.g. `"13.99 EUR/month"`. |
| `note` | One extra line for the event, e.g. "Cancel by PEC to …". |

All dates are `YYYY-MM-DD`; months are `YYYY-MM`.

## Item types

| `type` | Fields | Where to find them |
|---|---|---|
| `vehicle` | `vehicle_kind` (`car`, `motorcycle`, `moped`, `van`, `truck`), `registration_date`, `last_inspection_date`, `tax_expiry_month`, `insurance_expiry` | Registration document (libretto/DU: first registration, field I), last inspection sticker or record, last car tax receipt, insurance policy |
| `id_card` | `expiry_date` or `issue_date`; `paper: true` for old paper cards | The card |
| `passport` | `expiry_date` or `issue_date` | Data page |
| `driving_licence` | `category` (e.g. `B`), `expiry_date` or `issue_date` (last renewal) | Licence front (field 4b = expiry) |
| `health_card` | `expiry_date` | The card |
| `residence_permit` | `expiry_date` | The permit |
| `insurance` | `expiry_date` | Policy (home, health, travel…) |
| `travel_pass` / `document` | `expiry_date` | Any document with an expiry date |
| `household` | `pays_imu`, `files_730`, `rai_exemption` (booleans) | Ask the person: these are yes/no facts |
| `boiler` | `fuel` (`gas`, `lpg`, `oil`, `pellet`, `wood`…), `power_kw`, `last_efficiency_check`, `last_maintenance`, `maintenance_interval_months` | Boiler logbook (libretto di impianto), last check report |
| `subscription` | `renewal_date` (next or last renewal), `period` (`weekly`, `monthly`, `quarterly`, `half-yearly`, `yearly`) or `every_months`, `on_trial` + `trial_end_date`, `price` | Receipt, confirmation email, account page |
| `contract` | `end_date`, `notice_days`, `renewal_period_months` (default 12), `auto_renew` (default true) | The contract's duration and cancellation clause |
| `purchase` | `delivery_date`; `has_commercial_warranty` + `warranty_end_date` | Receipt or invoice, warranty card |
| `deadline` | `date`, `label` | Any one-off date in a bill or letter (e.g. a TARI instalment) |

## Never put in the file

Plates, document numbers, tax codes, IBANs, card or policy numbers. The
engine drops known keys (`targa`, `document_number`, `codice_fiscale`, …) and
masks values that look like them, but do not rely on it: leave them out.
