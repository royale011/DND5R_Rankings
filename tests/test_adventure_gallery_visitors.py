"""Income from a different speaker or different hearing is not a class feature."""

import json
import lzma
import unittest
from copy import deepcopy
from fractions import Fraction

from strength import gallery_choices as page
from strength.adventure import artwing_check as audit
from strength.adventure import artwing_detour as routes
from strength.adventure import artwing_report as report
from strength.adventure import grid_policy
from strength.adventure.captive_report import data


class Visitors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = page.payload()
        cls.cases = data(report.PUBLIC / "contacts.csv.gz")

    def test_trace_and_groups(self):
        self.assertEqual(report.verify(), {"primary": "square", "quarantined": {}})
        self.assertEqual(len(self.cases), 5488)
        self.assertEqual(len({x["old"] for x in self.cases}), 2240)
        self.assertEqual(len({x["stamp"] for x in self.cases}), 5488)

    def test_attempt_clock(self):
        for r in self.cases:
            if r["result"] == "V15":
                self.assertEqual(
                    (r["runner"], r["guide"], r["at"]), ("V15", "V15", "7200")
                )
            if r["arrived"] == "1":
                self.assertEqual(int(r["at"]) - int(r["first"]), 18)
                self.assertEqual((r["delivery"], r["safe"]), ("0", "0"))
            if r["result"] == "guard called backup":
                self.assertFalse(int(r["answered"]))
                self.assertFalse(int(r["launch"]))

    def test_late_arrival_is_not_worn_armor(self):
        for case, method, expected in [
            ("donning", "base-kit", 13),
            ("don-tie", "base-kit", 15),
            ("don-tie", "base-cache", 15),
            ("geared", "ward", 16),
        ]:
            group = [r for r in self.cases if r["case"] == case and r["arm"] == method]
            self.assertEqual(len(group), 32)
            self.assertTrue(all(int(t["ac"]) == expected for t in group))

    def test_same_assignment_and_a_real_witness(self):
        for mode in ("square", "alternating"):

            def key(arm, c, mode=mode):
                return self.panel[f"{mode}/{arm}/all/{c}"]

            self.assertEqual(key("bard", "base-kit"), key("appeal", "skip-kit"))
            self.assertEqual(key("self", "base-kit"), key("self", "skip-kit"))
            self.assertEqual(
                key("appeal", "skip-kit")["answered"]
                - key("appeal", "base-kit")["answered"],
                8,
            )
        self.assertFalse(
            any(r["speaker"] == "one" for r in self.cases if r["case"] == "bad-tip")
        )

    def test_exact_check_not_frequency(self):
        self.assertEqual(audit.chance(-1), Fraction(1, 2))
        self.assertEqual(audit.chance(-1, True), Fraction(27, 40))
        self.assertEqual(audit.chance(2), Fraction(13, 20))
        self.assertEqual(audit.chance(5), Fraction(4, 5))

    def test_recovered_meetings(self):
        rows = [x for x in self.cases if x["set"] == "reroll"]
        self.assertEqual(len(rows), 768)
        self.assertEqual({r["seed"] for r in rows}, {"29122312", "30122313"})
        self.assertEqual(sum(int(r["delivery"]) for r in rows), 512)
        self.assertEqual(sum(int(r["safe"]) for r in rows), 320)
        self.assertTrue(
            all(
                r["speaker"] == "three"
                and int(r["roll"]) - 1 < 10 <= int(r["roll"]) - 1 + int(r["bonus"])
                for r in rows
            )
        )

    def test_unavailable_die(self):
        history = report.prior_stops()
        with lzma.open(report.PUBLIC / report.TAPE) as f:
            for line in f:
                tag, k, v = json.loads(line)
                if (
                    tag.startswith("replies-")
                    and v.get("gift")
                    and v["gift"]["spent"]
                    and v["gift"]["spent"][1] == "appeal"
                ):
                    break
        x = next(t for t in self.cases if t["stamp"] == k and t["set"] == "die")
        old = next(v for (_, key), v in history.items() if key == x["old"])
        rows = list(report.batch.cases())
        match = next(
            z
            for z in rows
            if z[0] == (int(x["seed"]), 0, x["mode"], "grasp")
            and z[1] == x["case"]
            and z[2] == x["arm"]
            and z[4] == "appeal"
        )
        later = next(
            z[8]
            for z in rows
            if z[0] == (*match[0][:3], "none")
            and z[1] == x["case"]
            and z[2] == x["arm"]
            and z[4] == "appeal"
        )
        v["q"] = report.help_rules.packet(match[8], "die", later)
        audit.check(v, old, x["case"])
        v["gift"]["until"] = 7000
        self.assertRaisesRegex(
            ValueError, "double-spent", audit.check, v, old, x["case"]
        )

    def test_route_requires_a_new_encounter(self):
        batches = {m: {("stairs",): routes.via_stair(m)} for m in grid_policy.MODES}
        check = grid_policy.choose(batches, routes.audit)
        self.assertEqual(check["primary"], "square")
        entry = next(r for r in batches["square"][("stairs",)] if r["entry"])
        self.assertEqual(entry["total"], 110)
        entry["total"] -= 5
        self.assertEqual(
            grid_policy.choose(batches, routes.audit)["primary"], "alternating"
        )
        alt = deepcopy(batches["square"])
        self.assertRaises(
            grid_policy.RangeConflict,
            grid_policy.choose,
            {"square": alt, "alternating": alt},
            routes.audit,
        )

    def test_equipment_and_funds(self):
        r = data(report.PUBLIC / "rigs.csv")
        self.assertEqual(len(r), 1024)
        self.assertTrue(all(max(int(v["ref"]), int(v["bard"])) <= 7506 for v in r))
        self.assertTrue(any(int(v["ref"]) < int(v["bard"]) for v in r))
        self.assertTrue(any(int(v["ref"]) > int(v["bard"]) for v in r))

    def test_page(self):
        self.assertEqual(page.render(), page.PAGE.read_bytes())
