"""Regression tests against the actual openings and deliberately broken contact histories."""

import json
import lzma
import unittest
from copy import deepcopy

from strength import reacquire_choices as ui
from strength.adventure import reacquire_audit as audit
from strength.adventure import reacquire_batch as batch
from strength.adventure import reacquire_carry as carry
from strength.adventure import reacquire_native as native
from strength.adventure import reacquire_relay as relay
from strength.adventure import reacquire_replay as replay
from strength.adventure import reacquire_report as report
from strength.adventure import reacquire_sight as sight
from strength.adventure.validation import digest


class Search(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = batch.old.party()
        cls.examples = {}
        wanted = {(29122310, 67), (30122311, 27), (30122311, 88), (30122312, 102)}
        for key, k, x, q in batch.starts(cls.cards):
            if key[:2] in wanted and key[2:] == ("square", "grasp") and k == "relief":
                cls.examples[key[1]] = (key, x, q)
                if len(cls.examples) == 4:
                    break

    def case(self, i, name="follow", **extra):
        key, x, _ = self.examples[i]
        rule = sight.RULES[name]
        r = replay.chase(
            key[0], key[1], False, key[-1], x, self.cards["Ranger"], rule, **extra
        )
        audit.check(key, x, r, rule, **extra)
        return r

    def test_follow_without_coordinates(self):
        track = sight.Trail()
        rule = sight.RULES["follow"]
        track.lost(40, rule)
        self.assertEqual((track.mode, track.goal, track.seen), ("search", 41, None))
        track.inspect(41, rule)
        self.assertEqual(track.goal, 47)
        for target in (48, 50, 66):
            self.assertFalse(sight.visible(46, target, rule))
            self.assertTrue(sight.visible(47, target, rule))
        self.assertTrue(track.observe(50))
        self.assertEqual((track.goal, track.resumed, track.seen), (None, 1, 50))
        self.assertFalse(track.observe(51))

    def test_never_spend_hidden_branch(self):
        track = sight.Trail()
        rule = sight.RULES["follow"]
        track.observe(68)
        track.lost(70, rule, fork=72)
        self.assertEqual((track.goal, track.seen), (72, 68))
        with self.assertRaises(ValueError):
            track.inspect(73, rule)
        track.inspect(72, rule)
        self.assertEqual(track.mode, "cold")
        with self.assertRaises(ValueError):
            track.observe(81)

    def test_no_evidence_no_pursuit(self):
        track = sight.Trail()
        track.lost(40, sight.RULES["no-lead"])
        self.assertEqual(track.mode, "cold")

    def test_window_cost_and_budget(self):
        r = self.case(67)
        seen = next(e for e in r["actions"] if e[1] == "found")
        self.assertEqual(seen[2:], [47, 50, [5, 3, 0, 0]])
        self.assertEqual(
            [e[2:8] for e in r["actions"] if e[:3] == [seen[0], "walk", 1]],
            [[1, 40, 49, 55, 60, "dash"]],
        )
        self.assertFalse(any(e[:2] == [seen[0], "grab"] for e in r["actions"]))
        self.assertEqual(r["wear"][0], 5)
        self.assertEqual(self.case(67, "no-lead")["stop"], "clear")

    def test_recontact_never_resets(self):
        r = self.case(67)
        key, x, _ = self.examples[67]
        next(e for e in r["actions"] if e[1] == "found")[-1][1] = 0
        with self.assertRaisesRegex(ValueError, "reset"):
            audit.check(key, x, r, sight.RULES["follow"])

    def test_wrong_movement_not_a_variant(self):
        r = self.case(67)
        key, x, _ = self.examples[67]
        next(e for e in r["actions"] if e[:3] == [r["release"], "walk", 1])[5] -= 5
        with self.assertRaises(report.grid.RangeConflict):
            audit.check(key, x, r, sight.RULES["follow"])

    def test_no_award_from_reaching_the_end(self):
        for i in (88, 102):
            self.assertEqual(self.case(i, "early")["stop"], "clear")
            aided = self.case(i, "aid")
            self.assertEqual(aided["stop"], "street-contact")
            self.assertTrue(aided["help"][0][-1])
            self.assertEqual(self.case(i, "aid", extra=1)["stop"], "clear")

    def test_checks_do_not_issue_a_second_round(self):
        r = self.case(88, "aid")
        present = r["actions"]
        give = next(e for e in present if e[1] == "give")
        spend = r["help"][0]
        self.assertLess(give[2], 66)
        self.assertLessEqual(give[3], 60)
        self.assertLess(present.index(give), present.index(spend))
        self.assertEqual(spend[2], 2)
        self.assertEqual(len([e for e in present if e[1] == "give"]), 1)
        key, x, _ = self.examples[88]
        present.insert(present.index(give) + 1, deepcopy(give))
        with self.assertRaisesRegex(ValueError, "unearned grant"):
            audit.check(key, x, r, sight.RULES["aid"])

    def test_same_map_same_cost_until_city_boundary(self):
        _, x, _ = self.examples[67]
        base, _ = replay.segment(x, 0)
        for layout in ("blocks", "bend", "open"):
            line, turns = replay.segment(x, 2, layout)
            self.assertEqual(line[: len(base)], base)
            self.assertEqual(audit.cost(line, 66, len(line) - 1), 660)
            self.assertEqual(len(turns), {"blocks": 12, "bend": 5, "open": 4}[layout])

    def test_late_arrival_cannot_retroactively_drag(self):
        r = self.case(27, "guard")
        _, x, _ = self.examples[27]
        s = relay.Support(90)
        alarm = relay.alert(r, s)
        self.assertEqual(
            relay.opportunity(r, x, alarm[0], False, s)["result"], "not-ready"
        )
        self.assertEqual(relay.opportunity(r, x, 7392, False, s)["drag"], 10)
        with self.assertRaises(ValueError):
            relay.Support(77)

    def test_specific_difference_is_a_check_not_a_class_bonus(self):
        key, x, _ = self.examples[27]
        r = self.case(27, "guard")
        s = relay.Support(90)
        outcomes = []
        for name, when in (("Ref", 7392), ("Wizard", 5436)):
            a = relay.opportunity(r, x, when, False, s)
            end = carry.follow(
                key[0],
                27,
                False,
                True,
                x,
                r,
                a,
                s,
                self.cards[name],
                self.cards["Ranger"],
                patrol=4,
            )
            outcomes.append(end["stop"])
            self.assertEqual(end["trace"][1][3], [9, 19])
        self.assertEqual(outcomes, ["route-end", "concealed"])

    def test_receipt_bound_to_dashes(self):
        key, _, _, _, r, qs = next(batch.groups(self.cards))
        with lzma.open(report.PUBLIC / report.TAPE, "rb") as f:
            plan, address, v = json.loads(next(f))
        q = qs["Ref"]
        self.assertEqual((plan, address), (key[-1], digest(q)))

        def check():
            native.verify(r, q, v, batch.CODE[plan], batch.DRIVER[plan])

        check()
        v["foot"]["counts"][1] = 0
        with self.assertRaisesRegex(ValueError, "lost effort"):
            check()

    def test_public_numbers(self):
        d = ui.values()
        rows = d["base"]
        r = rows["square/grasp/follow"]
        self.assertEqual(
            [
                r[f]
                for f in (
                    "deliveries",
                    "roof",
                    "back",
                    "search",
                    "free",
                    "quit",
                    "both",
                    "held",
                    "close",
                    "exposed",
                )
            ],
            [580, 71, 71, 42, 365, 149, 31, 46, 23, 43],
        )
        self.assertEqual(
            [
                rows["square/grasp/" + k]["free"]
                for k in ("early", "aid", "foot", "no-lead")
            ],
            [372, 410, 396, 400],
        )
        self.assertEqual(rows["alternating/grasp/follow"]["free"], 303)
        self.assertEqual(d["lengths"]["square/grasp/two"]["660blocks"], 396)
        self.assertEqual(ui.PAGE.read_bytes(), ui.render())


if __name__ == "__main__":
    unittest.main()
