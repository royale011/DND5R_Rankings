import os
import subprocess
import tempfile
import unittest
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

from strength.adventure import lily_meeting as study
from strength.adventure.captive_report import data


class Meeting(unittest.TestCase):
    def test_inputs(self):
        study.run()
        self.assertEqual(len(study.seats()), 30)
        rows = data(study.PUBLIC / "results.csv.gz")
        for row in rows:
            self.assertEqual(row["rankEligible"], "False")
            self.assertEqual(
                F(row["gap"]),
                F(int(row["units"]) - int(row["ref"]), 48 * int(row["n"])),
            )
            self.assertEqual(
                sum(int(row[t]) for t in ("cleared", "open", "waiting")), int(row["n"])
            )
            if row["method"] != "privateTools":
                self.assertEqual(int(row["limited"]), 0)
            if row["method"] in ("initial", "quiet"):
                self.assertEqual(int(row["retry"]), 0)

    def test_repeat(self):
        table = {
            (
                q["identity"],
                q["variant"],
                q["method"],
                q["policy"],
                q["fourth"],
                int(q["wave"]),
            ): F(q["gap"])
            for q in data(study.PUBLIC / "results.csv.gz")
        }
        names = sorted({(k, v) for k, v, *rest in table if k != "Ref"})

        def opposite(i, j, a, b):
            diffs = [
                table[*i, tag, a, b, x] - table[*j, tag, a, b, x]
                for tag in ("adviseTools", "discloseTools")
                for x in (0, 1, 2)
            ]
            return max(diffs[:3]) < 0 < min(diffs[3:]) or max(diffs[3:]) < 0 < min(
                diffs[:3]
            )

        pairs = [(i, j) for i, j in combinations(names, 2) if i[0] != j[0]]
        self.assertEqual(len(pairs), 405)
        robust = [
            (i, j)
            for i, j in pairs
            if all(
                opposite(i, j, a, b)
                for a, b in product(("equal", "lost"), ("True", "False"))
            )
        ]
        self.assertEqual(len(robust), 8)
        self.assertIn((("Ranger", ""), ("Warlock", "")), robust)
        for i in names:
            for a, b in product(("equal", "lost"), range(3)):
                self.assertEqual(
                    table[*i, "discloseTools", a, "True", b],
                    table[*i, "privateTools", a, "True", b],
                )

    def test_price_and_entry(self):
        script = """
import assert from 'node:assert/strict'
import {pathToFileURL} from 'node:url'
const {visit,CONDITIONAL}=await import(pathToFileURL(process.argv[2]))
const people=[0,1,2,3].map(i=>({proof:String(i),levels:{Ref:5},stat:[1,2,2,2,2,2],skill:Array(13).fill(-6),ac:16,hp:32,
   trained:[],dice:Array(5).fill(8),slots:[0,0,0],pact:[0,0],access:{},life:false,celestial:false,freeWord:false,mercy:false,silver:false}))
const enter=patch=>visit(people,1,{...CONDITIONAL,revisit:'quiet',independent:true,...patch},true)
assert.equal(enter({coin:21}).reason,'fare')
assert.equal(enter({coin:37}).reason,'no-room')
assert.equal(enter({coin:38}).cost,38)
assert.equal(enter({coin:38}).reason,'no-tool')
assert.equal(enter({independent:false}).entered,0)
assert.equal(enter({gear:false}).reason,'missing-gear')
assert.equal(enter({trust:false}).entered,0)
"""
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "/tmp")) as d:
            file = study.visit.build(Path(d) / "module")
            subprocess.run(
                [
                    "node",
                    "--v8-pool-size=1",
                    "--input-type=module",
                    "-e",
                    script,
                    "visit-spec",
                    str(file),
                ],
                check=True,
            )
