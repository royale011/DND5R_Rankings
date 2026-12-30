"""Conditioned on a real loss. The same wagon and hostage can never be counted twice."""

import json
import unittest
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"


def get(name):
    return json.loads((ROOT / (name + ".json")).read_bytes())


class Town(unittest.TestCase):
    def test_coverage(self):
        prior = {tuple(t[:-1]): Counter(t[-1]) for t in get("path-next")["summaries"]}
        a = get("robbery")
        self.assertFalse(a["eligible"] or a["quarantined"] or a["source"]["sample"])
        self.assertEqual(a["primary"], "square")
        all_rows = {tuple(row[:-1]): Counter(row[-1]) for row in a["rows"]}
        self.assertEqual(len(a["rows"]), len(all_rows))
        self.assertEqual(144, len(all_rows))
        amounts = {t["policy"]: t["limit"] for t in a["settings"]}
        self.assertEqual(
            amounts,
            dict(empty=0, worn=0, bulky=0, small=1000, advance=4000, mixed=4000),
        )
        total = Counter()
        for (grid, book, role, label, batch), cell in all_rows.items():
            a1 = prior["ranged", book, grid, role, batch]
            a2 = prior["close", book, grid, role, batch]
            self.assertEqual(a1["robbery"], a2["robbery"])
            self.assertEqual(a1["robbery"], cell["starts"])
            self.assertEqual(
                cell["returning"] + cell["down"] + cell["roadDead"], 4 * cell["starts"]
            )
            self.assertLessEqual(cell["principalCP"], amounts[label] * cell["borrowed"])
            self.assertEqual(cell["firstWolves"], cell["wolfOpen"])
            self.assertLessEqual(cell["repeatWolves"], cell["return"])
            self.assertLessEqual(cell["delivered"], cell["released"])
            self.assertLessEqual(cell["alertH8"], cell["inH8"])
            if batch == "all":
                self.assertEqual(
                    cell,
                    all_rows[grid, book, role, label, 1]
                    + all_rows[grid, book, role, label, 2],
                )
                total.update(cell)
        self.assertEqual(total["starts"], 6 * a["source"]["affected"])
        self.assertEqual(
            [
                total[k]
                for k in (
                    "starts",
                    "firstWolves",
                    "repeatWolves",
                    "inH8",
                    "ownMessenger",
                )
            ],
            [1338, 39, 9, 17, 17],
        )
        self.assertEqual(total["delivered"] + total["packDelivered"], len(a["rescues"]))
        self.assertEqual(total["oldTag"], 6 * 672)

    def test_rescue(self):
        (x,) = get("robbery")["rescues"]
        self.assertEqual(x["position"][:2], [560, 5])
        self.assertEqual(x["position"][-3:], ["Ref", "square", "MM"])
        self.assertEqual(x["mode"], "mixed")
        self.assertEqual(sum(i["cp"] for i in x["purchase"]), x["loan"])
        self.assertEqual(x["loan"], 1140)
        self.assertTrue(all(t["received"] < x["alarm"][1] for t in x["purchase"]))
        self.assertLess(x["alarm"][1], x["presented"])
        self.assertLess(x["presented"], x["released"])
        self.assertLess(x["released"], x["at"])
        self.assertEqual(x["at"], 172800)
        self.assertEqual(
            x["guide"], dict(hp=1, bound=False, location="village", dead=False)
        )
        self.assertFalse(x["cargo"])
