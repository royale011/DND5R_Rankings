"""Keep incorrect modifiers, missing evidence and a new capability out of the fast path."""

import subprocess
import sys
import unittest
from pathlib import Path

import assess
import bench
import challenge
import change
import continuation as con
import evidence
import hotspots
import reconcile

from strength.adventure import grid_policy
from strength.adventure.validation import encode


class Fixed(unittest.TestCase):
    def test_cantrip_and_source(self):
        path = "adventure/steading_turns.mjs"
        priest = {
            "classCantrips": ["Sacred Flame"],
            "newInitialChoices": {"choices": {"blessedStrikes": "Potent Spellcasting"}},
        }
        boon = {"name": "Agonizing Blast", "cantrip": "Eldritch Blast|XPHB"}
        warlock = {
            "invocationRules": {"Agonizing Blast": {}},
            "invocations": {"known": [boon]},
        }
        selections = {
            f"{role}:11:0:0:{i}:0": {"profile": {"stat": [0] * slot + [n]}}
            for role, slot in (("Cleric", 4), ("Warlock", 5))
            for i, n in enumerate([5, 5, 4, 5, 5, 4])
        }

        def rewrite():
            files = {
                path: b"const bonus=(name,r)=>name==='Eldritch Blast'?5:name==='Sacred Flame'?5:0;",
                "packet.json": encode({"selections": selections}),
                "adventure/steading-binding.json": encode(
                    {"picks": ["x", "a", "b"], "qualified": {"a": priest, "b": warlock}}
                ),
            }
            bench.correction(files)
            return files[path]

        subprocess.run(
            ["node", "--input-type=module"],
            input=rewrite()
            + b"""
        import assert from "node:assert/strict";
        const p={actor:{p:{stat:[0,0,0,0,4,5]}}};
        assert.deepEqual(['Sacred Flame','Eldritch Blast','other'].map(n=>bonus(n,p)),[4,5,0]);
        p.actor.p.stat=[0,0,0,0,5,4];
        assert.deepEqual(['Sacred Flame','Eldritch Blast'].map(n=>bonus(n,p)),[5,4]);
        """,
            timeout=15,
            check=True,
        )
        boon["cantrip"] = "other"
        self.assertRaises(ValueError, rewrite)
        boon["cantrip"] = "Eldritch Blast|XPHB"
        selections["Cleric:11:0:0:2:0"]["profile"]["stat"][4] = 5
        self.assertRaises(ValueError, rewrite)

    def test_sizes(self):
        self.assertEqual(len(change.extra()) * 2, 3776)
        self.assertEqual(len(challenge.area_cases()), 192)
        self.assertEqual(len(con.minimal()), 16)
        self.assertEqual(len(bench.tasks("2A")), 384)
        self.assertEqual(len(bench.tasks("3A")), 96)
        fixed = {h for ix, h in challenge.area_cases()}
        self.assertEqual(fixed, {(0, 1, 0, 0), (0, 3, 0, 0)})

    def test_unconfirmed_gaps(self):
        rows = ["p", "p", "q", "p", "p", "q"]
        con.eligibility(rows, "3A")
        rows[3] = "early"
        self.assertRaises(ValueError, con.eligibility, rows, "3A")
        self.assertRaises(ValueError, con.eligibility, rows, "2A")
        for token, role in [("other", "Cleric"), (con.BUNDLE, "other")]:
            self.assertRaises(
                ValueError, con.authorize, token, role, {"Cleric": con.BUNDLE}
            )
        self.assertRaises(ValueError, con.confirm, Path.cwd(), ({}, {}))

    def test_rulers(self):
        a = (96, (0, 0, 0, 0), [10, 4, 1, "m"])
        b = (144, a[1], [12, 4, 1, "s"])
        self.assertEqual(evidence.board([a, b])["primary"], "square")
        self.assertRaises(ValueError, evidence.board, [a, b, b])
        self.assertRaises(ValueError, evidence.board, [a, (*b[:2], ["bad"])])
        self.assertRaises(
            grid_policy.RangeConflict, evidence.board, [(*a[:2], ["bad"]), b]
        )

    def test_exclusive_measurements(self):
        self.assertEqual(
            hotspots.bucket(
                [("native_payments", "enumerate"), ("session", "advanceTo")]
            ),
            "pay",
        )
        self.assertEqual(
            hotspots.bucket([("last_tree", "same"), ("session", "#snapshot")]),
            "snapshot",
        )
        self.assertRaises(ValueError, hotspots.table, {"bad": []})

    def test_branch_digest(self):
        part = (Path(__file__).parent / "digest.inc").read_bytes()
        subprocess.run(
            ["node", "--input-type=module"],
            input=b"""
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const editionTag='abcdef', events=1;
let prefixHash=null;
function calc(records,fork) {
let stamp=createHash('sha256');
"""
            + part
            + b"""
return [stamp.digest('hex'),boundaryCount,encounterEvents,first];
}
const a=Object.freeze({type:'native-step',before:null,after:{},at:15});
const b=Object.freeze({nativeStep:'x',at:30});
const c=Object.freeze({...a,at:16});
const exact=calc([a,b],false);
calc([a,c],true);
const out=calc([a,b],true);
assert.equal(out[3],1);
assert.deepEqual(out.slice(0,3),exact.slice(0,3));
assert.equal(calc([c,b],true)[3],0);
prefixHash=null;
calc([{...a},c],true);
assert.equal(prefixHash,null);
""",
            check=True,
            timeout=15,
        )


class Archive(unittest.TestCase):
    def test_independent_receipts(self):
        evidence.verify(folder)
        items = reconcile.unpack(folder / "fixed.xz")
        self.assertEqual(
            [len(items["results"][k]) for k in ("2A", "3A", "area")], [384, 192, 192]
        )
        corrected = reconcile.unpack(folder / "corrected.xz")
        results, _, _ = assess.validate(corrected)
        self.assertEqual(
            (results[3]["n"], results[3]["changed"], results[4]["changed"]),
            (3840, 192, 8),
        )
        self.assertRaises(ValueError, assess.validate, corrected[:-1])
        items["results"]["2A"][0][8] = "0" * 64
        self.assertRaises(ValueError, evidence.validate, items, corrected)


folder = evidence.DEST
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1].startswith("/"):
        folder = Path(sys.argv.pop(1))
    unittest.main()
