"""Tests for the deadline-keeper engine and rule packs. Run: python3 -m unittest -v"""
import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills" / "deadline-keeper" / "scripts" / "deadlines.py"
sys.path.insert(0, str(SCRIPT.parent))
import deadlines as dk  # noqa: E402

TODAY = dt.date(2026, 12, 1)
D = dt.date


def run(items, country="IT", today=TODAY, **facts):
    return dk.compute({"country": country, "items": items, **facts}, today)


def by_rule(report, rule):
    return [d for d in report["deadlines"] if d["rule"] == rule]


def dates(report, rule):
    return [d["date"] for d in by_rule(report, rule)]


class Calendar(unittest.TestCase):
    def setUp(self):
        self.cal = dk.Calendar(dk.merged_holidays(dk.load_pack("it")))

    def test_easter(self):
        self.assertEqual(dk.easter(2026), D(2026, 4, 5))
        self.assertEqual(dk.easter(2027), D(2027, 3, 28))

    def test_holidays_and_weekends_shift(self):
        self.assertEqual(self.cal.next_business_day(D(2027, 3, 29)), D(2027, 3, 30))  # Easter Monday
        self.assertEqual(self.cal.next_business_day(D(2028, 4, 30)), D(2028, 5, 2))   # Sunday, then 1 May
        self.assertEqual(self.cal.next_business_day(D(2027, 10, 4)), D(2027, 10, 5))  # San Francesco since 2026
        self.assertEqual(self.cal.next_business_day(D(2025, 10, 6)), D(2025, 10, 6))

    def test_add_months_clamps(self):
        self.assertEqual(dk.add_months(D(2027, 1, 31), 1), D(2027, 2, 28))


class Vehicles(unittest.TestCase):
    def test_inspection_first_after_four_years(self):
        r = run([{"type": "vehicle", "label": "Car", "registration_date": "2024-05-10"}])
        self.assertEqual(dates(r, "it.vehicle.inspection"), ["2028-05-31"])

    def test_inspection_from_last_check(self):
        r = run([{"type": "vehicle", "label": "Car", "registration_date": "2015-01-01",
                  "last_inspection_date": "2025-09-12"}])
        self.assertEqual(dates(r, "it.vehicle.inspection"), ["2027-09-30"])

    def test_inspection_rolls_forward_with_a_note(self):
        r = run([{"type": "vehicle", "label": "Car", "registration_date": "2019-03-12"}])
        d = by_rule(r, "it.vehicle.inspection")[0]
        self.assertEqual(d["date"], "2027-03-31")
        self.assertTrue(any("Presuppone" in n for n in d["notes"]))

    def test_not_for_unsupported_vehicle_kind(self):
        r = run([{"type": "vehicle", "label": "Truck", "vehicle_kind": "truck", "registration_date": "2024-01-01"}])
        self.assertEqual(by_rule(r, "it.vehicle.inspection"), [])

    def test_car_tax_month_after_expiry_with_shift(self):
        r = run([{"type": "vehicle", "label": "Car", "tax_expiry_month": "2026-03"}])
        self.assertEqual(dates(r, "it.vehicle.tax"), ["2027-04-30", "2028-05-02"])

    def test_car_tax_lombardy_is_one_month_earlier(self):
        car = {"type": "vehicle", "label": "Car", "registration_date": "2018-06-15"}
        other = dates(run([car], region="Campania"), "it.vehicle.tax")[0]
        lombardy = dates(run([car], region="Lombardia"), "it.vehicle.tax")[0]
        self.assertEqual(other, "2027-08-02")     # 31 July 2027 is a Saturday
        self.assertEqual(lombardy, "2027-06-30")

    def test_insurance_needs_its_date(self):
        r = run([{"type": "vehicle", "label": "Car", "registration_date": "2024-01-01"}])
        self.assertIn("insurance_expiry", [m["fact"] for m in r["missing_facts"]])


class Documents(unittest.TestCase):
    def test_id_card_adult_expires_on_birthday(self):
        r = run([{"type": "id_card", "label": "CIE", "issue_date": "2021-02-03"}],
                person={"birth_date": "1994-05-20"})
        self.assertEqual(dates(r, "it.id_card.expiry"), ["2030-05-20"])

    def test_id_card_child_five_years(self):
        r = run([{"type": "id_card", "label": "CIE", "issue_date": "2025-09-01"}],
                person={"birth_date": "2015-01-10"})
        self.assertEqual(dates(r, "it.id_card.expiry"), ["2031-01-10"])

    def test_id_card_over_70_since_july_2026_never_expires(self):
        r = run([{"type": "id_card", "label": "CIE", "issue_date": "2026-09-01"}],
                person={"birth_date": "1950-01-01"})
        self.assertEqual(by_rule(r, "it.id_card.expiry"), [])
        self.assertEqual(by_rule(r, "core.expiry"), [])

    def test_printed_expiry_wins_and_no_duplicate(self):
        r = run([{"type": "id_card", "label": "CIE", "expiry_date": "2033-04-02"}])
        self.assertEqual([d["date"] for d in r["deadlines"]], ["2033-04-02"])

    def test_paper_id_card_transition(self):
        r = run([{"type": "id_card", "label": "Carta", "paper": True, "expiry_date": "2028-01-01"}])
        self.assertEqual(dates(r, "it.id_card.paper"), ["2027-01-31"])

    def test_licence_bands_by_age(self):
        r = run([{"type": "driving_licence", "label": "B", "issue_date": "2026-03-01"}],
                person={"birth_date": "1970-08-15"})  # 55 at renewal: 5 years
        self.assertEqual(dates(r, "it.driving_licence.renewal"), ["2031-08-15"])

    def test_passport_does_not_align_to_birthday(self):
        r = run([{"type": "passport", "label": "P", "issue_date": "2024-03-03"}],
                person={"birth_date": "1990-12-25"})
        self.assertEqual(dates(r, "it.passport.expiry"), ["2034-03-03"])

    def test_residence_permit_ninety_days_before(self):
        r = run([{"type": "residence_permit", "label": "PdS", "expiry_date": "2027-06-30"}])
        self.assertEqual(dates(r, "it.residence_permit.renewal"), ["2027-04-01"])
        self.assertEqual(dates(r, "core.expiry"), ["2027-06-30"])

    def test_missing_birth_date_is_reported(self):
        r = run([{"type": "id_card", "label": "CIE", "issue_date": "2021-02-03"}])
        self.assertEqual(r["missing_facts"][0]["fact"], "birth_date")

    def test_expired_document_is_overdue(self):
        r = run([{"type": "health_card", "label": "Tessera", "expiry_date": "2026-10-01"}])
        self.assertEqual(r["deadlines"][0]["status"], "overdue")


class HomeAndTaxes(unittest.TestCase):
    def test_imu_two_years(self):
        r = run([{"type": "household", "label": "Casa", "pays_imu": True}])
        got = dates(r, "it.home.imu")
        self.assertEqual(got[0], "2026-12-16")
        self.assertEqual(len(got), 4)
        self.assertTrue(all(D.fromisoformat(x).weekday() < 5 for x in got))

    def test_730_moves_off_saturday(self):
        r = run([{"type": "household", "label": "Casa", "files_730": True}])
        self.assertIn("2028-10-02", dates(r, "it.tax.730"))

    def test_rai_exemption_moves_off_sunday(self):
        r = run([{"type": "household", "label": "Casa", "rai_exemption": True}])
        self.assertIn("2027-02-01", dates(r, "it.tax.rai_exemption"))

    def test_household_flags_off_means_nothing(self):
        r = run([{"type": "household", "label": "Casa"}])
        self.assertEqual(r["deadlines"], [])

    def test_boiler_gas_every_four_years(self):
        r = run([{"type": "boiler", "label": "Caldaia", "fuel": "metano", "last_efficiency_check": "2024-02-01",
                  "last_maintenance": "2026-02-01"}])
        self.assertEqual(dates(r, "it.home.boiler_efficiency"), ["2028-02-01"])
        self.assertEqual(dates(r, "it.home.boiler_maintenance"), ["2027-02-01"])
        self.assertEqual(by_rule(r, "it.home.boiler_efficiency")[0]["confidence"], "check")

    def test_boiler_halved_above_100kw(self):
        r = run([{"type": "boiler", "label": "C", "fuel": "gas", "power_kw": 150, "last_efficiency_check": "2025-02-01"}])
        self.assertEqual(dates(r, "it.home.boiler_efficiency"), ["2027-02-01"])


class Everyday(unittest.TestCase):
    def test_monthly_subscription_is_one_repeating_event(self):
        r = run([{"type": "subscription", "label": "Netflix", "renewal_date": "2026-10-31", "period": "monthly"}])
        (d,) = by_rule(r, "core.subscription.renewal")
        self.assertEqual(d["repeats"], "FREQ=MONTHLY;BYMONTHDAY=-1")
        self.assertEqual(d["lead_days"], [3])

    def test_yearly_subscription_occurrences(self):
        r = run([{"type": "subscription", "label": "iCloud", "renewal_date": "2025-12-20", "period": "yearly"}])
        self.assertEqual(dates(r, "core.subscription.renewal"), ["2026-12-20", "2027-12-20"])

    def test_trial_only_when_on_trial(self):
        item = {"type": "subscription", "label": "Prime", "renewal_date": "2027-01-05", "period": "yearly",
                "trial_end_date": "2026-12-10"}
        self.assertEqual(dates(run([item]), "core.subscription.trial"), [])
        self.assertEqual(dates(run([{**item, "on_trial": True}]), "core.subscription.trial"), ["2026-12-10"])

    def test_contract_notice_rolls_to_next_renewal(self):
        r = run([{"type": "contract", "label": "Gym", "end_date": "2026-12-15", "notice_days": 30}])
        self.assertEqual(dates(r, "core.contract.cancel"), ["2027-11-15"])

    def test_legal_guarantee_italian_version_replaces_eu(self):
        r = run([{"type": "purchase", "label": "Lavatrice", "delivery_date": "2025-06-10"}])
        self.assertEqual(dates(r, "it.purchase.legal_guarantee"), ["2027-06-10"])
        self.assertEqual(by_rule(r, "eu.purchase.legal_guarantee"), [])

    def test_other_countries_get_core_and_eu_only(self):
        r = run([{"type": "purchase", "label": "TV", "delivery_date": "2025-06-10"},
                 {"type": "vehicle", "label": "Car", "registration_date": "2020-01-01"}], country="EU")
        self.assertEqual(dates(r, "eu.purchase.legal_guarantee"), ["2027-06-10"])
        self.assertTrue(any("no rule applies" in w for w in r["warnings"]))

    def test_english_titles(self):
        r = dk.compute({"country": "IT", "items": [{"type": "household", "label": "Home", "pays_imu": True}]},
                       TODAY, lang="en")
        self.assertTrue(r["deadlines"][0]["title"].startswith("IMU property tax"))


class Privacy(unittest.TestCase):
    def test_sensitive_fields_are_dropped_and_values_masked(self):
        r = run([{"type": "vehicle", "label": "Panda AB 123 CD", "targa": "AB123CD",
                  "registration_date": "2024-01-01", "insurance_expiry": "2027-01-01",
                  "note": "polizza 123456789012, CF RSSMRA80A01H501U"}])
        blob = json.dumps(r)
        self.assertNotIn("AB123CD", blob)
        self.assertNotIn("AB 123 CD", blob)
        self.assertNotIn("123456789012", blob)
        self.assertNotIn("RSSMRA80A01H501U", blob)
        self.assertTrue(any("targa" in w for w in r["warnings"]))


class Ics(unittest.TestCase):
    def facts(self):
        return {"country": "IT", "person": {"birth_date": "1994-05-20"}, "items": [
            {"type": "vehicle", "label": "Fiat Panda", "registration_date": "2019-03-12", "insurance_expiry": "2027-01-10"},
            {"type": "subscription", "label": "Netflix, piano base; 4K", "renewal_date": "2026-11-15", "period": "monthly"},
            {"type": "household", "label": "Casa", "pays_imu": True},
            {"type": "health_card", "label": "Tessera", "expiry_date": "2026-10-01"}]}

    def ics(self, facts=None, today="2026-12-01"):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "facts.json"
            f.write_text(json.dumps(facts or self.facts()))
            out = Path(tmp) / "out.ics"
            res = subprocess.run([sys.executable, str(SCRIPT), str(f), "--out", str(out), "--today", today],
                                 capture_output=True, text=True, check=True)
            return out.read_bytes(), json.loads(res.stdout)

    def test_structure(self):
        raw, report = self.ics()
        text = raw.decode()
        self.assertTrue(text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n"))
        self.assertEqual(text.count("BEGIN:VEVENT"), report["events_in_ics"])
        self.assertNotIn("Tessera", text)  # overdue items stay out of the calendar
        self.assertIn("SUMMARY:Rinnovo Netflix\\, piano base\\; 4K", text)
        for line in text.split("\r\n"):
            self.assertLessEqual(len(line.encode()), 75)

    def test_uids_are_stable_between_runs(self):
        a, _ = self.ics()
        b, _ = self.ics(today="2026-12-02")
        uid = lambda raw: sorted(l for l in raw.decode().split("\r\n") if l.startswith("UID:"))  # noqa: E731
        self.assertEqual(uid(a), uid(b))

    def test_parses_with_icalendar_if_installed(self):
        try:
            import icalendar
        except ImportError:
            self.skipTest("icalendar not installed")
        raw, report = self.ics()
        events = list(icalendar.Calendar.from_ical(raw).walk("VEVENT"))
        self.assertEqual(len(events), report["events_in_ics"])
        insurance = next(e for e in events if str(e["SUMMARY"]).startswith("Scade l'assicurazione"))
        triggers = [a["TRIGGER"].dt for a in insurance.walk("VALARM")]
        self.assertEqual(triggers, [dt.timedelta(days=-30, hours=9), dt.timedelta(days=-7, hours=9)])

    def test_trigger(self):
        self.assertEqual(dk.trigger(0), "PT9H")
        self.assertEqual(dk.trigger(1), "-P0DT15H")


class RulePacks(unittest.TestCase):
    def test_every_pack_is_valid(self):
        self.assertEqual(dk.check_packs(), [])

    def test_every_rule_has_recent_verification(self):
        for pack in dk.available_packs():
            for rule in dk.load_pack(pack)[-1].get("rules", []):
                self.assertGreaterEqual(rule["verified"], dt.date(2026, 1, 1), rule["id"])

    def test_needs_lists_item_types(self):
        self.assertIn("vehicle", dk.needs("it"))


if __name__ == "__main__":
    unittest.main()
