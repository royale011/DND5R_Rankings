import unittest

from strength import volunteer_choices
from strength.adventure import intervention_stability as study
from strength.adventure.captive_report import data


class StationRepeat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data(study.PUBLIC / "net.csv")
        cls.sessions = data(study.PUBLIC / "arrival.csv")

    def test_records(self):
        self.assertEqual(study.verify(), 984)
        self.assertEqual(
            sum(8 * (int(t["before"]) + int(t["after"])) for t in self.sessions), 28680
        )
        self.assertEqual(sum(int(t["commonDice"]) for t in self.sessions), 3400117)

    def test_same_benchmark_is_not_40_extra_trials(self):
        shift = [
            r
            for r in self.sessions
            if r["grid"] == "square"
            and r["index"] == "0"
            and r["newHand"] != r["oldHand"]
        ]
        self.assertEqual(len(shift), 1)
        self.assertEqual(
            [
                shift[0][k]
                for k in (
                    "seed",
                    "arrivalTurn",
                    "arrivalHP",
                    "arrivalSlots",
                    "before8",
                    "after8",
                )
            ],
            ["3620570160", "-2", "-9", "2", "0", "1"],
        )
        rows = [
            q
            for q in self.rows
            if q["grid"] == "square" and q["repeat"] == "1" and q["batch"] == "all"
        ]
        self.assertEqual(len(rows), 41)
        self.assertTrue(all(t["referenceHand"] == "1" for t in rows))

    def test_subgroups_and_controls_keep_their_own_denominator(self):
        t = {(r["grid"], r["index"], r["repeat"], r["batch"]): r for r in self.rows}
        for (g, i, m, b), v in t.items():
            if b != "all":
                continue
            for q in ("common", "n", "matched12", "reference12", "paired12"):
                self.assertEqual(
                    int(v[q]), sum(int(t[g, i, m, p][q]) for p in ("a", "b"))
                )
            if i == "0":
                self.assertEqual(v["paired12"], "0")
        self.assertEqual(len(volunteer_choices.payload()["helpTest"]), 246)
        self.assertEqual(
            volunteer_choices.render(), volunteer_choices.PAGE.read_bytes()
        )

    def test_reversal_is_conditional(self):
        for g, counts in [("square", [19, 15, 16, 13]), ("alternating", [5, 9, 7, 6])]:
            self.assertEqual(
                [
                    sum(
                        int(v["opposed"])
                        for v in self.rows
                        if v["grid"] == g
                        and v["batch"] == "all"
                        and int(v["repeat"]) == m
                    )
                    for m in (1, 2, 4, 8)
                ],
                counts,
            )
