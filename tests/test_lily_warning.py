import unittest
from fractions import Fraction as F

from strength.adventure import lily_warning as warning
from strength.adventure.captive_report import data


class GuardianFate(unittest.TestCase):
    def test_recorded_continuations(self):
        warning.verify()
        raw = data(warning.PUBLIC / "handoffs.csv.gz")
        rows = {
            (q["mode"], q["identity"], q["variant"], q["wave"], q["strategy"]): q
            for q in raw
        }
        self.assertEqual(len(rows), 1080)
        columns = (
            *warning.comparison.prior.FIELDS,
            *warning.comparison.scene.EXTRA,
            *warning.comparison.scene.ADDONS,
        )
        for (mode, n, v, w, k), q in rows.items():
            values = {key: int(q[key]) for key in columns}
            warning.verify_counts(values)
            ref = rows[mode, "Ref", "", w, k]
            for p in (
                "lost",
                "equal",
                "clearLost",
                "clearEqual",
                "strictLost",
                "strictEqual",
            ):
                self.assertEqual(
                    F(q[p + "Diff"]), F(values[p] - int(ref[p]), 48 * values["n"])
                )
            if w == "0":
                for field in columns:
                    self.assertEqual(
                        values[field],
                        sum(int(rows[mode, n, v, t, k][field]) for t in ("1", "2")),
                    )
        self.assertRaises(
            ValueError, warning.verify_counts, {**values, "clear": values["local"] + 1}
        )
        self.assertRaises(
            ValueError,
            warning.verify_counts,
            {**values, "strictEqual": values["equal"] + 1},
        )

    def test_who_pays(self):
        for t in data(warning.PUBLIC / "effects.csv.gz"):
            self.assertEqual(
                F(t["change"]) - F(t["referenceChange"]), F(t["netChange"])
            )
            self.assertEqual(t["rankEligible"], "False")
