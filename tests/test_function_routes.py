"""Regression cases for paid skill choices and the shared action and position rules."""

import gzip
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from strength.function.named_loadout import literary
from strength.function.route_revision import RANGED
from strength.function.route_trials import coords

ROOT = Path(__file__).resolve().parents[1]


class FunctionRoutes(unittest.TestCase):
    def test_ranger_skill_and_expertise_are_not_retroactive(self):
        for level, num, expert in ((1, 5, []), (3, 6, []), (5, 6, []), (6, 7, []), (7, 7, ["Perception"])):
            card = dict(
                id=RANGED,
                level=level,
                proficiency=3,
                source_path="test",
                features=[],
                modifiers=dict(str=2, dex=4, int=0, wis=2, cha=0, con=1),
                levels={"Fighter": min(level, 5), "Ranger": max(0, level - 5)},
            )
            result = literary(card)
            self.assertEqual(len(result["trained"]), num)
            self.assertIn("Investigation", result["trained"])
            self.assertEqual("Athletics" in result["trained"], level >= 6)
            self.assertEqual(result["expertise"], expert)
            old = literary(card, ranger_skill=None)
            self.assertEqual(
                result["skills"]["Athletics"] - old["skills"]["Athletics"], 3 if level >= 6 else 0
            )
            self.assertEqual(result["skills"]["Investigation"], old["skills"]["Investigation"])
        with self.assertRaises(ValueError):
            literary(card, ranger_skill="Investigation")

    def test_named_careers_use_class_levels_and_only_their_eligible_days(self):
        self.assertEqual(coords(RANGED, 5, "day", {"Fighter": 5}), [])
        self.assertEqual(coords(RANGED, 6, "day", {"Fighter": 5, "Ranger": 1}), [(5, 0), (8, 0)])
        self.assertEqual(coords("other", 9, "day", {"Warlock": 1}), [])
        self.assertEqual(coords("other", 9, "day", {"Warlock": 2}), [(9, 0)])
        self.assertNotIn((12, 1), coords(RANGED, 8, "field", {"Fighter": 5, "Ranger": 3}))
        self.assertIn((12, 1), coords("Ranger", 6, "field", {"Ranger": 6}))

    @unittest.skipUnless(shutil.which("node"), "Node.js runs the scenario engine")
    def test_spent_actions_and_remaining_healing_pool(self):
        code = """
import * as r from './strength/function/route_runtime.mjs';
import assert from 'node:assert/strict';
const d = {window:1,w:{crewPolicy:1},r:{die:()=>4}};
const actor = (cls,level) => ({
  p:{cls,level,speed:30,hp:100,gear:new Set(),save:[0,2]},
  hp:60,used:new Set(),special:{},bonus:true,can:()=>null,lay:0
});
assert.equal(r.arrive(d,actor('Ref',10),50),0);
const rogue=actor('Rogue',2);
assert.equal(r.arrive(d,rogue,50),1);
assert.equal(rogue.bonus,false);
const fighter=actor('Fighter',5);fighter.surge=1;fighter.wind=1;
assert.equal(r.arrive(d,fighter,65),1);
assert.deepEqual([fighter.surge,fighter.wind,fighter.bonus],[0,0,false]);
const pal=actor('Paladin',14);pal.lay=70;
let turns=0;
const result=r.crew(d,pal,true,27,16,{
  fresh:()=>{pal.bonus=true;turns++},endTurn:()=>{},area:()=>null,medicine:()=>false,
  healing:(v,dist)=>{if(dist>5)return 0;let x=Math.min(27,pal.lay);pal.lay-=x;return x}
});
assert.equal(turns,3);
assert.equal(result,54/81);
assert.equal(pal.lay,16);
const sweep=actor('Paladin',14);sweep.lay=70;d.w.crewPolicy=2;
let paidTurns=0;
const outcome=r.crew(d,sweep,true,27,16,{
  fresh:()=>{sweep.bonus=true},endTurn:()=>{assert.equal(sweep.bonus,false);paidTurns++},
  area:()=>null,medicine:()=>false,healing:()=>{throw Error('Dash already spent the action')}
});
assert.equal(paidTurns,3);assert.equal(sweep.lay,0);assert.equal(outcome,70/81);
const expert=actor('Expert Sidekick',14);
assert.deepEqual(r.assist({...d,r:{sum:(n,s)=>n*s}},expert,60),{edge:true,add:6});
assert.equal(expert.bonus,false);
const wizard=actor('Wizard',14);let paid=[];
wizard.can=(spell,min=0)=>['slot',min?7:3];
wizard.pay=(spell,payment)=>{paid.push(payment[1]);return true};
assert.equal(r.dispel(d,wizard,5),true);assert.deepEqual(paid,[7]);
wizard.can=()=>['slot',3];assert.equal(r.dispel(d,wizard,5),false);
assert.deepEqual(paid,[7]);
const evader=actor('Rogue',7);
assert.equal(r.dexHalf(d,evader,21,()=>true),0);
assert.equal(r.dexHalf(d,evader,21,()=>false),10);
evader.incapacitated=true;
assert.equal(r.dexHalf(d,evader,21,()=>false),21);
const named=actor('Rogue',20);named.p.named={class_levels:{Rogue:6,Fighter:1}};
assert.equal(r.dexHalf(d,named,21,()=>true),10);
assert.equal(r.roving(actor('Ranger',5).p),false);
const warlock=actor('Warlock',9);warlock.p.slots=[0,0,0,0,2];warlock.slots=[0,0,0,0,0];
const day={party:[warlock],w:{},tick:()=>{}};
assert.equal(r.rite(day),true);assert.equal(r.rite(day),false);assert.equal(warlock.slots[4],1);
"""
        subprocess.run(["node", "--input-type=module", "-e", code], cwd=ROOT, check=True)

    def test_signed_correction_is_a_function_only_delta(self):
        import hashlib

        source = ROOT / "data/strength/corrections/function-routes-20261205/scene-update.json"
        data = json.loads(source.read_bytes())
        self.assertEqual(
            hashlib.sha256(source.with_name("confirmed.json.gz").read_bytes()).hexdigest(), data["source"]
        )
        self.assertLessEqual(data["maximum_prior_error"], 1e-8)
        self.assertEqual(data["paired_rows"], sum(data["calculated"].values()))
        self.assertGreater(data["confirmation_trials_per_arm"], 0)
        self.assertGreater(data["changed"]["panel.7.3"], 0)
        self.assertFalse(any(k.startswith("damage") for k in data["replacements"]))
        self.assertEqual(
            len(data["affected_score_coordinates"]), len(set(map(tuple, data["affected_score_coordinates"])))
        )

    def test_published_pairs_preserve_the_old_arm_and_actual_costs(self):
        path = ROOT / "data/strength/corrections/function-routes-20261205/confirmed.json.gz"
        archive = json.loads(gzip.decompress(path.read_bytes()))
        records = {tuple(r["task"]): r for r in archive["records"]}
        self.assertEqual(len(records), len(archive["records"]))
        self.assertEqual(list(records), list(map(tuple, archive["plan"]["tasks"])))
        for record in records.values():
            self.assertFalse(record["errors"])
            for job, old, replayed, *_ in record["rows"]:
                self.assertNotEqual(job["seed"], job["train"])
                self.assertLessEqual(max(abs(x - y) for x, y in zip(old, replayed, strict=True)), 1e-8)
        for key, job, branch, rate, resource, spent in [
            ("Paladin", 11, 1, 70 / 81, "layHP", 70),
            ("Fighter", 10, 0, 1, "surgeDash", 1),
            ("Wizard", 8, 1, 1, "dispel/7", 1),
            ("Ref", 10, 0, 0, "surgeDash", 0),
        ]:
            r = records[14, 0, key, 0, "", "field"]
            rows = [x for x in r["rows"] if (x[0]["task"], x[0]["branch"]) == (job, branch)]
            self.assertEqual(len(rows), 2)
            for row in rows:
                self.assertAlmostEqual(row[3][0], rate)
                self.assertAlmostEqual(row[6].get(resource, 0), spent * r["n"])
        levels = []
        for key, variant, lv, info, control, changed in archive["named"]["rows"]:
            if key == RANGED:
                levels.append(lv)
                self.assertIn("Athletics", info["paid_character"]["trained"])
                self.assertEqual(changed, [])
        self.assertEqual(levels, list(range(6, 21)))
