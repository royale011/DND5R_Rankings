import itertools
import os
import subprocess
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_entry_rates as rates
from strength.adventure.captive_report import data


class DoorMethods(unittest.TestCase):
    def test_faces_independent(self):
        for b, d, adv in itertools.product(range(-2, 11), (10, 15, 20), (True, False)):
            n = min(20, max(0, d - b - 1))
            self.assertEqual(rates.chance(b, adv, d), 400 - n * (n if adv else 20))
        self.assertEqual(rates.chance(5, True), 319)
        self.assertEqual(rates.chance(7, True), 351)

    def test_entrance(self):
        script = """
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const h=await import(pathToFileURL(process.argv[2]))
const {setup}=await import(pathToFileURL(process.argv[3]))
const actors=Array.from({length:4},(_,i)=>({
  proof:'test-'+i,levels:i?{Fighter:5}:{Artificer:5},hp:42,ac:16,
  stat:[1,2,2,2,2,2],skill:[i===1?7:1,0,5,3,1,4,3,4,5,0,0,2,2],
  trained:i===1||i===2?['Athletics']:[],dice:Array(5).fill(8),
  slots:[0,0,0],pact:[0,0],access:{},life:false,celestial:false,freeWord:false,mercy:false,silver:false
}))
const opt={...setup(h.CONDITIONAL,'ask'),inventory:{Artificer:{modifier:5,trained:true,held:true,sleight:true}}}
const results=new Set()
for(let t=0;t<90;t++){
  const v=h.visit(actors,t,opt,true)
  const yes=h.visit(actors,t,{...opt,firstPass:true},true)
  assert.ok(v.door&&yes.entered)
  assert.equal(yes.cost,v.cost)
  assert.deepEqual(yes.selected,v.selected)
  assert.equal(yes.at-v.at,v.entered?0:24)
  assert.deepEqual(yes.trace.filter(x=>x[0]<v.at-(v.entered?24:0)),v.trace.filter(x=>x[0]<v.at-(v.entered?24:0)))
  assert.deepEqual(v.tool,['Tools','0',5,true])
  if(v.solo)assert.deepEqual(v.selected,v.tool)
  else assert.deepEqual(v.selected,['Athletics','1',7,true])
  results.add(v.selected[0])
}
assert.equal(results.size,2)
"""
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "/tmp")) as d:
            hook = rates.gate.instrument(Path(d) / "q")
            subprocess.run(
                [
                    "node",
                    "--v8-pool-size=1",
                    "--input-type=module",
                    "-e",
                    script,
                    "entry-case",
                    str(hook),
                    str(rates.HERE / "lily_contact.mjs"),
                ],
                check=True,
            )

    def test_no_rating(self):
        rates.verify()
        actual = data(rates.PUBLIC / "gates.csv.gz")
        self.assertEqual(len(actual), 5130)
        for q in actual:
            self.assertEqual(q["rankEligible"], "False")
            self.assertEqual(int(q["added"]) + int(q["changed"]), int(q["breaks"]))
            self.assertEqual(int(q["eligible"]), int(q["tools"]) + int(q["breaks"]))
            for m, k in itertools.product(("quiet", "exact"), ("Equal", "Lost")):
                key = m + k
                delta = F(int(q[key]) - int(q[key + "Ref"]), 400 * 48 * int(q["n"]))
                self.assertEqual(float(delta), float(q[key + "Delta"]))
        changes = data(rates.PUBLIC / "methods.csv.gz")
        for v in changes:
            for style in ("tool", "force"):
                for dc in (10, 15, 20):
                    self.assertEqual(
                        rates.chance(int(v[style]), v[style + "Help"] == "True", dc),
                        int(v[style + str(dc)]),
                    )
        self.assertRaises(
            ValueError,
            rates.read_orders,
            {"[5,true,5,true,true]": dict.fromkeys(rates.study.FULL, 1)},
        )
