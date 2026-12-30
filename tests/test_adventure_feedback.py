import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import feedback_trials as t, approach_risk as progress
from strength.adventure.field_challenges import Check


class Feedback(unittest.TestCase):
    def test_keep_first_success(self):
        scout = Check(7, 1, False, True)
        expected = 1 - F(7, 20) ** 3
        self.assertEqual(progress.chance(scout, 3), (expected, expected * F(11, 13)))
        self.assertEqual(progress.chance(Check(-6), 20), (0, 0))
        party = (Check(13, 10, False, True), Check(2), Check(2), scout)
        self.assertEqual(progress.chances(party, 1), (1, F(13, 125), F(99, 2000)))
        self.assertEqual(progress.lane()["unopposedDashTurns"], [7, 2])

    def test_records(self):
        from strength.adventure.feedback_verify import verify

        self.assertEqual(verify()["days"], 1408)


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        folder = t.edition.build(Path(tmp.name))
        requests = []
        for seed, label in [
            (1835443, "kit-known"),
            (1835453, "kit-known"),
            (1835453, "kit-limit"),
            (1835453, "kit-twice"),
            (1835453, "kit-quiet"),
        ]:
            requests.append(next(j for j in t.options(seed) if j["label"] == label))
        requests.append(
            next(j for j in t.original.cases(622392) if j["label"] == "screened")
        )
        cls.rows = t.one(folder, requests)

    def test_see_failure_but_do_not_reroll_a_low_success(self):
        r = self.rows[0]
        self.assertEqual(
            [(c[-2], c[-1]) for c in r["checks"] if c[3] == "hide"],
            [("failure", 11), ("success", 15)],
        )
        self.assertTrue(r["contact"])
        self.assertIsNone(r["vane"])

    def test_each_fresh_main_expended_at_the_same_lock(self):
        _, r, one, two, unheard, prior = self.rows
        locks = [c for c in r["checks"] if c[3] == "unlock"]
        self.assertEqual([c[-1] for c in locks], [12, 15, 19, 8, 19, 25])
        self.assertEqual([c[0] - locks[0][0] for c in locks], list(range(0, 36, 6)))
        self.assertIs(r["vane"], True)
        for x, n in [(one, 1), (two, 2)]:
            self.assertEqual(x["checks"], r["checks"][:n])
            self.assertTrue(x["stopped"])
            self.assertIsNone(x["vane"])
        self.assertEqual(unheard["checks"][0][-2], "undisclosed")
        self.assertEqual(unheard["approach"], r["approach"])
        self.assertEqual([c[2] for c in prior["checks"] if c[3] == "hide"], ["cove"])
        self.assertIs(prior["vane"], True)


class Gate(unittest.TestCase):
    def test_rebuild_from_exact_threshold_retreat(self):
        from strength.adventure import door_feedback as old, retreat_risk as risk

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            origin = old.exits.mountain_return_edition.build(work)
            paths = old.exits.prepare(work, origin.parent)
            before = old.install(work, work / paths["clear"], "wait")
            current = risk.movement.revise(before, work / "fixed", before.name)
            script = old.extend_referee(work, work / "verify.mjs")
            (result,) = risk.observe(script, current, "hurry", [2467228])
            self.assertEqual(
                result["boundary"],
                [(38, "rogue", "fort", "ramp"), (38, "rogue", "ramp", "outside")],
            )
            self.assertIs(result["parts"]["withdrawal"], True)
            self.assertEqual(result["dead"], [])
            self.assertEqual(result["closedAt"], 48)

    def test_conditional_death_never_overrides_an_earlier_arrival(self):
        from strength.adventure.return_bounds import cap, MEMBERS

        row = dict(
            parts=dict(entrance=True, withdrawal=None), dead=["rogue"], upper="1"
        )
        self.assertEqual(cap(row, MEMBERS), F(1, 2))
        row["parts"]["entrance"] = None
        self.assertEqual(cap(row, {"rogue"}), F(1, 2))
        self.assertEqual(cap(row, {"wizard"}), 0)
        self.assertEqual(cap(dict(row, dead=[]), {"wizard"}), 1)
        with self.assertRaises(ValueError):
            cap(row, MEMBERS)
