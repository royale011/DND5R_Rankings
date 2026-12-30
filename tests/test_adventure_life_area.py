"""Full paired evidence survives a correction to an earlier, shared cantrip."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

from strength.adventure.validation import digest
from tools.adventure_life.acid_check import assess, references

FOLDER = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"


def read(file):
    return json.loads((FOLDER / ("area-" + file + ".json")).read_bytes())


def keyed(records):
    rows = {tuple(q[:-1]): Counter(q[-1]) for q in records}
    if len(rows) != len(records):
        raise ValueError("repeated conditions")
    return rows


class RevisedArea(unittest.TestCase):
    def test_distinct_victims_and_same_source(self):
        evidence = read("trail")
        first = evidence["acid"]
        again = evidence["after"]
        for a in (first, again, read("west")["effect"]):
            self.assertIs(a["eligible"], False)
            self.assertEqual(a["sources"], references())
            self.assertEqual(a["primary"], "square")
            self.assertFalse(a["quarantined"])
        self.assertEqual(again["earlier"], digest(first))
        self.assertEqual((first["qualifying"], first["changedStarts"]), (132, 131))
        road = keyed(first["totals"])
        self.assertEqual(len(road), 24)
        for (mode, role, book, batch), row in road.items():
            if batch == "all":
                self.assertEqual(
                    row, road[mode, role, book, 1] + road[mode, role, book, 2]
                )
        total = sum((v for k, v in road.items() if k[-1] == "all"), Counter())
        self.assertEqual(
            [
                total[k]
                for k in ("starts", "cast", "targets", "several", "other", "damaged")
            ],
            [4576, 2602, 4244, 1642, 414, 2149],
        )
        delta = sum(keyed(first["impact"]).values(), Counter())
        self.assertEqual(
            [delta[k] for k in ("different", "same", "10", "01")], [1018, 3558, 26, 31]
        )
        d = sum(keyed(again["summary"]).values(), Counter())
        self.assertEqual(
            [
                d[k]
                for k in (
                    "starts",
                    "pre-heal",
                    "would-fall",
                    "still-standing",
                    "first-casts",
                    "return-casts",
                )
            ],
            [9152, 10, 2, 10, 2484, 2189],
        )

    def test_safe_intersection(self):
        spec = dict(
            actor="medic",
            unit=1,
            grid="square",
            origin=[0, 0, 0],
            aim=[1.5, 0.5, 0],
            range=7.5,
            enemies=[["b", [1, 0, 0]], ["c", [2, 0, 0]]],
            avoid=[["friend", [0, 0, 0]]],
            targets=["b", "c"],
            count=1,
            footprint=[[1, 0, 0], [2, 0, 0], [1, 1, 0], [2, 1, 0]],
        )
        self.assertEqual(assess(spec, 1, "medic", "square"), ["b", "c"])
        for field, wrong in (
            ("aim", [1, 0, 0]),
            ("range", 10),
            ("footprint", spec["footprint"][:2]),
            ("targets", ["c"]),
            ("avoid", [["captive", [2, 1, 0]]]),
            ("grid", "alternating"),
        ):
            trial = deepcopy(spec)
            trial[field] = wrong
            with self.assertRaises(ValueError):
                assess(trial, 1, "medic", "square")

    def test_real_continuation_not_a_new_result(self):
        x = read("trail")
        y = read("west")
        self.assertEqual(digest(x["travel"]), x["meet"]["source"])
        self.assertEqual(digest(x["meet"]), x["again"]["parent"])
        self.assertEqual(digest(x["again"]), x["equal"]["parent"])
        self.assertEqual(digest(x["equal"]), y["ledger"]["parent"])
        self.assertEqual(y["effect"]["parent"], digest(y["ledger"]))
        self.assertEqual(y["effect"]["geometry"], digest(y["geometry"]))
        self.assertEqual(len(keyed(y["effect"]["groups"])), 32)
        a = keyed(x["meet"]["groups"])
        f = keyed(x["equal"]["summary"])
        for k, t in a.items():
            self.assertEqual(t["starts"], 572 if k[-1] == "all" else 286)
            self.assertEqual(t["earlier"] + t["returned-cargo"], t["signed"])
            self.assertLessEqual(t["signed"], t["starts"])
            self.assertEqual(
                f[k]["priorHold"] + f[k]["rejoinedHold"] + f[k]["newHold"], f[k]["post"]
            )
        for side, checks in [
            ("ranged", [(521, 339), (476, 272)]),
            ("close", [(520, 328), (466, 241)]),
        ]:
            for role, expected in zip(("Cleric", "Ref"), checks, strict=True):
                k = side, "XMM", "square", role, "all"
                self.assertEqual((a[k]["signed"], f[k]["post"]), expected)
        for key, batch in keyed(y["light"]["conditions"]).items():
            method, side, book, grid, who = key
            m = "protected" if method == "torches-rested" else "immediate"
            item = keyed(y["ledger"]["summary"])[side, m, book, grid, who, "all"]
            self.assertEqual(item["upper"], batch["currentUpper"])
            self.assertEqual(
                item["upper"],
                batch["costedUpper"] + batch["recoveredUpper"] - batch["noLongerUpper"],
            )
            self.assertLessEqual(batch["relitEpisodes"], batch["lostLight"])

    def test_only_use_the_verified_second_approach(self):
        a = read("shelter")
        signed = a.pop("proof")
        a["groups"] = [
            item for side in ("ranged", "close") for item in read(side)["groups"]
        ]
        self.assertEqual(signed, digest(a))
        self.assertEqual(a["predecessor"], digest(read("west")["ledger"]))
        self.assertFalse(a["eligible"])
        self.assertFalse(a["quarantined"])
        self.assertEqual(a["primary"], "square")
        rows = keyed(a["groups"])
        self.assertEqual(len(rows), 480)
        for (*k, style, wave), r in rows.items():
            self.assertEqual(r["starts"], 572 if wave == "all" else 286)
            if wave == "all":
                self.assertEqual(r, rows[*k, style, 1] + rows[*k, style, 2])
            if style == "carry":
                continue
            self.assertEqual(r["awakened"], rows[*k, "carry", wave]["awake-at-cover"])
            self.assertEqual(r["upper"], r["already-up"] + r["returned-upper"])
            self.assertEqual(r["effort"], r["slots"] + r["secondSlots"])
            self.assertEqual(
                r["returned"] + r["needs-new-light"] + r["later"], r["awakened"]
            )
            self.assertLessEqual(r["gained"], r["potential"])
        for (*k, style), diff in keyed(a["changes"]).items():
            q = rows[*k, style, "all"]
            p = rows[
                *k,
                {"shared": "individual", "individual": "heal", "heal": "retain"}[style],
                "all",
            ]
            self.assertEqual(q["upper"] - p["upper"], diff["01"] - diff["10"])
            self.assertEqual(q["effort"] - p["effort"], diff["slotChange"])
            self.assertEqual(q["deaths"] - p["deaths"], diff["deathChange"])
