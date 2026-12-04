import assert from 'node:assert/strict';
import {Actor,prepareProfiles} from '../tier-adventure-days/trial/actors.mjs';
import {advanceBarbs,attachBarbs,barbsFace,barbsTest,sccSuccess} from '../tier-adventure-days/trial/barbs.mjs';
import {barbsProfile,SCC} from '../tier-adventure-days/trial/barbs-profiles.mjs';
const raw={cls:'Bard',short:'',level:5,pb:3,known:[SCC,'Shield'],releasable:[SCC,'Shield'],free:[],arcanum:[],mastery:[],flex:[],
  shortBook:[],longBook:[],ritual:[],slots:[4,3,2],gear:[],flags:{},trained:[],skillTraits:[],skills:[],stat:[0,2,1,0,0,3],
  save:[0,2,1,0,0,3],hp:30,inspire:0,prime:3,atts:1};
const world={sccBarbsMode:'on',tables:{},spells:{[SCC]:{level:1,time:{unit:'reaction'}},Shield:{level:1,time:{unit:'reaction'}}},
  clericSet:new Set(),window:[0],barbsTrace:()=>{}};
let cases=0;
function make(opts={}){
  const w={...world,sccBarbsMode:opts.mode??'on'};
  const ps=prepareProfiles([raw,{...raw,known:[],releasable:[]},raw],w);
  const party=ps.map(p=>new Actor(p,w,0,0,0)),d={w,party,envSeed:39,lv:5,policy:0,sccTurn:-1,sccTestDie:()=>opts.second??2};
  attachBarbs(d);
  const target={m:{type:'undead',condition:['charmed']},hp:40};
  const event={kind:'attack',face:20,success:true,hostile:true,critical:true,ids:[0,1],target,distance:60,
    alliesTogether:true,recipientOrder:[1,0],test:f=>f===20||f!==1&&f+4>=15};
  return [d,event,party];
}
for(const key of ['attack','check','save']){
  const [d,e,p]=make();e.kind=key;
  assert.equal(sccSuccess(d,e),2);assert.equal(p[0].slots[0],3);assert.equal(p[0].react,false);
  assert.equal(p[1].special.sccAdvUntil,60);assert.equal(p[0].slotTurn,undefined);cases++;
}
for(const change of [{distance:60.01},{visible:false},{totalCover:true},{success:false},{automatic:true},{legendarySuccess:true},
                     {target:{m:{type:'object'}}},{hostile:false},{ids:[]}]) {
  const [d,e,p]=make();assert.equal(sccSuccess(d,{...e,...change}),20);
  assert.equal(p[0].slots[0],4);assert.equal(p[0].react,true);cases++;
}
for(const mutate of [p=>p.react=false,p=>p.hp=0,p=>p.rageOn=true,p=>p.silenced=true,p=>p.blinded=true]){
  const [d,e,p]=make();mutate(p[0]);assert.equal(sccSuccess(d,e),20);assert.equal(p[0].slots[0],4);cases++;
}
{
  const [d,e,p]=make();p[0].slotTurn=true;d.sccTurn=0;
  assert.equal(sccSuccess(d,e),20);p[0].p.free.add(SCC);assert.equal(sccSuccess(d,e),2);
  assert.equal(p[0].slots[0],4);assert(p[0].used.has(SCC));cases++;
}
{
  const [d,e,p]=make();p[0].slotTurn=true;d.sccTurn=1;assert.equal(sccSuccess(d,e),2);
  assert.equal(p[0].slotTurn,true);assert.equal(p[0].slots[0],3);cases++;
}
{
  const [d,e,p]=make();e.kind='save';e.legendarySuccess=true;e.giftOnly=true;e.face=3;e.test=n=>n>=17;
  assert.equal(sccSuccess(d,e),3);assert.equal(p[0].slots[0],3);assert.equal(p[1].special.sccAdvUntil,60);
  assert.equal(d.sccReversedSave,undefined);cases++;
}
{
  const [d,e,p]=make();p[0].silenced=true;p[0].slotTurn=true;d.sccTurn=0;p[0].p.mastery.add(SCC);
  assert.equal(sccSuccess(d,e),20);p[0].p.barbsRote=true;assert.equal(sccSuccess(d,e),2);
  assert.equal(p[0].slots[0],4);cases++;
}
{
  const [d,e,p]=make();p[0].p.gear.add('sccEnspelledStaff');p[0].sccStaff=6;p[0].sccStaffDawn=0;
  p[0].prepared=new Set();p[0].silenced=true;p[0].slotTurn=true;d.sccTurn=0;d.r={die:()=>1};
  for(let j=0;j<6;j++){p[0].react=true;assert.equal(sccSuccess(d,e),2);}
  assert.equal(p[0].slots[0],4);assert.equal(p[0].sccStaff,0);assert.equal(p[0].sccStaffBroken,true);
  p[0].react=true;assert.equal(sccSuccess(d,e),20);cases++;
}
{
  const [d,e,p]=make({second:19});e.kind='save';e.face=18;e.test=f=>f+15>=12;
  assert.equal(sccSuccess(d,e),18);assert.equal(p[1].special.sccAdvUntil,60);
  const dice={die:()=>2};d.sccTestDie=()=>18;
  assert.equal(barbsFace(p[1],dice),18);assert.equal(barbsFace(p[1],dice),2);cases++;
}
{
  const [d,e,p]=make();sccSuccess(d,e);p[2].react=true;
  const again={...e,ids:[2,1],recipientOrder:[1,2]};sccSuccess(d,again);
  assert.equal(p[1].special.sccAdvUntil,60);assert.equal(p[2].special.sccAdvUntil,60);
  d.sccTestDie=()=>20;let pulled=0;const dice={die:()=>{pulled++;return 7;}};
  assert.equal(barbsFace(p[1],dice,-1),7);assert.equal(pulled,1);
  advanceBarbs(d,60);assert.equal(barbsFace(p[2],dice),7);cases++;
}
{
  const [d,e,p]=make();e.triggerActor=0;e.hostile=false;e.choose=true;e.recipientOrder=[0,1];
  assert.equal(sccSuccess(d,e),2);assert.equal(p[0].special.sccAdvUntil,undefined);assert.equal(p[1].special.sccAdvUntil,60);cases++;
}
{
  const [d,e,p]=make();e.board={inRoom:[false,true],pos:[55,55],x:60};assert.equal(sccSuccess(d,e),20);
  e.board.inRoom[0]=true;e.board.pos[0]=0;assert.equal(sccSuccess(d,e),2);cases++;
}
{
  const [d,e,p]=make();e.kind='check';e.face=1;e.test=n=>n+18>=14;d.sccTestDie=()=>20;
  assert.equal(sccSuccess(d,e),1);assert.equal(e.test(1),true);assert.equal(barbsTest(p[1],{die:()=>20},28,0),false);cases++;
}
{
  const duplicate={...raw,known:[SCC,'Dissonant Whispers','Shield'],releasable:['Dissonant Whispers','Shield'],
    publication:{innateKnown:['Dissonant Whispers','Shield']}};
  const paid=barbsProfile(duplicate,'on');
  assert(paid.releasable.includes(SCC)&&!paid.known.includes('Dissonant Whispers'));
  assert.deepEqual(barbsProfile(paid,'legacy'),duplicate);
  assert.deepEqual(barbsProfile(paid,'off'),barbsProfile(duplicate,'off'));
  const independent={...duplicate,known:[...duplicate.known,'Faerie Fire'],releasable:['Faerie Fire'],
    publication:{innateKnown:['Dissonant Whispers','Faerie Fire']}};
  const replaced=barbsProfile(independent,'on');assert(replaced.known.includes('Dissonant Whispers'));assert(!replaced.known.includes('Faerie Fire'));
  cases++;
}
console.log(cases,'组SCC机制/归属对照通过');
