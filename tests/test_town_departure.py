"""Withdrawal requires a real arrival. Fire and the choice of ruler remain separate."""

import json
import unittest
from collections import Counter
from fractions import Fraction
from unittest import mock

from strength import triboar_choices as page
from strength.adventure import grid_policy, town_clock, town_heat
from strength.adventure import town_departure as day


class Departure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = day.rows("endings")
        cls.exits = day.rows("exits")

    def test_rebuild_every_public_cell(self):
        h = day.verify()
        self.assertFalse(h["scoresWritten"])
        tables, choice = day.measure(
            day.restore(self.inputs), ancestor=day.previous.verify()["primary"]
        )
        self.assertEqual(choice, h["distance"])
        for k in day.FILES:
            published = day.rows(k)
            self.assertEqual(len(published), len(tables[k]), k)
            for old, new in zip(published, tables[k], strict=True):
                self.assertEqual(
                    old,
                    {key: str(v) if v is not None else "" for key, v in new.items()},
                    k,
                )

    def test_actual_threshold_and_handoff(self):
        table = {
            r["side"]: r
            for r in day.rows("totals")
            if r["part"] == "all"
            and r["grid"] == "square"
            and r["weather"] == "local"
            and r["trial"] == "advance"
        }
        for side, values in (
            ("party", [37, 22, 59, 133, 8, 30, 13, 46, 359, 360]),
            ("ref", [12, 48, 60, 132, 3, 51, 17, 43, 357, 358]),
        ):
            r = table[side]
            self.assertEqual(
                [
                    int(r[k])
                    for k in "immediate escapedLate survivors deaths wakeInSafety woke selfSafe alliesSafe timelyResidents reached".split()
                ],
                values,
            )
            self.assertEqual(int(r["scheduledSeconds"]) % 3600, 0)
        self.assertEqual(
            Fraction(table["party"]["lowMean"]) - Fraction(table["ref"]["lowMean"]),
            Fraction(615, 64),
        )
        rows = [
            r
            for r in day.rows("clock")
            if r["weather"] == "local"
            and r["trial"] == "advance"
            and r["grid"] == "square"
        ]
        for r in rows:
            e = json.loads(r["record"])
            self.assertEqual(e["ready"], e["at"] + 3600 * e["hours"])
            self.assertIn(e["hours"], range(1, 5))
            self.assertEqual(
                (e["slots"], e["items"], e["hitDice"], e["hpAfter"]), (0, 0, 0, 1)
            )
            if e["result"] == "sheltered":
                self.assertIsNone(e["exit"])
            else:
                self.assertGreater(e["exit"], e["ready"])
                self.assertEqual(e["to"][1], -245)
                self.assertEqual(e["stand"], 15 if e["prone"] else 0)
        self.assertEqual(
            [r["arrival"] for r in rows if r["actor"] == "civil-4"], ["14467"] * 2
        )

    def test_time_and_movement_are_not_free(self):
        row, s, last = next(
            (r, t, v)
            for r, t, v in day.restore(self.inputs)
            if v and "S" in r["partyStatus"]
        )
        with self.assertRaisesRegex(ValueError, "unsafe pause"):
            town_clock.scene(s | {"alive": ["enemy"]}, last)
        with self.assertRaisesRegex(ValueError, "borrowed wake-up die"):
            town_clock.scene(s | {"triggers": []}, last)
        e = next(
            t
            for t in town_clock.continue_scene(s, last, int(row["seed"]), "local")[0]
            if t["result"] == "exited"
        )
        with self.assertRaises(ValueError):
            town_clock.certify(e | {"exit": e["ready"]})
        with self.assertRaises(ValueError):
            town_clock.certify(e | {"turns": e["turns"][:-1]})
        patient = next(t for t in town_clock.scene(s, last)[1] if not t.outside)
        self.assertEqual(
            town_clock.journey(patient, {patient.xy}, patient.due, patient.due + 60),
            ([], []),
        )
        self.assertEqual(
            town_clock.journey(patient, set(), patient.due, patient.due + 5), ([], [])
        )

    def test_pressure_never_changes_combat(self):
        flags = Counter()
        by = {}
        for row in self.exits:
            key = day.results.identity(row)
            event = [
                row[k]
                for k in (
                    "initial",
                    "slots",
                    "history",
                    "immediate",
                    "kept",
                    "message",
                    "booked",
                    "timelyResidents",
                )
            ]
            self.assertEqual(by.setdefault(key, event), event)
            if row["weather"] == "local":
                self.assertEqual(int(row["crewHit"]), 0)
                if int(row["unresolved"]):
                    self.assertEqual(row["freshDanger"], "1")
            if (
                row["trial"] == "advance"
                and row["grid"] == "square"
                and row["weather"] == "gust30"
            ):
                flags[row["side"]] += int(row["crewHit"])
        self.assertEqual(flags, {"party": 20, "ref": 42})
        # A brief contact alone need not be a death.
        self.assertEqual(town_heat.exposure(3, "hero", 100, 0, 1, 0)[0], "interrupted")

    def test_fault_quarantines_both_sides_and_the_preview(self):
        inputs = list(day.restore(self.inputs))
        # Single corrupt geometry event. Reuse published valid outcomes elsewhere.
        cache = {(day.results.identity(r), r["weather"]): r for r in self.exits}

        def fake(row, s, last, mode):
            if row is inputs[0][0] and mode == "local":
                raise grid_policy.RangeConflict("fixture")
            return cache[day.results.identity(row), mode], []

        self.assertEqual(inputs[0][0]["grid"], "square")
        with mock.patch.object(day.results, "close", side_effect=fake):
            tables, decision = day.measure(inputs, ancestor="square")
        self.assertEqual(decision["primary"], "alternating")
        for k in ("exits", "pairs", "totals", "shifts"):
            self.assertEqual({r["grid"] for r in tables[k]}, {"alternating"})
        self.assertEqual(len(tables["pairs"]), 48 * 19 * 3)
        payload = page.report(
            {"primary": "alternating", "distance": decision},
            day.previous.rows("totals"),
            tables["totals"],
        )
        self.assertEqual(payload["rulers"], ["alternating"])
        self.assertIsNone(payload["sample"])
        self.assertTrue(all(k.startswith("alternating|") for k in payload["totals"]))
        bad = next(e for e in inputs if e[0]["grid"] == "alternating")

        def broken(row, *args):
            if row is bad[0]:
                raise grid_policy.RangeConflict("fixture")
            return fake(row, *args)

        with mock.patch.object(day.results, "close", side_effect=broken):
            with self.assertRaises(grid_policy.RangeConflict):
                day.measure(inputs, ancestor="square")
