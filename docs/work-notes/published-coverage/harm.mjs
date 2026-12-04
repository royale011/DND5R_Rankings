/* Raw, paired, book-legal action samples on the formal target HP/AC/save panels. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import {Dice,mix,prepareProfiles} from '../tier-adventure-days/trial/actors.mjs';
import {Day} from '../tier-adventure-days/trial/actions.mjs';
import {setup,readyCombat,offense,attackRoll,reduceHP} from '../tier-adventure-days/trial/combat.mjs';
import {encounterPets,companionTurn} from './companions.mjs';
import * as wl from './warlord_runtime.mjs';
import {bindShelves} from './spell_permissions.mjs';
import {finishCommandedTurn} from './commanded_turn.mjs';
import {endTurn} from '../tier-adventure-days/trial/healing.mjs';
import * as parity from './parity_actions.mjs';
import {advanceBarbs,barbsAvailable,barbsTurn} from '../tier-adventure-days/trial/barbs.mjs';
import {sccRollEligible} from './barbs_roll_subject.mjs';
const a=Object.fromEntries(process.argv.slice(2).map(s=>s.split('=')));
const root=process.env.DND5R_TRIAL_CACHE;const n=Number(a.n||512);const seed=Number(a.seed||1639701);
const read=name=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,name))));
const world=read('world.json.gz'), targets=JSON.parse(fs.readFileSync(path.join(root,'targets.json'),'utf8'));
world.clericSet=new Set(world.clericList);world.window=Array(25).fill(0);
function choose(draw,u){let p=0;for(const [ids,w] of draw){p+=w;if(u<p)return ids[0];}return draw.at(-1)[0][0];}
function battle(p,ref,lv,lane,target,spend,range,key){
  const close=lane.startsWith('close'),area=lane.endsWith('aoe'),rounds=lane.endsWith('sustained')?3:1;
  const f={name:'DPR target',cr:Number(target.cr)||0,type:'monstrosity',ac:target.ac,hp:target.hp,save:Object.values(target.saves),immune:[],resist:[],condition:[],mr:false,lr:0};
  const day=new Day(world,[p,ref,ref,ref],lv,0,spend?1:2,'center',key);
  const actor=day.party[0],ch=p.publication?.chassis;
  // Other party seats witness positioning. They neither attack nor contribute resources.
  day.combatReach=range;day.battleIds=[0];day.publicParty=!!p.publication;day.recordArea=area;
  day.canBarb=barbsAvailable(actor);
  if(day.canBarb){day.sccDistances=new Map([[0,range]]);day.sccRollEligible=sccRollEligible;}
  if(!spend){
    // Ordinary resources must support two three-round encounters. Divisible charges
    // split evenly in expectation; a single daily use is not guaranteed in both.
    const half=v=>Math.floor(v/2)+((v%2)&&((key>>>3)&1)?1:0);
    actor.slots=actor.slots.map(half);
    for(const r of ['rages','wild','inspire','focus','channel','surge','lay'])actor[r]=half(actor[r]);
    if(ch?.psi)actor.special.pubUsed.psi=ch.psi-half(ch.psi);
    if(actor.di&&((key>>>3)&1)===0)actor.di=false;
    parity.reserveNormal(actor,half);
    if(p.publication?.magusSurge&&((key>>>3)&1)===0)actor.used.add('long/Lesser Spell Surge');
  }
  if(ch?.pet){actor.special.summoned=!!((key>>>8)&1)&&(!ch.ancient||ch.transportStatue);}
  const ledger={self:0,body:0};
  const foes=Array.from({length:target.count},()=>({m:f,hp:f.hp,lr:0,stopped:0,reactions:0,sight:true,nearParty:close,lossLedger:ledger}));
  parity.bind(day,foes,[0],{newEncounter:true,rounds,spacing:area?5:undefined,urgent:!!spend});
  const pets=day.publicParty?encounterPets(day,{ids:[0],reach:range},day.r):[];
  if(day.warlordActive)wl.beginEncounter(day,[0]);
  const ownerInit=pets.some(x=>x.kind==='wolf')?day.rd[0].die(20)+p.stat[1]:0;
  let effective=0,body=0;
  for(let r=0;r<rounds;r++){
    const alive=foes.filter(e=>e.hp>0);if(!alive.length)break;
    day.at++;day.areaAttempted=false;
    const earlierPet=day.canBarb&&pets.some(pet=>pet.kind==='wolf'&&pet.init>ownerInit);
    if(!earlierPet)actor.round();
    if(day.warlordActive)wl.setTurn(day,0,r+1);
    if(day.canBarb){advanceBarbs(day,6);barbsTurn(day,0);}
    const before=foes.map(e=>e.hp),previousBody=ledger.body;
    const assist={attack:attackRoll,damage:(e,hp,ty)=>reduceHP(e,hp,ty,'body')};
    for(const pet of pets)if(pet.kind==='wolf'&&pet.init>ownerInit){
      if(day.canBarb)barbsTurn(day,pet);
      companionTurn(day,pet,alive,assist,'own');
    }
    if(earlierPet)actor.round();
    if(day.canBarb)barbsTurn(day,0);
    const available=alive.filter(e=>e.hp>0);
    if(available.length)offense(day,0,available,close,{round:r+1,urgent:!!spend,ally:true,noSurge:!spend});
    if(ch?.pet){
      if(day.canBarb)barbsTurn(day,'commanded companion');
      finishCommandedTurn(day,0,foes,assist);
      if(day.canBarb)barbsTurn(day,0);
    }
    if(actor.p.publication?.parity?.hound)parity.hound.freeBite(day,0,foes,{attack:attackRoll,damage:reduceHP});
    for(const pet of pets)if(pet.kind==='wolf'&&pet.init<=ownerInit){
      if(day.canBarb)barbsTurn(day,pet);
      companionTurn(day,pet,foes,assist,'own');
    }
    endTurn(actor);
    const lost=foes.map((x,i)=>before[i]-x.hp);
    if(!area||day.areaAttempted||lost.filter(x=>x>0).length>=2){effective+=lost.reduce((a,b)=>a+b,0);body+=ledger.body-previousBody;}
  }
  const denom=f.hp*target.count*rounds;return [effective/denom,body/denom];
}
function level(lv){
  const raw=read('level-'+lv+'.json.gz');bindShelves(raw,world);const pp=prepareProfiles(raw.profiles,world);pp.forEach(readyCombat);
  let keys=a.keys?a.keys.split('|'):Object.keys(raw.families);const all=[];
  const funding={},observed=[],audit=raw.personalReference;
  if(audit){
    const ordinary=pp[raw.families.Ref[0][0][0][0][0]],seen=new Map();
    const paid=(i)=>{
      if(!seen.has(i)){
        const p=pp[i],candidate=new Day(world,[p,ordinary,ordinary,ordinary],lv,0,1,'center',73199);
        seen.set(i,barbsAvailable(candidate.party[0]));
      }
      return seen.get(i);
    };
    for(const k of keys){
      funding[k]=raw.families[k][0][0].reduce((mass,[ids,weight])=>mass+(paid(ids[0])?weight:0),0);
    }
    const always=new Set(audit.always);keys=keys.filter(k=>always.has(k)||funding[k]>0);
  }
  const lanes=Object.keys(targets[String(lv)]);
  for(let laneId=0;laneId<lanes.length;laneId++){
    const lane=lanes[laneId],target=targets[lv][lane],seen=new Map(),proofs=new Map();
    const foo=raw.families.Ref[0][0][0][0][0],ref=pp[foo];
    for(const k of keys){
      // Compare classes before any magic item or external help. Includes fixed ASIs,
      // spell choices, source-granted assets and preconditions.
      const draw=raw.families[k][0][0];
      const sig=JSON.stringify(draw);if(seen.has(sig)){
        all.push([k,lane,...seen.get(sig)]);if(audit)observed.push([k,lane,...proofs.get(sig)]);continue;
      }
      const vals=[0,0],samples=[0,0],bodies=[0,0];
      const counts=[[0,0,0],[0,0,0]];let active=0;
      if(audit)world.barbsTrace=(kind,v)=>{
        if(kind==='cast'&&v.caster===0){counts[active][0]++;if(v.changed)counts[active][1]++;}
        if(kind==='spent-advantage'&&v.who===0)counts[active][2]++;
      };
      for(let j=0;j<n;j++){
        const z=mix(seed^Math.imul(lv+1,36007)^Math.imul(1+laneId,67897)^Math.imul(j+1,0x9e3779b1));
        const u=((j%64)+((z>>>5)%1024)/1024)/64;const p=pp[choose(draw,u)];
        const range=lane.startsWith('close')?5:((mix(z^92317)/4294967296)<.35?60:20);
        for(let pay=0;pay<=1;pay++){
          active=pay;
          const [d,b]=battle(p,ref,lv,lane,target,pay,range,z);bodies[pay]+=b/n;
          vals[pay]+=d/n;samples[pay]+=d*d/n;
        }
      }
      // Report each policy. A card can keep the ordinary itinerary with a full pool.
      if(vals[1]<vals[0]){vals[1]=vals[0];bodies[1]=bodies[0];samples[1]=samples[0];}
      const row=[...vals,...samples.map((q,i)=>Math.sqrt(Math.max(0,q-vals[i]**2)/n)),vals[0]-bodies[0],bodies[0],vals[1]-bodies[1],bodies[1]];
      seen.set(sig,row);all.push([k,lane,...row]);
      if(audit){proofs.set(sig,counts.flat());observed.push([k,lane,...counts.flat()]);}
    }
  }
  const dest=path.join(root,a.folder||'harm');fs.mkdirSync(dest,{recursive:true});const name=path.join(dest,'level-'+lv+'.json.gz');
  const packet=audit?{lv,n,seed,all,funding,observed,parentShares:audit.shares}:{lv,n,seed,all};
  fs.writeFileSync(name+'.tmp',zlib.gzipSync(JSON.stringify(packet)));fs.renameSync(name+'.tmp',name);
  console.log('L'+lv+' source damage rows '+all.length);
}
for(const lv of a.levels.split(',').map(Number))level(lv);
