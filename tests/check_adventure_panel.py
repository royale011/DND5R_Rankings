"""Validate the published, non-scoring experiment without the large runtime, credentials or a checkout-specific cache."""

import csv
import io
import json
import lzma
import unittest
from fractions import Fraction as F
from functools import cache
from pathlib import Path

import entry
import maneuver
import paired as p
import project as proj
import replication
import windows

from strength.bands import band
from strength.function.core import tier
from strength.holdout import key, physical

D = Path(__file__).resolve().parents[1] / "docs/work-notes/panel-20261229"


def content(name):
    q = D / name
    buf = q.read_bytes()
    return lzma.decompress(buf) if name.endswith(".xz") else buf


@cache
def data(name):
    return json.loads(content(name))


def table(n):
    return list(csv.DictReader(io.StringIO(content(n).decode("utf-8-sig"))))


class ExactDay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runset = data("results.json.xz")
        cls.snap = data("conditions.json.xz")
        cls.bodies = p.indexed(cls.runset["entries"])
        cls.weights = {
            k: {a: F(v) for a, v in m.items()} for k, m in cls.runset["shares"].items()
        }

    def test_sets_and_draws(self):
        doc = self.runset
        self.assertFalse(doc["rankingEligible"])
        self.assertEqual(
            (doc["grid"], doc["n"], doc["signals"]),
            (p.GRID, 2048, ["before", "onlyRules", "after"]),
        )
        self.assertEqual(len(self.bodies), 7200)
        self.assertEqual(len(doc["entries"]), 480)
        self.assertEqual(set(self.weights), set(p.PEOPLE.values()))
        for rec in doc["entries"]:
            proof = rec["proof"]
            self.assertEqual(
                [(r["day"], r["team"], r["seed"]) for r in rec["rows"]],
                p.coordinate(proof["level"]),
            )
            self.assertEqual(len(proof["rolls"]), 64)
            for r in rec["rows"]:
                for j, number in enumerate(r["sum"]):
                    self.assertAlmostEqual(
                        number / (p.GRID * p.N), r["metrics"][j][0], places=10
                    )
                for up, down, details in r["changes"]:
                    self.assertTrue(0 <= up + down <= 2048 and 0 <= details <= 2048)
        with self.assertRaises(ValueError):
            p.indexed(doc["entries"][:1] * 2)
        with self.assertRaises(ValueError):
            p.units(1 / 7)
        self.assertEqual(p.units(0.1 + 0.2), p.units(0.3))
        hero = p.SUBJECTS[10]
        one = self.bodies[hero, 11, 10, "mixed", p.SEEDS[0]]
        with self.assertRaises(ValueError):
            p.sums({"base": one["base"]}, self.weights[hero])

    def test_old_release_and_new_intervention(self):
        names = dict(zip(p.SUBJECTS, proj.NAMES, strict=True))
        rates = proj.condition(names, self.bodies, self.weights)
        for (actor, lv, d, t, s), (own, ref) in sorted(
            rates.items(), key=lambda z: z[0][1]
        ):
            pos = 4 * (d + 5 - 5 * tier(lv)) + p.TEAMS.index(t) * 2 + p.SEEDS.index(s)
            source = physical(lv)
            for k, result in ((actor, own[0]), ("Ref", ref[0])):
                self.assertAlmostEqual(
                    float(result),
                    100 * source[key(0, k, "standard")][0][pos][0],
                    places=7,
                )
        rows, counts = proj.detail(names, rates)
        self.assertEqual(content("calendar.csv.xz"), proj.csv_bytes(rows))
        self.assertEqual(
            content("history.csv"), proj.csv_bytes(proj.update_history(counts, 3200))
        )
        self.assertEqual(counts["opposite-up"] + counts["opposite-down"], 863)
        self.assertTrue(all(r["rankEligible"] == "False" for r in table("stages.csv")))

    def test_reference_member_equality_and_rehearsals(self):
        who = "Monk/Warrior of Mercy/XPHB"
        batches, _, value = replication.published()[who, 4]
        self.assertNotEqual(value, sum(batches) / 2)
        self.assertEqual(band(4, value), "C+")
        self.assertEqual(band(4, sum(batches) / 2), "C")
        batch = {(r["身份"], r["阶段"]): r for r in table("paired.csv")}
        cross = {(r["身份"], r["阶段"]): r for r in table("stages.csv")}
        self.assertEqual(len(cross), 64)
        self.assertEqual(set(batch), set(cross))
        for k, r in cross.items():
            self.assertEqual(r["跨线"], batch[k]["均值跨线"])
            self.assertAlmostEqual(
                float(r["旧分"]),
                sum(float(batch[k][f"旧{n}"]) for n in "甲乙") / 2,
                places=5,
            )
            self.assertAlmostEqual(
                float(r["冻结其他项的分数"]),
                sum(float(batch[k][f"对照{n}"]) for n in "甲乙") / 2,
                places=5,
            )
        self.assertEqual(sum(r["跨线"] == "True" for r in cross.values()), 30)
        self.assertEqual(len(table("paired-order.csv")), 480)
        self.assertEqual(
            sum(r["两次完整配对同样翻转"] == "True" for r in table("paired-order.csv")),
            24,
        )
        self.assertEqual(len(table("formation.csv")), 940)
        audit = data("portal.json")["events"]

        def outcome(mode):
            return [
                [s, plan, y]
                for k, request, s, plan, y in audit
                if k == mode and request is None
            ]

        self.assertEqual(outcome("guide"), outcome("declared"))
        self.assertEqual(outcome("arcana"), outcome("declared"))
        self.assertEqual(outcome("exceptArcana"), outcome("legacy"))
        self.assertNotEqual(outcome("legacy"), outcome("declared"))

    def test_four_anchors(self):
        proof = self.snap["roles"]
        self.assertEqual(len(proof), 192)
        for r in proof:
            for team, seed, counts, h in r["rows"]:
                self.assertEqual(sum(counts.values()), 2048)
                self.assertEqual(len(h), 64)
        self.assertEqual(
            self.snap["tags"], {k: list(v) for k, v in windows.READS.items()}
        )
        self.assertEqual(len(table("evidence.csv")), 1024)
        entrybook = data("entry.json.xz")
        self.assertEqual(entrybook["requirements"], entry.check_source())
        self.assertEqual(len(entrybook["records"]), 48)
        self.assertEqual(len({tuple(g) for g in entrybook["order"]}), 286)
        self.assertEqual(entry.prob((-1, 1), 20, False), 0)
        self.assertEqual(entry.prob((0, 1), 15, True), F(51, 100))
        for r in entrybook["records"]:
            self.assertEqual(len(r["gaps"]), 286)
        scouts = data("scouts.json.xz")
        self.assertTrue(all(len(v) == 286 for v in scouts["net"].values()))
        self.assertEqual(len(scouts["net"]), 16)
        self.assertEqual(scouts["teams"], entrybook["order"])

    def test_admission_and_costs(self):
        self.assertEqual(len(self.snap["extra"]), 4)
        for case in self.snap["extra"]:
            self.assertEqual(len(case["rows"]), 360)
            size = 8 if case["method"] == "freeFirst" else 10
            expected = maneuver.expected(size, case["arm"] == "paid")
            for row in case["proof"]:
                self.assertEqual(sum(F(n, d) for d, y, e, n in row["counts"]), 1)
                self.assertEqual(
                    sum(F(n * y, d) for d, y, e, n in row["counts"]), expected["pass"]
                )
                self.assertEqual(
                    sum(F(n * e[0], d) for d, y, e, n in row["counts"]),
                    expected["wind"],
                )
                self.assertEqual(
                    sum(F(n * e[6], d) for d, y, e, n in row["counts"]),
                    expected["honed"],
                )
        self.assertEqual(maneuver.expected(8)["pass"], F(1, 2))
        self.assertEqual(maneuver.expected(10)["pass"], F(11, 20))
        rows = self.snap["delivery"]["observed"]
        self.assertEqual(len(rows), 20)
        for r in rows:
            self.assertEqual(r["paid"] + r["delivered"] + r["aliveNotAdmitted"], 1000)
            self.assertAlmostEqual(
                r["score"], 0.275 * r["guards"] + 0.00045 * r["delivered"]
            )
        self.assertEqual(
            [r["delivered"] for r in rows[1::4]], [750, 500, 750, 500, 750]
        )
        self.assertEqual([r["guards"] for r in rows[1::4]], [2, 1, 2, 1, 2])
        self.assertTrue(all(not v["rankEligible"] for v in self.snap["fees"]))

    def test_all_reference_members(self):
        import math

        from normal import prices

        from strength.percentiles import approved

        doc = approved()[0]["official_subclasses"]
        names = {q["identity"] for q in doc}
        rows = table("reference.csv")
        index = {(r["身份"], int(r["阶段"])): r for r in rows}
        self.assertEqual(len(rows), 572)
        self.assertEqual(len(names), 143)
        inputs = data("reference.json.xz")
        self.assertFalse(inputs["rankEligible"])
        for step in range(1, 5):
            self.assertEqual({k for k, lv in index if lv == step}, names)
            calculated = prices(inputs["entries"][str(step)], self.runset, step)
            self.assertEqual(len(calculated), 148 * (4 if step in (1, 4) else 6) * 20)
            for q in doc:
                old = q["scores"][step - 1]
                v = index[q["identity"], step]
                self.assertAlmostEqual(float(v["旧分"]), old, places=5)
                self.assertEqual(v["旧档"], band(step, old))
                self.assertTrue(math.isfinite(float(v["变化"])))
                self.assertEqual(
                    v["同步跨线"] == "True", v["旧档"] != v["同步移动对照"]
                )
        self.assertEqual(
            sum(v["同步跨线"] == "True" for v in rows if v["阶段"] == "2"), 43
        )
        self.assertEqual(
            sum(v["固定跨线"] == "True" for v in rows if v["阶段"] == "2"), 105
        )

    def test_skip_and_pillar(self):
        stats = data("waits.json")
        self.assertEqual(stats["parent"], self.snap["delivery"]["program"])
        self.assertFalse(stats["rankEligible"])
        self.assertEqual([v["i"] for v in stats["rows"]], list(range(20)))
        for v in stats["rows"]:
            self.assertEqual(v["a"]["visits"], v["b"]["visits"] + v["b"]["skipped"])
            self.assertTrue(v["a"]["visits"] > 0 and v["b"]["visits"] > 0)
            self.assertEqual(len(v["log"]), 64)
        self.assertEqual(sum(v["events"] for v in stats["rows"]), 62484)
        self.assertEqual(sum(v["b"]["skipped"] for v in stats["rows"]), 11332)
        pillar = data("pillar.json")
        self.assertFalse(pillar["rankEligible"])
        self.assertEqual(len(pillar["rows"]), 160)
        for v in pillar["rows"]:
            self.assertEqual(v["netChange"] == 0 or v["mode"] != "same", True)
            q = v["counts"]
            if v["mode"] == "free":
                self.assertEqual(q.get("spent", 0), 0)
            self.assertLessEqual(
                q.get("converted", 0), q.get("spent", 0) + q.get("free", 0)
            )
            self.assertLessEqual(
                q.get("spent", 0) + q.get("free", 0),
                q.get("objectMiss", 0) - q.get("naturalOne", 0),
            )
            if v["mode"] != "damageDiagnostic":
                self.assertNotIn("unsupportedDamage", q)
        self.assertTrue(
            any(
                v["mode"] == "damageDiagnostic"
                and v["counts"].get("unsupportedDamage", 0) > 0
                for v in pillar["rows"]
            )
        )


if __name__ == "__main__":
    unittest.main()
