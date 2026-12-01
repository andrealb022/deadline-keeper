#!/usr/bin/env python3
"""deadline-keeper engine: facts in, deadlines and an .ics calendar out.

The agent reads the person's documents and writes the facts it found to a
JSON file (format: references/facts.md). This script applies the rule packs
in rules/ (core -> eu -> country), computes every deadline, and writes:

  * a JSON report on stdout (deadlines, overdue items, missing facts, warnings)
  * an .ics file with one all-day event per deadline and reminders before it

Standard library only, no network access: documents and facts never leave
the machine.

Usage:
  python3 deadlines.py facts.json --out deadlines.ics [--today YYYY-MM-DD] [--lang it]
  python3 deadlines.py --needs IT        # which facts each rule uses, per item type
  python3 deadlines.py --check           # validate every rule pack
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    sys.exit("deadline-keeper needs Python 3.11 or newer (for tomllib).")

RULES_DIR = Path(__file__).resolve().parent.parent / "rules"
METHODS = {}
CONFIDENCE = ("high", "medium", "check")
DEFAULT_HORIZON_MONTHS = 24

# Keys that must never reach the calendar, whatever the agent extracted.
SENSITIVE_KEYS = {
    "plate", "targa", "license_plate", "document_number", "numero_documento",
    "tax_code", "codice_fiscale", "fiscal_code", "iban", "card_number",
    "policy_number", "numero_polizza", "passport_number", "ssn",
}
SENSITIVE_PATTERNS = [
    re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b", re.I),  # Italian codice fiscale
    re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b"),                  # IBAN
    re.compile(r"\b[A-Z]{2}\s?\d{3}\s?[A-Z]{2}\b"),                    # Italian plate (AB 123 CD)
    re.compile(r"\b\d{8,}\b"),                                         # long numbers (cards, policies)
]


class MissingFact(Exception):
    """A rule applies to an item but a fact it needs is missing."""


# ---------------------------------------------------------------- dates

def parse_date(value, field="date") -> dt.date:
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise ValueError(f"'{field}' must be YYYY-MM-DD, got {value!r}") from exc


def parse_month(value, field) -> dt.date:
    m = re.fullmatch(r"(\d{4})-(\d{2})", str(value).strip())
    if not m:
        raise ValueError(f"'{field}' must be YYYY-MM, got {value!r}")
    return dt.date(int(m[1]), int(m[2]), 1)


def add_months(d: dt.date, months: int) -> dt.date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return dt.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def end_of_month(d: dt.date) -> dt.date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def birthday_in(year: int, birth: dt.date) -> dt.date:
    if birth.month == 2 and birth.day == 29 and not calendar.isleap(year):
        return dt.date(year, 2, 28)
    return dt.date(year, birth.month, birth.day)


def age_on(birth: dt.date, day: dt.date) -> int:
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def easter(year: int) -> dt.date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


class Calendar:
    """Business days for a country: weekends plus the pack's public holidays."""

    def __init__(self, holidays: dict):
        self.spec = holidays

    def holidays(self, year: int) -> set:
        days = {dt.date(year, *map(int, md.split("-"))) for md in self.spec.get("fixed", [])}
        for extra in self.spec.get("extra", []):
            if year >= extra.get("since", 0):
                days.add(dt.date(year, *map(int, extra["date"].split("-"))))
        if self.spec.get("easter_monday"):
            days.add(easter(year) + dt.timedelta(days=1))
        return days

    def next_business_day(self, d: dt.date) -> dt.date:
        while d.weekday() >= 5 or d in self.holidays(d.year):
            d += dt.timedelta(days=1)
        return d


# ---------------------------------------------------------------- rule packs

def load_pack(pack_id: str, seen=None) -> list[dict]:
    """Return the chain of packs for pack_id, base first (core, eu, it...)."""
    seen = seen or []
    path = RULES_DIR / f"{pack_id.lower()}.toml"
    if not path.exists():
        raise SystemExit(f"No rule pack for '{pack_id}'. Available: {', '.join(available_packs())}")
    if pack_id.lower() in seen:
        raise SystemExit(f"Rule packs extend each other in a loop: {seen + [pack_id]}")
    with path.open("rb") as fh:
        pack = tomllib.load(fh)
    pack["_file"] = path.name
    chain = []
    for parent in pack.get("pack", {}).get("extends", []):
        for p in load_pack(parent, seen + [pack_id.lower()]):
            if p["pack"]["id"] not in [c["pack"]["id"] for c in chain]:
                chain.append(p)
    return chain + [pack]


def available_packs() -> list[str]:
    return sorted(p.stem for p in RULES_DIR.glob("*.toml"))


def merged_rules(chain: list[dict]) -> list[dict]:
    rules: dict[str, dict] = {}
    for pack in chain:
        for rid in pack.get("pack", {}).get("replaces", []):
            rules.pop(rid, None)
        for rule in pack.get("rules", []):
            for rid in rule.get("replaces", []):
                rules.pop(rid, None)
            rules[rule["id"]] = {**rule, "_pack": pack["pack"]["id"]}
    return list(rules.values())


def merged_holidays(chain: list[dict]) -> dict:
    out = {"fixed": [], "extra": [], "easter_monday": False}
    for pack in chain:
        h = pack.get("pack", {}).get("holidays", {})
        out["fixed"] += h.get("fixed", [])
        out["extra"] += h.get("extra", [])
        out["easter_monday"] |= h.get("easter_monday", False)
    return out


def text(value, lang: str) -> str:
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or next(iter(value.values()), "")
    return value or ""


def check_packs() -> list[str]:
    errors = []
    for pack_id in available_packs():
        chain = load_pack(pack_id)
        pack = chain[-1]
        meta = pack.get("pack", {})
        if meta.get("id") != pack_id:
            errors.append(f"{pack['_file']}: [pack].id must be '{pack_id}'")
        ids = set()
        for rule in pack.get("rules", []):
            rid = rule.get("id", "?")
            where = f"{pack['_file']}:{rid}"
            if rid in ids:
                errors.append(f"{where}: duplicate id")
            ids.add(rid)
            if not rid.startswith(f"{pack_id}."):
                errors.append(f"{where}: id must start with '{pack_id}.'")
            for key in ("applies_to", "method", "title", "lead_days", "confidence", "verified", "sources"):
                if key not in rule:
                    errors.append(f"{where}: missing '{key}'")
            if rule.get("method") not in METHODS:
                errors.append(f"{where}: unknown method '{rule.get('method')}'")
            if rule.get("confidence") not in CONFIDENCE:
                errors.append(f"{where}: confidence must be one of {CONFIDENCE}")
            if not isinstance(rule.get("verified"), dt.date):
                errors.append(f"{where}: 'verified' must be a date (YYYY-MM-DD)")
            for src in rule.get("sources", []):
                if not str(src.get("url", "")).startswith("https://") or not src.get("title"):
                    errors.append(f"{where}: every source needs a title and an https url")
            if not rule.get("sources"):
                errors.append(f"{where}: at least one source is required")
            if not isinstance(rule.get("title"), dict) or "en" not in rule.get("title", {}):
                errors.append(f"{where}: title must be a table with at least an 'en' entry")
    return errors


# ---------------------------------------------------------------- methods

def method(fn):
    METHODS[fn.__name__] = fn
    return fn


def fact(item: dict, field: str, required=True):
    value = item.get(field)
    if value in (None, "") and required:
        raise MissingFact(field)
    return value


@method
def field(item, p, ctx):
    """A date stated in a document, optionally moved by an offset."""
    d = parse_date(fact(item, p["field"]), p["field"])
    d = add_months(d, p.get("offset_months", 0)) + dt.timedelta(days=p.get("offset_days", 0))
    return [(d, "once", None)]


@method
def fixed_once(item, p, ctx):
    """One fixed calendar date set by law (e.g. the end of a transition period)."""
    return [(parse_date(p["date"]), "once", None)]


@method
def periodic_month_end(item, p, ctx):
    """First check N years after a start date, then every M years; due by the end of that month."""
    every = p["every_years"]
    last = item.get(p["last"])
    if last:
        due = end_of_month(add_months(parse_date(last, p["last"]), 12 * every))
        return [(due, "next", None)]
    start = parse_date(fact(item, p["start"]), p["start"])
    due = end_of_month(add_months(start, 12 * p["first_years"]))
    note = None
    while due < ctx["today"]:
        due = end_of_month(add_months(due, 12 * every))
        note = ctx["t"]({"en": f"Assumes past checks were done on time; check the last date ({p['last']}).",
                         "it": f"Presuppone che i controlli passati siano stati fatti in tempo; verifica l'ultima data ({p['last']})."})
    return [(due, "next", note)]


@method
def annual_month_end_after(item, p, ctx):
    """Yearly payment due by the end of the month after the expiry month (e.g. Italian car tax)."""
    note = None
    if item.get(p["month_field"]):
        expiry = parse_month(item[p["month_field"]], p["month_field"])
    else:
        start = parse_date(fact(item, p["fallback_start"]), p["fallback_start"])
        expiry = start.replace(day=1)
        region = str(item.get("region") or ctx["facts"].get("region") or "").strip().lower()
        for override in p.get("region_month_shift", []):
            if region == override["region"] and start.year >= override.get("min_year", 0):
                expiry = add_months(expiry, override["shift"])
        note = ctx["t"]({"en": "Expiry month estimated from the registration date: check your last receipt.",
                         "it": "Mese di scadenza stimato dalla data di immatricolazione: controlla l'ultima ricevuta."})
    out = []
    due_month = add_months(expiry, 1)
    while end_of_month(due_month) < ctx["today"]:
        due_month = add_months(due_month, 12)
    while due_month <= ctx["horizon"]:
        due = ctx["cal"].next_business_day(end_of_month(due_month)) if p.get("shift") else end_of_month(due_month)
        out.append((due, str(due_month.year), note))
        due_month = add_months(due_month, 12)
    return out


@method
def birthday_validity(item, p, ctx):
    """Validity by age at issue; optionally expiring on the holder's birthday."""
    if item.get(p.get("printed", "expiry_date")):
        return field(item, {"field": p.get("printed", "expiry_date")}, ctx)
    issue = parse_date(fact(item, p["issue"]), p["issue"])
    birth_raw = item.get("birth_date") or ctx["facts"].get("person", {}).get("birth_date")
    if not birth_raw:
        raise MissingFact("birth_date")
    birth = parse_date(birth_raw, "birth_date")
    age = age_on(birth, issue)
    since = p.get("unlimited_since")
    if p.get("unlimited_from_age") is not None and age >= p["unlimited_from_age"] and \
            (since is None or issue >= parse_date(since)):
        return []
    years = next(b["years"] for b in p["bands"] if age < b["below"])
    target = add_months(issue, 12 * years)
    if not p.get("align_birthday", True):
        return [(target, "once", None)]
    bday = birthday_in(target.year, birth)
    return [(bday if bday >= target else birthday_in(target.year + 1, birth), "once", None)]


@method
def fixed_dates(item, p, ctx):
    """Dates that repeat every year (e.g. tax payments), moved to the next business day if needed."""
    out = []
    for year in range(ctx["today"].year, ctx["horizon"].year + 1):
        for entry in p["dates"]:
            d = dt.date(year, *map(int, entry["date"].split("-")))
            if p.get("shift"):
                d = ctx["cal"].next_business_day(d)
            if ctx["today"] <= d <= ctx["horizon"]:
                out.append((d, f"{year}-{entry['date']}", ctx["t"](entry.get("label"))))
    return out


@method
def every_years_from(item, p, ctx):
    """N years after the last check; N depends on a property of the item (e.g. boiler fuel)."""
    last = parse_date(fact(item, p["last"]), p["last"])
    kind = str(fact(item, p["by"])).lower()
    if kind not in p["years"]:
        raise MissingFact(f"{p['by']} (one of: {', '.join(p['years'])})")
    years = p["years"][kind]
    power = item.get(p.get("power_field", ""), 0) or 0
    if p.get("halve_above") and float(power) > p["halve_above"]:
        years = max(1, years // 2)
    return [(add_months(last, 12 * years), "next", None)]


@method
def every_months_from(item, p, ctx):
    """Every N months after the last time (N from the item or a default)."""
    last = parse_date(fact(item, p["last"]), p["last"])
    months = int(item.get(p.get("interval_field", ""), 0) or p["default_months"])
    due = add_months(last, months)
    while due < ctx["today"]:
        due = add_months(due, months)
    return [(due, "next", None)]


PERIODS = {"weekly": 0, "monthly": 1, "quarterly": 3, "half-yearly": 6, "yearly": 12, "annual": 12}


@method
def recurring(item, p, ctx):
    """Subscription renewals. Weekly and monthly ones become one repeating event."""
    anchor = parse_date(fact(item, p["anchor"]), p["anchor"])
    period = str(item.get(p["period_field"], "monthly")).lower()
    months = int(item["every_months"]) if item.get("every_months") else PERIODS.get(period)
    if months is None:
        raise MissingFact(f"{p['period_field']} (weekly, monthly, quarterly, half-yearly or yearly)")
    if months == 0:
        while anchor < ctx["today"]:
            anchor += dt.timedelta(days=7)
        return [(anchor, "series", "FREQ=WEEKLY")]
    k = 0
    while add_months(anchor, k * months) < ctx["today"]:
        k += 1
    first = add_months(anchor, k * months)
    if months == 1:
        rule = f"FREQ=MONTHLY;BYMONTHDAY={anchor.day}" if anchor.day <= 28 else "FREQ=MONTHLY;BYMONTHDAY=-1"
        return [(first, "series", rule)]
    out = []
    while add_months(anchor, k * months) <= ctx["horizon"]:
        d = add_months(anchor, k * months)
        out.append((d, d.isoformat(), None))
        k += 1
    return out or [(first, first.isoformat(), None)]


@method
def notice(item, p, ctx):
    """Last day to cancel a contract that renews by itself (end date minus notice period)."""
    end = parse_date(fact(item, p["end"]), p["end"])
    days = int(fact(item, p["notice"]))
    renew = int(item.get(p["renew_months"]) or 12)
    if item.get("auto_renew", True):
        while end - dt.timedelta(days=days) < ctx["today"]:
            end = add_months(end, renew)
    return [(end - dt.timedelta(days=days), end.isoformat(), ctx["t"](
        {"en": f"The contract renews on {end.isoformat()}.", "it": f"Il contratto si rinnova il {end.isoformat()}."}))]


# ---------------------------------------------------------------- engine

def matches(rule: dict, item: dict) -> bool:
    types = rule["applies_to"] if isinstance(rule["applies_to"], list) else [rule["applies_to"]]
    if item.get("type") not in types:
        return False
    for key, expected in rule.get("when", {}).items():
        value = item.get(key)
        if isinstance(expected, list):
            if value is not None and str(value).lower() not in [str(e).lower() for e in expected]:
                return False
        elif value != expected:
            return False
    return True


def mask(value: str) -> tuple[str, int]:
    count = 0
    for pattern in SENSITIVE_PATTERNS:
        value, n = pattern.subn("•••", value)
        count += n
    return value, count


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "item"


def compute(facts: dict, today: dt.date, lang: str | None = None, horizon_months=DEFAULT_HORIZON_MONTHS) -> dict:
    country = str(facts.get("country", "core")).lower()
    chain = load_pack(country)
    lang = (lang or facts.get("language") or chain[-1]["pack"].get("language", "en")).lower()
    rules = merged_rules(chain)
    t = lambda v: text(v, lang)  # noqa: E731
    ctx = {"today": today, "horizon": add_months(today, horizon_months), "facts": facts,
           "cal": Calendar(merged_holidays(chain)), "t": t}

    deadlines, missing, warnings, masked = [], [], [], 0
    for index, raw in enumerate(facts.get("items", [])):
        dropped = sorted(k for k in raw if k.lower() in SENSITIVE_KEYS)
        item = {k: v for k, v in raw.items() if k.lower() not in SENSITIVE_KEYS}
        if dropped:
            warnings.append(f"item {index}: ignored sensitive fields {dropped}")
        label = str(item.get("label") or item.get("type") or f"item {index}")
        label, n = mask(label)
        masked += n
        item_key = str(item.get("id") or slug(label))
        applied = [r for r in rules if matches(r, item) and not r.get("fallback")]
        claimed = {c for r in applied for c in r.get("claims", [])}
        applied += [r for r in rules if r.get("fallback") and matches(r, item)
                    and not claimed & set(r.get("claims", []))]
        if not applied:
            warnings.append(f"item {index} ('{label}', type '{item.get('type')}'): no rule applies")
        for rule in applied:
            try:
                occurrences = METHODS[rule["method"]](item, rule.get("params", {}), ctx)
            except MissingFact as exc:
                missing.append({"item": label, "rule": rule["id"], "fact": str(exc),
                                "why": t(rule["title"]).format(label=label, occurrence="")})
                continue
            except (ValueError, KeyError) as exc:
                warnings.append(f"item {index} ('{label}'), rule {rule['id']}: {exc}")
                continue
            lead = item.get("lead_days") or rule["lead_days"]
            if isinstance(lead, dict):
                lead = lead.get(str(item.get("period", "monthly")).lower(), lead.get("default", [7]))
            for when, occ_key, extra in occurrences:
                rrule = extra if extra and extra.startswith("FREQ=") else None
                occ_label = "" if rrule else (extra or "")
                title = t(rule["title"]).format(label=label, occurrence=occ_label)
                title = re.sub(r"\s*\(\s*\)", "", title).strip(" :–-")
                notes = [n for n in (t(rule.get("summary")), occ_label if occ_label and occ_label not in title else "",
                                     t(rule.get("notes"))) if n]
                if item.get("price"):
                    notes.append(f"{t({'en': 'Amount', 'it': 'Importo'})}: {item['price']}")
                if item.get("note"):
                    notes.append(str(item["note"]))
                title, n1 = mask(title)
                notes_masked = [mask(n) for n in notes]
                masked += n1 + sum(n for _, n in notes_masked)
                uid = hashlib.sha1(f"{rule['id']}|{item_key}|{occ_key}".encode()).hexdigest()[:20]
                deadlines.append({
                    "date": when.isoformat(),
                    "days_left": (when - today).days,
                    "status": "overdue" if when < today else "upcoming",
                    "title": title,
                    "item": label,
                    "category": item.get("type"),
                    "rule": rule["id"],
                    "confidence": rule["confidence"],
                    "lead_days": sorted(set(int(x) for x in lead), reverse=True),
                    "repeats": rrule,
                    "notes": [m for m, _ in notes_masked],
                    "sources": [{"title": s["title"], "url": s["url"]} for s in rule["sources"]],
                    "verified": rule["verified"].isoformat(),
                    "uid": f"{uid}@deadline-keeper",
                })
    deadlines.sort(key=lambda d: (d["date"], d["title"]))
    return {"today": today.isoformat(), "country": country.upper(), "language": lang,
            "rule_packs": [p["pack"]["id"] for p in chain], "deadlines": deadlines,
            "missing_facts": missing, "warnings": warnings, "masked_values": masked}


# ---------------------------------------------------------------- .ics

def ics_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line: str) -> str:
    out, cur = [], b""
    for ch in line:
        enc = ch.encode()
        if len(cur) + len(enc) > (75 if not out else 74):
            out.append(cur.decode())
            cur = b""
        cur += enc
    out.append(cur.decode())
    return "\r\n ".join(out)


def trigger(days: int) -> str:
    """Alarm at 09:00 local time, `days` days before an all-day event."""
    return "PT9H" if days <= 0 else f"-P{days - 1}DT15H"


LABELS = {
    "calendar": {"en": "Deadlines", "it": "Scadenze"},
    "rule": {"en": "Rule", "it": "Regola"},
    "source": {"en": "Source", "it": "Fonte"},
    "verified": {"en": "verified", "it": "verificata il"},
    "medium": {"en": "⚠ Check this date: the rule can change from year to year.",
               "it": "⚠ Verifica questa data: la regola può cambiare di anno in anno."},
    "check": {"en": "⚠ Local rules may differ: check with your local authority.",
              "it": "⚠ Le regole locali possono essere diverse: verifica con l'ente competente."},
    "reminder": {"en": "Reminder", "it": "Promemoria"},
}


def to_ics(report: dict, now: dt.datetime) -> str:
    lang = report["language"]
    t = lambda key: text(LABELS[key], lang)  # noqa: E731
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    seq = int((now - dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)).total_seconds() // 60)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//andrealb022//deadline-keeper//EN",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{t('calendar')}"]
    for d in report["deadlines"]:
        if d["status"] == "overdue":
            continue
        start = dt.date.fromisoformat(d["date"])
        desc = list(d["notes"])
        if d["confidence"] in ("medium", "check"):
            desc.append(t(d["confidence"]))
        desc.append(f"{t('rule')}: {d['rule']} ({t('verified')} {d['verified']})")
        desc += [f"{t('source')}: {s['title']} — {s['url']}" for s in d["sources"]]
        lines += ["BEGIN:VEVENT", f"UID:{d['uid']}", f"DTSTAMP:{stamp}", f"SEQUENCE:{max(seq, 0)}",
                  f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{start + dt.timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{ics_escape(d['title'])}", f"DESCRIPTION:{ics_escape(chr(10).join(desc))}",
                  f"CATEGORIES:{ics_escape(str(d['category']))}", "TRANSP:TRANSPARENT"]
        if d["repeats"]:
            lines.append(f"RRULE:{d['repeats']}")
        for days in d["lead_days"]:
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY",
                      f"DESCRIPTION:{ics_escape(t('reminder') + ': ' + d['title'])}",
                      f"TRIGGER:{trigger(days)}", "END:VALARM"]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


# ---------------------------------------------------------------- CLI

def needs(country: str) -> dict:
    out: dict[str, list] = {}
    for rule in merged_rules(load_pack(country)):
        types = rule["applies_to"] if isinstance(rule["applies_to"], list) else [rule["applies_to"]]
        for t in types:
            out.setdefault(t, []).append({"rule": rule["id"], "needs": rule.get("needs", []),
                                          "when": rule.get("when", {}), "title": text(rule["title"], "en")})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("facts", nargs="?", help="facts JSON file (see references/facts.md)")
    ap.add_argument("--out", help="where to write the .ics file")
    ap.add_argument("--today", help="pretend today is YYYY-MM-DD (for tests)")
    ap.add_argument("--lang", help="language for titles and notes (default: the country's)")
    ap.add_argument("--horizon-months", type=int, default=DEFAULT_HORIZON_MONTHS)
    ap.add_argument("--needs", metavar="COUNTRY", help="list the facts each rule uses")
    ap.add_argument("--check", action="store_true", help="validate every rule pack")
    args = ap.parse_args(argv)

    if args.check:
        errors = check_packs()
        print("\n".join(errors) if errors else f"OK  {len(available_packs())} rule packs: {', '.join(available_packs())}")
        return 1 if errors else 0
    if args.needs:
        print(json.dumps(needs(args.needs), indent=2, ensure_ascii=False))
        return 0
    if not args.facts:
        ap.error("give a facts file, --needs COUNTRY or --check")

    facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))
    today = parse_date(args.today) if args.today else dt.date.today()
    report = compute(facts, today, args.lang, args.horizon_months)
    if args.out:
        now = dt.datetime.combine(today, dt.time(), dt.timezone.utc) if args.today else dt.datetime.now(dt.timezone.utc)
        Path(args.out).write_text(to_ics(report, now), encoding="utf-8", newline="")
        report["ics"] = args.out
        report["events_in_ics"] = sum(1 for d in report["deadlines"] if d["status"] != "overdue")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
