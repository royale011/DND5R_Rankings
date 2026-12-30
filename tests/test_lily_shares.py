import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F

from strength.adventure import lily_shares as cases
from strength.adventure.captive_report import data


class Stratified(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases.verify()
        cls.by = defaultdict(list)
        for t in data(cases.PUBLIC / "cards.csv.gz"):
            cls.by[t["i"], t["mode"], int(t["batch"])].append(t)
        cls.sums = {
            (t["i"], t["mode"], int(t["batch"])): t
            for t in data(cases.PUBLIC / "teams.csv.gz")
        }

    def test_all_openings(self):
        self.assertEqual(len(self.by), 2280)
        self.assertEqual(len(self.sums), 3420)
        evidence = defaultdict(set)
        for k, choices in self.by.items():
            _i, _m, b = k
            r = self.sums[k]
            self.assertEqual(r["rankEligible"], "False")
            self.assertEqual(sum(int(x["draws"]) for x in choices), 286)
            self.assertEqual(sum(int(x["priorDraws"]) for x in choices), 4576)
            self.assertEqual(len(choices), len({x["proof"] for x in choices}))
            self.assertEqual({x["n"] for x in choices}, {"286"})
            self.assertEqual(sum(F(x["share"]) for x in choices), 1)
            evidence[b].update(x["matched"] for x in choices)
            self.assertEqual(
                F(r["declared"]),
                sum(F(x["share"]) * int(x["equal"]) for x in choices) / (286 * 48),
            )
            self.assertEqual(
                F(r["sampled"]), F(sum(int(x["drawnequal"]) for x in choices), 286 * 48)
            )
            self.assertEqual(
                F(r["uniform"]),
                F(sum(int(x["equal"]) for x in choices), 286 * 48 * len(choices)),
            )
        self.assertEqual([len(evidence[k]) for k in (1, 2)], [1, 1])
        self.assertNotEqual(evidence[1], evidence[2])

    def test_common_reserve(self):
        by = Counter()
        ref = {
            (m, b): F(t["declared"])
            for (i, m, b), t in self.sums.items()
            if t["category"] == "replacement"
        }
        self.assertEqual(len(ref), 6)
        for (i, m, b), t in self.sums.items():
            if b:
                continue
            by[m, t["category"]] += 1
            self.assertEqual(F(t["declaredNet"]), F(t["declared"]) - ref[m, b])
            self.assertEqual(
                F(t["declared"]) * 2,
                sum(F(self.sums[i, m, j]["declared"]) for j in (1, 2)),
            )
            if t["menus"] == "1":
                self.assertEqual(t["sampled"], t["declared"])
                self.assertEqual(t["differVaries"], "0")
            if t["missed"] != "0":
                self.assertGreater(F(t["missingShare"]), 0)
        for m in ("square", "alternating"):
            self.assertEqual(
                [by[m, k] for k in ("base", "subclass", "build", "replacement")],
                [35, 524, 10, 1],
            )

    def test_repeated_samples(self):
        folder = cases.PUBLIC
        blocks = data(folder / "blocks.csv.gz")
        proof = defaultdict(set)
        score = defaultdict(list)
        for r in blocks:
            key = r["series"], r["batch"], r["id"]
            proof[key].add(r["matched"])
            score[r["series"], r["i"], r["mode"], r["batch"]].append(F(r["net"]))
        self.assertEqual(len(proof), 64)
        self.assertTrue(all(len(s) == 1 for s in proof.values()))
        self.assertEqual(len(set.union(*proof.values())), 64)
        for seed, name, detail in [
            ("53000000", "repeat", "details"),
            ("56000000", "confirm", "independent"),
        ]:
            by = defaultdict(list)
            for t in data(folder / (detail + ".csv.gz")):
                by[t["i"], t["mode"], t["batch"]].append(t)
            for t in data(folder / (name + ".csv.gz")):
                k = t["i"], t["mode"], t["batch"]
                raw = by[k]
                n = int(t["n"])
                self.assertEqual(n, sum(int(v["draws"]) for v in raw))
                self.assertEqual(
                    F(t["declared"]),
                    sum(F(v["share"]) * int(v["equal"]) for v in raw) / (48 * n),
                )
                if t["batch"] != "0":
                    z = score[seed, *k]
                    self.assertEqual(len(z), 16)
                    self.assertEqual(sum(z), 16 * F(t["declaredNet"]))

    def test_split_card_is_not_an_extra_vote(self):
        def choice(proof, share, score, used):
            raw = dict.fromkeys(cases.FIELDS, 0)
            raw["equal"] = score
            return {
                "key": proof * 64,
                "p": share,
                "used": used,
                "all": raw,
                "selected": {"equal": score * used},
            }

        a = choice("a", "3/4", 48, 1)
        b = choice("b", "1/4", 0, 0)
        before = cases.combine([a, b], 1)
        after = cases.combine(
            [a, choice("c", "1/8", 0, 0), choice("d", "1/8", 0, 0)], 1
        )
        self.assertEqual(before["declared"], F(3, 4))
        self.assertEqual(before["declared"], after["declared"])
        self.assertNotEqual(before["uniform"], after["uniform"])
        with self.assertRaises(ValueError):
            cases.combine([a], 1)
