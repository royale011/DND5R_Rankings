import unittest
from fractions import Fraction as F

from strength.adventure import lily_anonymous as trial
from strength.adventure.captive_report import data


class OtherPortrait(unittest.TestCase):
    def test_people_retained(self):
        trial.verify()
        rows = data(trial.PUBLIC / "episodes.csv.gz")
        matrix = {
            (r["mode"], r["identity"], r["variant"], int(r["wave"]), r["choice"]): r
            for r in rows
        }
        self.assertEqual(len(matrix), len(rows))
        for (mode, who, v, w, k), item in matrix.items():
            values = {
                f: int(item[f])
                for f in (
                    *trial.IMPACT,
                    *trial.SIDE,
                    "n",
                    "likeness",
                    "unknown",
                    "attempted",
                    "anonymous",
                )
            }
            if w:
                trial.verify_one(values)
            else:
                for field, val in values.items():
                    self.assertEqual(
                        val, sum(int(matrix[mode, who, v, b, k][field]) for b in (1, 2))
                    )
            self.assertEqual(item["rankEligible"], "False")
            first = F(item["firstNet"])
            others = sum(F(item[p + "Net"]) for p in ("second", "third", "fourth"))
            self.assertEqual((first + others) / 4, F(item["equalNet"]))
            self.assertEqual((first * 9 + others) / 12, F(item["lostNet"]))
            self.assertEqual(
                F(item["equalNet"]) - F(item["shrineEqualNet"]),
                F(3, 16) * F(item["fourthNet"]),
            )
            if k == "observed":
                c = matrix[mode, who, v, w, "known"]
                for field in trial.IMPACT:
                    self.assertEqual(item[field], c[field])
                self.assertEqual(
                    int(item["anonymous"]), int(item["fourth"]) - int(c["fourth"])
                )

    def test_no_more_than_entered(self):
        raw = data(trial.PUBLIC / "episodes.csv.gz")
        item = next(q for q in raw if q["wave"] == "1" and q["choice"] == "known")
        fields = (
            *trial.IMPACT,
            *trial.SIDE,
            "n",
            "likeness",
            "unknown",
            "attempted",
            "anonymous",
        )
        q = {f: int(item[f]) for f in fields}
        with self.assertRaises(ValueError):
            trial.verify_one({**q, "fourth": q["third"] + 1})
        with self.assertRaises(ValueError):
            trial.verify_one({**q, "paid": 0, "loss": 0})
