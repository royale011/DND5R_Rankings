"""One route per opening and choice. Neither reply nor local survival is a release."""

import json
import unittest
from collections import Counter
from pathlib import Path

from tools.adventure_life.den_inputs import floor

from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1] / "docs" / "work-notes" / "life-20261230"


def read(filename):
    return json.loads((ROOT / filename).read_bytes())


def index(data):
    m = {tuple(x[:-1]): Counter(x[-1]) for x in data}
    if len(m) != len(data):
        raise ValueError("duplicated opening")
    return m


class Den(unittest.TestCase):
    def setUp(self):
        self.f = read("den-ledger.json")
        self.h = read("halt-aid.json")
        self.enc = index(self.f["summary"])
        self.aid = index(self.h["summary"])

    def test_map_and_provenance(self):
        ch = floor()
        tiles = set(map(tuple, ch["floor"]))
        self.assertEqual(len(tiles), 36)
        self.assertIn((3, 7, 1), tiles)
        self.assertTrue(
            all(tuple(p) in tiles for p in ch["lower"] + ch["bosses"] + [ch["guideAt"]])
        )
        self.assertEqual(self.f["earlier"], read("area-shelter.json")["proof"])
        self.assertEqual(self.h["parent"], digest(self.f))
        for a in self.f, self.h:
            self.assertFalse(a["eligible"])
            self.assertEqual(a["primary"], "square")
            self.assertFalse(a["quarantined"])
        for key, value in self.f["observed"].items():
            if key in self.h["observed"]:
                self.assertEqual(value, self.h["observed"][key])

    def test_different_opportunities(self):
        self.assertEqual(len(self.enc), 192)
        self.assertEqual(len(self.aid), 96)
        for (*k, mode, wave), r in self.enc.items():
            if wave == "all":
                self.assertEqual(r, self.enc[*k, mode, 1] + self.enc[*k, mode, 2])
            self.assertEqual(r["starts"], 572 if wave == "all" else 286)
            if mode == "door":
                self.assertEqual(
                    r["at-door"]
                    + r["earlier-stop"]
                    + r["light-ended"]
                    + r["light-unavailable"]
                    + r["time-observed"],
                    r["starts"],
                )
                self.assertLessEqual(r["runner"], r["at-door"])
                continue
            self.assertEqual(r["entered"], self.enc[*k, "door", wave]["at-door"])
            self.assertEqual(
                r["entered"],
                sum(
                    r[col]
                    for col in (
                        "no-active",
                        "separated",
                        "cleared",
                        "parley",
                        "hearing",
                        "round-limit",
                        "observed",
                    )
                ),
            )
            self.assertEqual(r["cease"], r["parley"] + r["hearing"])
            self.assertLessEqual(r["seeing"], r["dragged"])
            self.assertLessEqual(r["hearing"], r["persuaded"])
            self.assertLessEqual(r["persuaded"], r["asked"])
            if mode != "den-talk":
                self.assertEqual(r["asked"], 0)
            if mode == "den-ledge":
                continue
            a = self.aid[*k, mode, wave]
            if wave == "all":
                self.assertEqual(a, self.aid[*k, mode, 1] + self.aid[*k, mode, 2])
            self.assertEqual(a["starts"], r["starts"])
            self.assertEqual(a["paused"], r["cease"])
            self.assertEqual(
                a["patients"],
                sum(
                    a[z]
                    for z in (
                        "firstAid",
                        "raised",
                        "natural",
                        "stabilizedSelf",
                        "newLosses",
                    )
                ),
            )
            self.assertLessEqual(a["bySubject"], a["raised"])
            self.assertLessEqual(a["allAwake"], a["fourAlive"])
            self.assertLessEqual(a["fourAlive"], a["paused"])

    def test_not_the_union_of_successful_routes(self):
        for (*k, after), d in index(self.f["changed"]).items():
            before = "den-ledge" if after == "den-view" else "den-view"
            self.assertEqual(sum(d[n] for n in ("00", "01", "10", "11")), 572)
            self.assertEqual(self.enc[*k, before, "all"]["cease"], d["10"] + d["11"])
            self.assertEqual(self.enc[*k, after, "all"]["cease"], d["01"] + d["11"])
        for (*k, metric), d in index(self.h["changes"]).items():
            self.assertEqual(sum(d.values()), 572)
            self.assertEqual(self.aid[*k, "den-view", "all"][metric], d["10"] + d["11"])
            self.assertEqual(self.aid[*k, "den-talk", "all"][metric], d["01"] + d["11"])
        label = ("ranged", "XMM", "square")
        for actor, response, attempt, heard, ready in [
            ("Cleric", 173, 192, 51, 182),
            ("Ref", 89, 114, 32, 93),
        ]:
            before = self.enc[*label, actor, "den-view", "all"]
            after = self.enc[*label, actor, "den-talk", "all"]
            self.assertEqual(
                (before["cease"], after["asked"], after["hearing"], after["cease"]),
                (response, attempt, heard, ready),
            )
            self.assertLess(after["cease"] - before["cease"], after["hearing"])

    def test_a_temporary_offer_does_not_resurrect_the_party(self):
        doc = read("den-terms.json")
        self.assertFalse(doc["eligible"])
        self.assertEqual(digest(self.h), doc["earlier"])
        self.assertEqual((doc["primary"], doc["quarantined"]), ("square", {}))
        terms = index(doc["summary"])
        self.assertEqual(len(terms), 96)
        for (side, book, actor, grid, mode, wave), row in terms.items():
            parent = self.aid[
                side,
                book,
                grid,
                actor,
                "den-view" if mode == "terms-after" else "den-talk",
                wave,
            ]
            self.assertEqual(row["accepted"], parent["paused"])
            self.assertEqual(row["can-continue"], parent["fourAlive"])
            self.assertEqual(parent["allAwake"], row["beforeExtraAid"])
            self.assertEqual(row["mobileNow"] + row["waited"], row["can-continue"])
            self.assertLessEqual(row["beyondHour"], row["waited"])
            self.assertLessEqual(row["asked"], row["can-continue"])
            self.assertLessEqual(row["rested"], row["can-continue"])
            self.assertLessEqual(row["noLight"], row["can-continue"])
            if wave == "all":
                self.assertEqual(
                    row,
                    terms[side, book, actor, grid, mode, 1]
                    + terms[side, book, actor, grid, mode, 2],
                )
        for actor, expected in [
            ("Cleric", (107, 56, 120, 70)),
            ("Ref", (32, 48, 54, 40)),
        ]:
            row = terms["ranged", "XMM", actor, "square", "terms-after", "all"]
            self.assertEqual(
                tuple(row[k] for k in ("mobileNow", "waited", "rested", "asked")),
                expected,
            )
