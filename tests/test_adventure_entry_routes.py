"""Check the revised boundary without treating a conditional climb as a finished day."""

from collections import Counter
from fractions import Fraction as F
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from strength.adventure import door_feedback as feedback, entry_trials, entry_recheck, exit_checks as exits
from strength.adventure import mountain_entry as entry
from strength.adventure.field_challenges import Check
from strength.adventure.live_pilot import ROOT, HERE, sha
from strength.adventure.validation import digest
from strength.adventure.mission_outcomes import PARTY

BASE = ROOT / "docs/work-notes/adventure-policy-evidence/entrance-20261213"


class GuardLevel(unittest.TestCase):
    def test_tunnel_is_not_the_destination(self):
        events = [entry.Crossing(who, "C", "21", 1, "walk") for who in PARTY]
        self.assertIsNone(entry.entrance(PARTY, events)["entrance"])
        self.assertFalse(entry.entrance(PARTY, events, closed=True)["entrance"])
        events.extend(entry.Crossing(who, "15", "10", 20, "climb") for who in PARTY)
        self.assertIsNone(entry.entrance(PARTY, events[:-1])["entrance"])
        self.assertEqual(entry.entrance(PARTY, events)["earliest"], 20)
        with self.assertRaises(ValueError):
            entry.entrance(PARTY, [entry.Crossing("wizard", "21", "10", 1, "jump")])

    def test_same_original_four_may_enter_from_different_routes(self):
        arrivals = [entry.Crossing(who, "2", "3", 6, "front") for who in PARTY[:2]]
        arrivals.extend(entry.Crossing(who, "B", "7", 48, "climbed") for who in PARTY[2:])
        self.assertEqual(entry.entrance(PARTY, arrivals)["earliest"], 48)
        with self.assertRaises(ValueError):
            entry.entrance(PARTY, list(reversed(arrivals)))
        with self.assertRaises(ValueError):
            entry.entrance(PARTY, arrivals + [arrivals[-1]])
        with self.assertRaises(ValueError):
            entry.entrance(PARTY, [entry.Crossing("guest", "B", "7", 1, "arrival")])

    def test_no_credit_for_threshold_stale_move_or_unverified_passenger(self):
        move = dict(index=1, to="fort", at=17, ids=["cleric"], vital={"cleric": {"dead": False}}, step="a")
        passed = dict(index=2, action="passed-door", id="cleric", step="a", at=17)
        row = dict(
            placements=[("e4", 17, "a", "cleric", 92.5, 5, 5, 30, [])],
            moves=[move],
            history=[passed],
            inside=[("cleric", "e4", 17, 92.5, "cleric", "a")],
        )
        self.assertEqual(entry.front(row)["events"], {"cleric": "e4"})
        with self.assertRaises(ValueError):
            entry.front(dict(row, placements=[]))
        for fake in [
            ("cleric", "e4", 17, 90, "cleric", "a"),
            ("cleric", "e3", 17, 92.5, "cleric", "a"),
            ("cleric", "e4", 17, 92.5, "rogue", "a"),
        ]:
            with self.assertRaises(ValueError):
                entry.front(dict(row, inside=[fake]))
        row["moves"].append(dict(move, index=2, to="ramp"))
        with self.assertRaises(ValueError):
            entry.front(row)

    def test_one_check_at_a_time(self):
        self.assertEqual(entry.descent(Check(-1), anchored=False), (F(1, 4), F(1, 5), F(11, 20)))
        self.assertEqual(entry.descent(Check(-1), anchored=True), (F(3, 4), F(1, 5), F(1, 20)))
        for b in range(-3, 15):
            for rope in (True, False):
                success, _, save = entry.descent(Check(b), anchored=rope)
                # At -1 the DC 10 save fails exactly half the time.
                self.assertEqual(entry.direct_check(b, -1, anchored=rope), (success, save / 2))

    def test_check_published_runs(self):
        proof = json.loads((BASE / "exit.json").read_bytes())
        self.assertEqual(proof["plan"]["rooms"], entry.verify_rooms())
        self.assertEqual(proof["plan"]["criterion"], entry.REVISION)
        records = list(map(json.loads, (BASE / "exit.jsonl").read_bytes().splitlines()))
        self.assertEqual(len(records), 960)
        self.assertEqual(proof["observations"], digest(records))
        self.assertEqual(exits.summary(records), proof["counts"])
        for who, path in exits.SOURCES.items():
            self.assertEqual(sha(path.read_bytes()), proof["plan"]["inputs"][who])
        follow = json.loads((BASE / "feedback.json").read_bytes())
        rows = list(map(json.loads, (BASE / "feedback.jsonl").read_bytes().splitlines()))
        self.assertEqual(follow["prior"], digest(records))
        self.assertEqual(follow["observations"], digest(rows))
        self.assertEqual(feedback.verify(records, rows), follow["counts"])
        for filename, pin in {**proof["plan"]["programs"], **follow["program"]}.items():
            if filename == "verify.mjs":
                script = (
                    exits.mission_plan.PROGRAMS["1E"]
                    .read_text()
                    .replace("  return {world,first,end,history,moves};", exits.AUDIT)
                )
                self.assertEqual(sha(script.encode()), pin)
            else:
                self.assertEqual(sha((HERE / filename).read_bytes()), pin)
        self.assertEqual(proof["plan"]["scorer"], sha(Path(entry.__file__).read_bytes()))
        chimney = json.loads((BASE / "chimney.json").read_bytes())
        self.assertEqual(chimney["rooms"], entry.verify_rooms())
        self.assertEqual(chimney["script"], sha(Path(entry_trials.__file__).read_bytes()))
        self.assertEqual(F(chimney["expedition"]["oneKnotThenFirstDescent"]), F(81, 320))
        for name, pin in chimney["generation"].items():
            self.assertEqual(sha((HERE / name).read_bytes()), pin)
        raw = (BASE / "chimney.csv").read_bytes()
        self.assertEqual(chimney["paired"], sha(raw))
        data = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        self.assertEqual(len(set(r["key"] for r in data)), 574)
        self.assertEqual(Counter(r["team"] for r in data), {"mixed": 575, "bard": 575})
        self.assertTrue(all(F(r["allRopeParty"]) >= F(r["allBareParty"]) for r in data))

    def test_transfer_and_new_seeds(self):
        previous = json.loads((BASE / "feedback.json").read_bytes())
        extra = json.loads((BASE / "additional.json").read_bytes())
        rows = list(map(json.loads, (BASE / "additional.jsonl").read_bytes().splitlines()))
        self.assertEqual(extra["program"], sha(Path(entry_recheck.__file__).read_bytes()))
        self.assertEqual(extra["inputs"], digest(list(entry_recheck.conditions())))
        self.assertEqual(extra["controllers"], previous["editions"])
        self.assertEqual(extra["observations"], digest(rows))
        self.assertEqual(entry_recheck.summarize(rows), extra["groups"])
        self.assertEqual(len([r for r in rows if r["mode"] == "repeat"]), 128)
        with self.assertRaises(ValueError):
            entry_recheck.summarize(rows[1:])

    def test_cold_gate_before_and_after(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            old = exits.mountain_return_edition.build(out)
            self.assertEqual(
                json.loads(json.dumps(entry_trials.expedition(old.parent))),
                json.loads((BASE / "chimney.json").read_bytes())["expedition"],
            )
            controllers = exits.prepare(out, old.parent)
            # Same legal party. Clearing the exit lets a former passenger walk out.
            cases = [
                i
                for i in exits.inputs()
                if i[1:3] == ("choices", "ordinary") and i[3]["seed"] in (622419, 737340, 737342)
            ]
            old_rows = exits.one_batch(out, controllers, 0, cases)
            self.assertIsNone(old_rows[0]["start"]["withdrawal"])
            self.assertTrue(old_rows[0]["end"]["withdrawal"])
            self.assertEqual(old_rows[0]["later"], 72)
            self.assertEqual(old_rows[1]["attempts"], 77)
            self.assertTrue(old_rows[2]["interior"]["entrance"])
            assembly = {
                (k, mode): feedback.install(out, out / addr, mode)
                for k, addr in controllers.items()
                if k == "clear"
                for mode in feedback.POLICIES
            }
            result = feedback.rerun(assembly, feedback.extend_referee(out, out / "verify.mjs"), cases)
            moment = next(r for r in result if r["mode"] == "repeat" and r["seed"] == 737342)
            self.assertTrue(moment["parts"]["withdrawal"])
            alternative = next(r for r in result if r["mode"] == "once")
            self.assertEqual(len(alternative["attempts"]), 4)
            self.assertIsNone(alternative["parts"]["entrance"])
            self.assertIsNone(alternative["parts"]["withdrawal"])
            waited = next(r for r in result if r["mode"] == "wait")
            self.assertEqual(waited["aliveOutside"], 4)
            self.assertIsNone(waited["parts"]["withdrawal"])
            self.assertTrue(any(row[3] == 87.5 for row in waited["feedback"]))
            self.assertEqual(
                sha((out / "regroup.mjs").read_bytes()),
                json.loads((BASE / "feedback.json").read_bytes())["referee"],
            )
