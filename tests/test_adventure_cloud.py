"""2E. No hidden targeting, no free rescue, no skipped conditions."""

import json
import lzma
import unittest
from copy import deepcopy

from strength import cloud_choices
from strength.adventure import cloud_check as audit
from strength.adventure import cloud_report as report
from strength.adventure import cloud_tables as stats
from strength.adventure import cloud_trial as trial
from strength.adventure import grid_policy, rejoin
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


def lookup(table, **keys):
    matches = [
        t
        for t in data(report.PUBLIC / (table + ".csv"))
        if all(t[k] == str(v) for k, v in keys.items())
    ]
    if len(matches) != 1:
        raise AssertionError((table, keys, len(matches)))
    return matches[0]


class Cloud(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = {}
        requested = {
            digest(q): q
            for q in trial.cases(rejoin.frozen())
            if q["feature"] == "plain"
            and q["origin"] == "middle"
            and q["retry"] in (19, 26, 52)
        }
        with lzma.open(report.PUBLIC / report.TAPE) as file:
            for line in file:
                name, key, v = json.loads(line)
                if name != "cloud":
                    break
                if key in requested:
                    q = requested[key]
                    cls.sample[q["lane"], q["retry"]] = v | {"q": q}
                if len(cls.sample) == 6:
                    break
        assert len(cls.sample) == 6

    def test_authentic_tables(self):
        self.assertEqual(report.verify(), {"primary": "square", "quarantined": {}})

    def test_opaque_segment(self):
        center = (2.5, 2.5)
        for a, b in [((-30, 0), (0, 0)), ((-30, 0), (30, 0)), ((0, 0), (0, 0))]:
            self.assertFalse(audit.sight(a, b, center))
            self.assertFalse(audit.sight(b, a, center))
        self.assertTrue(audit.sight((-30, 0), (-20, 0), center))
        self.assertTrue(audit.sight((-30, 0), (0, 0), None))

    def test_real_observer_vs_spare_reaction(self):
        for trial_no, spare in [(26, ["wizard"]), (52, [])]:
            v = self.sample["square", trial_no]
            e = next(h for h in audit.selected(v, "sight") if h["memory"])
            self.assertEqual(e["observers"], [])
            self.assertEqual(e["available"], spare)
            self.assertFalse(any(e["visibleTo"].values()))
            self.assertTrue(
                all(
                    a["token"] != e["token"]
                    for a in v["contest"]
                    if a["kind"] == "proxy-answer"
                )
            )
        v = self.sample["square", 26]
        self.assertEqual(
            audit.selected(v, "sight")[2]["observers"], ["warlock", "rogue"]
        )

    def test_no_shared_eyes(self):
        v = deepcopy(self.sample["square", 26])
        e = audit.selected(v, "sight")[1]
        e["visibleTo"][e["host"]] = ["wizard"]
        with self.assertRaises(grid_policy.RangeConflict):
            audit.geometry("square", None, v)

    def test_immediate_memory_expires(self):
        v = deepcopy(self.sample["square", 26])
        e = audit.selected(v, "sight")[1]
        e["positions"]["wizard"][0] += 10
        self.assertRaises(ValueError, audit.casting, v)

    def test_suppression_and_reserve(self):
        v = deepcopy(self.sample["square", 26])
        result = next(e for e in v["contest"] if e["kind"] == "proxy-result")
        self.assertEqual(result["slots"][4], 2)
        result["slots"][4] += 1
        self.assertRaises(ValueError, audit.casting, v)

    def test_body_is_not_an_automatic_con_save_failure(self):
        v = self.sample["square", 19]
        hits = audit.selected(v, "save")
        self.assertEqual([h["why"] for h in hits], ["cast", "end"])
        h = next(h for h in hits[0]["checks"] if h["g"] == "cleric")
        self.assertEqual(h["hp"], 0)
        self.assertTrue(1 <= h["face"] <= 20)
        self.assertEqual(h["passed"], h["face"] + 2 >= 17)
        self.assertEqual(hits[1]["actor"], "cleric")
        self.assertEqual(hits[0]["at"], hits[1]["at"])
        self.assertEqual(
            [stats.first_turn(i, s) for i in (1, 2) for s in (False, True)],
            [1, 9, 9, 19],
        )

    def test_no_double_pulse_or_early_drift(self):
        v = deepcopy(self.sample["square", 19])
        e = audit.selected(v, "save")[1]
        v["fog"].insert(v["fog"].index(e), deepcopy(e))
        self.assertRaises(ValueError, audit.field, v)
        x = deepcopy(self.sample["square", 26])
        audit.selected(x, "shift")[0]["at"] -= 6
        self.assertRaises(ValueError, audit.field, x)

    def test_turn_meter_and_fallback(self):
        # Two diagonal steps in the warlock's lane cost 5+10 on the alternate ruler.
        cases = {k: {1: deepcopy(self.sample[k, 26])} for k in grid_policy.MODES}

        def steps(k):
            return [
                x
                for x in audit.selected(cases[k][1], "step")
                if x["id"] == "warlock" and x["dir"] == 1
            ]

        self.assertEqual([x["feet"] for x in steps("alternating")], [5, 10, 5, 5])
        self.assertEqual([x["feet"] for x in steps("square")], [5] * 4)
        steps("square")[0]["feet"] = 10
        self.assertEqual(
            grid_policy.choose(cases, audit.geometry)["primary"], "alternating"
        )
        steps("alternating")[1]["feet"] = 5
        self.assertRaises(
            grid_policy.RangeConflict, grid_policy.choose, cases, audit.geometry
        )

    def test_departure_does_not_price_as_free_aim(self):
        for mode in grid_policy.MODES:
            v = self.sample[mode, 26]
            when = {e["at"] for e in audit.selected(v, "step") if e["id"] == "rogue"}
            self.assertFalse(
                any(
                    e[0] in when and e[2] in ("aim-bow", "blade-aim")
                    for e in v["turns"]
                )
            )

    def test_complete_denominator(self):
        for mode in grid_policy.MODES:
            base = lookup(
                "summary",
                lane=mode,
                origin="middle",
                feature="plain",
                answer="move",
                block="all",
            )
            self.assertEqual(
                [
                    int(base[k])
                    for k in (
                        "n",
                        "cloud",
                        "previous",
                        "blocked",
                        "clear",
                        "lost",
                        "full",
                    )
                ],
                [32, 14, 5, 3, 29, 3, 18],
            )
            dispel = lookup(
                "summary",
                lane=mode,
                origin="middle",
                feature="plain",
                answer="dispel",
                block="formed",
            )
            self.assertEqual(
                [int(dispel[k]) for k in ("n", "run", "reserve", "dispel")],
                [14, 8, 8, 4],
            )
            self.assertEqual(
                lookup(
                    "summary",
                    lane=mode,
                    origin="middle",
                    feature="diviner",
                    answer="move",
                    block="all",
                )["cloud"],
                "8",
            )

    def test_followups_are_not_extra_openings(self):
        for mode in grid_policy.MODES:
            for version in ("fresh", "fixed"):
                group = lookup("follow", lane=mode, attack="fog", variant=version)
                self.assertEqual(group["n"], "14")
                base = lookup(
                    "abilities",
                    lane=mode,
                    variant=version,
                    feature="plain",
                    batch="all",
                )
                self.assertEqual(
                    (base["full"], base["deaths"]), (group["full"], group["deaths"])
                )
                for feature in ("evoker", "fiend", "diviner"):
                    r = lookup(
                        "abilities",
                        lane=mode,
                        variant=version,
                        feature=feature,
                        batch="all",
                    )
                    self.assertEqual(
                        int(r["full"]) - int(base["full"]),
                        int(r["gained"]) - int(r["lostFull"]),
                    )
        self.assertEqual(
            lookup("order", lane="square", variant="fixed", attack="fog", retry=2)[
                "order"
            ],
            "rogue warlock",
        )

    def test_care_after_dispel(self):
        for face, stable in [(3, 0), (9, 1)]:
            row = lookup(
                "flanks",
                lane="square",
                retry=19,
                spread=1,
                aid=1,
                sacrifice=0,
                face=face,
            )
            self.assertEqual(
                [int(row[k]) for k in ("steps", "stabilized", "full")],
                [4, stable, stable],
            )

    def test_page(self):
        self.assertEqual(cloud_choices.render(), cloud_choices.PAGE.read_bytes())
