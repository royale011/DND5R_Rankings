import unittest

from strength.adventure import fork_measurement as study
from strength.adventure.captive_report import data


class ReturnFromTown(unittest.TestCase):
    def test_operator_must_be_present_qualified_and_ready(self):
        player = ["Reader", 1, 25, 40, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1]
        party = [player.copy() for _ in range(4)]
        choose = study.test.operator
        self.assertEqual(choose(party, 2), (2, "scroll"))
        self.assertIsNone(choose(party, None))
        party[2][13] = 0
        self.assertIsNone(choose(party, 2))
        party[0][9] = 1
        party[0][10] = 1
        self.assertEqual(choose(party, 2), (0, "slot"))
        party[0][8] = 1
        self.assertIsNone(choose(party, 2))
        party[2][13] = 1
        self.assertEqual(choose(party, 2), (2, "scroll"))
        party[3][2] = 20
        self.assertIsNone(choose(party, 2))

    def test_late_approach_never_refunds_first_trip(self):
        self.assertEqual(study.verify(), 450)
        evidence = data(study.PUBLIC / "sensitivity.csv")
        self.assertEqual(len(evidence), 24)
        for v in evidence:
            self.assertEqual(v["entered"], v["outOfTime"])
            self.assertEqual(v["rankEligible"], "False")
        raw, _, _, last = [
            x for x in evidence if x["grid"] == "square" and x["familiarity"] == "once"
        ]
        self.assertEqual((raw["handoff"], raw["successSeeds"]), ("3", "1"))
        self.assertEqual(
            (last["selected"], last["entered"], last["handoff"], last["successSeeds"]),
            ("314", "228", "35", "7"),
        )
        sign = data(study.PUBLIC / "deliveries.csv")
        self.assertEqual({v["retained"] for v in sign}, {"0"})
        self.assertEqual(
            sum(
                int(v["dead"]) > 0
                for v in sign
                if v["familiarity"] == "once" and v["grid"] == "square"
            ),
            18,
        )

    def test_known_net_uses_full_rotation_not_only_returnees(self):
        x = next(
            v
            for v in data(study.PUBLIC / "seats.csv")
            if v["grid"] == "square" and v["arm"] == "once" and v["index"] == "38"
        )
        self.assertEqual(
            (x["original"], x["entered"], x["handoff"], x["largestSeed"]),
            ("572", "8", "7", "5"),
        )
        self.assertEqual((x["change12"], x["scale"]), ("63", "54912"))
        self.assertEqual(
            (x["exitDelta"], x["referenceExitDelta"], x["netExitDelta"]),
            ("-199", "-32", "-167"),
        )
