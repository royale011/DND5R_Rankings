"""Conditional emergency care. Check at the opening, not only among the survivors."""

import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure.chain_catalog import read as source
from strength.adventure.validation import digest

ART = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"
LABELS = ("historical", "next", "nearby", "reach")


def read(name):
    return json.loads((ART / (name + ".json")).read_bytes())


def tab(v, field):
    data = {tuple(row[:-1]): Counter(row[-1]) for row in v[field]}
    if len(data) != len(v[field]):
        raise AssertionError("duplicate")
    return data


class Care(unittest.TestCase):
    def test_bound_injury(self):
        rule = source(
            "book/book-xphb.json",
            "/bookData/0/data/1/entries/17/entries/9/entries/3/entries/1",
        )
        self.assertEqual(rule["page"], 28)
        self.assertEqual(rule["name"], "Knocking Out a Creature")
        self.assertEqual(
            digest(rule),
            "6d5eb9fc8692d240074c6301ec430a82028bf4d40c4dd203f0bc1bc9acf55425",
        )

    def test_all_roles(self):
        baseline = read("road-care-historical")
        self.assertEqual(baseline["old"], baseline["observed"])
        for case in LABELS:
            evidence = read("road-care-" + case)
            self.assertEqual(evidence["case"], case)
            self.assertFalse(evidence["eligible"] or evidence["quarantined"])
            self.assertEqual(evidence["primary"], "square")
            self.assertEqual(evidence["old"], baseline["old"])
            cells = tab(evidence, "tally")
            self.assertEqual(len(cells), 24)
            for (*key, b), c in cells.items():
                if b == "all":
                    self.assertEqual(c, cells[*key, 1] + cells[*key, 2])
                self.assertEqual(c["starts"], 572 if b == "all" else 286)
                self.assertLessEqual(c["acted"], c["considered"])
                self.assertLessEqual(c["loggedAction"], c["nextTurn"])
                self.assertLessEqual(c["woken"], c["attempts"])
                self.assertEqual(
                    c["woken"], c["nextTurn"] + c["fightEnded"] + c["downAgain"]
                )
                self.assertEqual(c["signed"] + c["firstPursuit"], c["cleared"])
                self.assertEqual(
                    c["cleared"], c["oldVictory"] + c["winGain"] - c["winLoss"]
                )
                self.assertEqual(
                    c["signed"], c["oldSigned"] + c["signGain"] - c["signLoss"]
                )
                if case == "historical":
                    self.assertEqual(c["attempts"], 0)
                if case == "nearby":
                    self.assertEqual(c["moved"], 0)
                if case == "next":
                    self.assertEqual(c["downAgain"], 0)
            for (grid, book, key), p in tab(evidence, "pairs").items():
                self.assertEqual(sum(p.values()), 572)
                self.assertEqual(
                    p["11"] + p["10"], cells[grid, book, "Cleric", "all"][key]
                )
                self.assertEqual(
                    p["11"] + p["01"], cells[grid, book, "Ref", "all"][key]
                )

    def test_replacement_and_deferred_goods(self):
        evidence = read("aid-arrival")
        self.assertFalse(evidence["eligible"] or evidence["quarantined"])
        self.assertEqual(len(tab(evidence, "summaries")), 96)
        for name in ("historical", "next"):
            self.assertEqual(
                evidence["anchors"][name][0], read("road-care-" + name)["observed"]
            )
        for c in tab(evidence, "summaries").values():
            self.assertEqual(c["signed"], c["first"] + c["later"])
            self.assertEqual(c["starts"], c["signed"] + c["robbed"] + c["tetheredOpen"])
            self.assertEqual(c["engaged"], c["downAtPost"] + c["exposedNoFall"])
        a = tab(evidence, "changes")
        for (*key, wave), row in a.items():
            self.assertEqual(
                row["first-10"],
                row["lostThenSigned"] + row["lostStillOpen"] + row["lostToRobbery"],
            )
            self.assertEqual(
                row["downAtPost-10"],
                row["absent"] + row["newCrew"] + row["bothPresent"],
            )
            if wave == "all":
                self.assertEqual(row, a[*key, 1] + a[*key, 2])
        wake = tab(read("road-care-next"), "tally")["square", "XMM", "Ref", "all"]
        self.assertEqual(
            [wake[x] for x in ("woken", "nextTurn", "fightEnded")], [547, 537, 10]
        )
        self.assertGreater(wake["ownAid"], 0)
        self.assertGreater(wake["winLoss"], 0)
        self.assertGreater(
            tab(read("road-care-reach"), "tally")["square", "XMM", "Ref", "all"][
                "downAgain"
            ],
            0,
        )

    def test_delivery_is_separate_from_receipt(self):
        paired = read("care-delivery")
        self.assertFalse(paired["eligible"])
        self.assertEqual(paired["early"], digest(read("road-care-next")))
        self.assertEqual(paired["approach"], digest(read("aid-arrival")))
        c = tab(paired, "changes")
        self.assertEqual(len(c), 432)
        for (*keys, wave), z in c.items():
            self.assertEqual(sum(z.values()), 572 if wave == "all" else 286)
            if wave == "all":
                self.assertEqual(z, c[*keys, 1] + c[*keys, 2])
        for index, policy in enumerate(("historical", "next")):
            item = read("path-" + policy)
            self.assertEqual(digest(item), paired["verified"][index])
            self.assertFalse(item["eligible"] or item["quarantined"])
            self.assertEqual(item["policy"], policy)
            for row in tab(item, "summaries").values():
                self.assertEqual(
                    row["starts"],
                    sum(v for k, v in row.items() if k.startswith("end-")),
                )
                self.assertLessEqual(row["both"], min(row["signed"], row["delivered"]))
                self.assertLessEqual(row["delivered"], row["released"])
                self.assertLessEqual(row["released"], row["clearedChief"])
                self.assertLessEqual(row["living"], row["delivered"])
            if not index:
                old = tab(read("escortDirect"), "summary")
                for (s, b, m, k, w), values in tab(item, "summaries").items():
                    self.assertEqual(
                        old[s, m, b, k, w]["escorted"], values["delivered"]
                    )
