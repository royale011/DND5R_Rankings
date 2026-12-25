"""Actual payment, multiple turns and real outcomes in the second 2E contact."""

import json
import lzma
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength import connection_choices as page
from strength.adventure import grid_policy
from strength.adventure import sentinel_check as check
from strength.adventure import sentinel_gate as gate
from strength.adventure import sentinel_report as r
from strength.adventure.captive_report import data


class Connection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jobs = {}
        base = r.rejoin.frozen()
        with lzma.open(r.PUBLIC / r.TAPE) as f:
            for group in r.PROGRAMS:
                jobs[group] = {}
                for q in r.requests(group, base, jobs):
                    tag, key, v = json.loads(next(f))
                    if tag != group or key != r.digest(q):
                        raise ValueError("bad input")
                    jobs[tag][key] = v | {"q": q}
        cls.opts = r.lookup(jobs)
        cls.panels = {
            (x["panel"], x["plan"]): x
            for x in data(r.PUBLIC / "summary.csv")
            if x["mode"] == "square"
        }

    def get(self, tag, n, proxy=None, info=False, finish=None, early=None, upcast=None):
        return self.opts[tag, "square", n, info, proxy, finish, early, upcast]

    def test_full_replay(self):
        self.assertEqual(r.verify(), {"primary": "square", "quarantined": {}})
        self.assertEqual(len(self.opts), 684)
        self.assertEqual(page.render(), page.PAGE.read_bytes())

    def test_knowledge_is_not_inferred_from_failure(self):
        raw = self.get("prevention", 12)
        told = self.get("prevention", 12, info=True)
        self.assertEqual(raw["lessons"], [])
        self.assertEqual(raw["stop"], "var")
        self.assertFalse(any(x[2] == "cast-prevent" for x in raw["turns"]))
        check.prefix(raw, told, 14430)
        self.assertEqual(told["lessons"][-1]["end"], 14490)
        self.assertEqual(told["actors"][0][2][4], 0)
        self.assertTrue(told["passed"])
        for option in (
            "advised",
            "observe",
            "guard",
            "separate",
            "combined",
            "survival",
        ):
            self.assertEqual(self.panels["information", option]["full"], "17")
        for k in ("lesson", "slot", "timing"):
            a = deepcopy(told)
            if k == "lesson":
                a["q"]["lesson"] = False
            if k == "slot":
                a["actors"][0][2][4] = 1
            if k == "timing":
                a["lessons"][-1]["end"] += 1
            with self.assertRaises(ValueError):
                check.inventory(a)

    def test_awareness_and_suppression_are_separate(self):
        x = self.get("responses", 12, "guard", True)
        self.assertEqual(x["alert"]["book"], 2)
        self.assertEqual([e["kind"] for e in x["contest"]], ["proxy-awareness"])
        self.assertEqual(len(x["visitors"]), 7)
        self.assertEqual(len(self.get("prevention", 12, info=True)["visitors"]), 1)
        self.assertTrue(any(t >= 14436 and i == "west-4" for t, i, *_ in x["salvos"]))

    def test_counterspell_reacts_only_to_a_real_cast(self):
        v = self.get("channel", 12, "guard")
        glow, cast, reply, after = v["contest"]
        self.assertEqual(
            [x["kind"] for x in (glow, cast, reply, after)],
            ["proxy-glow", "proxy-declare", "proxy-answer", "proxy-result"],
        )
        self.assertEqual(
            (reply["hero"], reply["rank"], reply["modifier"], reply["until"]),
            ("warlock", 5, 3, 14496),
        )
        self.assertTrue(after["interrupted"])
        self.assertEqual(cast["old"], after["slots"])
        self.assertEqual(reply["after"][4], 1)
        for field, value in (
            ("until", 14437),
            ("modifier", 8),
            ("observed", {"hp": 1}),
            ("after", reply["before"]),
        ):
            modified = deepcopy(v)
            modified["contest"][2][field] = value
            with self.assertRaises(ValueError):
                check.spells(modified)
        modified = deepcopy(v)
        del modified["contest"][1]
        with self.assertRaises(ValueError):
            check.spells(modified)

    def test_multiple_bodies_never_grant_an_extra_reaction(self):
        v = self.get("channel", 2, "guard")
        answers = [e for e in v["contest"] if e["kind"] == "proxy-answer"]
        self.assertEqual([x["hero"] for x in answers], ["warlock", "wizard", "warlock"])
        self.assertNotEqual(answers[0]["marker"], answers[2]["marker"])
        self.assertEqual(
            len(
                [
                    z
                    for z in self.get("single", 2, "guard")["contest"]
                    if z["kind"] == "proxy-glow"
                ]
            ),
            1,
        )
        self.assertEqual(self.panels["rules", "resist"]["stopped"], "0")
        self.assertEqual(self.panels["rules", "remote"]["stopped"], "4")

    def test_waking_requires_actual_recovery(self):
        v = self.get("watchers", 19, "expend")
        self.assertEqual(v["patients"][0]["oldDue"], 14508)
        self.assertEqual(v["patients"][1]["due"], 25242)
        self.assertLess(
            next(x["at"] for x in v["branch"] if x["stage"] == "reader returns"), 25242
        )
        self.assertEqual(
            self.get("responses", 19, "expend")["stop"], "no time to study"
        )
        self.assertTrue(v["passed"])
        for mode in ("clock", "watch"):
            copy = deepcopy(v)
            if mode == "clock":
                copy["patients"][1]["due"] = 14508
            else:
                copy["treatment"] = [
                    e for e in v["treatment"] if e.get("actor") != "warlock"
                ]
            with self.assertRaises(ValueError):
                check.medical(copy)

    def test_exhausted_quiver_and_close_range(self):
        for early in (True, False):
            v = self.get("sword", 24, "guard", early=early)
            check.blade(v)
            wrong = deepcopy(v)
            wrong["edges"][1]["to"] = [0, 0, 0]
            with self.assertRaises(grid_policy.RangeConflict):
                check.geometry("square", None, wrong)
        old = self.get("channel", 52, "guard")
        self.assertEqual(old["final"][-1]["hp"], 1)
        self.assertGreater(self.get("channel_later", 52, "guard")["at"], old["at"])

    def test_a_route_can_survive_the_loss_of_the_wizard(self):
        for higher in (False, True):
            v = self.get("relay", 24, "guard", early=False, upcast=higher)
            self.assertTrue(v["passed"])
            self.assertEqual(len(v["halted"]), 1 + int(higher))
            self.assertEqual(sum(x["dead"] for x in v["final"]), 2)
            self.assertTrue(all(x[1] == "rogue" and x[3] == 2 for x in v["rolls"]))
            self.assertEqual(v["key"]["holder"], "follow-lead")
            self.assertEqual(v["alert"]["book"], 3)
            self.assertTrue(all(t[2] != "2e-unarmed" for t in v["turns"]))
            forged = deepcopy(v)
            forged["q"]["detail"] = forged["q"]["returnGroup"]
            forged["rolls"][0][3] = 9
            with self.assertRaises(ValueError):
                gate.gate(forged)

    def test_local_gate_chances(self):
        self.assertEqual(gate.before_help(1)[:3], (F(2, 5), F(3, 5), 0))
        self.assertEqual(gate.before_help(1, 0, 1)[:3], (F(16, 25), F(9, 25), 0))
        self.assertEqual(gate.before_help(5)[0], F(61, 150))
        self.assertEqual(gate.before_help(5, 0, 10)[0], F(404, 625))
        for hp in (5, 16, 22, 27, 37):
            a = gate.before_help(hp)
            b = gate.before_help(hp, 0, 10)
            self.assertGreater(b[0], a[0])
            self.assertLess(b[1], a[1])
