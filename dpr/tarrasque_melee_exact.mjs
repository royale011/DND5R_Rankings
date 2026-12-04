// Exact categorical hit/crit probabilities and integer damage convolution.
// The omitted tail (damage >= full HP) cannot return below the kill threshold.
import {readFileSync} from "node:fs";
const input=JSON.parse(readFileSync(0,"utf8")), hp=input.hp,ac=input.ac;
const dieCache=new Map(), packetCache=new Map(),actorCache=new Map();

function convolve(a,b,limit=Infinity) {
  const c=new Float64Array(Math.min(a.length+b.length-1,limit));
  for(let x=0;x<a.length && x<c.length;x++)if(a[x]) {
    const end=Math.min(b.length,c.length-x);
    for(let y=0;y<end;y++)if(b[y])c[x+y]+=a[x]*b[y];
  }
  return c;
}
function pool(pools,crit) {
  const k=JSON.stringify([pools,crit]);
  if(dieCache.has(k))return dieCache.get(k);
  let p=[1];
  for(const [n,s,floor=1] of pools) {
    const die=new Float64Array(s+1);
    for(let v=1;v<=s;v++)die[Math.max(v,floor)]+=1/s;
    for(let i=0;i<n*(crit?2:1);i++)p=convolve(p,die);
  }
  dieCache.set(k,p);return p;
}
function packet(hit,crit,ink) {
  const key=JSON.stringify([hit.parts,hit.vorpal||false,crit,ink]);
  if(packetCache.has(key))return packetCache.get(key);
  const pcs=hit.parts.map(([kind,d,flat=0])=>[kind,d,flat]);
  if(crit && hit.vorpal)pcs.push(["vorpal",[],30]); // body too large; no instant beheading
  if(ink)pcs.push(["necrotic",[[4,6]],0]);
  const groups={};
  for(const [kind,d,flat] of pcs) {
    const g=groups[kind]??=[[],0];g[0].push(...d);g[1]+=flat;
  }
  let out=[1];
  for(const [kind,[d,flat]] of Object.entries(groups)) {
    if(input.immune.includes(kind))continue;
    const die=pool(d,crit), div=input.resist.includes(kind)?2:1;
    const next=new Float64Array(Math.floor((die.length-1+flat)/div)+1);
    for(let k=0;k<die.length;k++)next[Math.floor((k+flat)/div)]+=die[k];
    out=convolve(out,next);
  }
  const mean=out.reduce((a,x,i)=>a+x*i,0);
  // Skip impossible leading and trailing integer outcomes inside the hot loop.
  const mass=[];
  for(let i=0;i<out.length;i++)if(out[i])mass.push([i,out[i]]);
  const result={mean,mass};packetCache.set(key,result);return result;
}
function capped(p) {
  let deficit=0,survival=0;
  for(let i=0;i<p.length;i++){survival+=p[i];deficit+=(hp-i)*p[i];}
  return {cap:hp-deficit,kill:Math.max(0,Math.min(1,1-survival))};
}
function move(out,p,pr,damage) {
  for(const [d,c] of damage) {
    if(d>=hp)continue;
    const w=pr*c,end=Math.min(p.length,hp-d);
    for(let i=0;i<end;i++)out[i+d]+=w*p[i];
  }
}
function compute(a) {
  const key=JSON.stringify(a);if(actorCache.has(key))return actorCache.get(key);
  // Remaining tattoo charges, remaining boon, and the real previous miss.
  const code=(charges,boon,miss)=>charges*4+(boon?2:0)+(miss?1:0);
  let states=new Map();
  states.set(code(a.ink?10:0,a.boon,false),{p:Float64Array.of(1),weight:1});
  let raw=0,hits=0,crits=0;
  for(const e of a.attacks) {
    const next=new Map();
    for(const [s,state] of states) {
      const charges=s>>2,boon=Boolean(s&2),prior=Boolean(s&1);
      const adv=!e.forgo && (a.adv || (a.studied && prior));
      const base=Math.max(.05,Math.min(.95,(21+e.bonus-ac)/20));
      const h=adv?1-(1-base)**2:base,crit=adv?.0975:.05;
      for(const [outcome,pr] of [["miss",1-h],["hit",h-crit],["crit",crit]]) {
        if(!pr)continue;
        const corrected=outcome==="miss" && boon,okay=outcome!=="miss" || corrected;
        const isCrit=outcome==="crit",charge=Boolean(okay && e.ink && charges>0);
        const to=code(charges-Number(charge),boon&&!corrected,a.studied&&!okay);
        if(!next.has(to))next.set(to,{p:new Float64Array(hp),weight:0});
        const dest=next.get(to),w=state.weight*pr;dest.weight+=w;
        if(okay) {
          const part=packet(e,isCrit,charge);
          raw+=w*part.mean;hits+=w;crits+=w*Number(isCrit);
          move(dest.p,state.p,pr,part.mass);
        } else {
          const d=e.graze||0;raw+=w*d;move(dest.p,state.p,pr,[[d,1]]);
        }
      }
    }
    states=next;
  }
  const total=new Float64Array(hp);
  let weight=0;
  for(const v of states.values()){
    weight+=v.weight;
    for(let i=0;i<v.p.length;i++)total[i]+=v.p[i];
  }
  if(Math.abs(weight-1)>1e-10)throw new Error("attack outcome weights do not sum to one");
  const result={raw,hits,crits,p:total,...capped(total)};
  actorCache.set(key,result);return result;
}
const stats=[];
for(const case_ of input.cases) {
  const own=compute(case_.own), unit=case_.unit?compute(case_.unit):null;
  const combined=unit?capped(convolve(own.p,unit.p,hp)):own;
  stats.push({raw:own.raw+(unit?.raw||0),cap:combined.cap,kill:combined.kill,
    ownRaw:own.raw,ownCap:own.cap,ownKill:own.kill,unitRaw:unit?.raw||0,
    unitCap:combined.cap-own.cap,ownHits:own.hits,unitHits:unit?.hits||0,
    ownCrit:own.crits,unitCrit:unit?.crits||0});
}
process.stdout.write(JSON.stringify(stats));
