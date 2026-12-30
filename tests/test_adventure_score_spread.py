import unittest
from fractions import Fraction as F

from strength import volunteer_choices
from strength.adventure import score_spread as study
from strength.adventure.captive_report import data


class Influence(unittest.TestCase):
    def test_road_and_station_share_are_not_the_schedule(self):
        one = [{"first": 3, "finish": 0}, {"first": 0, "finish": 1}]
        before = study.dispersion(one, [(0, 1)], 1, 25)
        self.assertEqual(before["confirmedRescueShare"], F(1, 4))
        self.assertEqual(before["stationLarger"], 1)
        self.assertEqual(before["opposite"], 1)
        repeated = [one[0], one[1] | {"finish": 8}]
        self.assertEqual(
            study.dispersion(repeated, [(0, 1)], 8, 25)["confirmedRescueShare"], F(1, 4)
        )
        tie = study.dispersion([one[0], one[0]], [(0, 1)], 1, 25)
        self.assertEqual((tie["confirmedRescueShare"], tie["equal"]), ("", 1))

    def test_measurement_stays_separate(self):
        self.assertEqual(study.verify(), 2476)
        x = data(study.PUBLIC / "panel.csv")
        self.assertEqual(len(x), 984)
        last = [t for t in x if t["repeat"] == "8" and t["batch"] == "all"]
        self.assertEqual(sum(8 * int(v["arrived"]) for v in last), 75552)
        self.assertTrue(
            all(int(v["n"]) == 572 and v["rankEligible"] == "False" for v in last)
        )
        q = volunteer_choices.influence(study.PUBLIC)
        self.assertEqual(len(q["days"]), 240)
        main = q["militia"]["square/all/8/25"]
        self.assertEqual(main[:3], [71, 7, 0])
        self.assertAlmostEqual(main[3], 45208 / 53281)
        point = q["days"]["square/all/8/25/same"]
        self.assertEqual([point[0], *point[2:]], [71, 4, 4])
        self.assertAlmostEqual(point[1], 0.8387, 4)
        self.assertGreater(q["days"]["square/all/8/0/same"][1], point[1])
        self.assertEqual(
            volunteer_choices.PAGE.read_bytes(), volunteer_choices.render()
        )

    def test_joint_reading_after_cancellation(self):
        active = [{"first": 3, "finish": 0}, {"first": 0, "finish": 1}]
        same = [(1, 0), (1, 1)]
        v = study.compare_days(active, same, [(0, 1)], 1, 25, 0)
        self.assertEqual(v["giantDays"], F(2, 3))
        self.assertEqual(v["delivery"], F(1, 2))
        self.assertEqual(v["giantLarger"], 1)

    def test_wounded_defenders_are_not_repriced(self):
        table = study.encounter_costs()
        self.assertEqual([x["nominalXP"] for x in table], [21500, 25000, 20000, 21200])
        self.assertTrue(
            all(x["four"] == 21600 and x["rankEligible"] is False for x in table)
        )
