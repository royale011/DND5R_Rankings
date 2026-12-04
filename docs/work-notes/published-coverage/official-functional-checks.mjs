/* Exhaustive capability check for the short T1 workshop and a reachable fixture. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {prepareProfiles} from '../tier-adventure-days/trial/actors.mjs';
import {result} from '../tier-adventure-days/field-trial/jobs.mjs';
import {honed,honeyed,bufferingStrike,resetTactical} from './official_feat_runtime.mjs';
const here=path.dirname(fileURLToPath(import.meta.url)),dir=path.resolve(here,'../../../tmp/published-coverage/official');
const read=p=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir,p))));
const w=read('world.json.gz');w.field=JSON.parse(fs.readFileSync(path.join(here,'../tier-adventure-days/field-trial/field-settings.json')));
w.window=[0];w.clericSet=new Set(w.clericList);
let cards=0;
for(const lv of [1,2,3,4]){
  const data=read('level-'+lv+'.json.gz'),profiles=prepareProfiles(data.profiles,w);
  for(const p of profiles){
    assert.equal(p.slots.slice(2).some(Boolean),false);assert.equal(p.readyDI,false);
    assert.equal(result(p,w,lv,15,1,0,0,2971215073),.2);cards++;
  }
}
const synthetic=read('level-1.json.gz').profiles.find(p=>p.cls==='Wizard');
const p=prepareProfiles([{...synthetic,slots:[2,0,1],known:[...synthetic.known,'Conjure Tools']}],w)[0];
assert.equal(result(p,w,1,15,1,0,0,2971215073),.4);
const fey={p:{paidFeat:'Fey Pact'},used:new Set(),exhaust:0};
assert.equal(honeyed(fey,'Deception',15,8,2,1,0,0,{die:()=>4}),6);
assert.ok(!fey.used.has('honeyed'));assert.equal(honeyed(fey,'Persuasion',15,11,2,1,0,0,{die:()=>15}),17);
assert.ok(fey.used.has('honeyed'));assert.equal(honeyed(fey,'Persuasion',15,11,2,1,0,0,{die:()=>20}),11);
const fighter={p:{paidFeat:'Tactical Combatant'},wind:1,special:{},temp:0};
assert.equal(honed(fighter,17,13,{die:()=>4}),17);assert.equal(fighter.wind,1);
bufferingStrike(fighter,7);assert.equal(fighter.temp,7);bufferingStrike(fighter,12);assert.equal(fighter.temp,7);
resetTactical(fighter);bufferingStrike(fighter,12);assert.equal(fighter.temp,12);
const joined={p:{paidFeat:'other legal purchase',officialPaidFeat:'Tactical Combatant'},wind:0,special:{},temp:0};
assert.equal(honed(joined,12,10,{die:()=>2}),12);
console.log(cards+' 张 T1 实际人物卡各得 .20，实际具有三环槽并准备造工具术的控制卡得 .40。');
