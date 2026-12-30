"""Check local outcomes and their limits independently of the published ranks."""

import json
import lzma
import unittest
from collections import Counter
from copy import deepcopy
from fractions import Fraction

from strength.adventure import legion_after as court
from strength.adventure import legion_branches as branches
from strength.adventure import legion_checks as audit
from strength.adventure import legion_handover as gate
from strength.adventure import legion_results as patrol
from strength.adventure.captive_report import data


def examples(report, tag):
    with lzma.open(report.PUBLIC / report.TAPE) as f:
        for line in f:
            label, code, row = json.loads(line)
            if label == tag:
                yield code, row


class Recorded(unittest.TestCase):
    def test_rebuild(self):
        self.assertEqual(
            gate.verify(), {"reconsider": 50, "force": 132, "together": 6, "joint": 66}
        )
        self.assertEqual(court.verify(), {"longer": 40, "vigil": 24})

    def test_conditions(self):
        draws = data(patrol.PUBLIC / "roster.csv")
        self.assertEqual(len(draws), 256)
        for crew, empty, posted in [("post", 17, 0), ("entrance", 15, 21)]:
            counts = Counter(x["kind"] for x in draws if x["garrison"] == crew)
            self.assertEqual(
                (counts["before"], counts["posted"], counts["none"]),
                (57, posted, empty),
            )
        self.assertEqual(patrol.geometry(), {"primary": "square", "quarantined": {}})

    def test_same_prisoners_different_formation(self):
        rows = data(patrol.PUBLIC / "paired.csv.gz")
        x = {
            r["formation"]: r
            for r in rows
            if (r["garrison"], r["strategy"], r["level"], r["seed"])
            == ("post", "flex", "9", "310027")
        }
        self.assertEqual(x["standard"]["fire"], "0")
        self.assertGreater(int(x["apart"]["fire"]), 0)
        self.assertNotEqual(x["standard"]["complete"], x["apart"]["complete"])

    def test_no_role_changes_in_other_rooms(self):
        src = patrol.roving.sources()
        packets = {patrol.digest(q): q for _, _, _, _, q in patrol.draw.cases(src) if q}
        for key, v in examples(patrol, "outpost"):
            q = packets[key]
            self.assertFalse(any(z[1] == "deathlock" for z in v["salvos"]))
            if q["detail"]["kind"] == "link" and q["seed"] == 32:
                v["q"] = q
                t = v["boundary"][0]["at"]
                audit.column(v, t)
                self.assertEqual(v["alert"]["book"], 1)
                damaged = deepcopy(v)
                damaged["orders"] = [
                    x for x in damaged["orders"] if x[2] != "rush-path"
                ]
                with self.assertRaises(ValueError):
                    audit.column(damaged, t)
                h = next(i for i in v["patrolHits"] if i.get("stand"))
                h["fortitude"]["passed"] = False
                with self.assertRaises(ValueError):
                    audit.column(v, t)
                break
        else:
            self.fail("no link")

    def test_ward_lost(self):
        packets = {
            patrol.digest(q): q for q in patrol.field.cases(patrol.roving.sources())
        }
        key, v = next(
            (k, v)
            for k, v in examples(patrol, "field")
            if any(e["kind"] == "spirits-check" and not e["active"] for e in v["field"])
        )
        v["q"] = packets[key]
        t = v["boundary"][0]["at"]
        audit.magic(v, t)
        hit = next(
            i for i in v["field"] if i["kind"] == "spirits-check" and not i["active"]
        )
        hit["active"] = True
        with self.assertRaises(ValueError):
            audit.magic(v, t)

    def test_gate_law(self):
        for role, f in [("retry", Fraction(15, 16)), ("relay", Fraction(3, 4))]:
            cases = branches.mass(role)
            self.assertEqual(Fraction(cases[0], sum(cases.values())), f)
            self.assertEqual(cases[12] * 6, cases[7])
            self.assertEqual(
                [cases[x] for x in range(2, 13)],
                [cases[x] for x in range(12, 1, -1)],
            )
        values = data(gate.PUBLIC / "mass.csv")
        self.assertEqual(len(values), 18)
        for r in values:
            self.assertEqual(
                Fraction(r["complete"]),
                Fraction(15, 16) if r["action"] == "retry" else Fraction(3, 4),
            )
            self.assertEqual(r["passed"], "1")

    def test_relay_not_telepathic(self):
        k, v = next(
            (k, v)
            for k, v in examples(gate, "together")
            if "need-disruption" in v["knowledge"]["warlock"]
        )
        for _, q, row in gate.gate.conditions(patrol.PUBLIC):
            actual = q | {"recovery": "relay", "pace": "together"}
            if patrol.digest(actual) == k:
                v["q"] = actual
                gate.validate(row["v"], v)
                v["knowledge"]["warlock"] = []
                with self.assertRaises(ValueError):
                    gate.validate(row["v"], v)
                break
        else:
            self.fail("unknown room")

    def test_rescue_call(self):
        rows = data(court.PUBLIC / "closures.csv.gz")
        self.assertEqual(len(rows), 57)
        lost = [x for x in rows if int(x["dead"])]
        self.assertEqual((len(lost), sum(int(r["able"]) > 0 for r in lost)), (35, 6))
        self.assertEqual(sum(int(r["contact"]) for r in rows), 4)
        _, v = next(
            (k, r) for k, r in examples(court, "vigil") if r["stop"] == "requested"
        )
        court.examine(v)
        v["calls"][-1]["received"] = False
        with self.assertRaises(ValueError):
            court.examine(v)

    def test_natural_clock(self):
        rows = data(court.PUBLIC / "waking.csv")
        case = {
            r["help"]: r for r in rows if r["level"] == "9" and r["seed"] == "310009"
        }
        self.assertEqual((case["0"]["at"], case["0"]["stop"]), ("14412", "new alert"))
        self.assertEqual(
            (case["1"]["at"], case["1"]["stop"]), ("7338", "account received")
        )
        self.assertTrue(all(r["treated"] == "0" for r in rows if r["patient"]))
