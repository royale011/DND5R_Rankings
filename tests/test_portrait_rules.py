import unittest
from fractions import Fraction as F

from strength.adventure import portrait_rules as p
from strength.adventure.captive_report import data


class Restoration(unittest.TestCase):
    def test_local_review(self):
        record = p.selection()
        self.assertEqual(
            (record["level"], record["others"], record["decision"]),
            (5, ["2A", "2B"], "retain"),
        )
        a = ("A", "Gorba", True, True, True, True, False, False)
        b = ("B", "Glitter", True, True, True, True, True, False)
        self.assertEqual(p.uses([a]), {"Gorba"})
        self.assertRaises(ValueError, p.uses, [a, b])
        self.assertEqual(p.uses([a, b], summoned_control=True), {"Gorba", "Glitter"})
        self.assertRaises(ValueError, p.uses, [a, ("A", *b[1:])], summoned_control=True)
        self.assertRaises(ValueError, p.uses, [("C", "Sylvarie", False, *a[3:])])
        self.assertRaises(ValueError, p.uses, [(*a[:-1], True)])

    def test_method(self):
        self.assertEqual(p.attempt(cursed=True, athletics=22), "blocked")
        self.assertEqual(p.attempt(cursed=False, athletics=18), "destroyed")
        self.assertEqual(p.attempt(cursed=False, athletics=17), "psychic-4d6")
        self.assertEqual(
            p.attempt(cursed=False, athletics=22, disruption_needed=True), "unresolved"
        )
        self.assertEqual(
            p.attempt(
                cursed=False, athletics=18, disruption_needed=True, disrupted=True
            ),
            "destroyed",
        )
        self.assertRaises(
            ValueError, p.attempt, cursed=False, splash=True, athletics=20
        )
        self.assertEqual(p.risk(4), 1)
        self.assertEqual(p.risk(25), 0)
        self.assertEqual(p.risk(24), F(1, 1296))

    def test_components(self):
        parameters = {
            "celestial": True,
            "actually_available": True,
            "fresh": True,
            "allowed": True,
            "used": True,
        }
        self.assertTrue(p.application(**parameters))
        for name in parameters:
            self.assertFalse(p.application(**(parameters | {name: False})))
        self.assertEqual(p.attempt(cursed=False, splash=True), "destroyed")
        self.assertEqual(p.attempt(cursed=True, splash=True), "blocked")

    def test_check_or_damage(self):
        a = (7, True, 0, False, False, False)
        b = (-1, False, 7, True, False, False)
        c = (-1, False, 0, False, False, True)
        person = p.trial((a, b, c, c))
        self.assertEqual(person[0], F(1, 2))
        self.assertEqual(person[1], F(1, 2))
        self.assertEqual(person[2], F(1, 2))
        self.assertEqual(person[-1], F(3, 4))
        self.assertEqual(p.trial((a, a, c, c))[1:3], (F(3, 4), 0))

    def test_all_four(self):
        self.assertEqual(p.selection()["tierSlots"], [13, 12])
        self.assertEqual(p.selection()["ifRemoved"], {"2A": "1/12", "2B": "1/12"})
        self.assertEqual(p.relay((), retry=True, help_available=True), (0, 0, 0))
        self.assertEqual(
            p.relay(((7, True, 24),), retry=True, help_available=True), (0, 0, 0)
        )
        # A single trained adventurer cannot help themself. At 25 HP,
        # any failure will pass the task on, regardless of the policy.
        actor = (7, True, 25)
        one = p.relay((actor,), retry=True, help_available=True)
        self.assertEqual(one, (F(1, 2), F(15, 64), F(1, 16)))
        both = p.relay((actor, actor), retry=False, help_available=False)
        self.assertEqual(both[0], F(3, 4))
        self.assertEqual(both[-1], F(3, 16))
        allies = p.relay((actor, (7, True, 24)), retry=True, help_available=True)
        self.assertEqual(allies[-1], F(3, 4) ** 4)
        self.assertEqual(
            p.relay((actor,) * 4, retry=False, help_available=False)[2], F(1, 2)
        )
        self.assertEqual(
            p.relay((actor, (7, False, 24)), retry=True, help_available=True), one
        )
        self.assertRaises(
            ValueError, p.relay, ((7, True, 0),), retry=False, help_available=False
        )

    def test_chained_damage(self):
        # From 29 HP the only extra chance is exactly 4 damage.
        self.assertEqual(
            p.relay(((7, False, 29),), retry=True, help_available=False)[0],
            F(1, 2) + F(1, 4 * 1296),
        )
        self.assertEqual(
            p.relay(((7, False, 29),), retry=False, help_available=False)[0], F(1, 2)
        )
        from collections import Counter
        from functools import lru_cache
        from itertools import product

        rolls = Counter(sum(i) for i in product(range(1, 7), repeat=4))

        @lru_cache(None)
        def sequential(need, hp, next_hp):
            if not need:
                return F(1)
            if hp <= 24:
                if next_hp == 0:
                    return F()
                return sequential(need, next_hp, 0)
            return sequential(need - 1, hp, next_hp) / 2 + sum(
                n * sequential(need, hp - v, next_hp) for v, n in rolls.items()
            ) / (2 * 1296)

        stats = p.relay(
            ((7, False, 38), (7, False, 32)), retry=True, help_available=False
        )
        self.assertEqual(stats[2], sequential(4, 38, 32))
        self.assertEqual(stats[1], sum(sequential(i, 38, 32) for i in range(1, 5)) / 4)

    def test_repeat_slots(self):
        t = {"known": ["Dispel Magic"], "slots": [4, 3, 2], "pact": None}
        self.assertEqual(p.slots(t), 2)
        self.assertEqual(p.slots(t | {"known": []}), 0)
        self.assertEqual(
            p.slots(t | {"slots": [3, 0], "pact": {"rank": 3, "count": 1}}), 1
        )
        self.assertEqual(
            p.slots(t | {"slots": [3, 0], "pact": {"rank": 2, "count": 2}}), 0
        )
        a = (-1, False, 6, True, False, False, 32, 2)
        b = (7, True, 0, False, False, False, 44, 0)
        self.assertEqual(p.diagnostic((a, b, b, b))[-2:], (True, False))
        self.assertEqual(p.diagnostic((a, b, a, b))[-2:], (True, True))
        self.assertEqual(p.diagnostic((b, b, b, b))[-2:], (False, False))

    def test_same_actions_different_beneficiaries(self):
        # The identity of the first named person is known *in this control*.
        # Equal per-person weighting is 75% total for the other three.
        people = [v for v in data(p.PUBLIC / "relay.csv.gz") if v["identity"] != "Ref"]
        self.assertEqual(len(people), 569)
        for key, small, large in (
            ("Safe", 5.372517425, 16.117552276),
            ("Help", 6.383683037, 19.151049111),
        ):
            for other, n, peak in ((F(1, 4), 1, small), (F(3, 4), 32, large)):
                pairs = []
                for row in people:
                    main = F(row["first" + key + "Delta"])
                    equal = F(row["share" + key + "Delta"])
                    rest = (4 * equal - main) / 3
                    after = main * (1 - other) + other * rest
                    if other == F(3, 4):
                        self.assertEqual(after, equal)
                    pairs.append((main, after))
                change = [abs(a - b) for a, b in pairs if a * b < 0]
                self.assertEqual(len(change), n)
                self.assertLess(max(change), F(4, 1000))
                self.assertAlmostEqual(
                    100 * float(max(abs(a - b) for a, b in pairs)), peak
                )

    def test_report(self):
        p.run()
        t = data(p.PUBLIC / "agents.csv.gz")
        self.assertEqual(len(t), 570)
        self.assertEqual(
            sum(v["identity"] == "Wizard" and v["familiar"] == "1.0" for v in t), 1
        )
        self.assertEqual(len(data(p.PUBLIC / "changes.csv.gz")), 3983)
        follow = data(p.PUBLIC / "relay.csv.gz")
        self.assertEqual(len(follow), 570)
        self.assertEqual(len(data(p.PUBLIC / "history.csv")), 2038)
        for v in follow:
            self.assertEqual(v["rankEligible"], "False")
            self.assertGreaterEqual(float(v["firstSafe"]), float(v["shareSafe"]))
            self.assertGreaterEqual(float(v["shareSafe"]), float(v["fourSafe"]))
            self.assertGreaterEqual(float(v["fourHelp"]), float(v["fourSafe"]))
            self.assertGreaterEqual(float(v["fourSafe"]), float(v["fourBacklash"]))
            self.assertGreaterEqual(float(v["oneSlot"]), float(v["fourSlots"]))
        self.assertTrue(all(v["rankEligible"] == "False" for v in t))


if __name__ == "__main__":
    unittest.main()
