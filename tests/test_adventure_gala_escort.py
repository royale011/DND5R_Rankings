import json
import lzma
import unittest
from copy import deepcopy

from strength.adventure import gala_consent_report as consent
from strength.adventure.captive_report import data


class Gala(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manual = consent.old_records()
        cls.groups = data(consent.PUBLIC / "counts.csv")
        cls.exhibits = {}
        with lzma.open(consent.PUBLIC / consent.TAPE) as src:
            for _, case, arm, look, gear, _, before, _, q, _ in consent.run.plans():
                _, key, row = json.loads(next(src))
                if arm == "base-kit" and (case, look, gear) not in cls.exhibits:
                    assert key == consent.digest(q)
                    cls.exhibits[case, look, gear] = (
                        row | {"q": q},
                        cls.manual[consent.digest(before)],
                    )

    def test_all(self):
        self.assertEqual(consent.verify(), {"primary": "square", "quarantined": {}})
        for g, expected in (("square", (144, 54, 4)), ("alternating", (84, 0, 0))):
            by = {
                z["look"]: z
                for z in self.groups
                if z["case"] == z["arm"] == "all"
                and z["custody"] == "accept"
                and z["grid"] == g
            }
            for k in ("0", "30"):
                r = by[k]
                self.assertEqual(
                    (int(r["delivery"]), int(r["gained"]), int(r["lost"])), expected
                )
                self.assertEqual(
                    (int(r["n"]), int(r["calledBefore"]), int(r["deposit"])),
                    (448, 248, 64),
                )
            self.assertEqual(int(by["60"]["ready"]), 336)
            self.assertEqual(int(by["close"]["stall"]), 336)
            self.assertEqual(int(by["close"]["statusOpen"]), 448)

    def test_an_order_is_not_detention(self):
        v, prev = self.exhibits["bad-tip", 0, "exclude"]
        consent.phase(v, prev, "bad-tip")
        self.assertIsNone(v["award"]["free"])
        self.assertIsNone(v["award"]["handoff"])
        changed = deepcopy(v)
        changed["award"]["free"] = 0
        with self.assertRaises(ValueError):
            consent.phase(changed, prev, "bad-tip")

    def test_no_armor_or_early_peek(self):
        for issue in ("suit", "timing", "entry", "gear", "claim"):
            with self.subTest(issue):
                v, prev = deepcopy(self.exhibits["north", 30, "accept"])
                if issue == "suit":
                    v["storage"]["at"]["holder"] = "three"
                elif issue == "timing":
                    consent.checks.events(v, "at-gala")[0]["at"] -= 6
                elif issue == "entry":
                    consent.checks.events(v, "clearance")[0]["watched"] = False
                elif issue == "gear":
                    v["storage"]["fitted"] = True
                else:
                    v["storage"]["contact"]["at"] -= 1
                with self.assertRaises(ValueError):
                    consent.phase(v, prev, "north")

    def test_silent_guide(self):
        for x in data(consent.PUBLIC / "paired.csv.gz"):
            self.assertEqual((x["after"], x["free"]), ("0", "0"))
