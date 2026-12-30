"""Grant, surface promise and opportunity cost are separate facts."""

import gzip
import json
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

from strength.adventure import nightsea_terms as old
from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "tools/adventure_assignment/sea"
DIR = ROOT / "docs/work-notes/sea-flash-20261230"


class Cross(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules))
        self.enterContext(patch.object(sys, "path", [str(HERE), *sys.path]))
        import court
        import verify_court

        self.site = court
        self.audit = verify_court
        self.meta = json.loads((DIR / "checked.json").read_bytes())
        self.row = self.meta["example"]
        self.party = tuple(
            (tuple(tuple(z) for z in p), n, v) for p, n, v in self.row["team"]
        )

    def test_sources(self):
        self.assertFalse(self.meta["eligible"])
        self.assertEqual(self.meta["prior"], old.LEVEL)
        self.assertEqual(self.meta["proof"], self.site.PROOF)
        self.assertEqual(
            old.sources(),
            json.loads((old.PUBLIC / "evidence.json").read_bytes())["sources"],
        )
        feature = old.read("class/class-artificer.json", "/classFeature/7")
        self.assertEqual(
            (feature["source"], feature["name"], feature["level"]),
            ("EFA", "Flash of Genius", 7),
        )
        self.assertIn("within 30 feet", str(feature["entries"]))
        text = old.read(
            old.HERE, old.ROOT_KEY + "9/entries/5/entries/9/entries/1/entries/0"
        )
        for key in ("Zisatta", "{@dc 14}", "week"):
            self.assertIn(key, text)

    def test_branch_ends_at_agreement(self):
        for case, receipt in self.row["branches"].items():
            with self.subTest(case=case):
                result = self.site.witness(self.party, receipt["die"], case)
                self.assertEqual(result, receipt)
                self.assertFalse(result["copied"] or result["delivered"])
                if case == "flash":
                    x, y = result["transaction"]
                    self.assertEqual(
                        (
                            x["actor"],
                            x["bonus"],
                            x["charges"],
                            y["charges"],
                            y["reaction"],
                        ),
                        (1, 5, 1, 0, False),
                    )
                    self.assertEqual(
                        (result["total"], result["final"], result["option"]),
                        (13, 18, "agree-copy"),
                    )
                else:
                    self.assertEqual(result["option"], "seek-alternative")
                    self.assertIsNone(result["transaction"])
        self.assertIsNone(self.site.witness(self.party, [20], "flash")["transaction"])

    def test_weighted_conditional_cells(self):
        allrows = json.loads(gzip.decompress((DIR / "cells.json.gz").read_bytes()))
        self.assertEqual(digest(allrows), self.meta["cells"])
        self.assertEqual(len(allrows), 1144 * 6)
        z = {(k, t, m): list(map(F, vals)) for k, t, m, *vals in allrows}
        self.assertEqual(len(z), len(allrows))
        overall = {(k, mode): list(map(F, x)) for k, mode, *x in self.meta["aggregate"]}
        for (sub, mode), numbers in overall.items():
            trio = [v for (k, t, m), v in z.items() if k == sub and m == mode]
            self.assertEqual(len(trio), 286)
            self.assertEqual([sum(c) for c in zip(*trio, strict=True)], numbers)
        for (k, t, m), v in z.items():
            if m != "mean":
                continue
            self.assertEqual(v, z[k, t, "spent"])
            a = z[k, t, "flash"]
            self.assertEqual(a[0] - v[0], a[3])
            self.assertTrue(0 <= a[3] <= a[2] <= 1)
            self.assertEqual(z[k, t, "far"], z[k, t, "hidden"])
        for k, value in self.audit.archive({x[0] for x in overall}).items():
            self.assertEqual(overall[k][0], 286 * value)

    def test_mind_and_flash_both_costed(self):
        def agent(mod, level=0, wind=False):
            return (
                ((mod, False, False, wind), (0, False, False, wind)),
                level,
                5 if level else 0,
            )

        group = (agent(4, wind=True), agent(-1, 12), agent(2), agent(3))
        for mode in ("flash", "spent", "mean", "plain", "far"):
            answer = self.site.attempt(group, mode)
            trial, lead, helper = self.audit.expected(group, mode)
            self.assertEqual(answer[:2], trial[:2])
        self.assertEqual(self.site.attempt(group, "flash")[2][4], F(9, 20))
        self.assertLess(
            self.site.attempt(group, "flash")[1], self.site.attempt(group, "mean")[1]
        )
        self.assertFalse(
            self.site.attempt((agent(4), agent(0, 6), agent(2), agent(1)), "flash")[2]
        )

    def test_all_measured_workers_ran_the_correct_data(self):
        a = json.loads((DIR / "timing.json").read_bytes())
        data = json.loads(gzip.decompress((DIR / "cells.json.gz").read_bytes()))
        for arm in ("mean", "flash"):
            payload = [
                [name, t.split("/"), *out[:4]]
                for name, t, kind, *out in data
                if kind == arm
            ]
            # Use the same zero notation for absent counters.
            self.assertEqual(len(payload), 1144)
            runs = [x for x in a["pairs"] if x["mode"] == arm]
            self.assertEqual(len(runs), 6)
            self.assertTrue(all(x["sha"] == digest(payload) for x in runs))
            self.assertEqual(
                {x["jobs"] for x in runs}, {self.meta["checked"]["distinct"]}
            )
