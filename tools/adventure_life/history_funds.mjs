// Authority reads full cards. Decisions get only current opportunities and observed facts.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const out=process.env.PHASE;
const read=f=>JSON.parse(readFileSync(f));
const plan=read(resolve(out,'forms.json'));
const base=resolve(process.env.LC,'bound',plan.edition);
const packet=read(resolve(base,'packet.json'));
const load=s=>import(pathToFileURL(resolve(base,'adventure',s+'.mjs')));
const {openParty}=await load('party_source');
const {createInformationState,createInformationResolver}=await load('information');
const {Dice}=await load('native');
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const actors=Object.values(plan.groups).flat().flatMap(x=>Object.values(x.old));
const spellbook=read(resolve(process.env.W,'5etools-src/data/spells/spells-xphb.json')).spell;
const amulet=read(resolve(process.env.W,'5etools-src/data/items.json')).item[76];
assert.ok(amulet.source==='XPHB'&&amulet.group.includes("Holy Symbol")&&amulet.value===500);
const holy=spellbook.find(v=>v.name==='Bless').components.m;
const inv=()=>({read:()=>({revision:0,freeHand:true,canSpeak:true,holySymbol:true}),
 allows:(name,c)=>c.materials.every(m=>!m.consumed && (!m.minCp&&m.focusOrPouchAllowed ||
      name==='Bless' && m.text===holy.text&&m.minCp===holy.cost&&m.minCp<=amulet.value))});
const grants=[
 ['Aid','slot',5],['Death Ward','slot',4],['Bless','slot',1],['Healing Word','slot',1],['Cure Wounds','slot',1],
 ['Heal','slot',6],['Mass Cure Wounds','slot',5],['Mass Heal','slot',9],['Mass Healing Word','slot',3],
 ['Power Word Fortify','slot',7],['Divination','slot',4],['Revivify','slot',3],
 ['Power Word Fortify','grand',7],['Heal','grand',6],['Revivify','intervention',3],['Mass Cure Wounds','intervention',5],
 ['Divination','intervention',4],['Death Ward','intervention',4],['Fly','grand',3],['Aid','intervention',2],
 ['Mass Heal','grand',9],['Heal','intervention',6],['Counterspell','intervention',3],
];
const records=[];
function fill(m,spell,route,rank){
 const r=m.sourceInventory.filter(v=>v.resource===spell&&v.families?.includes(route));
 const known=m.io.snapshot();
 for(const g of r){
   const req={actorId:m.id,claim:{grantId:g.grantId,route,rank,spell}};
   const [q]=m.io.enumerate(req,known);
   if(!q)continue;
   const z=q.cost;
   assert.equal(z.printRef.sourceId,plan.spells[spell][2]);
   assert.equal(z.rank,rank);assert.equal(z.spell,spell);assert.equal(z.route,route);
   assert.equal(z.duration,6);
   assert.equal(z.slotRank,route==='slot'?rank:null);
   assert.deepEqual(JSON.parse(g.grantId).slice(0,2),[m.id,m.selection]);
   assert.deepEqual(known,m.io.snapshot());
   return {req,token:{...q,expectedVersion:known.version},receipt:[spell,route,rank,z.channel,g.canonicalGrantId,z.printRef.sourceId,z.ruleRef?.sourceId??g.sourceRef.sourceId]};
 }
 return null;
}
function newGroup(wait){
 const time={now:0},members=actors.map(({key},i)=>({pick:key,id:"sample"+i,inventory:inv(),lastLongRestFinished:null,
      interventionHistory:{remainingLongRests:wait,evidence:'conditional audit, no frequency assigned'}}));
 return {time,host:openParty({members,clock:()=>time.now,dice:new Dice(3620410000),createInformationState,
     bindInformation:state=>createInformationResolver({state,adapters:{now:()=>time.now}})})};
}
const previous=new Map();
for(const wait of [0,1,2,3,4,5,6,7,8]){
 const {host}=newGroup(wait);
 for(const [i,m]of host.actors.entries()){
   const {key,source}=actors[i];const o=packet.selections[key],p=o.profile;
   assert.equal(m.selection,source);assert.equal(m.actor.greater,true);
   assert.equal(m.actor.di,wait===0);assert.equal(m.io.snapshot().state.diLongRests,wait);
   const tested=grants.map(a=>fill(m,...a)?.receipt??null);
   const names=new Set(p.known);
   for(let k=0;k<grants.length;k++){
      const [name,via,lv]=grants[k];
      const expected=via==='slot'?names.has(name)&&!['Revivify','Divination'].includes(name):
         wait===0 && lv<=(via==='grand'?8:5)&&name!=='Counterspell';
      assert.equal(!!tested[k],expected,key+" "+[name,via,lv]);
   }
   const features=(o.subclass?.features??[]).map(x=>x.ref.name);
   assert.equal(features.includes('Disciple of Life'),p.short==='Life');
   const state={hp:p.hp,ac:p.ac,stat:p.stat,save:p.save,dc:p.dc,cls:p.cls,short:p.short,level:p.level,prime:p.prime,pb:p.pb,
        speed:p.speed,atts:p.atts,trained:p.trained,slots:[...m.actor.slots],channel:m.actor.channel,features,
        prepared:[...m.actor.prepared].sort(),grants:tested.filter(Boolean)};
   assert.equal(state.channel,4);
   const phase=wait?'cooling':'ready';
   if(wait<=1){
     if(!previous.has(key))previous.set(key,{});
     previous.get(key)[phase]=state;
   }else assert.deepEqual(previous.get(key).cooling,state);
   records.push([key,wait,hash(state)]);
 }
}
const cards=[];
for(const [name,groups]of Object.entries(plan.groups)){
 for(const group of groups){
   const choices=Object.values(group.old).map(r=>previous.get(r.key));
   assert.deepEqual(choices[0],choices[1]);assert.deepEqual(choices[1],choices[2]);
   cards.push({name,id:group.id,portion:group.weight,source:group.old,...choices[0]});
 }
}
const ref=packet.control.profile;
assert.equal(ref.cls,"Ref");
const absent={...ref,features:[],grants:[],prepared:[],channel:0};
cards.push({name:"Ref",id:packet.control.sourceId,portion:"1",ready:absent,cooling:absent});
assert.equal(cards.length,13);
const choices=read(resolve(base,"adventure/lineup.json")).companions;
const common=Object.fromEntries(Object.entries(packet.selections).filter(([k])=>!k.includes('/')).map(([key,v])=>[key,v.profile]));
const result={edition:plan.edition,claim:'local permissions only',records,cards,common,choices,rankEligible:false};
writeFileSync(resolve(out,"permissions.json"),JSON.stringify(result));
console.log("readiness",records.length,grants.length,hash(records),cards.length);
