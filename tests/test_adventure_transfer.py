"""Read-only acceptance for the archived forecast comparison, without a model or a solver."""

import csv
import gzip
import hashlib
import json
import math
import unittest
from collections import defaultdict
from pathlib import Path

NOTES = Path(__file__).resolve().parents[1] / "docs/work-notes"
REPORT = NOTES / "transfer-20261230"


def load(name):
    return json.loads((REPORT / name).read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(name):
    with (gzip.open if name.endswith(".gz") else open)(
        REPORT / name, "rt", encoding="utf-8-sig", newline=""
    ) as f:
        return list(csv.DictReader(f))


def rms(values):
    return math.sqrt(math.fsum(x * x for x in values) / len(values))


class Transfer(unittest.TestCase):
    def test_inputs(self):
        data = load("holdout.json")
        self.assertFalse(data["eligible"])
        for k, d in data["inputs"]["files"].items():
            self.assertEqual(sha(NOTES / k), d)
        self.assertEqual(sum(data["inputs"]["verified"].values()), 1230)
        a = data["controls"][0]
        self.assertEqual(a["main"], [267, 49, 49, 75])
        self.assertEqual(a["fixed"], [316, 316])
        self.assertEqual(a["repeat"], [21, 27, 0, 1])
        self.assertEqual(a["pairPickup"][1:3], [36, 16])
        self.assertEqual(
            [x["counts"][1:3] for x in a["groups"]], [[18, 36], [11, 8], [20, 5]]
        )
        self.assertEqual(data["controls"][-1]["assign"], 318)

    def test_full_denominators(self):
        forecasts = defaultdict(list)
        contrasts = defaultdict(list)

        def group(x):
            return x["task"], x["grid"], x["from"], x["scope"]

        for row in rows("pair.csv.gz"):
            forecasts[group(row)].append(row)
        for row in rows("positions.csv"):
            contrasts[group(row)].append(row)
        readout = load("holdout.json")["main"]
        self.assertEqual(len(readout), 16)
        self.assertEqual(len(forecasts), 16)
        self.assertEqual(len(contrasts), 16)
        for panel in readout:
            key = panel["task"], panel["grid"], panel["fromPair"], panel["subset"]
            table = forecasts[key]
            people = contrasts[key]
            self.assertEqual(len(set(v["party"] for v in table)), len(table))
            self.assertEqual(len(table), 286 if key[-1] == "all" else 220)
            self.assertEqual(panel["n"], 2 * len(table))
            self.assertEqual({int(v["index"]) for v in people}, set(range(1, 41)))
            self.assertEqual(len(people), 40)
            r = panel["results"]
            diff = [float(z["out1"]) + float(z["out2"]) for z in table]
            for item in ("both", "plus", "class", "total"):
                row = r["pair"]["stats"][item]
                values = [float(z[item]) for z in table]
                self.assertAlmostEqual(
                    row["rmse"],
                    100 * rms([x - v / 2 for x, v in zip(values, diff, strict=True)]),
                    places=7,
                )
                self.assertAlmostEqual(
                    row["mae"],
                    100
                    * sum(abs(x - v / 2) for x, v in zip(values, diff, strict=True))
                    / len(table),
                    places=7,
                )
                a, b = row["fixed"]
                self.assertEqual(sum(diff), a - b)
                self.assertEqual(
                    row["chosen"],
                    (
                        a
                        + b
                        + sum(
                            (int(x > 0) - int(x < 0)) * v
                            for x, v in zip(values, diff, strict=True)
                        )
                    )
                    / 2,
                )
                self.assertAlmostEqual(
                    r["all40"]["rmse"][item],
                    rms([float(z[item + "RMSE"]) for z in people]),
                    places=7,
                )
            for who in ("pair", "devotion", "berserker", "replacement"):
                for arm in ("class", "total", "both", "plus"):
                    z = r[who]["stats"][arm]
                    self.assertAlmostEqual(
                        z["bias"], z["prediction"] - z["real"], places=7
                    )
                    self.assertLessEqual(z["mae"], z["rmse"] + 1e-8)
        summary = rows("review.csv")
        self.assertEqual(len(summary), 56)
        self.assertEqual(len({(*group(x), x["model"]) for x in summary}), 56)

    def test_fit_population_and_scoring_population(self):
        samples = rows("pair.csv.gz")
        results = []
        for original in load("holdout.json")["controls"]:
            expected = None
            values = []
            for group in ("all", "noBard"):
                pairs = {
                    q["party"]: q
                    for q in samples
                    if q["scope"] == group
                    and q["task"] == "colossus"
                    and q["grid"] == original["grid"]
                    and q["from"] == original["fromPair"]
                    and "Bard" not in q["party"].split("/")
                }
                self.assertEqual(len(pairs), 220)
                answers = {k: (v["out1"], v["out2"]) for k, v in pairs.items()}
                if expected is not None:
                    self.assertEqual(answers, expected)
                expected = answers

                def pick(label, records=pairs, base=original["fixed"][1]):
                    return base + sum(
                        (float(r["out1"]) + float(r["out2"]))
                        * (
                            1
                            if float(r[label]) > 0
                            else 0
                            if float(r[label]) < 0
                            else 0.5
                        )
                        for r in records.values()
                    )

                values.extend([pick("both"), pick("plus")])
            results.append([*values, pick("total")])
        self.assertEqual(
            results,
            [
                [327, 323, 322, 325, 322],
                [327, 320, 324, 326, 330],
                [326, 325, 321, 326, 339],
                [317, 317, 319, 320, 320],
            ],
        )

    def test_separate_archives(self):
        second = load("supplement.json")
        panel = load("life-cells.json")
        self.assertFalse(second["eligible"] or panel["formal"])
        self.assertEqual(second["compact"], sha(REPORT / "life-cells.json"))
        self.assertEqual(panel["checks"], dict(station=24, colossus=12))
        for k, d in panel["inputs"].items():
            self.assertEqual(sha(NOTES / "life-20261230" / k), d)
        cells = defaultdict(set)
        aggregate = defaultdict(int)
        for j, grid, task, names, phase, *scores in panel["data"]:
            batch = str(1 + j // 286)
            key = (batch, grid, task)
            self.assertNotIn(tuple(names), cells[key])
            cells[key].add(tuple(names))
            self.assertIn(phase, range(4 if task == "station" else 5))
            for role, n in zip(panel["roles"], scores, strict=True):
                aggregate[grid, task, role, batch] += n
        self.assertEqual(len(cells), 8)
        self.assertTrue(all(len(x) == 286 for x in cells.values()))
        station = json.loads((NOTES / "life-20261230/triage.json").read_bytes())
        giant = json.loads((NOTES / "life-20261230/shaft-retry.json").read_bytes())
        for tag, grid, task, role, wave, answer in station["totals"]:
            if tag == "care" and task == "station" and wave != "all":
                self.assertEqual(
                    aggregate.pop((grid, task, role, wave)), answer["earned12"] * 5
                )
        for grid, role, wave, answer in giant["rows"]:
            if wave != "all":
                self.assertEqual(
                    aggregate.pop((grid, "colossus", role, wave)),
                    answer["delivered"] * 3,
                )
        self.assertFalse(aggregate)
        self.assertEqual(len(second["scores"]), 12)
        for row in second["scores"]:
            self.assertEqual(row["n"], 286)
            self.assertEqual({row["past"], row["test"]}, {1, 2})
            for case in row["results"].values():
                for fit in case["stats"].values():
                    self.assertEqual(len(fit["wave"]), 1)
                    self.assertLessEqual(fit["chooseA"], row["n"])
                    self.assertGreaterEqual(fit["chooseA"], 0)
                    self.assertTrue((fit["chooseA"] * 2).is_integer())
                    self.assertAlmostEqual(fit["wave"][0], fit["rmse"], places=8)
