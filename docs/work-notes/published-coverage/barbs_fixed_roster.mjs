/* Expand the actual four seats, including source-conditioned paid fourth-seat Bard choices. */
import fs from 'node:fs';
import zlib from 'node:zlib';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import crypto from 'node:crypto';
const root=path.resolve(process.argv[2]),engine=path.join(root,'parity/engines/f756531312ea179d91');
const {Actor,commoner,prepareProfiles}=await import(pathToFileURL(path.join(engine,'tier-adventure-days/trial/actors.mjs')));
const {readyCombat}=await import(pathToFileURL(path.join(engine,'tier-adventure-days/trial/combat.mjs')));
const groups={official:path.join(root,'barbs/inputs-annotated/official'),production:path.join(root,'parity/production'),
  shelves:path.join(root,'parity/shelves'),selective:path.join(root,'parity/selective'),pack316:path.join(root,fs.existsSync(path.join(root,'warlord-pack-316-current'))?'warlord-pack-316-current':'warlord-pack-316')};
const unpack=p=>JSON.parse(zlib.gunzipSync(fs.readFileSync(p)));
function enc(x){
  if(x===undefined)return '<undefined>';
  if(x instanceof Set)return [...x].map(enc);
  if(x instanceof Map)return [...x].map(([k,v])=>[k,enc(v)]);
  if(Array.isArray(x))return x.map(enc);
  if(x&&typeof x==='object')return Object.fromEntries(Object.entries(x).sort(([a],[b])=>a.localeCompare(b,'en')).map(([k,v])=>[k,enc(v)]));
  return x;
}
const digest=x=>crypto.createHash('sha256').update(JSON.stringify(enc(x))).digest('hex');
const fq=x=>Math.round(x*1e14)/1e14;
const knownNames=['shortBook','longBook','releasable','known','free','mastery','arcanum','flex','prepared','ritual'];
const cfg={};for(const [g,base] of Object.entries(groups)){
 const w=unpack(path.join(base,'world.json.gz'));w.clericSet=new Set(w.clericList);w.window=[...w.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0),1,1,1,1];w.sccBarbsMode='on';cfg[g]=w;
}
const dest=path.join(root,'barbs/fixed-roster');fs.mkdirSync(dest,{recursive:true});
const main=process.argv[3]?process.argv[3].split(',').map(Number):Array.from({length:20},(_,k)=>k+1);
for(const lv of main){
 const ownCache=new Map();
 const held={};for(const [g,base] of Object.entries(groups)){const f=path.join(base,'level-'+lv+'.json.gz');if(!fs.existsSync(f))continue;
  const d=unpack(f),keys=Object.keys(d.families).filter(k=>['Ref','Bard','Artificer','Barbarian','Cleric','Druid','Fighter','Monk','Paladin','Ranger','Rogue','Sorcerer','Warlock','Wizard'].includes(k));
  const ids=new Set(keys.flatMap(k=>d.families[k].flat(2).flatMap(([ids,w])=>w>0?ids:[])));
  held[g]={families:Object.fromEntries(keys.map(k=>[k,d.families[k]])),gear:d.gearWeights,raw:Object.fromEntries([...ids].map(i=>[i,d.profiles[i]])),w:cfg[g],pp:new Map()};
 }
 const tier=Number(lv>=5)+Number(lv>=11)+Number(lv>=17),rows=[],patterns=new Map(),causes=[];
 function get(g,kind,id,di,win){
   const k=[g,kind,id,di,win].join('|');if(ownCache.has(k))return ownCache.get(k);
   const ctx=held[g],raw=ctx.raw[id];if(!ctx.pp.has(id)){const A=prepareProfiles([raw],ctx.w)[0];readyCombat(A);ctx.pp.set(id,A);}
   let p=ctx.pp.get(id);if(['Guard','Guide'].includes(kind)){p=commoner(p,kind);readyCombat(p);}
   const a=new Actor(p,ctx.w,di,win,0),prop={},values={};
   for(const [n,v] of Object.entries(p)){
     if(['plans','barbsPayment','barbsSource','offense'].includes(n))continue;
     prop[n]=digest(v);if(knownNames.includes(n))values[n]=enc(v);
   }
   prop.prepared=digest(a.prepared);values.prepared=enc(a.prepared);
   prop.preparedArcanum=digest(a.arcanum);
   const armed=a.prepared.has('Silvery Barbs')||p.free.has('Silvery Barbs')||p.mastery.has('Silvery Barbs')||a.arcanum.has('Silvery Barbs')||p.gear.has('sccEnspelledStaff');
   const v={armed,prop,values,h:digest(prop)};ownCache.set(k,v);return v;
 }
 function member(g,key,job,gear,win,di,u){
   let t=0,candidates;for(const [ids,p] of held[g].families[key][win][gear]){t+=p;candidates=ids;if(u<t)break;}
   if(candidates.length!==1){const s=held[g].raw[candidates[0]].short;if(['Armorer','Land','Stars'].includes(s))throw Error('base form unexpected');}
   return get(g,job,candidates[0],di,win);
 }
 for(const target of Object.keys(held).filter(k=>k!=='official')){
  for(const [job,key] of [['Ref','Ref'],['Guard','Ref'],['Guide','Ref'],['Bard','Bard'],...Object.keys(held.official.families).filter(k=>!['Ref','Bard'].includes(k)).map(k=>['primary:'+k,k])]){
   if(!held[target].families[key])continue;
   for(let di=5*tier;di<5*tier+5;di++)for(let win=0;win<4;win++)for(let g=0;g<4;g++){
    const refFamily=key==='Ref';
    const cs=new Set([0,1]);if(!refFamily)for(const src of ['official',target]){let x=0;for(const [,w] of held[src].families[key][win][g]){x=fq(x+w);if(x>0&&x<1)cs.add(x);}}
    const points=[...cs].sort((a,b)=>a-b);
    let old=0,cur=0,changed=0;const diff={};
    for(let j=0;j<points.length-1;j++){
      const span=points[j+1]-points[j],u=refFamily?0:(points[j]+points[j+1])/2;
      const x=member('official',key,job,g,win,di,u),y=member(target,key,job,g,win,di,u);
      if(x.armed)old+=span;if(y.armed)cur+=span;if(x.h===y.h)continue;changed+=span;
      for(const k of new Set([...Object.keys(x.prop),...Object.keys(y.prop)])){
        if(x.prop[k]===y.prop[k])continue;diff[k]=(diff[k]??0)+span;
        if(x.values[k]&&y.values[k]){
          const sign=JSON.stringify([k,x.values[k],y.values[k]]);
          if(!patterns.has(sign))patterns.set(sign,{n:patterns.size,name:k,off:x.values[k],pub:y.values[k]});
          if(win===held.official.w.window[di]&&held.official.gear[g]>0){
            const onlyOff=x.values[k].filter(v=>!y.values[k].includes(v));
            const onlyPublished=y.values[k].filter(v=>!x.values[k].includes(v));
            causes.push([target,job,lv,di,win,g,points[j],points[j+1],k,onlyOff,onlyPublished,
                !onlyOff.length&&!onlyPublished.length,patterns.get(sign).n]);
          }
        }
      }
    }
    rows.push([target,job,lv,di,win,g,Number(win===held.official.w.window[di]),held.official.gear[g],held[target].gear[g],fq(old),fq(cur),fq(changed),diff]);
   }
  }
 }
 const output={level:lv,rows,patterns:[...patterns.values()],causes,groups:Object.keys(held)};
 fs.writeFileSync(path.join(dest,'L'+lv+'.json.gz'),zlib.gzipSync(JSON.stringify(output),{level:4}));console.log('L'+lv,output.groups.join(','),rows.length);
}
