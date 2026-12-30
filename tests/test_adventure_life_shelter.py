"""Recover both paired comparisons without awarding a new task or stage weight."""

import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure.validation import digest

D = Path(__file__).resolve().parents[1] / "docs/work-notes/life-20261230"


def read(name):
    return json.loads((D / (name + ".json")).read_bytes())


def evidence():
    x = read("shelter")
    stamp = x.pop("full")
    x["groups"] = []
    for tag in ("ranged", "close"):
        y = read("shelter-" + tag)
        if y["eligible"] is not False or not all(t[0] == tag for t in y["groups"]):
            raise ValueError("wrong branch")
        x["groups"].extend(y["groups"])
    if stamp != digest(x) or x["eligible"] is not False:
        raise ValueError("unknown evidence")
    return x


def index(rows):
    m = {tuple(z[:-1]): Counter(z[-1]) for z in rows}
    if len(m) != len(rows):
        raise ValueError("duplicate observation")
    return m


class Shelter(unittest.TestCase):
    def test_crossing_and_team_identity(self):
        x = evidence()
        a = read("west-ledger")
        self.assertEqual(x["predecessor"], digest(a))
        rows = index(x["groups"])
        self.assertEqual(len(rows), 480)
        before = index(a["summary"])
        for (side, rest, book, rule, owner, style, wave), n in rows.items():
            key = (side, rest, book, rule, owner)
            previous = before[
                side,
                "protected" if rest == "rested" else "immediate",
                book,
                rule,
                owner,
                wave,
            ]
            self.assertEqual(n["starts"], 286 if wave != "all" else 572)
            self.assertEqual(n["already-up"], previous["upper"])
            if wave == "all":
                self.assertEqual(n, rows[*key, style, 1] + rows[*key, style, 2])
            if style == "carry":
                self.assertLessEqual(n["newlyAwake"], n["pickup"])
                self.assertGreaterEqual(
                    n["lifted"], n["awake-at-cover"] + n["survivors-at-cover"]
                )
                continue
            self.assertEqual(n["awakened"], rows[*key, "carry", wave]["awake-at-cover"])
            self.assertEqual(n["upper"], n["already-up"] + n["returned-upper"])
            self.assertEqual(
                n["awakened"], n["returned"] + n["needs-new-light"] + n["later"]
            )
            self.assertEqual(
                n["returned"],
                n["returned-upper"] + n["returned-stable"] + n["returned-loss"],
            )
            self.assertLessEqual(n["tended"], n["awakened"])
            self.assertEqual(n["slots"], n["Cure Wounds"] + n["Healing Word"])
            self.assertEqual(n["self"] + n["companion"], n["slots"] + n["Lay on Hands"])
            self.assertLessEqual(n["gained"], n["potential"])
            self.assertEqual(n["effort"], n["slots"] + n["secondSlots"])
            if style == "retain":
                self.assertEqual(n["tended"], 0)
            if style not in ("individual", "shared"):
                self.assertEqual(n["short"] + n["wind"], 0)
            if style != "shared":
                self.assertEqual(n["lentFuel"], 0)
        self.assertEqual(x["primary"], "square")
        self.assertFalse(x["quarantined"])
        for rule, record in x["geometry"].items():
            self.assertEqual(
                record["replayed"],
                sum(
                    c["returned"]
                    for k, c in rows.items()
                    if k[3] == rule and k[-1] == "all"
                ),
            )

    def test_one_decision_changes_at_a_time(self):
        x = evidence()
        rows = index(x["groups"])
        for (*key, after), diff in index(x["changes"]).items():
            before = {"heal": "retain", "individual": "heal", "shared": "individual"}[
                after
            ]
            p = rows[*key, before, "all"]
            q = rows[*key, after, "all"]
            self.assertEqual(sum(diff[z] for z in ("00", "01", "10", "11")), 572)
            self.assertEqual(q["upper"] - p["upper"], diff["01"] - diff["10"])
            self.assertEqual(q["effort"] - p["effort"], diff["slotChange"])
            self.assertEqual(q["deaths"] - p["deaths"], diff["deathChange"])
        for (*key, style, field), pairs in index(x["pairs"]).items():
            self.assertEqual(sum(pairs.values()), 572)
            if field == "secondDeaths":
                continue
            for role, n in [("Cleric", "10"), ("Ref", "01")]:
                self.assertEqual(
                    rows[*key, role, style, "all"][field], pairs[n] + pairs["11"]
                )

    def test_no_free_relight_or_transport(self):
        x = evidence()
        rows = index(x["groups"])
        for role, expected in [
            ("Cleric", [271, 283, 289, 289]),
            ("Ref", [169, 175, 180, 181]),
        ]:
            self.assertEqual(
                [
                    rows["ranged", "rested", "XMM", "square", role, mode, "all"][
                        "upper"
                    ]
                    for mode in ("retain", "heal", "individual", "shared")
                ],
                expected,
            )
        self.assertEqual(
            sum(c["lentFuel"] for k, c in rows.items() if k[-1] == "all"), 5
        )
        self.assertEqual(
            sum(c["laterObstacle"] for k, c in rows.items() if k[-1] == "all"), 14
        )
