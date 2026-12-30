"""Small refusal cases, plus an offline reconstruction of the signed rows."""

import subprocess
import sys
import unittest
from pathlib import Path

import briefing
import dependencies as dep
import exercise
import meeting
import openings
import policy_costs as pilot
import publish
import schedule as sched

from strength.adventure.margin_review import classify
from strength.storage import ROOT


class Policies(unittest.TestCase):
    def test_passive_teammate(self):
        wizard = (0, 1)
        safe = briefing.decision(5, wizard, (0, 0, 1), True)
        self.assertEqual(safe, ("spend",))
        self.assertEqual(briefing.decision(5, wizard, (0, 0, 1), False), ("last",))
        self.assertEqual(briefing.decision(5, wizard, (0, 0, 0), True), ("last",))
        self.assertEqual(
            briefing.decision(5, (0, 0), (0, 0, 1), True), ("no-offensive-choice",)
        )
        self.assertEqual(
            briefing.decision(11, (1, 0), (1, 0, 0), True), ("offer", 1, 2)
        )
        self.assertEqual(briefing.decision(11, (1, 0), (1, 0, 0), False), ("stay",))
        self.assertEqual(briefing.decision(11, (0, 0), (1, 0, 0), True), ("stay",))
        self.assertEqual(
            briefing.decision(11, (0, 0), (1, 1, 0), True), ("offer", 0, 1)
        )

    def test_no_slots_no_pledge(self):
        p = {
            "cls": "Cleric",
            "known": ["Aid", "Healing Word"],
            "hp": 18,
            "slots": [1, 1],
        }
        self.assertEqual(briefing.available(5, p), (1, 0))
        for q in ({"slots": [0, 1]}, {"slots": [1, 0]}, {"hp": 0}, {"known": ["Aid"]}):
            self.assertEqual(briefing.available(5, p | q), (0, 0))
        self.assertEqual(briefing.available(11, p | {"slots": [1, 0]}), (1, 0))

    def test_literal_weights(self):
        k = dep.S
        crew = {str(i): [[k, (0, 0)]] for i in range(13)}
        crew["0"] = [[k, (0, 1)]]
        crew["1"] = [[k // 5, (1, 0)], [k // 5, (1, 0)], [3 * k // 5, (0, 0)]]
        direct = briefing.summarize(5, crew, "0")
        grouped = briefing.compact(5, crew, "0")
        self.assertEqual(direct, grouped)
        self.assertEqual(briefing.analyze(5, grouped)["different"], "6/65")
        grouped[0][2][0][-1] += 1
        with self.assertRaises(ValueError):
            briefing.analyze(5, grouped)

    def test_missing_grant_or_known_different_role(self):
        a = {
            "cls": "Cleric",
            "known": ["Aid", "Healing Word"],
            "hp": 38,
            "slots": [4, 3],
        }

        def effect(row, grants=None):
            return dep.relevant(
                {k: [] for k in dep.SPELL_FIELDS} | row, grants or {}, "2A"
            )

        self.assertNotEqual(effect(a), effect(a | {"known": ["Healing Word"]}))
        self.assertNotEqual(effect(a), effect(a | {"known": a["known"] + ["Fireball"]}))
        self.assertNotEqual(effect(a), effect(a | {"slots": [4, 2]}))
        self.assertNotEqual(effect(a), effect(a, {'["list","prepared","Aid"]': True}))
        self.assertNotEqual(
            dep.program("2A", True, "brief", False),
            dep.program("2A", True, "brief", True),
        )

    def test_unknown_area_must_not_license_any_hits(self):
        prior = sched.CARDS["3A"]
        bound = sched.contract("3A", sched.PROGRAM, prior)
        self.assertTrue(bound.compatible())
        for obj in [
            sched.contract("3A", "other", prior),
            sched.contract("3A", sched.PROGRAM, "new"),
            sched.contract("3A", sched.PROGRAM, prior, effects=sched.TAGS | {"other"}),
        ]:
            self.assertFalse(pilot.choose(obj, [(1, 0.001)] * 4, 16).use_table)
        self.assertFalse(pilot.choose(bound, [(1, 0.1)] * 3 + [(1, 2)], 16).use_table)

    def test_restore_attribution_without_crossing_roles(self):
        new = [[["cleric", "Cleric", ["Aid"]], ["cleric", "new"]]]
        old = [["cleric", "Cleric", [], [2, 2], 18]]
        labels = [["cleric", ["old"]]]
        x, y = openings.expand(new, old, labels)
        self.assertEqual(x, [["cleric", "Cleric", ["Aid"], [2, 2], 18]])
        self.assertEqual(y, [["cleric", ["new"]]])
        self.assertEqual(old[0][2], [])
        with self.assertRaises(ValueError):
            openings.expand(new, old, [["cleric", ["a", "b"]]])
        old[0][1] = "Ref"
        with self.assertRaises(ValueError):
            openings.expand(new, old, labels)

    def test_shift_is_not_net(self):
        self.assertEqual(classify((2, 3), (4, 5)), "opposite-up")
        self.assertEqual(classify((2, 3), (3, 5)), "open")
        self.assertEqual(classify((2, 3), (0, 1)), "aligned")

    def test_approval_is_local_to_the_observed_decision(self):
        row = {"plan": "posts", "q": {"map": "posts", "seed": 19, "variant": "split"}}
        other = {"plan": "rotate", "q": row["q"] | {"map": "rotate"}}
        ledger = [
            "cover-two-roads",
            3630,
            {"knows": True, "who": ["warlock", "rogue"], "pool": 12},
            dict.fromkeys(["parent", "fixed", "orders", "team"], "posts"),
        ]
        self.assertTrue(meeting.after_order(row, other, ledger, 12, "team"))
        self.assertIsNone(meeting.after_order(row, other, None, 12, "team"))
        self.assertIsNone(meeting.after_order(row, other, ledger, 0, "team"))
        self.assertIsNone(meeting.after_order(row, other, ledger, 12, "fixed"))
        for new in ({"seed": 20}, {"variant": "default"}, {"clue": False}):
            alt = other | {"q": other["q"] | new}
            self.assertIsNone(meeting.after_order(row, alt, ledger, 12, "team"))
        ledger[2]["knows"] = False
        self.assertIsNone(meeting.after_order(row, other, ledger, 12, "team"))

    def test_reset_new_session_keep_fork(self):
        source = (ROOT / "tools/adventure_branches/choice.mjs").read_text() + (
            ROOT / "tools/adventure_options/aid.inc"
        ).read_text()
        program = (
            exercise.per_session(source)
            + """
const v={id:'warlock',at:22,own:{able:true,bonus:true},allies:[{id:'cleric',visible:true,down:true,distance:40}],foes:[]};
begin('team',1,12);
alternative(v,{kind:'attack'},'before');
assert.equal(witness().length,1);
const replaySaved=forward();
alternative(v,{kind:'attack'},'after');
assert.equal(witness().length,2);
replaySaved();
assert.equal(witness().length,1);
begin('team',2,12);
assert.deepEqual(witness(),[]);
alternative(v,{kind:'attack'},'before');
assert.equal(witness().length,1);
"""
        )
        subprocess.run(
            ["node", "--input-type=module"],
            input=program.encode(),
            env={**__import__("os").environ, "CARE_SCOPE": "reach"},
            check=True,
            timeout=30,
        )


class Records(unittest.TestCase):
    def test_archive(self):
        publish.verify(folder)

    def test_bad_evidence(self):
        data = publish.back.unpack(folder / "2A.json.xz")
        manifest = publish.back.unpack(folder / "opening.json.xz")
        key = data["all"][0]
        key[4] = "0" * 64
        with self.assertRaises(ValueError):
            publish.validate_day("2A", data["all"], manifest, data["meta"])


folder = publish.DEST
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].startswith("/"):
        folder = Path(sys.argv.pop(1))
    unittest.main()
