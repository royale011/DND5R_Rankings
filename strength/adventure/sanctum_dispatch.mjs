// A second, explicit capability test with only the actual travelers present.
// No ending in the same cell, no implicit fourth climber, no free second use.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {face} from './outpost_gate.mjs';
import {envelope,traverse} from './continuity_field.mjs';
import {bound,room,neighbors,malaina,same,distance} from './outlook_geometry.mjs';

const {cards}=JSON.parse(readFileSync(new URL('./sanctum_inputs.json',import.meta.url)));
function travel(q){
  const {seed,mode,party,withStaff,material,at}=q;
  assert.ok([1,2,4].includes(party.length)&&Number.isSafeInteger(at)&&at>0);
  const ids=party.map(p=>p.id);
  assert.equal(new Set(ids).size,party.length);
  const pos=[[-1,-1],[-1,0],[-1,1],[-2,-1]].slice(0,ids.length);
  const path=[[[0,-1],[0,0]],[[0,0]],[[0,1],[0,0]],[[-1,-1],[0,-1],[0,0]]];
  const profiles=ids.map(id=>cards[id]);
  assert.ok(party.every((p,i)=>p.hp>0&&p.hp<=profiles[i].hp&&profiles[i].speed===30&&distance(pos[i],malaina)<=10));
  const slot=q.payment;
  if(material==='spell'){
    const mage=party.find(t=>t.id==='Wizard');
    assert.ok(mage&&slot>=ids.length+1&&mage.slots[slot-1]>0&&
      !mage.slots.slice(ids.length,slot-1).some(v=>v));
    assert.ok(cards.Wizard.abilities.Invisibility);
  } else assert.ok(['dust','potion'].includes(material)&&slot===0&&(material!=='potion'||ids.length===1));
  if(ids.length===2)assert.equal(distance(...pos),5);
  if(material==='dust')assert.ok(pos.every(p=>distance(p,pos[0])<=10));
  assert.ok(!q.late||material==='dust');
  let now=at+(q.late?0:6);
  const hide=[],clues=[];
  const tag={key:q.key,starts:now,hide,clues,slot,material};
  for(const [i,id] of ids.entries()){
    const skill=profiles[i],floor=id==='Rogue'&&skill.trained?10:1;
    let value,n=0;
    do{
      const die=face(seed,20,'outlook-hide',id,++n);
      value=Math.max(floor,die)+skill.stealth;
    }while(value<15&&n<100);
    hide.push([n,value]);
  }
  now+=6*Math.max(...hide.map(a=>a[0]));
  if(hide.some(a=>a[1]<15))return {...tag,stop:'cover'};
  if(q.late){now+=6;tag.starts=now;}
  const crossed=[];
  let heading=false;
  for(const [i,id] of ids.entries()){
    for(const dest of path[i]){
      assert.ok(bound(room,dest)&&neighbors(pos[i],room).some(p=>same(p,dest))&&!pos.some(p=>p&&same(p,dest)));
      now++;pos[i]=dest;
    }
    pos[i]=null;
    now+=2;crossed.push(now);
    now+=4-i;
    if(!heading){
      const die=face(seed,20,'outlook-heading',...(i?[id]:[]));
      const total=Math.max(id==='Rogue'&&profiles[i].alertSkill?10:1,die)+profiles[i].perception;
      clues.push([id,die,total]);
      now+=6; heading=total>=20;
    }
  }
  if(!heading)return {...tag,stop:'no-heading'};
  const e=envelope(mode);
  now+=6*Math.ceil(e.front/30);
  tag.front=[e.start,e.out,e.front];
  const passes=[];
  for(let phase=0;phase<5;phase++){
    const hp=party.map(p=>p.hp),proof=[],hits=[];
    let retained=true;
    const team=ids.map((id,i)=>({
      id,dex:profiles[i].stat[1],speed:profiles[i].speed,save:profiles[i].save[1],
      take(amount,k){
        hp[i]=Math.max(0,hp[i]-amount);
        if(material==='spell'&&id==='Wizard'&&amount){
          const save=face(seed,20,'outlook-concentration',k,id,0);
          retained=hp[i]>0&&save+profiles[i].save[2]>=Math.min(30,Math.max(10,amount>>1));
        }
        hits.push([k,i,amount,hp[i],retained]);
        return !hp[i]||!retained;
      },
      examine(k,feet,budget){
        assert.ok(feet===25&&budget===30);
        const d=face(seed,20,'west-sign',id);
        const total=Math.max(id==='Rogue'&&profiles[i].survivalTrained?10:1,d)+profiles[i].survival;
        proof.push([i,now+6*k,d,total]);
      }
    }));
    const x=traverse({seed,phase,mode,care:true,dash:true,search:withStaff},team);
    assert.equal(new Set(x.indices).size,team.length);
    const path=x.events.map(ev=>ev[1]==='spring'?[ev[0],-1,ev[3]]:[ev[0],ids.indexOf(ev[1]),...ev.slice(2)]);
    if(!phase)tag.steps=path;
    else assert.deepEqual(path,tag.steps);
    if(x.through)assert.ok(retained&&hp.every(t=>t>0));
    const exit=now+x.seconds;
    passes.push([x.through,exit,x.through?exit+120:null,hp,proof,hits]);
  }
  const debit=material==='spell'?party.find(a=>a.id==='Wizard').slots.slice():null;
  if(debit){debit[slot-1]--;assert.ok(debit[slot-1]>=0);}
  return {...tag,crossed,atCliff:now,passes,debit};
}
for(const q of JSON.parse(process.argv[2]))console.log(JSON.stringify(travel(q)));
