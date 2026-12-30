"""Rebuild the sealed actions and compare the two plans against the earlier 16-way records."""

import gzip
import json
import unittest
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from strength.adventure.validation import digest
from tools.adventure_assignment.policy import choice

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "docs/work-notes/field-choice-20261230"
EARLIER = ROOT / "docs/work-notes/discovery-20261230"


def read(p):
    return json.loads(
        gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
    )


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observations = read(PUBLIC / "individual.json.gz")
        cls.signed = read(PUBLIC / "selected.json")
        cls.tables = read(PUBLIC / "comparison.json")

    def test_reproduce_choices_without_outcomes(self):
        self.assertFalse(self.tables["eligible"] or self.signed["eligible"])
        self.assertEqual(self.tables["precommit"], digest(self.signed))
        self.assertEqual(self.tables["pairs"], digest(self.observations))
        self.assertEqual(
            self.signed["observations"],
            digest([r["inputs"] for r in self.observations]),
        )
        self.assertEqual(self.signed["choice"], choice.pin(Path(choice.__file__)))
        self.assertEqual(
            self.signed["plan"], choice.pin(Path(choice.__file__).with_name("plan.md"))
        )
        self.assertEqual(len(self.signed["entries"]), 156)
        for r, (plan, score) in zip(
            self.observations, self.signed["entries"], strict=True
        ):
            args = choice.parse(r["inputs"])
            self.assertEqual(choice.choose(*args), (tuple(plan), tuple(score)))
            self.assertEqual(plan, r["chosen"]["plan"])
            v = deepcopy(r["inputs"])
            v["people"].reverse()
            v["offers"].reverse()
            self.assertEqual(choice.choose(*choice.parse(v)), choice.choose(*args))
            for bad in (
                "history",
                "fast",
                "score",
                "seed",
                "class",
                "index",
                "outcome",
            ):
                with self.assertRaises(ValueError):
                    choice.parse({**v, bad: 0})
            v["offers"].pop()
            with self.assertRaises(ValueError):
                choice.parse(v)

    def test_way_to_the_bottom_and_one_teleporter(self):
        crew, rope, n, offers = choice.parse(
            next(r for r in self.observations if r["index"] == 238)["inputs"]
        )
        self.assertEqual([x.rounds(n) for x in crew.values()], [3, 3, 3, 2])
        lead = replace(crew[0], wall=True, bonus_dash=True, approach=5)
        self.assertEqual(lead.rounds(n), 1)
        self.assertEqual(replace(lead, approach=10).rounds(n), 2)
        self.assertEqual(replace(lead, maximum=100, hp=50).bloodied, True)
        alone = {k: replace(p, transport=k == 3) for k, p in crew.items()}
        self.assertNotEqual(choice.choose(alone, rope, n, offers)[0][1], 3)
        alone[2] = replace(alone[2], transport=True)
        self.assertEqual(choice.choose(alone, rope, n, offers)[0], (3, 3, 1))

    def test_original_reference_and_receipts(self):
        raw = read(EARLIER / "cases.json.gz")
        self.assertEqual(self.tables["origin"], digest(raw))
        by = {
            (j, mode): (i, q, scene)
            for j, i, q, t, grids in raw
            for mode, scene in grids.items()
        }
        summary = {(g, b, k): Counter(t) for g, b, k, t in self.tables["totals"]}
        rebuilt = Counter()
        for row in self.observations:
            j, mode = row["index"], row["mode"]
            i, q, old = by.pop((j, mode))
            self.assertEqual([row["seat"], row["profile"]], [i, q])
            crew, _, _, opts = choice.parse(row["inputs"])

            def legacy(k, crew=crew, row=row):
                p = crew[k]
                return (
                    p.speed * (1 + int(p.bonus_dash)),
                    p.wall,
                    p.climb,
                    p.hp,
                    row["source"]["details"][k]["wisdom"],
                )

            quick = max(old["order"], key=legacy)
            self.assertEqual(
                row["fast"]["plan"], [quick, quick, int(quick != old["owner"])]
            )
            self.assertEqual(
                row["exists"], any(c[2]["delivered"] for c in old["choices"])
            )
            for arm in ("fast", "chosen"):
                t = row[arm]
                proof = next(r for r in old["choices"] if r[0] == t["plan"])
                self.assertEqual(proof[3], t["receipt"])
                self.assertEqual(proof[5], t["mask"])
                for key, count in proof[2].items():
                    self.assertEqual(t["values"][key], count)
                self.assertEqual(t["clock"][1] - t["clock"][0], t["plan"][2])
                for index, (tag, stock, left, prior, spent) in enumerate(t["people"]):
                    self.assertEqual(stock, row["source"]["details"][index]["slots"])
                    current = stock[:]
                    for at, who, spell, level in t["casts"]:
                        if who != index:
                            continue
                        self.assertTrue(t["clock"][1] <= at <= t["clock"][2])
                        current[level - 1] -= 1
                        self.assertGreaterEqual(current[level - 1], 0)
                    self.assertEqual(current, left)
                    self.assertEqual(sum(stock) - sum(left), spent - prior)
                    masks = t["mask"]
                    m = 1 << index
                    expected = (
                        "through"
                        if m & masks[4]
                        else "dead"
                        if m & masks[3]
                        else "outside"
                        if m & masks[0] and m & (masks[1] | masks[2])
                        else "unknown"
                    )
                    self.assertEqual(tag, expected)
                for wave in ("all", str(1 + j // 286)):
                    for k, n in t["values"].items():
                        rebuilt[mode, wave, arm, k] += n
        self.assertFalse(by)
        self.assertEqual(len(summary), 18)
        for (g, b, arm), v in summary.items():
            if arm == "pair":
                self.assertEqual(
                    v["more"] - v["less"],
                    summary[g, b, "chosen"]["delivered"]
                    - summary[g, b, "fast"]["delivered"],
                )
                self.assertEqual(
                    v["starts"], 78 if b == "all" else 40 if b == "1" else 38
                )
                continue
            for k, n in v.items():
                self.assertEqual(rebuilt[g, b, arm, k], n)
            self.assertEqual(
                v["after"],
                sum(
                    v[tag + "Used"] for tag in ("through", "outside", "unknown", "dead")
                ),
            )
            self.assertEqual(v["safe"], v["throughPeople"] + v["outsidePeople"])
            self.assertEqual(
                v["safe"] + v["dead"] + v["open"], 4 * summary[g, b, "pair"]["starts"]
            )

    def test_counterexamples_in_context(self):
        raw = read(PUBLIC / "contrasts.json")
        self.assertEqual(digest(raw), self.tables["examples"])
        for j, g, rows in raw:
            if j == 238:
                self.assertEqual(len(rows), 16)
                self.assertEqual(
                    {tuple(r["plan"][:2]) for r in rows if r["values"]["delivered"]},
                    {(1, 1), (1, 2), (2, 1), (2, 2)},
                )
                continue
            self.assertEqual((j, g), (156, "square"))
            u, v = rows
            self.assertEqual([r["plan"] for r in rows], [[0, 0, 1], [0, 3, 1]])
            self.assertTrue(
                all(r["actual"] == 0 and r["mask"] == [1, 1, 0, 12, 1, 0] for r in rows)
            )
            self.assertEqual(u["people"][0], v["people"][0])
            self.assertEqual(
                [a[-1] - b[-1] for a, b in zip(u["people"], v["people"])], [0, 0, 1, 2]
            )
            self.assertEqual(v["clock"][2] - u["clock"][2], 1)
        losses = []
        for row in self.observations:
            f, c = row["fast"], row["chosen"]
            if row["index"] == 238:
                self.assertEqual(f["plan"], c["plan"])
                self.assertEqual(c["plan"], [3, 3, 1])
            if row["index"] == 156:
                self.assertEqual(c["plan"], [1, 1, 0])
            if c["values"]["delivered"] < f["values"]["delivered"]:
                losses.append((row["index"], row["mode"]))
            self.assertEqual([p[1:] for p in f["people"]], [p[1:] for p in c["people"]])
        self.assertEqual(
            losses, [(260, "alternating"), (279, "alternating"), (432, "square")]
        )
