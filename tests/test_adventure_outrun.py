"""The city observation line is not an obstacle in the adventure."""

import unittest
from copy import deepcopy

from strength import outrun_choices as page
from strength.adventure import gala_report as gala
from strength.adventure import outrun_audit as check
from strength.adventure import outrun_bounds as bound
from strength.adventure import outrun_contact as contact
from strength.adventure import outrun_foot as foot
from strength.adventure import outrun_stats as stats
from strength.adventure import outrun_stride as stride
from strength.adventure import reacquire_batch as prior
from strength.adventure import reacquire_replay as replay
from strength.adventure import reacquire_sight as sight


class Closing(unittest.TestCase):
    def test_grid_of_bounds(self):
        self.assertEqual(check.bounds(), 42336)

    def test_order_and_action(self):
        case = bound.Lead(10, 25, 10)
        self.assertEqual(bound.arrival(case), (None, None))
        self.assertEqual(bound.arrival(case, moves_first=False), (1, 1))
        self.assertEqual(bound.arrival(bound.Lead(30, 20, 20)), (2, 3))

    def test_dashing_not_a_free_grab(self):
        p = bound.test(bound.Lead(30, 20, 15))
        self.assertEqual(
            (p["ability"], p["reach"], p["attempt"]), ("dash-only", 3, None)
        )
        self.assertEqual(bound.test(bound.Lead(30, 10, 15))["attempt"], 2)
        self.assertEqual(bound.test(bound.Lead(25, 5, 15))["minimumSaves"], 0)

    def test_contact_is_not_retroactively_cancelled(self):
        self.assertFalse(bound.assess(5, 5, [1, 4], [5, 5], held=True)["secure"])
        self.assertFalse(bound.assess(30, 30, [0, 5], [6, 9])["secure"])
        self.assertFalse(bound.assess(50, 5, [1, 4], [6, 8])["secure"])
        self.assertFalse(bound.assess(30, 30, [1, 4], [6, 8], active=False)["secure"])

    @classmethod
    def setUpClass(cls):
        cls.cards = prior.old.party()
        wanted = {(30122311, 88), (30122312, 102), (29122313, 120)}
        cls.cases = {}
        for key, k, x, _ in prior.starts(cls.cards):
            if k == "relief" and key[2:] == ("square", "grasp") and key[:2] in wanted:
                policy = sight.RULES["follow" if key[1] == 120 else "aid"]
                r = replay.chase(
                    key[0], key[1], False, key[-1], x, cls.cards["Ranger"], policy
                )
                cls.cases[key[1]] = key, x, r, policy
                if len(cls.cases) == len(wanted):
                    break

    def test_preserve_both_ten_foot_balances(self):
        for n, oldgap, shot in ((88, 30, 50), (102, 50, 75)):
            key, x, r, rule = self.cases[n]
            self.assertEqual(stats.check(key, x, r)["gap"], oldgap)
            paid = stride.project(key, x, r, rule, "paid")
            self.assertEqual(paid["rush"], r["rush"])
            self.assertEqual(paid["wear"], r["wear"])
            gain = stats.check(key, x, paid)
            self.assertEqual(
                (gain["gap"], gain["thrown"], gain["secure"]), (oldgap + 10, shot, 1)
            )
            self.assertEqual(paid["stop"], "street-contact")
            check.stride(key, x, paid, "paid", rule, self.cards)

    def test_no_future_counter_leaks(self):
        key, x, r, rule = self.cases[88]
        rec = stride.project(key, x, r, rule, "paid")
        before = deepcopy(r)
        before["wear"] = [5, 5]
        before["rush"] = [19, 20]
        before["actions"][-1][-1] = [19, 20, 5, 5]
        self.assertEqual(stride.project(key, x, before, rule, "paid"), rec)

    def test_no_second_move_on_an_escape(self):
        key, x, r, rule = self.cases[120]
        strict = contact.clock(key, x, r, contact.CASES["both"], policy=rule)
        braced = contact.clock(key, x, r, contact.CASES["brace"], policy=rule)
        self.assertEqual(strict["stop"], "still-on-line")
        drop = foot.land(key, x, r, strict, dash=False, side=True)
        climb = foot.land(key, x, r, strict, dash=True, side=True)
        self.assertEqual((drop["hp"], drop["prone"], drop["status"]), (5, True, "held"))
        self.assertEqual(
            (climb["hp"], climb["prone"], climb["status"]), (10, False, "held")
        )
        self.assertEqual(
            foot.land(key, x, r, braced, dash=True, side=True)["status"], "unavailable"
        )

    def test_fifth_level_is_not_custody(self):
        key, x, r, rule = self.cases[120]
        c = contact.clock(key, x, r, contact.CASES["both"], policy=rule)
        self.assertEqual((c["wear"][0], c["hp"], c["grip"]), (5, 10, False))
        self.assertIsNone(foot.land(key, x, r, c, dash=True, side=False)["grasp"])

    def test_old_and_new_classifications_stay_distinct(self):
        view = page.values()
        for role, expected in (("follow", (43, 6, 5)), ("aid", (45, 6, 3))):
            c = view["catch"]["square/grasp/" + role + "/paid"]
            self.assertEqual((c["total"], c["steady"], c["far"]), expected)
        self.assertEqual(page.render(), page.PAGE.read_bytes())


class Gala(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = gala.full.gem.earlier.party()
        key, q, s = next(
            v
            for v in gala.ward.starts(cls.cards)
            if v[0] == (29122310, 87, "square", "grasp")
        )
        cls.key = key
        cls.q = q
        cls.s = s
        cls.trials = {
            name: (source, h, v, r, g, packet)
            for name, source, h, v, r, g, packet in gala.tickets(key, q, s, cls.cards)
        }

    def test_no_staff_exclusion(self):
        self.assertEqual(
            gala.full.authority(),
            "a6d3ddc72bfbcefe92b156c4f69b4aa79b8ccec27bc4792f6040ad34e40feee5",
        )
        for _, h, _, _, _, q in self.trials.values():
            entry, _, arrival, was_locked, permission = q["expedition"]["relief"]
            self.assertTrue(was_locked and permission and entry >= arrival > h["owner"])

    def test_first_wall_cut_does_not_read_later_success(self):
        for key, q, s in gala.ward.starts(self.cards):
            i = next(
                (
                    i
                    for i, a in enumerate(s["events"])
                    if a[1] == "move" and type(a[2]) is int
                ),
                None,
            )
            if i is not None:
                break
        actual = gala.full.opening(key, q, s, self.cards)
        changed = s | {
            "events": s["events"][: i + 1] + [[20000, "made-up"]],
            "stop": "changed",
            "at": 21100,
        }
        self.assertEqual(gala.full.opening(key, q, changed, self.cards), actual)
        self.assertEqual(actual["stop"], "at-wall")

    def test_same_blow_lands_only_on_armor_fifteen(self):
        _, armor, _, a, *_ = self.trials["kit"]
        _, magic, _, b, *_ = self.trials["ward"]
        self.assertIsNone(a)
        self.assertEqual(b["stop"], "clear")
        self.assertEqual((armor["hp"], magic["hp"]), (1, 2))
        for candidate, expected in ((armor, [2, 2]), (magic, [0, 0])):
            self.assertEqual(
                [r[6] for r in candidate["log"] if r[1] == "strike" and r[5] == 12],
                expected,
            )

    def test_no_retrospective_stacking(self):
        s = self.trials["ref"][0]
        with self.assertRaises(ValueError):
            gala.full.route(self.key, self.q, s, "ward", self.cards, leather=True)

    def test_no_change_to_the_ordinary_slot(self):
        for k, j in (("ref", "control"), ("kit", "ref-kit")):
            self.assertEqual(self.trials[k][:4], self.trials[j][:4])

    def test_defense_results(self):
        d = page.values()["gallery"]
        for name, total, free in (
            ("ref", 715, 450),
            ("kit", 774, 482),
            ("ward", 801, 500),
        ):
            v = d["square/grasp/" + name]
            self.assertEqual(
                (v["starts"], v["delivery"], v["free"]), (1024, total, free)
            )
        self.assertEqual(d["alternating/grasp/ward"]["delivery"], 738)

    def test_unearned_armor_is_rejected(self):
        q = self.trials["ward"][-1]
        with self.assertRaises(ValueError):
            gala.equipment(
                "ward",
                q,
                {"body": [["examined", "street", 8, [2]]], "ward": {"ac": 16}},
            )

    def test_handoff_requires_the_wearer(self):
        q = self.trials["kit"][-1]
        with self.assertRaises(ValueError):
            gala.equipment(
                "kit",
                q,
                {
                    "body": [
                        ["examined", "street", 8, [2]],
                        ["three", "street", 1, []],
                    ],
                    "suit": {
                        "location": {"holder": "one", "at": "street"},
                        "dressing": [],
                    },
                },
            )

    def test_source_does_not_offer_a_second_loan(self):
        self.assertEqual(len(gala.suit.rules()), 64)
        self.assertEqual(
            self.trials["ward"][-1]["expedition"]["ward"]["target"], "three"
        )


if __name__ == "__main__":
    unittest.main()
