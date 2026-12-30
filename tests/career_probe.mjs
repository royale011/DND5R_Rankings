import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {gunzipSync} from 'node:zlib';
import assert from 'node:assert/strict';
const base=process.argv[2];
const imp=n=>import(pathToFileURL(base+'/probe/tier-adventure-days/trial/'+n+'.mjs'));
const {Day}=await imp('actions'), {prepareProfiles}=await imp('actors');
const {physical,object,readyCombat,setup}=await imp('combat');
function start(level,key){
  const {base:s,cards}=JSON.parse(gunzipSync(readFileSync(base+'/'+level+'.gz')));
  const w=s.world;
  w.clericSet=new Set(w.clericList);
  w.window=w.cards.map(()=>0);
  const name=key.startsWith('find:')?Object.keys(cards).find(n=>n.endsWith(key.slice(5))):key;
  const actor=cards[name];
  if(!actor)throw Error('unknown probe '+key);
  const ps=prepareProfiles([actor,actor,actor,actor],w);
  ps.forEach(readyCombat);
  const d=new Day(w,ps,level,0,0,'center',5673981);
  d.party.forEach(a=>setup(a));
  const a=d.party[0];
  a.round();
  const dice=d.rd[0];
  dice.die=s=>s===20?10:1;
  return [d,a,dice];
}
for(const lv of [1,4,5,6,7,8,13,14,17,18,20]){
  const [d,a]=start(lv,'hybrid/support');
  const p=a.p,f=lv<=5?lv:Math.max(5,lv-3);
  assert.equal(p.named.class_levels.Fighter,f);
  assert.equal(p.prime,p.stat[4]);
  assert.equal(p.named.owner_dc['Healing Word'],8+p.pb+p.stat[4]);
  assert.equal(p.atts,1+Number(f>=5)+Number(f>=11));
  assert.equal(a.surge,Number(f>=2)+Number(f>=17));
  const miss=object(d,500,10+p.stat[1]+p.pb+3);
  physical(d,0,miss,false);
  assert.equal(miss.hp,500);
  assert.equal(a.arrows,20-p.atts);
  const goal=object(d,500,10+p.stat[1]+p.pb+2);
  physical(d,0,goal,false);
  assert.equal(goal.hp,500-p.atts*(p.stat[1]+1));
  assert.equal(a.arrows,20-2*p.atts);
  assert.equal(a.maneuver,p.named.resources.superiority?.short??0);
  const carry=a.arrows;
  a.rest(true,d.rd[0]);
  assert.equal(a.arrows,carry);
}
{
  const [d,a]=start(17,'twin/support');
  const goal=object(d,500,1);
  physical(d,0,goal,true);
  physical(d,0,goal,true,{extra:true});
  assert.equal(goal.hp,500-7*(1+a.p.stat[1]));
  assert.equal(a.arrows,20);
}
{
  const [d,a,dice]=start(10,'find:技能控制混合');
  assert.equal(a.p.named.class_levels.Wizard,1);
  a.slots.fill(0);
  a.rest(false,dice);
  assert.equal(a.slots.reduce((n,x,i)=>n+x*(i+1),0),1);
}
for(const arm of ['hybrid/support','hybrid/support/reserve']){
  const [d,a]=start(13,arm), name='Healing Word';
  const paid=a.can(name);
  assert.equal(paid[0],'free');
  a.pay(name,paid);a.round();
  assert.equal(a.can(name)?.[0],arm.endsWith('reserve')?undefined:'slot');
}

{
  const {initiative}=await imp('career-turn');
  const [d,a]=start(13,'hybrid/support');
  const name='Healing Word';
  const free=a.can(name);a.pay(name,free);
  initiative(d.party);
  const slot=a.can(name);assert.equal(slot[0],'slot');a.pay(name,slot);
  assert.equal(a.can(name,0,{offTurn:true}),null);
  assert.throws(()=>a.pay(name,slot),/second slot/);
  a.react=false;
  initiative(d.party);
  assert.equal(a.can(name,0,{offTurn:true})[0],'slot');
  assert.equal(a.react,false);
  initiative(d.party,false);
}
