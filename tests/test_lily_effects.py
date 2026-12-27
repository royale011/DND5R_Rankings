import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F

from strength import lily_overview as overview
from strength.adventure import lily_effects as checks
from strength.adventure import lily_rights
from strength.adventure import lily_roof_review as roof
from strength.adventure.captive_report import data


class Resources(unittest.TestCase):
    def test_spells(self):
        checks.verify()
        self.assertEqual(lily_rights.rules()[0], checks.tactics.rules()[0])
        permissions = data(checks.PUBLIC / "permissions.csv")
        self.assertEqual(len(permissions), len({t["proof"] for t in permissions}))
        self.assertEqual(len({t["identity"] for t in permissions}), 14)
        groups = Counter(z for q in permissions for z in q["grants"].split("|"))
        self.assertEqual(
            groups,
            {
                "Cure Wounds": 9,
                "Enhance Ability": 15,
                "Aura of Vitality": 5,
                "Healing Word": 21,
                "Guidance": 15,
            },
        )
        for row in permissions:
            if "Spellcaster Sidekick" in row["identity"]:
                self.assertIn(row["mode"].split("/")[0], ("healer", "prodigy"))
            if "Tamer" in row["identity"]:
                self.assertEqual(row["ability"], "Cha")
            self.assertEqual(row["rankEligible"], "False")

    def test_carry(self):
        table = data(checks.PUBLIC / "rescue.csv.gz")
        key = lambda t: (
            t["identity"],
            t["variant"],
            t["entry"],
            t["mode"],
            int(t["batch"]),
            t["policy"],
        )
        lookup = {key(t): t for t in table}
        self.assertEqual(len(lookup), 34200)
        for row in table:
            n, v, e, m, b, k = key(row)
            ref = lookup["Ref", "", e, m, b, k]
            restored = lookup[n, v, e, m, b, "restored"]
            for z in ("entered", "local", "assist", "dead"):
                self.assertEqual(row[z], restored[z])
            self.assertEqual(row["rankEligible"], "False")
            self.assertEqual(int(row["n"]), 4576 if b else 9152)
            self.assertLessEqual(int(row["broken"]), int(row["checked"]))
            if k == "restored":
                self.assertEqual(int(row["uses"]), 0)
            for p, price in (("equal", 9), ("lost", 3)):
                self.assertEqual(
                    F(row[p + "Net"]), F(int(row[p]) - int(ref[p]), 48 * int(row["n"]))
                )
                self.assertEqual(
                    int(row["day" + p.title()]) - int(row[p]),
                    price * (int(row["fourth"]) - int(row["freed"])),
                )
            if not b:
                for a in (
                    "first",
                    "fourth",
                    "checked",
                    "lost",
                    "equal",
                    "freed",
                    "dead",
                ):
                    self.assertEqual(
                        int(row[a]),
                        sum(int(lookup[n, v, e, m, j, k][a]) for j in (1, 2)),
                    )

    def test_no_extra_rescue(self):
        self.assertIn(roof.verify(), ("square", "alternating"))
        observed = data(checks.PUBLIC / "rescue.csv.gz")
        freq = {
            (t["mode"], t["identity"], t["variant"], t["entry"], t["batch"]): int(
                t["fourth"]
            )
            - int(t["freed"])
            for t in observed
            if t["policy"] == "cooperate"
        }
        matched = defaultdict(set)
        for t in data(roof.PUBLIC / "roof.csv.gz"):
            k = t["mode"], t["identity"], t["variant"], t["entry"], t["batch"]
            n = freq[k]
            self.assertEqual(n, int(t["n"]))
            self.assertLessEqual(int(t["safe"]), n)
            self.assertNotIn(t["site"], matched[k])
            matched[k].add(t["site"])
            if t["site"] in ("short", "noAnchor", "lateAnchor"):
                self.assertEqual(t["safe"], "0")
            if t["site"] == "lateAnchor":
                self.assertEqual(t["back"], t["roof"])
            if t["site"] == "offset" and t["mode"] == "alternating":
                self.assertEqual(t["step"], "0")
        for k, n in freq.items():
            if n:
                self.assertEqual(matched[k], set(roof.VARIANTS))
        self.assertRaises(
            roof.grid.RangeConflict,
            roof.audit,
            "alternating",
            (7, 2, "known"),
            {"height": 30, "distance": 30, "move": False, "reach": 30},
        )

    def test_ui_both_prices(self):
        view = overview.collect()
        self.assertEqual(view["primary"], 25)
        self.assertEqual(view["control"], 75)
        self.assertEqual(len(view["replay"]["items"]), 570)
        for actor in view["replay"]["items"]:
            self.assertEqual(len(actor), 40)
            for j, values in enumerate(actor):
                self.assertEqual(len(values), 14 if j < 8 else 9)
                self.assertTrue(
                    0 <= values[8] <= values[5] <= values[7] <= values[1] <= values[0]
                )
                for t in values[9:]:
                    self.assertLessEqual(t + values[8], values[5])
