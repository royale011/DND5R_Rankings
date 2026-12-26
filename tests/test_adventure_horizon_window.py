"""Two clocks per party, paid protections, live returns and the actual post relief."""

import json
import lzma
import unittest
from copy import deepcopy
from dataclasses import replace

from strength import horizon_choices as page
from strength.adventure import grid_policy as grid
from strength.adventure import horizon_after as check
from strength.adventure import horizon_check as audit
from strength.adventure import horizon_report as report
from strength.adventure import horizon_time as timing
from strength.adventure import horizon_watch as watch
from strength.adventure.captive_report import data


class Times(unittest.TestCase):
    def test_hour_is_not_a_message(self):
        x = timing.Opportunity(True, None, None, None, 158)
        self.assertIsNone(x.permits_hour(10))
        self.assertIsNone(replace(x, relief_announced=False).permits_hour(10))
        y = replace(x, can_reach=True, safe_seconds=3600, free_seconds=3600)
        self.assertTrue(y.permits_hour(1))
        self.assertTrue(replace(y, relief_announced=False).permits_hour(1))
        self.assertFalse(y.permits_hour(0))
        for delta in (
            {"deadline": 3757},
            {"free_seconds": 3599},
            {"safe_seconds": 0},
            {"can_reach": False},
        ):
            self.assertFalse(replace(y, **delta).permits_hour(20))

    def test_expiry_and_use(self):
        a = timing.Protection("Aid", 6, 28806, ("a", "b", "c"))
        self.assertEqual(
            [a.remaining(t) for t in (0, 6, 3606, 28805, 28806)],
            [0, 28800, 25200, 1, 0],
        )
        w = timing.Protection("Death Ward", 6, 28806, ("a",), 12)
        self.assertGreater(w.remaining(11), 0)
        self.assertEqual(w.remaining(12), 0)
        with self.assertRaises(ValueError):
            replace(a, spent=42)
        with self.assertRaises(ValueError):
            replace(w, spent=28806)

    def test_each_strike(self):
        a = {"since": 6, "until": 28806}
        h = [
            [90, "a", "giant", 7, 9, 1, True, False],
            [90, "a", "giant", 1, 8, 0, False, False],
        ]
        uses = [
            {
                "at": 90,
                "before": 7,
                "after": 1,
                "amount": 9,
                "target": "a",
                "from": "giant",
                "expires": 28806,
            }
        ]
        v = [
            [
                90,
                "giant",
                [["a", 7, 9, 1, False], ["a", 1, 8, 0, False], ["b", 9, 4, 5, False]],
            ]
        ]
        audit.protect("a", a, h, uses, v)
        wrong = deepcopy(v)
        wrong[0][2][1][0] = "b"
        with self.assertRaises(ValueError):
            audit.protect("a", a, h, uses, wrong)
        with self.assertRaises(ValueError):
            audit.protect("a", a, h, uses * 2, v)
        h[1][6] = True
        with self.assertRaises(ValueError):
            audit.protect("a", a, h, uses, v)


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = {}
        with lzma.open(report.PUBLIC / report.TAPE) as f:
            for line in f:
                tag, _key, v = json.loads(line)
                if (
                    tag in ("courier", "shelter", "assemble")
                    and v["home"]["why"] == "sheltered"
                ):
                    cls.samples.setdefault("home", v)
                if (
                    tag == "deeper"
                    and v["extension"]["rests"]
                    and any(r[2] == "cast-aid" for r in v["transition"]["watch"])
                ):
                    cls.samples.setdefault("rest", v)
                if tag == "exile" and v["banish"]:
                    note = v["banish"][-1]
                    if note.get("why") == "broken":
                        cls.samples.setdefault("broken", v)
                    if note.get("why") == "duration":
                        cls.samples.setdefault("duration", v)
                    if v["banish"][0]["sealed"]:
                        cls.samples.setdefault("denial", v)
                if tag == "wards" and v["invested"]:
                    cls.samples.setdefault("paid", v)

    def test_banishment(self):
        for group in ("broken", "duration", "denial"):
            v = deepcopy(self.samples[group])
            v["q"] = {"exile": "blocked" if group == "denial" else "local"}
            audit.exile(v)
            if group == "denial":
                v["banish"][0]["away"] = True
            else:
                v["banish"][-1]["at"] += 6
            with self.assertRaises(ValueError):
                audit.exile(v)

    def test_an_actual_hour(self):
        v = deepcopy(self.samples["rest"])
        v["q"] = {"window": "rest"}
        self.assertTrue(timing.paid_hour(v))
        e = v["extension"]
        self.assertEqual(
            timing.from_session(self.samples["paid"], e).remaining(e["at"]),
            28806 - e["at"],
        )
        v["q"]["window"] = "duty"
        with self.assertRaises(ValueError):
            timing.paid_hour(v)

    def test_one_earned_key_per_person(self):
        b = deepcopy(self.samples["home"])
        b["q"] = b["initial"]["q"]
        check.shelter(b)
        exits = [r for r in b["home"]["actions"] if r[2] == "return-gatehouse"]
        exits[2][4] = exits[0][4]
        with self.assertRaises(ValueError):
            check.shelter(b)

    def test_second_quiver(self):
        for n in (9, 10):
            q = watch.kit(n)
            self.assertEqual((q["gp"], q["paidCp"], q["load100"]), (6, 200, 7012))
            self.assertLess(q["load100"], q["limit100"])
        a = [
            r
            for r in data(report.PUBLIC / "arrows.csv")
            if r["level"] == "9"
            and r["seed"] == "24"
            and r["window"] == "duty"
            and r["mode"] == "square"
        ]
        self.assertEqual(
            {(r["spare"], r["arrows"], r["reason"]) for r in a},
            {("0", "20", "opposition"), ("1", "23", "secured")},
        )

    def test_duration_across_encounters(self):
        rows = [
            x
            for x in data(report.PUBLIC / "follow.csv.gz")
            if x["mode"] == "square" and x["plan"] == "aid4" and x["window"] == "rest"
        ]
        self.assertEqual(len(rows), 16)
        self.assertTrue(
            all(
                int(x["secondsLeft"]) > 0
                and x["rest"] == "1"
                and int(x["overBase"]) > 0
                for x in rows
            )
        )

    def test_grid_fallback(self):
        sets = {k: {"one": 1, "two": 2} for k in grid.MODES}

        def check(mode, name, row):
            grid.consistent(mode != "square" or name != "one", "single tape error")

        self.assertEqual(grid.choose(sets, check)["primary"], "alternating")
        with self.assertRaises(grid.RangeConflict):
            grid.choose(sets, lambda *x: grid.consistent(False, "both"))

    def test_archive(self):
        counts = report.verify()
        self.assertEqual(sum(counts.values()), 2146)
        self.assertEqual(counts["wards"], 1024)
        self.assertEqual(counts["deeper"], 384)
        self.assertEqual(counts["trails"], 128)

    def test_selectors(self):
        self.assertEqual(page.render(), page.PAGE.read_bytes())
        values = page.values()
        for mode in grid.MODES:
            for ref in ("all", "9", "10", "A", "B"):
                x = values["open"][mode + "/" + ref + "/keep"]
                self.assertEqual(x["n"], 128 if ref == "all" else 64)
            self.assertEqual(values["keys"][mode + "/banish-local/1"]["sheltered"], 10)
            self.assertEqual(values["after"][mode + "/all/aid4/rest"]["complete"], 16)
