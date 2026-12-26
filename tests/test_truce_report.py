"""Mutation and boundary checks against full 2E openings and the guarded library return."""

import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import truce_audit as audit
from strength.adventure import truce_groups as study
from strength.adventure import truce_report as proof
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


class Truce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = proof.verify()
        cls.records = data(proof.PUBLIC / "records.csv.gz")
        cls.rows = [json.loads(x["payload"]) for x in cls.records]
        cls.modes = {x["key"]: r for x, r in zip(cls.records, cls.rows, strict=True)}

    def pick(self, mode, condition=lambda v: True):
        return deepcopy(
            next(
                r
                for r in self.rows
                if r["q"].get("pace", r["q"].get("response", r["q"]["policy"])) == mode
                and "books" not in r["q"]
                and condition(r)
            )
        )

    def test_complete_population(self):
        self.assertEqual(
            Counter(x["folder"] for x in self.records),
            dict(
                terms=1472,
                obstruction=64,
                shelf=513,
                relief=512,
                pressure=768,
                dodge=256,
            ),
        )
        self.assertFalse(any(v["rankEligible"] for v in self.rows))
        with self.assertRaises(ValueError):
            proof.restore(self.records[1:])

    def test_weakness_does_not_buy_a_promise(self):
        for mode in ("half", "clear", "no-protection", "quiet"):
            d = self.pick(
                mode, lambda v: audit.choice(v) and not audit.choice(v)["faces"]
            )
            claim = audit.choice(d)
            self.assertFalse(claim["trust"])
            claim["trust"] = True
            with self.assertRaises(ValueError):
                audit.speech(d)

    def test_same_first_dice_not_a_new_draw(self):
        assisted = self.pick(
            "assured", lambda v: audit.choice(v) and audit.choice(v)["helped"]
        )
        a = audit.choice(assisted)
        raw = audit.choice(self.modes[digest(assisted["q"] | {"policy": "promise"})])
        self.assertEqual(a["faces"], raw["faces"][:1])
        self.assertEqual(len(raw["faces"]), 2)
        assisted["activity"] = [
            t for t in assisted["activity"] if t[2] != "support-terms"
        ]
        with self.assertRaises(ValueError):
            audit.speech(assisted)

    def test_cost_and_timing_of_a_handoff(self):
        r = self.pick(
            "first",
            lambda v: (
                audit.choice(v)
                and audit.choice(v)["actor"] == "rogue"
                and any(e[1:3] == ["warlock", "dash"] for e in v["entry"])
            ),
        )
        x = audit.choice(r)
        self.assertFalse(x["helped"])
        t = x["at"]
        r["entry"].append([t, "rogue", "dash", "main", None])
        with self.assertRaises(ValueError):
            audit.speech(r)
        r = self.pick(
            "first", lambda v: audit.choice(v) and not audit.choice(v)["trust"]
        )
        r["decision"].append(audit.choice(r))
        with self.assertRaises(ValueError):
            audit.speech(r)

    def test_threat_is_personal_and_delivery_is_distinct(self):
        r = self.pick("assured", study.full)
        t = deepcopy(r)
        audit.choice(t)["evidence"]["threatenedBy"] = []
        with self.assertRaises(ValueError):
            audit.speech(t)
        t = deepcopy(r)
        t["activity"] = [e for e in t["activity"] if e[2] != "report"]
        with self.assertRaises(ValueError):
            audit.speech(t)
        t = deepcopy(r)
        t["knowledge"]["wizard"].remove("need-disruption")
        with self.assertRaises(ValueError):
            audit.speech(t)

    def test_key_holder_must_leave(self):
        t = self.pick("temple", lambda r: bool(r["terms"]))
        t["seals"] = [e for e in t["seals"] if e["kind"] != "key-applied"]
        with self.assertRaises(ValueError):
            audit.flight(t)
        t = self.pick("clear", lambda r: bool(r["terms"]))
        t["pendant"]["position"]["holder"] = "wizard"
        with self.assertRaises(ValueError):
            audit.flight(t)
        t = self.pick("assured", study.full)
        t["activity"] = [e for e in t["activity"] if e[2] != "withdraw-carefully"]
        with self.assertRaises(ValueError):
            audit.flight(t)

    def test_blocked_teleport_is_not_repeated(self):
        hits = [x for x in self.rows if x["q"]["policy"] == "door" and x["terms"]]
        self.assertEqual(
            Counter(r["whereabouts"]["at"] for r in hits),
            {"gatehouse": 13, "area32": 33},
        )
        blocked = deepcopy(
            next(v for v in hits if v["whereabouts"]["at"] == "gatehouse")
        )
        self.assertTrue(
            all(
                sum(x["kind"] == "vanish-court" for x in r["decision"]) == 1
                for r in hits
            )
        )
        blocked["leverage"] = [d for d in blocked["leverage"] if d[1] != "phaia"]
        with self.assertRaises(ValueError):
            audit.flight(blocked)

    def test_second_offer_does_not_reuse_the_first_turn(self):
        r = self.pick("wait", lambda v: len(v["leverage"]) == 2)
        d = [e for e in r["spells"] if e[5] == "phaia"]
        self.assertEqual(d[1][0] - d[0][0], 6)
        d[1][0] = d[0][0]
        with self.assertRaises(ValueError):
            audit.check(r)

    def test_same_clock_different_resources(self):
        saved = Counter()
        held = [v for v in self.rows if v["q"].get("pace") == "dodge"]
        self.assertEqual(len(held), 256)
        for v in held:
            w = self.modes[digest(v["q"] | {"pace": "wait"})]
            for k in (
                "stop",
                "at",
                "final",
                "care",
                "terms",
                "proof",
                "passed",
                "halted",
                "salvos",
            ):
                self.assertEqual(v[k], w[k])
            for i, (a, b) in enumerate(
                zip(v["actors"][0][2], w["actors"][0][2], strict=True), 1
            ):
                self.assertGreaterEqual(a, b)
                if a != b:
                    saved[i] += a - b
        self.assertEqual(saved, {2: 34, 4: 78})

    def test_measured_controls_only(self):
        from strength import parley_choices as page

        required = {
            "n",
            "inLab",
            "secondShots",
            "offered",
            "rogue",
            "danger",
            "preferredFlight",
            "checks",
            "heard",
            "rescued",
            "read",
            "bothViaBooks",
            "followup",
            "complete",
        }
        self.assertFalse(required - set(page.FIELDS))
        self.assertEqual(page.PAGE.read_bytes(), page.render())

    def test_library_does_not_give_a_rest(self):
        v = deepcopy(
            next(
                r
                for r in self.rows
                if r["q"].get("books") == "east-alcove" and study.full(r)
            )
        )
        base = self.modes[digest({k: x for k, x in v["q"].items() if k != "books"})]
        self.assertFalse(study.full(base))
        self.assertEqual(len(v["books"]), 4)
        s = v["books"][-1]
        s["after"][0][2][0] += 1
        with self.assertRaises(ValueError):
            audit.shelf(v, base)
        t = deepcopy(
            next(
                r
                for r in self.rows
                if r["q"].get("books") == "elsewhere" and r["books"]
            )
        )
        base = self.modes[digest({k: x for k, x in t["q"].items() if k != "books"})]
        t["knowledge"]["wizard"].append("need-disruption")
        with self.assertRaises(ValueError):
            audit.shelf(t, base)
