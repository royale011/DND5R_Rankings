import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir,...picks]=process.argv.slice(2);
const load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openParty}=await load('party_source');
const {Actor,Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');

let now=0,revision=1,canSpeak=true,hasMaterials=true,stock=1;
let tool={held:true,uid:"Tinker's Tools|XPHB"};
const inventory={
  read:()=>({revision,canSpeak}),
  artificerFocus:id=>id==='Artificer'?tool:null,
  allows:(_spell,c)=>(!c.verbal||canSpeak) && (!c.materials.length||hasMaterials) && (!c.materials.some(m=>m.consumed)||stock>0),
  spend:(req,pay)=>{
    if(req.expectedRevision!==revision || !inventory.allows(req.spell,req.components))return false;
    assert.ok(req.components.materials.some(m=>m.consumed));
    if(!pay())return false;
    stock--;revision++;return true;
  }
};
const party=openParty({members:picks.map(pick=>({pick,id:pick.split(':')[0],inventory,lastLongRestFinished:null})),
  clock:()=>now,dice:new Dice(5150),createInformationState,
  bindInformation:state=>createInformationResolver({state,adapters:{now:()=>now}})});
const actors=Object.fromEntries(party.actors.map(a=>[a.id,a]));
const row=(a,spell,basis)=>{
  const g=a.sourceInventory.find(x=>x.resource===spell && x.basis===basis);
  assert.ok(g?.grantId,`missing ${a.id} ${basis}: ${spell}`);return g;
};
const request=(a,spell,basis,route='slot')=>({actorId:a.id,claim:{grantId:row(a,spell,basis).grantId,spell,route}});
function quotes(a,r){
  const s=a.io.snapshot(),options=a.io.enumerate(r,s);assert.deepEqual(a.io.snapshot(),s);
  return options.map(q=>({...q,expectedVersion:s.version}));
}
const none=(a,r)=>assert.deepEqual(quotes(a,r),[],`${a.id} must reject ${r.claim.spell}`);
function ticket(a,r){const [q]=quotes(a,r);assert.ok(q,`missing ${a.id} ${r.claim.route}: ${r.claim.spell}`);return q;}

const casts={Bard:'Wall of Force',Druid:'Greater Restoration',Sorcerer:'Chromatic Orb',Paladin:'Bless',Ranger:'Pass without Trace',Artificer:'Cure Wounds'};
const locked={Druid:['Speak with Animals','Druidic'],Ranger:["Hunter's Mark",'Favored Enemy'],Paladin:['Divine Smite',"Paladin's Smite"]};
const balances=new Map();
for(const a of party.actors){
  assert.ok(a.actor instanceof Actor);assert.equal(a.actor.w,actors.Bard.actor.w);
  const s=a.access(),fixed=['Bard','Sorcerer'].includes(a.id),spell=casts[a.id];
  assert.ok(s.prepCapacity<=a.occupancy.rulePreparationLimit);
  assert.ok((fixed?s.fixedPrepared:s.ordinaryPrepared).includes(spell));
  const basis=fixed?'paid-selection':'class-list',r=request(a,spell,basis);
  const other=a.sourceInventory.find(g=>g.basis===(fixed?'elective':'class-list') && !s.prepared.includes(g.resource) && g.printRef?.path.endsWith('spells-xphb.json') && a.actor.w.spells[g.resource]?.level>0);
  assert.ok(other);none(a,request(a,other.resource,other.basis));
  if(locked[a.id]){
    const [name,feature]=locked[a.id],req=request(a,name,'always');
    assert.ok(s.alwaysPrepared.includes(name) && !s.ordinaryPrepared.includes(name));
    assert.equal(row(a,name,'always').ruleRef.name,feature);
    if(a.id==='Paladin')none(a,req); // Actual post-hit bonus trigger is not modeled.
    else ticket(a,req);
  }
  if(a.id==='Sorcerer')none(a,request(a,'Shield',basis)); // Actual reaction trigger is not modeled.
  const first=ticket(a,r),real=a.actor.slots.slice();balances.set(a,real);
  assert.equal(first.cost.ruleRef.name,a.id==='Bard'?'Magical Secrets':'Spellcasting');
  const printed=a.actor.w.spells[spell],m=first.cost.cast.components.materials;
  assert.equal(first.cost.rank,printed.level);assert.equal(printed.source,'XPHB');
  if(a.id==='Druid' || a.id==='Sorcerer'){
    assert.equal(m[0].minCp,printed.material.cost);assert.equal(m[0].consumed,printed.material.consume===true);
    assert.equal(m[0].focusOrPouchAllowed,false);
  }
  if(a.id==='Artificer'){
    assert.equal(printed.material,null);assert.equal(m.length,1);assert.equal(m[0].focusOrPouchAllowed,false);
    assert.equal(first.cost.cast.castingSourceRefs[0].sourceId.split(':')[0],'EFA');
    const before=a.io.snapshot();
    for(tool of [null,{held:false,uid:"Tinker's Tools|XPHB"},{held:true,proficient:true,uid:'Lute|XPHB'},
      {held:true,proficient:false,uid:"Smith's Tools|XPHB"}]){
      revision++;none(a,r);assert.equal(a.io.commit(r,first),false);
    }
    assert.deepEqual(before.state,a.io.snapshot().state);assert.notEqual(before.version,a.io.snapshot().version);
    tool={held:true,uid:"Thieves' Tools|XPHB"};revision++;ticket(a,r);
    tool={held:true,proficient:true,uid:"Smith's Tools|XPHB"};revision++;
  }
  hasMaterials=false;revision++;none(a,r);hasMaterials=true;revision++;
  if(first.cost.cast.components.verbal){canSpeak=false;revision++;none(a,r);canSpeak=true;revision++;}
  const q=ticket(a,r);none(a,{...r,claim:{...r.claim,rank:q.cost.rank-1}});
  assert.equal(a.io.commit(r,first),false);const oldStock=stock;
  assert.equal(a.io.commit(r,q),true);assert.equal(a.io.commit(r,q),false);
  assert.deepEqual(a.actor.slots,real.map((n,i)=>n-Number(i+1===q.cost.slotRank)));
  assert.equal(stock,oldStock-Number(m.some(x=>x.consumed)));assert.equal(a.actor.slotTurn,true);
}

// A single shared eight-hour window, six real rest receipts, no new Actors.
for(const a of party.actors)party.rests.begin(a.id,'long');now+=8*3600;
const replacements={Druid:['Cure Wounds','Detect Magic'],Paladin:['Heroism','Searing Smite'],
  Ranger:['Jump','Fog Cloud'],Artificer:['Revivify','Grease']};
for(const a of party.actors){
  const {event:e}=party.rests.apply(party.rests.finish(a.id).recovery);
  assert.equal(e.actorId,a.id);assert.deepEqual(a.actor.slots,balances.get(a));
  const old=a.access().ordinaryPrepared,adds=replacements[a.id];
  if(!adds){assert.equal(old.length,0);assert.throws(()=>a.prepare(e,old));continue;}
  for(const n of adds)assert.ok(!a.actor.prepared.has(n));
  const both=[...adds,...old.slice(2)];
  if(['Paladin','Ranger'].includes(a.id)){
    assert.throws(()=>a.prepare(e,both));a.prepare(e,[adds[0],...old.slice(1)]);
  }else a.prepare(e,both);
  assert.ok(!a.actor.prepared.has(old[0]));none(a,request(a,old[0],'class-list'));
  const r=request(a,adds[0],'class-list');
  if(a.id==='Artificer'){
    none(a,r); // A held proficient focus is not a consumed diamond.
    stock++;revision++;
    const q=ticket(a,r);assert.ok(q.cost.cast.components.materials.some(m=>m.minCp===30000 && m.consumed));
    assert.equal(a.io.commit(r,q),true);assert.equal(stock,0);
  }else ticket(a,r);
  assert.throws(()=>a.prepare(e,old));
}
assert.equal(party.attestSources().complete,false);
