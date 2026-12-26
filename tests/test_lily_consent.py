import json
import os
import subprocess
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_consent as current
from strength.adventure.captive_report import data


class Credibility(unittest.TestCase):
    def test_coverage(self):
        current.verify()
        panel = data(current.PUBLIC / "visits.csv.gz")
        self.assertEqual(len(panel), 5310)
        for row in panel:
            self.assertEqual(row["rankEligible"], "False")
            self.assertEqual(
                int(row["cleared"]) + int(row["open"]) + int(row["pending"]),
                int(row["n"]),
            )
            self.assertEqual(int(row["limitedFour"]), 0)
            for policy in current.POLICIES:
                self.assertEqual(
                    float(row[policy + "Net"]),
                    float(
                        F(
                            int(row[policy]) - int(row[policy + "Ref"]),
                            int(row["n"]) * 48,
                        )
                    ),
                )
                safe = list(map(int, row["safeCounts"].split()))
                open_ = list(map(int, row["openCounts"].split()))
                expected = sum(
                    m * (s * 4 + t)
                    for m, s, t in zip(
                        (0, 9, 10, 11, 12) if policy == "lost" else (0, 3, 6, 9, 12),
                        safe,
                        open_,
                        strict=True,
                    )
                )
                self.assertEqual(expected, int(row[policy]))
        x = {r["arm"]: r for r in panel if r["identity"] == "Ref" and r["wave"] == "0"}
        for arm, admitted, limited in (
            ("heard", 5469, 0),
            ("ask", 5598, 496),
            ("backed", 5715, 962),
        ):
            self.assertEqual(int(x[arm]["ilmar"]), 7630)
            self.assertEqual(int(x[arm]["entered"]), admitted)
            self.assertEqual(int(x[arm]["limited"]), limited)
        self.assertEqual(int(x["ask"]["appeal"]), 962)
        self.assertEqual(int(x["ask"]["limitedEntered"]), 327)
        self.assertEqual(int(x["noSource"]["ilmar"]), int(x["noSource"]["first"]))

    def test_gate_preserves_uncertainty(self):
        sub = next(
            x
            for x in data(current.PUBLIC / "visits.csv.gz")
            if x["identity"] == "Bard/College of Eloquence/TCE"
            and x["arm"] == "ask"
            and x["wave"] == "0"
        )
        self.assertEqual((int(sub["first"]), int(sub["appeal"])), (9152, 0))
        self.assertLess(int(sub["entered"]), 9152)
        q = next(
            z
            for z in data(current.PUBLIC / "visits.csv.gz")
            if z["identity"] == "Ref" and z["arm"] == "ask" and z["wave"] == "0"
        )
        info = {k: int(q[k]) for k in ("n", *current.STEPS)}
        info.update(
            safe=list(map(int, q["safeCounts"].split())),
            open=list(map(int, q["openCounts"].split())),
        )
        info["reasons"] = {
            "trusted": 7630,
            "appeal": 496,
            "uncertain": 466,
            "no-offer": 560,
        }
        current.check(info, "ask", 9152)
        for patch in (
            {"ilmar": 8126},
            {"appeal": 1924},
            {"limitedFour": 1},
            {"contact": 9152},
            {"soloEntered": 9152},
        ):
            self.assertRaises(ValueError, current.check, info | patch, "ask", 9152)

    def test_live_entrance(self):
        # Too little evidence and an unavailable diversion lead to different records.
        cmd = """
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const {setup}=await import(pathToFileURL(process.argv[2]))
const {visit,CONDITIONAL}=await import(pathToFileURL(process.argv[3]))
const crew=[0,1,2,3].map(j=>({proof:'actor/'+j,levels:{Ref:5},hp:32,ac:16,skill:Array(13).fill(2),stat:[1,2,2,2,2,2],trained:[],
  slots:[0,0,0],pact:[0,0],access:{},dice:Array(5).fill(8),life:false,celestial:false,freeWord:false,mercy:false,silver:false}))
const keys=new Set()
for(let seed=50;seed<150;seed++){
  const one=opts=>visit(crew,seed,{...setup(CONDITIONAL,'backed'),...opts},true)
  const seen=one({})
  assert.equal(seen.cost,38)
  const hidden=one({split:false})
  assert.equal(seen.offered,hidden.offered)
  assert.equal(seen.ilmar,hidden.ilmar)
  assert.equal(hidden.entered,0)
  const at=seen.trace.findIndex(q=>q[1]==='observe-tower')
  if(at>=0)assert.deepEqual(seen.trace.slice(0,at+1),hidden.trace)
  const obstacle=one({communicate:false,initialCommunication:false})
  assert.equal(obstacle.offered,0)
  assert.equal(obstacle.ilmar,0)
  if(seen.limited){
    keys.add('unverified')
    assert.equal(seen.recognized,0)
    assert.equal(seen.ilmar,0)
    assert.ok(seen.trace.find(x=>x[1]==='witness-in-person'))
    assert.equal(one({consent:false,request:false}).offered,0)
  }
  if(seen.first)keys.add('initial')
  if(seen.first===0&&seen.ilmar===1)keys.add('later')
}
console.log(JSON.stringify([...keys]))
"""
        with tempfile.TemporaryDirectory(
            dir=os.environ.get("TMPDIR", "/tmp")
        ) as folder:
            f = current.sim.bind(Path(folder) / "test")
            out = subprocess.check_output(
                [
                    "node",
                    "--v8-pool-size=1",
                    "--input-type=module",
                    "-e",
                    cmd,
                    "trial",
                    str(current.HERE / "lily_contact.mjs"),
                    str(f),
                ]
            )
        self.assertEqual(set(json.loads(out)), {"unverified", "initial", "later"})
