"""The map is a clue; each later action needs an independent witness."""

import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import court_audit as audit
from strength.adventure import court_report as evidence
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


class Court(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = evidence.verify()
        cls.rows = data(evidence.PUBLIC / "replays.csv.gz")
        cls.by_key = {(r["group"], r["key"]): r["payload"] for r in cls.rows}

    def grab(self, group, fn):
        for row in self.rows:
            if row["group"] == group:
                v = json.loads(row["payload"])
                if fn(v):
                    return v
        self.fail(group)

    def test_marker_after_stabilization(self):
        from strength.adventure import reader_aid

        cases = list(reader_aid.cases())
        rows = reader_aid.verify()
        self.assertEqual(len(rows), 7)
        self.assertEqual(sum(r["stop"] == "study still unsafe" for r in cases), 5)
        for before, row in zip(cases, rows, strict=True):
            if before["stop"] == "study still unsafe" and row["record"]["passed"]:
                altered = deepcopy(row["record"])
                altered["treatment"] = [
                    e for e in altered["treatment"] if e["kind"] != "stable-recovery"
                ]
                with self.assertRaises(ValueError):
                    reader_aid.proof(before, altered)

    def test_roll_table_is_conditional(self):
        faces = Counter(i + j for i in range(1, 5) for j in range(1, 5))
        self.assertEqual(
            [sum(v for k, v in faces.items() if k + alert <= 3) for alert in (0, 1)],
            [3, 1],
        )

    def test_sample(self):
        self.assertEqual(
            Counter(r["group"] for r in self.rows),
            {
                "garrison": 768,
                "inquiry": 512,
                "watch": 747,
                "company": 283,
                "token": 512,
                "museum": 576,
                "delay/museum": 192,
                "pause": 63,
                "alternate": 63,
            },
        )
        with self.assertRaises(ValueError):
            evidence.restore(self.rows[1:])
        self.assertFalse(evidence.pins()["scoresWritten"])

    def test_each_sleeper_gets_a_real_response(self):
        v = self.grab("garrison", lambda x: len(x["responses"]) == 8)
        t = deepcopy(v)
        t["responses"][0]["die"] += 1
        with self.assertRaises(ValueError):
            audit.muster(t)
        t = deepcopy(v)
        t["responses"][-1]["at"] -= 6
        with self.assertRaises(ValueError):
            audit.muster(t)
        t = deepcopy(v)
        t["residents"].pop()
        with self.assertRaises(ValueError):
            audit.muster(t)

    def test_player_does_not_see_the_key_to_the_map(self):
        r = self.grab("watch", lambda v: len(audit.events(v, "reading-complete")) == 2)
        t = deepcopy(r)
        audit.events(t, "checked-room")[0]["kindSeen"] = "library"
        with self.assertRaises(ValueError):
            audit.doors(t)
        t = deepcopy(r)
        t["research"] = [e for e in t["research"] if e["kind"] != "court-sight"]
        with self.assertRaises(ValueError):
            audit.doors(t)
        t = deepcopy(r)
        audit.events(t, "reading-complete")[0]["start"] -= 1
        with self.assertRaises(ValueError):
            audit.doors(t)

    def test_front_does_not_duplicate_reserves(self):
        v = self.grab("watch", lambda x: x["q"]["dispatch"] == "court")
        t = deepcopy(v)
        audit.events(t, "reinforcements", "patrol")[0]["ids"].append("troll35")
        with self.assertRaises(ValueError):
            audit.patrol(t)
        t = deepcopy(v)
        t["patrol"] = [e for e in t["patrol"] if e["kind"] != "patrol-holds"]
        with self.assertRaises(ValueError):
            audit.patrol(t)
        t = deepcopy(v)
        audit.events(t, "squad-lost", "patrol")[0]["arrival"] -= 1
        with self.assertRaises(ValueError):
            audit.patrol(t)
        t = deepcopy(v)
        t["shiftEnd"][0][1] = "reserve35"
        with self.assertRaises(ValueError):
            audit.patrol(t)

    def test_interruption_reuses_only_actual_work(self):
        r = self.grab(
            "company", lambda x: x["q"]["company"] == "resume" and x["passed"]
        )
        start = audit.events(r, "reading-start")
        self.assertGreater(start[1]["retained"], 0)
        start[1]["retained"] += 6
        with self.assertRaises(ValueError):
            audit.doors(r)

    def test_spare_key_reaches_the_correct_party(self):
        v = self.grab("token", lambda x: x["passed"] and x["key"]["id"] == "key-35")
        v["retrievals"] = [e for e in v["retrievals"] if e[2] != "cunning-dash"]
        with self.assertRaises(ValueError):
            audit.token(v)
        v = self.grab("token", lambda x: x["passed"] and x["key"]["id"] == "key-35")
        v["proof"]["key"] = "rebel-key"
        with self.assertRaises(ValueError):
            audit.gate(v)

    def test_study_is_not_an_automatic_rest(self):
        for mode, n in (("delay", 0), ("waiting", 3), ("light", 4)):
            t = self.grab("pause", lambda r: r["q"]["pause"] == mode)
            self.assertEqual(len(t["recovery"]), n)
            t["recovery"].append([t["at"], "wizard", "short-rest"])
            with self.assertRaises(ValueError):
                audit.rest(t)

    def test_the_replacement_gets_both_the_message_and_the_key(self):
        a = [json.loads(r["payload"]) for r in self.rows if r["group"] == "alternate"]
        retry = [v for v in a if any(p["id"] == "warlock" for p in v["phases"])]
        self.assertEqual(len(retry), 4)
        for v in retry:
            audit.substitute(v)
            t = json.loads(self.by_key["pause", digest(v["q"])])
            self.assertEqual(t["start"], v["start"])
            v["knowledge"]["warlock"].clear()
            with self.assertRaises(ValueError):
                audit.substitute(v)

    def test_no_eavesdropping_before_the_change_of_watch(self):
        t = self.grab(
            "museum",
            lambda x: x["q"]["decision"] == "listen" and x["q"]["opening"] == "ore",
        )
        self.assertEqual(t["route"]["departure"], 7506)
        t["route"]["departure"] = 7200
        with self.assertRaises(ValueError):
            audit.museum(t)
        t = self.grab(
            "museum",
            lambda x: x["q"]["decision"] == "listen" and x["q"]["opening"] == "split",
        )
        next(e for e in t["duty"] if e[2] == "listen")[3] = True
        with self.assertRaises(ValueError):
            audit.museum(t)
