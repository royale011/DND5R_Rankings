"""No hidden or hindsight assignments: archive checks for all starts and their switchable subset."""

import csv
import gzip
import hashlib
import json
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from tools.adventure_assignment.custody import Ready, decide

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs/work-notes/assignment-20261230"
SRC = ROOT / "tools/adventure_assignment"


def get(k):
    return json.loads((BASE / k).read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(name):
    with gzip.open(BASE / (name + ".gz"), "rt", encoding="utf-8") as h:
        return list(csv.DictReader(h))


def choice():
    data = read("groups.csv")
    sheet = {
        tuple(
            r[k] for k in ("cohort", "grid", "wave", "population", "sample")
        ): Counter({k: int(v) for k, v in list(r.items())[5:]})
        for r in data
    }
    if len(sheet) != len(data):
        raise ValueError("duplicate")
    return sheet


class L28(unittest.TestCase):
    def test_inputs(self):
        x = get("evidence.json")
        self.assertFalse(x["eligible"])
        for k, value in x["protocol"].items():
            self.assertEqual(sha((SRC / k).read_bytes()), value)
        for k, v in x["hashes"].items():
            data = (
                gzip.decompress((BASE / (k + ".gz")).read_bytes())
                if k.endswith(".csv")
                else (BASE / k).read_bytes()
            )
            self.assertEqual(sha(data), v)
        self.assertEqual(x["primary"], "square")
        self.assertEqual(
            x["verified"],
            {
                "rows": 52624,
                "archived-same": 50336,
                "archived-fast": 50336,
                "archived-key": 3432,
            },
        )
        self.assertEqual(get("single.json")["protocol"], x["protocol"])
        self.assertEqual(sum(get("single.json")["assignments"].values()), 1476)
        self.assertEqual(get("changes.json")["totals"]["paired"], 52624)

    def test_rolls(self):
        all_ = choice()
        for (cohort, grid, batch, kind, scope), a in all_.items():
            if batch == "both":
                key = lambda w, cohort=cohort, grid=grid, kind=kind, scope=scope: (
                    cohort,
                    grid,
                    w,
                    kind,
                    scope,
                )
                self.assertEqual(
                    a, all_.get(key("1"), Counter()) + all_.get(key("2"), Counter())
                )
            if scope == "available":
                self.assertEqual(a["n"], a["eligible"])
            if scope == "all" and kind == "all":
                self.assertEqual(
                    a["n"],
                    (41 if cohort == "current" else 5)
                    * (572 if batch == "both" else 286),
                )
                b = all_[cohort, grid, batch, kind, "available"]
                for rel in ("field-same", "field-fast"):
                    for axis in ("more", "less"):
                        self.assertEqual(
                            a[rel + ".delivered." + axis], b[rel + ".delivered." + axis]
                        )
            self.assertEqual(
                a["n"], a["eligible"] + a["not-available"] + a["same-person"]
            )
            self.assertEqual(
                a["eligible"],
                a["switched"] + a["transport"] + a["wound"] + a["same-pace"],
            )
            for target in ("same", "field", "fast", "touch", "key"):
                self.assertEqual(
                    4 * a["n"],
                    sum(a[target + "." + k] for k in ("aliveOutside", "dead", "open")),
                )
                self.assertEqual(
                    a[target + ".aliveOutside"],
                    a[target + ".friends"] + a[target + ".selfSafe"],
                )
                self.assertEqual(
                    a["n"],
                    sum(
                        a[target + "." + k]
                        for k in ("delivered", "noDecision", "endedDead")
                    ),
                )
            for rel in (
                "field-same",
                "field-fast",
                "fast-same",
                "touch-same",
                "key-same",
                "fast-key",
                "fast-touch",
            ):
                x, y = rel.split("-")
                self.assertEqual(
                    a[x + ".delivered"] - a[y + ".delivered"],
                    a[rel + ".delivered.more"] - a[rel + ".delivered.less"],
                )
            self.assertEqual(a["key.acquired"], a["same.acquired"])
            self.assertEqual(a["touch.acquired"], a["fast.acquired"])
        for grid, expected in (
            ("square", (9799, 6898, 13612, 14514, 14444)),
            ("alternating", (9764, 6738, 13124, 13959, 13905)),
        ):
            v = all_["current", grid, "both", "all", "all"]
            self.assertEqual(
                tuple(
                    v[m]
                    for m in (
                        "eligible",
                        "switched",
                        "same.delivered",
                        "fast.delivered",
                        "field.delivered",
                    )
                ),
                expected,
            )

    def test_sample(self):
        data = get("cases.json")
        for r in data["examples"].values():
            q = r["context"]
            a = q["base"][0]
            b = q["quick"]
            self.assertNotEqual(a, b)
            self.assertEqual(
                decide(Ready(*q["view"][a]), Ready(*q["view"][b]), bool(q["teleport"])),
                q["reason"],
            )
            for tag, (_, m, when, bills, t, resources) in r["actions"].items():
                before, after, holder, new, order = when
                self.assertEqual(order[0], b if tag in ("fast", "touch") else a)
                self.assertEqual(new, b if tag in ("fast", "key") else a)
                self.assertEqual(after - before, int(holder != new))
                self.assertEqual(resources[1], [e for e in resources[1] if e[0] <= t])
                self.assertEqual(
                    bills,
                    [
                        e
                        for e in resources[1]
                        if e[2] in ("Dispel Magic", "Shield", "Teleport")
                    ],
                )
                self.assertFalse(m[4] & m[3])
        crew = defaultdict(dict)
        for z in read("prior-pair.csv"):
            if z["grid"] == "square" and "Bard" not in z["partners"].split("/"):
                crew[z["index"]][z["seat"]] = z
        self.assertEqual(len(crew), 440)
        original = Counter(v["25"]["same"] + v["14"]["same"] for v in crew.values())
        self.assertEqual(original, {"11": 267, "10": 49, "01": 49, "00": 75})
        self.assertEqual(
            sum(
                v["14"]["fast"] == v["25"]["fast"] == "1"
                for v in crew.values()
                if v["14"]["same"] == "0" and v["25"]["same"] == "1"
            ),
            21,
        )

    def test_cluster(self):
        x = get("paired.json")
        self.assertEqual(len(x["rows"]), 2288)
        self.assertEqual(len({tuple(q[:3]) for q in x["rows"]}), 2288)
        s = choice()
        for g in ("square", "alternating"):
            for ref in ("same", "fast"):
                rows = [q[3] for q in x["rows"] if (q[1], q[2]) == (g, ref)]
                self.assertEqual(len(rows), 572)
                v = s["current", g, "both", "all", "all"]
                self.assertEqual(
                    sum(rows), v["field.delivered"] - v[ref + ".delivered"]
                )
            freq = sum(
                (Counter(values) for t, k, values in x["joints"] if t == g), Counter()
            )
            selection = s["current", g, "both", "all", "available"]
            self.assertEqual(sum(freq.values()), selection["n"])
            for i, branch in enumerate(x["roles"]):
                self.assertEqual(
                    sum(v for k, v in freq.items() if k[i] == "1"),
                    selection[branch + ".delivered"],
                )

    def test_eligibility_and_cost(self):
        x = get("paired.json")
        grouped = choice()
        for mode, counts in x["rangerOverlap"].items():
            self.assertEqual(sum(counts.values()), 572)
            for ix, person in enumerate(x["rangerPositions"]):
                q = grouped["current", mode, "both", "seat" + str(person), "all"]
                self.assertEqual(
                    sum(int(k.split(",")[ix]) * n for k, n in counts.items()),
                    q["field.delivered"] - q["fast.delivered"],
                )
        runs = get("clock.json")
        parts = Counter()
        for j, arm, span, tail, survey, total, stamp in runs["rows"]:
            self.assertTrue(total >= span >= tail >= survey >= 0)
            self.assertEqual(len(stamp), 64)
            parts[j, arm] += 1
        self.assertEqual(len(parts), 18 * 3)
        self.assertEqual(set(parts.values()), {1})
        self.assertEqual({k[0] for k in parts}, set(get("single.json")["positions"]))
        receipt = x["cases"]["380"]["sample"][-1]["same"]
        self.assertEqual(receipt[1], [7, 6, 0, 9, 6, 8])
        self.assertEqual(
            (receipt[1][0] & (receipt[1][1] | receipt[1][2])).bit_count(), 2
        )
        self.assertEqual(get("changes.json")["totals"]["responses"], 123736)
        for entry in get("cases.json")["examples"].values():
            for result, _, _, _, finish, (opening, usage, remaining) in entry[
                "actions"
            ].values():
                self.assertEqual(sum(n for _, n in remaining), result[16])
                reconstructed = [[stock.copy(), n] for stock, n in opening]
                for tick, agent, technique, rank in usage:
                    self.assertIn(agent, range(4))
                    self.assertLessEqual(tick, finish)
                    self.assertGreaterEqual(rank, 1)
                    reconstructed[agent][0][rank - 1] -= 1
                    self.assertGreaterEqual(reconstructed[agent][0][rank - 1], 0)
                    reconstructed[agent][1] += 1
                self.assertEqual(remaining, reconstructed)

    def test_archive_correction(self):
        table = choice()
        old = ROOT / "docs/work-notes/volunteer-exit-20261225/steps.csv.gz"
        with gzip.open(old, "rt", encoding="utf-8-sig") as f:
            result = {
                (r["grid"], r["index"], r["case"]): int(r["delivered"])
                for r in csv.DictReader(f)
                if r["scope"] == "panel"
                and r["wave"] == "confirmation"
                and r["batch"] == "all"
            }
        self.assertEqual(len(result), 164)
        for (mode, index, arm), saved in result.items():
            self.assertEqual(
                table["current", mode, "both", "seat" + index, "all"][
                    arm + ".delivered"
                ],
                saved,
            )
        self.assertEqual(
            [
                i
                for i in range(1, 41)
                if result["square", str(i), "same"] >= result["square", str(i), "fast"]
            ],
            [9, 29],
        )
