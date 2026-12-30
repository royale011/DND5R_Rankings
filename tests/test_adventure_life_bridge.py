"""An alarm is not an arrival. An arrival is not a mission grade."""

import json
import unittest
from collections import Counter
from pathlib import Path

from tools.adventure_life.den_bridge import bridge
from tools.adventure_life.den_lair import lair

from strength.adventure.validation import digest

DOC = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"


def read(name):
    return json.loads((DOC / (name + ".json")).read_bytes())


def index(data, label="summary"):
    counts = {tuple(v[:-1]): Counter(v[-1]) for v in data[label]}
    if len(counts) != len(data[label]):
        raise ValueError("duplicate")
    return counts


SETS = [
    ("stairSecure", "escortDirect"),
    ("stairWatch", "escortWatch"),
    ("stairTalk", "escortTalk"),
    ("stairFar", "escortFar"),
]


class Rooms(unittest.TestCase):
    def test_garrison(self):
        m, n = bridge(), lair()
        self.assertEqual(len(m["floor"]), 72)
        self.assertIn(m["stairs"], n["entry"])
        self.assertEqual([n["bear"][v]["hp"] for v in ("MM", "XMM")], [27, 33])
        self.assertEqual(
            (n["bear"]["XMM"]["armor"], n["bear"]["XMM"]["hammers"]), (14, 3)
        )
        self.assertEqual(len(set(map(tuple, n["ranks"].values()))), 5)
        self.assertNotIn(n["pit"], n["ranks"].values())

    def test_role_and_warning(self):
        base = read("route-inventory")
        pools = read("pool-crossings")
        changed = read("pool-roles")
        self.assertEqual(changed["other"], digest(pools))
        for value in (pools, changed):
            self.assertEqual(value["parent"], digest(base))
            self.assertEqual(value["mapProof"], digest(bridge()))
            self.assertEqual(len(index(value)), 96)
            for k, v in index(value).items():
                self.assertLessEqual(v["told"], v["sent"])
                self.assertLessEqual(v["sent"], v["entered"])
                self.assertLessEqual(v["allReady"], v["allAlive"])
                self.assertLessEqual(v["allAlive"], v["cleared"])
                self.assertEqual(v["starts"], 572 if k[-1] == "all" else 286)
        v = index(pools)["ranged", "XMM", "Cleric", "square", "pools-standard", "all"]
        self.assertEqual((v["told"], v["priorWarning"], v["cleared"]), (163, 59, 136))
        w = index(changed)["ranged", "XMM", "Ref", "square", "pools-late", "all"]
        self.assertEqual((w["told"], w["hitCourier"], w["changedReport"]), (79, 2, 1))

    def test_food_is_not_an_automatic_transfer(self):
        f = read("provisions")
        self.assertFalse(f["eligible"])
        self.assertTrue(f["tradeOnly"])
        self.assertEqual(f["prior"], digest(read("route-inventory")))
        self.assertEqual(len(f["results"]), 512)
        for data in f["offers"].values():
            for cost in data.values():
                self.assertEqual(cost["paid"], cost["bought"] * 50)
                self.assertEqual(cost["paid"] + cost["cash"], cost["before"])
                self.assertGreaterEqual(cost["margin100"], 700)
        for *_, v in f["results"]:
            self.assertLessEqual(v.get("three", 0), v.get("one", 0))
            self.assertLessEqual(v.get("one", 0), v["present"])

    def test_rescue_cost_and_replay(self):
        for start, finish in SETS:
            stage, final = read(start), read(finish)
            parent = read("pool-roles" if start == "stairFar" else "pool-crossings")
            self.assertEqual(
                (stage["prior"], stage["mapProof"]), (digest(parent), digest(lair()))
            )
            self.assertEqual((final["origin"], final["prior"]), (start, digest(stage)))
            for obj in (stage, final):
                self.assertFalse(obj["eligible"] or obj["quarantined"])
                self.assertEqual(obj["primary"], "square")
                self.assertEqual(len(index(obj)), 48)
                group = index(obj)
                for k, n in group.items():
                    if k[-1] == "all":
                        self.assertEqual(n, group[(*k[:-1], 1)] + group[(*k[:-1], 2)])
                        self.assertEqual(n["starts"], 572)
                for k, pair in index(obj, "pairs").items():
                    self.assertEqual(sum(pair.values()), 572)
                    self.assertEqual(
                        pair["10"] + pair["11"], group[(*k[:3], "Cleric", "all")][k[-1]]
                    )
                    self.assertEqual(
                        pair["01"] + pair["11"], group[(*k[:3], "Ref", "all")][k[-1]]
                    )
            roles = index(stage)
            for k, n in index(final).items():
                self.assertEqual(roles[k]["proofPossible"], n["canSeek"])
                chain = [
                    n[t]
                    for t in (
                        "canSeek",
                        "evidence",
                        "presented",
                        "freed",
                        "junction",
                        "escorted",
                        "allOriginal",
                    )
                ]
                self.assertEqual(chain, sorted(chain, reverse=True))
                self.assertEqual(n["lostMember"] + n["allOriginal"], n["escorted"])
                self.assertLessEqual(n["both"], n["escorted"])
                self.assertLessEqual(n["both"], n["priorCargo"])

    def test_unwarned_and_survivors(self):
        one = read("stairLater")
        self.assertEqual((one["first"], one["last"]), (328, 329))
        only = index(one)["ranged", "square", "XMM", "Ref", "all"]
        self.assertEqual(
            (only["waited"], only["foreseen"], only["no-active"]), (1, 0, 1)
        )
        main = read("escortDirect")
        self.assertEqual(
            index(main, "pairs")["ranged", "square", "XMM", "escorted"],
            {"00": 561, "10": 9, "01": 1, "11": 1},
        )
        primary = index(main)["ranged", "square", "XMM", "Cleric", "all"]
        self.assertEqual(
            (primary["slopeBottle"], primary["lostMember"], primary["allOriginal"]),
            (1, 3, 7),
        )
        self.assertGreater(
            index(read("stairWatch"))["ranged", "square", "XMM", "Cleric", "all"][
                "waited"
            ],
            0,
        )
