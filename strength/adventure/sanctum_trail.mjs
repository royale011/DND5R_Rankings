// Paid, narrow continuation. No danger-free fallback route is inferred for
// parties unable to carry out this particular group Invisibility approach.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {envelope,traverse} from './continuity_field.mjs';
import {face} from './outpost_gate.mjs';
import {bound,room,malaina,neighbors,same,distance} from './outlook_geometry.mjs';

const {cards}=JSON.parse(readFileSync(new URL('./sanctum_inputs.json',import.meta.url)));
const sig=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const key=p=>p.join(',');
const start=[[ -3,0],[-2,-1],[-2,1],[-1,0]];
const path=[
  [[-3,-1],[-2,-1],[-1,-1],[0,-1],[0,0]],
  [[-1,-1],[0,-1],[0,0]],
  [[-1,1],[0,1],[0,0]],[[0,0]]
];
const detour=[[-3,-1],[-3,-2],[-2,-2],[-1,-2],[-1,-1]];

export function observe(seed,mode,crew,seconds,answer=true,track=false){
  const at=start.slice(),names=crew.map(p=>p.id);
  const wizard=crew[3],team=crew.map(p=>cards[p.id]);
  let elapsed=seconds;
  const move=(i,dest)=>{
    assert.ok(bound(room,dest)&&neighbors(at[i],room).some(a=>same(a,dest))
      &&!at.some(a=>a&&same(a,dest)));
    at[i]=dest;elapsed+=1;
  };
  assert.ok(new Set(names).size===4&&team.every(c=>c.level===18&&c.speed===30)&&
    crew.every((a,i)=>a.hp>0&&!a.dead&&a.hp<=team[i].hp));
  assert.ok(at.every(p=>bound(room,p))&&new Set(at.map(key)).size===4);
  // Common language and a fixed, quiet briefing area. Ask only when she
  // has come back and the party has seen her distress. Stay for the reply.
  const listeners=at.map((p,i)=>[i,distance(p,malaina)])
    .filter(([,d])=>d<=10).map(([i])=>names[i]);
  const secret=answer&&listeners.includes(names[2])?listeners:[];
  if(secret.length)elapsed+=13;
  const base={secret,atReply:elapsed};
  const slot=wizard.slots.findIndex((v,i)=>v>0&&i>=4);
  if(wizard.id!=='Wizard'||slot<0)return {...base,stop:'no-group-spell'};
  assert.equal(cards.Wizard.abilities.Invisibility,'native');
  for(const to of detour)move(0,to);
  assert.ok(at.every(p=>Math.max(...p.map((v,i)=>Math.abs(v-at[3][i])))<=1));
  const paid=wizard.slots.slice();
  paid[slot]--; elapsed+=6;
  const expires=elapsed+3600;
  for(const to of [...detour.slice(0,-1).reverse(),start[0]])move(0,to);
  const attempts=[],hidden=[];
  for(const [i,c] of team.entries()){
    let n=0,result;
    do {
      n++;
      const d=face(seed,20,'outlook-hide',names[i],n);
      result=Math.max(d,c.cls==='Rogue'&&c.trained?10:1)+c.stealth;
    } while(n<100&&result<15);
    attempts.push(n); hidden.push(result);
  }
  elapsed+=6*Math.max(...attempts);
  Object.assign(base,{slot:slot+1,remaining:paid,hidden,attempts,expires});
  if(hidden.some(v=>v<15))return {...base,stop:'cover-unresolved'};
  // Preserve the spellcaster's position in the file. With no Rogue the
  // Cleric leads. A failure to hear the battle is not a known failed roll.
  const order=names[1]==='Rogue'?[1,3,2,0]:[2,3,1,0];
  let heading=false;
  const checks=[];
  for(const [j,i] of order.entries()){
    for(const p of path[i])move(i,p);
    at[i]=null;
    elapsed+=2+4-j; // cross, land, walk to the unoccupied lip cell
    if(!heading){
      const die=face(seed,20,'outlook-heading',...(j?[names[i]]:[]));
      const value=Math.max(die,names[i]==='Rogue'&&team[i].alertSkill?10:1)+team[i].perception;
      elapsed+=6;
      heading=value>=20;
      checks.push([names[i],die,value]);
    }
  }
  base.checks=checks;
  if(!heading)return {...base,stop:'direction-open'};
  elapsed+=6*Math.ceil(envelope(mode).front/30);
  assert.ok(elapsed<expires);
  function travel(fast){
  const phases=[];
  const evidence=[];
  for(let phase=0;phase<5;phase++){
    const hp=crew.map(p=>p.hp),damage=[];
    let veil=true;
    const prints=[];
    const field=order.map(i=>({
      id:names[i],dex:team[i].stat[1],speed:team[i].speed,save:team[i].save[1],
      examine(k,feet,budget){
        // Prearranged individual checks on the way down. No communication
        // assumed through wind. This sightline is a separate test condition.
        assert.ok(feet<=30 && budget===30);
        const die=face(seed,20,'west-sign',names[i]);
        const total=Math.max(die,names[i]==='Rogue'&&team[i].survivalTrained?10:1)+team[i].survival;
        prints.push([names[i],elapsed+6*k,feet,die,total]);
      },
      take(amount,k){
        const old=hp[i];
        hp[i]=Math.max(0,old-amount);
        let d=null;
        if(i===3&&amount&&veil){
          d=face(seed,20,'outlook-concentration',k,names[i],0);
          veil=hp[i]>0&&d+team[i].save[2]>=Math.min(30,Math.max(10,amount>>1));
        }
        damage.push([k,names[i],old,amount,hp[i],d,veil]);
        return !hp[i]||!veil;
      }
    }));
    const r=traverse({mode,seed,phase,care:fast,dash:fast,search:track},field);
    const end=elapsed+r.seconds+(r.through?120:0);
    if(r.through)assert.ok(end<expires&&veil&&hp.every(x=>x>0));
    if(track)evidence.push(prints);
    phases.push([r.through,end,hp,damage,sig([r.events,r.indices,r.initiative])]);
  }
  if(track)base[fast?"tracks":"walkTracks"]=evidence;
  return phases;
  }
  const phases=travel(true),walk=travel(false);
  return {...base,entry:elapsed,order:order.map(i=>names[i]),phases,walk};
}

if(process.argv[1]?.endsWith("sanctum_trail.mjs")&&process.argv[2]){
  for(const q of JSON.parse(process.argv[2])){
    const t=observe(q.seed,q.mode,q.crew,q.seconds,true,q.track);
    console.log(JSON.stringify({witness:q.witness,...t}));
  }
}
