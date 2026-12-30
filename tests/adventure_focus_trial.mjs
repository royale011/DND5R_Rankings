import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {dirname,join} from 'node:path';
import {pathToFileURL} from 'node:url';

const root=process.argv[2], data=JSON.parse(readFileSync(join(root,'adventure/controlled.json')));
const load=async root=>(await import(pathToFileURL(join(root,'adventure/controlled.mjs')))).runControlled;
const run=await load(root), parent=await load(join(dirname(root),data.controlledParent));
const trial=(subject,level,opts={})=>run({subject,level,seed:2,tasks:['control.0.3'],...opts}).receipts.at(-1).outcomes[0];
const events=(r,kind)=>r.events.filter(e=>e.kind===kind);
const saves=r=>events(r,'save').filter(e=>e.cause.startsWith('focus pressure'));
const wounds=r=>events(r,'damage').filter(e=>e.cause.startsWith('focus pressure'));
const pays=r=>events(r,'payment');
const slotCount=s=>s.slots.reduce((a,b)=>a+b,0);
const choice=r=>events(r,'watch-choice')[0];
function audit(r,id,name,rank,amount=1){
  assert.equal(r.score,null);assert.equal(r.status,'incomplete');
  assert.equal(pays(r).length,1);const [p]=pays(r);
  assert.deepEqual([p.id,p.spell,p.rank,p.at],[id,name,rank,r.entry.at]);
  assert.equal(p.source,data.rules[name].ref);
  assert.equal(slotCount(r.entry.actors[id])-slotCount(r.exit.actors[id]),+(rank>0));
  assert.equal(choice(r).plan.spell,name);assert.ok(choice(r).plan.grant);
  for(const j of Object.keys(r.before.roster).filter(j=>j!==id))assert.deepEqual(r.entry.actors[j].slots,r.exit.actors[j].slots);
  const checks=saves(r), hits=wounds(r);
  assert.ok(checks.length>0&&checks.length<=3);assert.equal(hits.length,checks.length);
  assert.equal(new Set(checks.map(e=>e.at)).size,checks.length);
  hits.forEach((e,i)=>{
    assert.equal(e.at,r.entry.at+6+6*i);assert.equal(checks[i].at,e.at);
    assert.equal(e.conBefore,name);assert.equal(e.id,id);assert.equal(e.cause,checks[i].cause);
    assert.equal(e.amount,amount);assert.equal(checks[i].dc,Math.max(10,Math.floor(amount/2)));
  });
  assert.equal(r.observed,checks.length===3&&hits.at(-1).conAfter===name);
  assert.equal(r.attempt,r.observed?'performed':'interrupted');
}

assert.deepEqual(Object.keys(data.extensions),['0.3']);
// Frozen parent actually has the reported missing route. Neighbor's execution
// is unchanged; its source snapshot properly has a different edition address.
const baseArgs={level:7,subject:'Wizard',tasks:['control.0.3']};
const old=parent(baseArgs).receipts[0].outcomes[0];
assert.equal(old.observed,null);assert.equal(pays(old).length,0);
const control={...baseArgs,tasks:['control.6.0']};
const a=run(control).receipts[0].outcomes[0], b=parent(control).receipts[0].outcomes[0];
for(const key of ['entry','exit','events','status','score','detail','observed','gap'])assert.deepEqual(a[key],b[key]);
assert.deepEqual(a.before.budget,b.before.budget);

for(const lv of [7,11,17]){
  const r=trial('Wizard',lv);audit(r,'Wizard','Invisibility',2,lv<11?1:22);
  assert.deepEqual(pays(r)[0].targets,['Wizard']);assert.ok(r.entry.actors.Wizard.prepared.includes('Invisibility'));
  assert.equal(events(r,'watch-effect')[0].until,r.entry.at+3600);
}
const wiz=trial('Wizard',7), broken=trial('Wizard',7,{seed:1});
assert.equal(wiz.observed,true);assert.equal(events(wiz,'watch-lookout')[0].invisible,true);
assert.deepEqual(events(wiz,'watch-lookout')[0].faces,[]);assert.equal(events(wiz,'watch-lookout')[0].alarm,false);
audit(broken,'Wizard','Invisibility',2);assert.equal(broken.observed,false);assert.equal(wounds(broken).length,1);
assert.deepEqual(choice(wiz).offers,choice(broken).offers);

const bless=trial('Cleric',7);audit(bless,'Cleric','Bless',1);
assert.ok(saves(bless).every(e=>e.bless>=1&&e.bless<=4));
for(const opts of [{holySymbol:false},{variant:'structural'}]){
  const r=trial('Cleric',7,opts);audit(r,'Cleric','Guidance',0);
  assert.equal(pays(r)[0].route,'cantrip');assert.equal(events(r,'watch-effect')[0].skill,'Perception');
  assert.ok(events(r,'check')[0].guidance>0);assert.ok(saves(r).every(e=>!e.bless));
  if(opts.holySymbol===false)assert.ok(choice(r).blocked.includes('Bless'));
}
for(const [lv,rank] of [[1,1],[7,4]]){
  const r=trial('Warlock',lv);audit(r,'Warlock','Hex',rank);
  assert.equal(pays(r)[0].channel,'bonus');assert.deepEqual(pays(r)[0].targets,['focus:opposing-lookout']);
  const [effect]=events(r,'watch-effect');assert.equal(effect.until,r.entry.at+(lv===1?1:8)*3600);
  assert.equal(effect.skill,'Wisdom');assert.equal(events(r,'watch-lookout')[0].faces.length,2);
}
const quiet=trial('Wizard',7,{arm:'alternate'}), closed=trial('Wizard',7,{variant:'structural'});
for(const r of [quiet,closed]){
  assert.equal(r.observed,null);assert.equal(r.attempt,'no-opportunity');
  assert.equal(choice(r).plan.kind,'guard');assert.equal(pays(r).length,0);assert.equal(saves(r).length,0);
}
const rogue=trial('Rogue',7,{mode:'joint'}), early=trial('Wizard',1);
for(const r of [rogue,early]){
  assert.equal(r.attempt,'no-route');assert.equal(r.observed,null);assert.equal(pays(r).length,0);
  assert.ok(events(r,'action').some(e=>e.name==='guard signal post'));
  assert.equal(wounds(r).length,0);assert.equal(saves(r).length,0);
}
// Two Misty Steps paid during 5.3, then a visible observer and a prepared
// curse, but not even one pact slot left. No offscreen rest or borrowed slot.
const spent=trial('Warlock',7,{mode:'joint',tasks:['control.5.3','control.0.3']});
assert.equal(slotCount(spent.entry.actors.Warlock),0);assert.ok(choice(spent).blocked.includes('Hex'));
assert.equal(pays(spent).length,0);assert.equal(saves(spent).length,0);

// A prior real Bless on *allies* persists. Its target list and duration
// cannot be replaced by a free self buff; no second slot or success credit.
const seq=run({level:7,subject:'Cleric',seed:2,mode:'joint',tasks:['control.4.1','control.0.3']});
const [prev,keep]=seq.receipts.map(r=>r.outcomes[0]);assert.deepEqual(prev.exit,keep.entry);
assert.deepEqual(pays(prev)[0].targets,['Wizard','Warlock','Rogue']);
assert.equal(choice(keep).plan.kind,'maintain');assert.equal(pays(keep).length,0);assert.equal(events(keep,'watch-effect').length,0);
assert.ok(saves(keep).length>0);assert.ok(saves(keep).every(e=>!e.bless));

const down=trial('Wizard',11,{mode:'joint'});audit(down,'Wizard','Invisibility',2,22);
assert.equal(wounds(down)[0].hpAfter,0);assert.equal(down.attempt,'interrupted');assert.equal(saves(down).length,1);
const unable=trial('Wizard',1,{mode:'joint',tasks:['control.0.1','control.0.3'],seed:1});
assert.equal(unable.entry.actors.Wizard.hp,0);assert.equal(unable.attempt,'interrupted');assert.equal(unable.observed,null);
assert.equal(choice(unable),undefined);assert.equal(pays(unable).length,0);assert.equal(saves(unable).length,0);
console.log('focus trial: generated child, parent baseline and joint controls OK');
