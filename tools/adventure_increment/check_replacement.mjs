// Apply both policies to exactly the same cards. Never write to the source modules.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {proposed} from './replacement.mjs';
const sha=x=>createHash('sha256').update(x).digest('hex');
const here=pathToFileURL(resolve('docs/work-notes/tier-adventure-days')+'/');
const source=async (file,name,pin)=>{
  const path=new URL(file,here);
  const content=readFileSync(path,'utf8');
  assert.equal(sha(content),pin);
  // Re-export only the unmodified ordered preferences for these two exact sources.
  const text=content.replace(/from (['"])(\.\.?\/[^'"]+)\1/g,(_,q,s)=>'from '+q+new URL(s,path).href+q)+'\nexport {'+name+'};';
  const spec='data:text/javascript;base64,'+Buffer.from(text).toString('base64');
  return (await import(spec))[name];
};
const I=await import(new URL('field-trial/jobs.mjs',here));
const {Actor,Dice,prepareProfiles}=await import(new URL('trial/actors.mjs',here));
const prefs=await source('field-trial/jobs.mjs','prefs','65077a15ec5e60a77ac1d49b77d22e42341480cfab739865b665fc0d0e4a5d58');
const day=await source('trial/actors.mjs','priority','cfd66f7c409de12bb561dfb51549725c294db9a573b08ce1fb4b4472c915898d');
const packet=JSON.parse(readFileSync(resolve(process.argv[2],'packet.json')));
const world=packet.world;
world.field=JSON.parse(readFileSync(new URL('field-trial/field-settings.json',here)));
world.window=[0];world.publishedSetting='';world.clericSet=new Set(world.clericList);
let inspect=null;
const pay=Actor.prototype.pay,can=Actor.prototype.can,uniform=Dice.prototype.uniform;
Actor.prototype.pay=function(spell,cost){
  if(!inspect)return pay.apply(this,arguments);
  const before=this.slots.slice(),ok=pay.apply(this,arguments);
  inspect.push(['payment',spell,cost,before,this.slots.slice(),ok]);return ok;
};
Actor.prototype.can=function(spell){
  const answer=can.apply(this,arguments);
  if(inspect)inspect.push(['request',spell,answer]);
  return answer;
};
Dice.prototype.uniform=function(){
  const result=uniform.call(this);
  if(inspect)inspect.push(['roll',this.x]);return result;
};
const bind=raw=>prepareProfiles([structuredClone(raw)],world)[0];
const delta=(prev,p)=>[...prev].filter(k=>!p.has(k));
const stats={};
const jobs=[];
for(const [pick,s] of Object.entries(packet.selections)){
  const raw=s.profile;
  if(raw.level!==3||!['Wizard','Cleric'].includes(raw.cls))continue;
  const row={field:0,day:0,queries:0,paid:0,steps:0,runs:0,changes:[],proofs:[]};
  stats[pick]=row;
  for(let idx=0;idx<17;idx++)for(const branch of [0,1]){
    const win=I.windowFor(1,idx,branch),oracle=bind(raw);
    const native=I.fieldPlan(oracle,idx,win);
    const first=proposed(oracle,'field',prefs[idx],win);
    assert.deepEqual(first.prepared,[...native]);
    const sorted=proposed(oracle,'field',prefs[idx],win,[...oracle.releasable].sort());
    if(delta(native,new Set(sorted.prepared)).length)row.changes.push([idx,branch,win,
      first.history,sorted.history]);
    row.field++;
    const policyPlans=new Map();
    for(const id of new Set([0,idx])){
      for(const window of new Set([win,2,3])){
        const current=new Actor(bind(raw),world,id,window,0);
        const plan=proposed(oracle,'day',day[id]??[],window);
        assert.deepEqual([...current.prepared],plan.prepared);
        policyPlans.set(4*id+window,new Set(plan.prepared));
        row.day++;
      }
    }
    for(const locked of I.lockFields.has(idx)?[false,true]:[false]){
      const attempt=explicit=>{
        const who=bind(raw);
        if(explicit){
          who.fieldPlans=new Map([[idx*4+win,new Set(first.prepared)]]);
          who.plans=structuredClone(policyPlans);
        }
        const history=inspect=[];
        const value=I.result(who,world,3,idx,branch,locked,0,3620410007);
        inspect=null;
        assert.ok(Number.isFinite(value));
        return [value,history];
      };
      const a=attempt(false), b=attempt(true);
      assert.deepEqual(a,b);
      row.runs++;
      row.queries+=a[1].filter(x=>x[0]==='request').length;
      row.paid+=a[1].filter(x=>x[0]==='payment'&&x.at(-1)).length;
      row.steps+=a[1].filter(x=>x[0]==='roll').length;
      const record=[idx,branch,win,locked,first,a[0],sha(JSON.stringify(a[1]))];
      row.proofs.push(sha(JSON.stringify(record)));
      jobs.push([pick,...record]);
    }
  }
  if(raw.short==='Life')row.forced8={actual:[0,1].map(b=>I.windowFor(1,8,b)),forced:3,result:proposed(bind(raw),'field',prefs[8],3)};
  const input=JSON.stringify(row.proofs);row.dutySHA=sha(input);delete row.proofs;
}
assert.equal(Object.keys(stats).length,8);
const proof={rankEligible:false,seed:3620410007,level:3,stats,scope:'fixed source cards, not opening-specific recruitment',jobs};
writeFileSync(process.argv[3],JSON.stringify(proof),{flag:'wx'});
console.log(Object.values(stats).map(s=>[s.field,s.day,s.runs,s.queries,s.paid,s.changes.length]));
