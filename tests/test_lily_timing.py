import os
import subprocess
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import lily_timing as timing
from strength.adventure.captive_report import data


class TowerTiming(unittest.TestCase):
    def test_replay_handoff(self):
        js = """
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const get=x=>import(pathToFileURL(process.argv[2]+'/'+x+'.mjs'))
const {advance, apply, entry, availableGuide}=await get("lily_first")
const {initial}=await get("lily_recovery")
const {encounter, BASE}=await get("lily_panel")
const party=Array.from({length:4},(_,i)=>({
  levels:i?{Cleric:5}:{Fighter:5},access:i===2?{Guidance:3}:{},
  freeWord:false,life:false,mercy:false,celestial:false,proof:'fixture-'+i,hp:60,stat:[3,1,4,1,2,1],skill:[i?2:7],
  dice:Array(5).fill(10),pact:[0,0],slots:[0,0,0],trained:i===1?['Athletics']:[]
}))
const route={floor:true,ward:true,upstairs:false,questions:false,known:true,seen:true,light:true,reachable:true}
assert.deepEqual(entry(route),{trigger:false,canStudy:true})
for (const k of ['floor','known','seen','light','reachable'])assert.ok(!entry({...route,[k]:false}).canStudy)
for (const k of ['questions','upstairs'])assert.deepEqual(entry({...route,[k]:true}),{trigger:true,canStudy:false})
const close=party.map((card,i)=>({card,hp:60,cursed:false,id:String(i)}))
assert.equal(availableGuide(close,close[0]),close[2])
close[1].hp=0
close[2].card={...party[2],trained:['Athletics']}
assert.equal(availableGuide(close,close[0]),undefined)
close[1].hp=1
close[2].cursed=true
assert.equal(availableGuide(close,close[0]),undefined)
const intro={entered:1,at:120,heard:1,state:party.map(initial)}
const opts={route,move:6,actions:1,checkMind:true,audible:true}
assert.throws(()=>advance(party,{...intro,heard:0},1,opts))
assert.throws(()=>advance(party,intro,1,{...opts,route:{...route,questions:true}}))
let restored=0, hurt=0, bonus=0, reused=0
for(let s=0;s<160;s++){
  const early=advance(party,intro,s,opts)
  const no=advance(party,intro,s,{...opts,audible:false,checkMind:false})
  assert.equal(early.clock,138)
  assert.equal(early.tries.length,1)
  assert.equal(early.tries[0].cast,1)
  assert.equal(early.tries[0].aid,true)
  assert.equal(early.tries[0].who,'0')
  assert.equal(early.tries[0].loss,early.costs)
  assert.ok(!no.released||early.released)
  const more=advance(party,intro,s,{...opts,actions:3})
  if(more.tries.length>1 && more.tries[1].guided && !more.tries[1].cast)reused++
  assert.equal(more.clock,150)
  const day={party:party.map(c=>({hp:c.hp,wind:initial(c).stock.wind}))}
  apply(day,early)
  assert.deepEqual(day.party.map(a=>a.hp),early.snapshot.map(a=>a.hp))
  assert.deepEqual(day.party.map(a=>a.wind),early.snapshot.map(a=>a.stock.wind))
  assert.equal(day.party[0].wind,3-Number(early.tries[0].mind&&early.released))
  if (early.released && early.tries[0].mind) bonus++
  const observed=[]
  const draw=(tag,id,rep,idx,n)=>{observed.push([tag,id,rep]);return n}
  const y=encounter(party,early.snapshot,{...BASE,opener:early,identified:[true,true,true,false]},s,'available',true,draw)
  const pulls=y.trace.filter(x=>x[1]==='destroy').map(t=>t[3])
  assert.equal(y.day.rescued,3)
  if(early.released){
     restored++
     assert.deepEqual(pulls,[1,2])
  }else{
     hurt++
     assert.ok(early.costs>=4&&early.costs<=24)
     assert.deepEqual(pulls,[0,1,2])
     assert.ok(observed.some(([tag,id,n])=>id==='0' && tag==='portrait-0' && n===1))
  }
}
assert.ok(restored&&hurt&&bonus&&reused)
"""
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR", "/tmp")) as path:
            hook = timing.sim.hook(Path(path) / "trial")
            subprocess.run(
                [
                    "node",
                    "--v8-pool-size=1",
                    "--input-type=module",
                    "-e",
                    js,
                    "fixture",
                    str(hook.parent),
                ],
                check=True,
            )

    def test_only_fourth_is_in_question(self):
        row = {"n": 1, "safeFour": 1, "lost": 48, "equal": 48}
        base = dict.fromkeys(row, 0)
        base.update(n=1, equal=36, lost=44)
        self.assertEqual(timing.fourth(row, base, "equal"), (F(3, 48), F(12, 48)))
        self.assertEqual(timing.fourth(base, row, "lost"), (-F(4, 48), -F(1, 48)))

    def test_subtotals(self):
        timing.verify()
        records = data(timing.PUBLIC / "receipts.csv.gz")
        earlier = timing.previous.original()
        index = {}
        for line in records:
            key = (line["identity"], line["variant"], int(line["wave"]), line["arm"])
            self.assertNotIn(key, index)
            self.assertEqual(line["rankEligible"], "False")
            raw = index[key] = {x: int(line[x]) for x in timing.FIELDS}
            if key[2]:
                timing.check(key[3], raw, earlier[*key[:3], "ask"])
            for p in ("lost", "equal"):
                expected = F(raw[p] - int(line[p + "Ref"]), 48 * raw["n"])
                self.assertEqual(expected, F(line[p + "Diff"]))
                self.assertTrue(
                    F(line[p + "ShrineLow"]) <= expected <= F(line[p + "ShrineHigh"])
                )
        for (who, v, wave, k), r in index.items():
            if wave:
                continue
            self.assertEqual(
                r,
                {x: sum(index[who, v, i, k][x] for i in (1, 2)) for x in timing.FIELDS},
            )
            if k == "inspect":
                self.assertEqual(r, index[who, v, 0, "after"])
        self.assertEqual(len(index), 5490)
        for line in data(timing.PUBLIC / "shifts.csv.gz"):
            self.assertEqual(
                F(line["change"]) - F(line["referenceChange"]), F(line["netChange"])
            )
            self.assertEqual(line["rankEligible"], "False")
