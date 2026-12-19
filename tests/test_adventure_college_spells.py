import json
import unittest

from strength.adventure import college_audit as evidence
from strength.adventure import college_spells as testable
from strength.adventure import inputs
from strength.adventure.source_access import stamp


def pick(cls, college):
    return f"{cls}/Mage of {college} (UA)/{testable.UA}"


class CollegeRules(unittest.TestCase):
    def test_distinct_tables_and_actual_grant_windows(self):
        for name in testable.COLLEGES:
            self.assertEqual({n for n, _ in testable.table(name)}, {3, 5, 7, 9})
        for job in ("Sorcerer", "Wizard"):
            key = pick(job, "Quandrix")
            self.assertEqual(testable.grants(key, 2)["cantrip"], [])
            self.assertEqual(testable.grants(key, 3)["cantrip"], ["Guidance"])
            field = "book" if job == "Wizard" else "learned"
            self.assertNotIn("Control Water", testable.grants(key, 6)[field])
            g = testable.grants(key, 7)[field]
            self.assertEqual(g[-2:], ["Control Water", "Freedom of Movement"])
            self.assertNotIn("Arcane Eye", g)
            self.assertNotIn("Spirit Guardians", g)
        self.assertIn(
            "Arcane Eye", testable.grants(pick("Bard", "Lorehold"), 7)["learned"]
        )
        self.assertIn(
            "Arcane Eye", testable.grants(pick("Wizard", "Lorehold"), 7)["book"]
        )
        self.assertEqual(
            testable.grants(pick("Druid", "Witherbloom"), 3)["always"][:2],
            ["Cure Wounds", "Inflict Wounds"],
        )
        with self.assertRaises(ValueError):
            testable.grants(pick("Rogue", "Lorehold"), 7)

    def test_actual_producer_and_legacy_cache_isolation(self):
        rows = [
            json.loads(x)
            for x in (evidence.PUBLISHED / "college.jsonl").read_bytes().splitlines()
        ]
        for cls in ("Wizard", "Sorcerer"):
            key = pick(cls, "Quandrix")
            old = inputs.produce(key, 10)
            revised = testable.produce(key, 10)
            (proof,) = [r for r in rows if r["identity"] == key and r["level"] == 10]
            self.assertEqual(stamp(revised), proof["candidate"])
            self.assertEqual(stamp(old), stamp(inputs.produce(key, 10)))
            self.assertEqual(stamp(old), proof["prior"])
            self.assertTrue(
                all(
                    "Arcane Eye" in a["alternatives"][0]["known"]
                    for a in old["profiles"]
                )
            )
            for group in revised["profiles"]:
                for p in group["alternatives"]:
                    self.assertNotIn("Arcane Eye", p["known"])
                    self.assertIn("Guidance", p["known"])
                    self.assertEqual("Control Water" in p["known"], cls == "Sorcerer")
                    if cls == "Wizard":
                        self.assertIn("Control Water", p["longBook"])
                        self.assertIn("Arcane Eye", p["shortBook"])
        self.assertEqual(
            stamp(inputs.produce("Wizard", 10)), stamp(testable.produce("Wizard", 10))
        )

    def test_screen_is_not_a_score(self):
        audit = evidence.verify()
        self.assertFalse(audit["rankEligible"])
        self.assertEqual(audit["remaining"], {"identities": 541, "selections": 3275})
        self.assertEqual(audit["before"]["selections"], 99)
        self.assertEqual(audit["after"]["selections"], 69)
        self.assertEqual(audit["withThreeSlots"]["selections"], 45)
        self.assertEqual(audit["checkedLevels"], 126)
