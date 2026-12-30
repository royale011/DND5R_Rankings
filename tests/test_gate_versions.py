import subprocess
from fractions import Fraction as F
from pathlib import Path
from unittest import TestCase

from strength.adventure import gate_versions as g
from strength.adventure.captive_report import data


class Gate(TestCase):
    def test_rules(self):
        g.build()
        self.assertRaises(ValueError, g.update, b"{}", "test")
        self.assertRaises(ValueError, g.group, [])
        self.assertRaises(ValueError, g.run, Path.cwd(), 2)
        self.assertEqual(g.limits({"lower": 3, "upper": 4, "n": 3}), (F(1, 2), F(2, 3)))
        subprocess.run(
            [
                "node",
                "--v8-pool-size=1",
                str(Path(__file__).with_name("adventure-gate-versions.test.mjs")),
            ],
            check=True,
        )

    def test_recompute(self):
        summary = data(g.PUBLIC / "summary.csv")
        records = data(g.PUBLIC / "sessions.csv.gz")

        def restore(k, x):
            if k in {
                "arm",
                "enteredBy",
                "deadBy",
                "pace",
                "version",
                "issue",
                "end",
                "trace",
                "before",
                "initiative",
            }:
                return x
            if k == "rankEligible":
                return x != "False"
            if x == "":
                return None
            return float(x) if "." in x else int(x)

        inputs = [{k: restore(k, v) for k, v in row.items()} for row in records]
        check = g.group(inputs)
        self.assertEqual(
            summary, [{k: str(v) for k, v in row.items()} for row in check["summary"]]
        )
        self.assertEqual(
            data(g.PUBLIC / "paired.csv"),
            [{k: str(v) for k, v in row.items()} for row in check["paired"]],
        )
        self.assertEqual(
            data(g.PUBLIC / "history.csv"),
            [{k: str(v) for k, v in row.items()} for row in check["history"]],
        )
        self.assertRaises(ValueError, g.group, inputs + [inputs[0]])
        inputs[1]["initiative"] = "changed"
        self.assertRaises(ValueError, g.group, inputs)
