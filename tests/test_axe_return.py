from unittest import TestCase

from strength.adventure import axe_return as axe
from strength.adventure.captive_report import data


def contact(version, *, owner=1, target="Dispel Magic"):
    return axe.Exit(
        axe.SEEDS[0],
        target,
        version=version,
        mode="square",
        owner=owner,
        slots=2,
        wake=False,
    )


class Fixed:
    def __init__(self, face):
        self.face = face

    def number(self, key, sides):
        return self.face

    def dice(self, key, n, sides):
        return n


class Instrument(TestCase):
    def test_bonus_versus_start(self):
        old = contact("MM")
        new = contact("XMM")
        for fight in (old, new):
            fight.rng = Fixed(1)
            fight.enemy(1)
        self.assertFalse(old.slept)
        self.assertEqual(new.slept, set(range(4)))
        self.assertTrue(new.count["pickupWindow"])
        old.player(1, 1)
        self.assertTrue(old.ground)
        old.player(1, 2)
        new.rng = old.rng = Fixed(18)
        new.player(1, 1)
        old.player(1, 3)
        self.assertIn(1, old.slept)
        self.assertNotIn(1, new.slept)
        self.assertTrue(new.ground)
        self.assertTrue(new.extra)
        self.assertEqual(new.count["retry"], 1)
        old.hurt(1, 1)
        self.assertIn(1, old.immune)
        old.player(2, 3)
        self.assertFalse(old.ground)
        self.assertEqual(old.owner, 2)
        self.assertEqual(old.chain[0][1:], (1, 2))

    def test_mastery_and_healing(self):
        x = contact("XMM")
        x.rng = Fixed(20)
        x.player(0, 1)
        self.assertEqual(
            (x.count["mastery"], x.count["hew"], x.count["smite"]), (2, 1, 1)
        )
        self.assertEqual(x.hp, 78 - (3 * (3 + 4) + 6 + 8))
        y = contact("XMM")
        y.rng = Fixed(20)
        y.hurt(3, 24)
        y.player(0, 1)
        self.assertEqual(y.team[3].hp, 17)
        self.assertEqual((y.count["mastery"], y.count["hew"], y.healing), (2, 0, 3))
        z = contact("XMM", owner=0)
        z.rng = Fixed(15)
        z.player(0, 1)
        self.assertEqual((z.count["mastery"], z.count["smite"], z.pact), (0, 0, 2))

    def test_dropped_case_can_be_recovered(self):
        x = contact("XMM", owner=0)
        x.ground = True
        x.team[3].prone = True
        x.player(3, 1)
        self.assertEqual(
            (x.owner, x.ground, x.count["relayFeet"], x.count["dash"]),
            (3, False, 35, 1),
        )
        self.assertEqual(x.mage, [3, 3, 3])
        self.assertEqual(axe.relay_cost(0, 1, False), 0)
        self.assertRaises(ValueError, axe.relay_cost, 4, 0, False)
        self.assertRaises(ValueError, contact, "other")
        self.assertRaises(ValueError, axe.trial, 0, "Fly", "MM", "square", "missing")

    def test_gate_and_both_batches(self):
        axe.build()
        both = {}
        for x in data(axe.PUBLIC / "contact.csv"):
            self.assertEqual(x["rankEligible"], "False")
            self.assertEqual(
                int(x["conditional"]) + int(x["pickupWindow"]) + int(x["unmeasured"]),
                int(x["n"]),
            )
            self.assertLessEqual(int(x["conditional"]), int(x["retrieved"]))
            both[x["stage"], x["version"], x["focus"], x["mode"], int(x["batch"])] = x
        self.assertEqual(len(both), 432)
        for (stage, version, focus, mode, b), x in both.items():
            if b == 2:
                for k in (
                    "conditional",
                    "dead",
                    "smite",
                    "mageSpent",
                    "retrieved",
                    "relayFeet",
                    "unmeasured",
                ):
                    self.assertEqual(
                        int(x[k]),
                        sum(
                            int(both[stage, version, focus, mode, t][k]) for t in (0, 1)
                        ),
                    )
                if mode == "square":
                    self.assertEqual(
                        {**x, "mode": "alternating"},
                        both[stage, version, focus, "alternating", b],
                    )
                if stage == "handoff":
                    self.assertEqual(x["planned"], "1024")
                    self.assertEqual(
                        int(x["conditional"]),
                        {
                            "MM": 743 if focus == "Ref" else 822,
                            "XMM": 787 if focus == "Ref" else 818,
                        }[version],
                    )
        for version in ("MM", "XMM"):
            for seed in axe.SEEDS[:32]:
                x = axe.trial(seed, "Dispel Magic", version, "square", "handoff")
                self.assertEqual(x["released"], x["conditional"])
                self.assertEqual(x["remainingPact"] + x["spent"] + x["smite"], 2)
