import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import zlib from 'node:zlib';
import {mix,commoner,prepareProfiles} from './actors.mjs';
import {Day} from './actions.mjs';
import {usesOf,jointUses} from './spell-usage.mjs';
import {readyCombat,setup} from './combat.mjs';
import {earlyScenes} from './scenes.mjs';
import {settingDay} from '../../published-coverage/setting_days.mjs';
import {bindShelves} from '../../published-coverage/spell_permissions.mjs';
import {highScenes,outsideScenes} from './high.mjs';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../..');
const cache=path.resolve(process.env.DND5R_TRIAL_CACHE||path.join(root,'tmp','tier-adventure-days'));
const read=n=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(cache,n))));
const w=read('world.json.gz');w.clericSet=new Set(w.clericList);
w.window=[...w.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0),1,1,1,1];
const scenes=[...earlyScenes,...highScenes,...outsideScenes];
const tiers=l=>l<5?0:l<11?1:l<17?2:3;
const budgets=[.6,.6,.6,.6];
const args=Object.fromEntries(process.argv.slice(2).map(x=>x.split('=')));
globalThis.trackHolyNova=['nova','guardians'].includes(args.usage);
const n=Number(args.n||1024),screen=Number(args.screen||48),seed=Number(args.seed||870251);
const condition=args.condition||'center';
const folder=path.join(cache,args.run||'central');
fs.mkdirSync(folder,{recursive:true});
const anchors={0:4,1:9,2:12,3:20};
function stratified(r,j,salt){
  // Randomized Latin strata in dyadic blocks. Pair the weights across alternatives
  // and with the counterfactual on the exact same gear and scene.
  const b=r>>>6,pos=r&63;
  const perm=mix(salt^Math.imul(b+1,j+971));
  return (((pos*(1+2*(perm&31))+(perm>>>6))&63)+mix(perm^Math.imul(pos+1,7919))/4294967296)/64;
}
function selected(rows,u){
  let sum=0;for(const [ids,x] of rows){sum+=x;if(u<sum)return ids;}return rows.at(-1)[0];
}
function scoreMode(p,day){
  // Only forms that can be changed before the mission are offered together.
  if(p.short==='Stars')return (day%5===2||day===13?p.mode==='龙':day===15?p.mode==='圣杯':p.mode==='弓')?2:0;
  if(p.short==='Armorer')return (day%5===2||day===18?p.mode==='潜入':p.mode==='守护')?2:0;
  if(p.short==='Land')return Number([...p.known].some(x=>['Wall of Stone','Web','Fireball','Invisibility'].includes(x)));
  return p.ac*.005+p.speed*.001;
}
function level(lv){
 const data=read('level-'+lv+'.json.gz');bindShelves(data,w);const pp=prepareProfiles(data.profiles,w);for(const p of pp)readyCombat(p);
 const keyset=args.keys?args.keys.split('|'):Object.keys(data.families);
 const t=tiers(lv),days=args.days?args.days.split(',').map(Number):[0,1,2,3,4].map(i=>5*t+i);
 if(!args.days&&anchors[t]===lv)days.push(20+t);
 const helperCache=new Map(), choiceCache=new Map();
 const results=[];const available=new Map();
 function members(key,di,gear,u){
   const win=w.window[di];const rows=data.families[key][win][gear];
   const ids=selected(rows,u);if(ids.length===1)return pp[ids[0]];
   const k=di+':'+ids.join('.');if(!choiceCache.has(k))choiceCache.set(k,
     pp[ids.reduce((a,b)=>scoreMode(pp[b],di)>scoreMode(pp[a],di)?b:a)]);
   return choiceCache.get(k);
 }
 function frame(di,r,s){
   const random=mix(s^Math.imul(lv,2971215073)^Math.imul(di+1,805459861));
   let gear=0,acc=data.gearWeights[0];const u=stratified(r,7,random);
   while(gear<3&&u>=acc)acc+=data.gearWeights[++gear];
   const ref=members('Ref',di,gear,0), hKey=di+','+gear;
   if(!helperCache.has(hKey)){
     const pair=['Guard','Guide'].map(job=>commoner(ref,job));pair.forEach(readyCombat);helperCache.set(hKey,pair);
   }
   const freeWeapon=gear>0&&(t===3||t===2&&gear!==2);
   const enchanted=freeWeapon&&(condition==='open'||condition!=='rush'&&stratified(r,31,random^0xd1570651)<.5);
   return {gear,ref,helpers:helperCache.get(hKey),enchanted,actorU:stratified(r,131,random^0xba71b451),
     bard:members(args.bard||'Bard',di,gear,stratified(r,47,random^0x6d2b79f5)),seed:mix(random^Math.imul(r+1,0x9e3779b1))};
 }
 function sample(p,di,shell,policy,f){
   const party=[p,f.helpers[0],f.helpers[1],shell?f.bard:f.ref];
   if(condition==='bookFive'&&di===15)party.push(f.helpers[0]);
   const day=new Day(w,party,lv,di,policy,condition,f.seed);
   for(const a of day.party){a.magicPrimary=f.enchanted;setup(a);}
   const [h,c,j1,j2,both]=args.setting?settingDay(day,args.setting):scenes[di](day);
   const mass=di<20?w.cards[di].combat_points/100:budgets[t];
   const value=mass*h+(1-mass)*c;
   if(!Number.isFinite(value)||value<0||value>1.00000001)throw Error('invalid '+[lv,di,p.cls,h,c,value]);
   const metrics=[value,h,c,j1,j2,both,day.rests,day.party[0].spent,day.party[0].surgesUsed,day.jobs||0,day.gates||0,Number(day.damaged||0),Number(day.ring||0)];
   if(globalThis.trackHolyNova){const uses=usesOf(day.party[0]);metrics.push(Number(uses>0),uses);}
   if(args.usage==='guardians')metrics.push(jointUses(day.party[0]));
   return metrics;
 }
 for(const di of days){
   const plans=new Map();const confirm=Array.from({length:n},(_,i)=>frame(di,i,seed));
   const pilots=Array.from({length:screen},(_,i)=>frame(di,i,Number(args.train||290117)));
   const equivalent=new Map();
   for(const k of ['Ref',...keyset.filter(x=>x!=='Ref')]){
     const signature=JSON.stringify(data.families[k][w.window[di]]);
     if(!equivalent.has(signature))equivalent.set(signature,k);
     available.set(k,equivalent.get(signature));
   }
   const shells=args.shells?args.shells.split(',').map(Number):[0,1];
   if(shells.some(s=>s!==0&&s!==1)||new Set(shells).size!==shells.length)throw Error('invalid party shell');
   for(const shell of shells){
     const saved=new Map();
     for(const key of ['Ref',...keyset.filter(x=>x!=='Ref')]){
       const same=available.get(key);
       if(same!==key){results.push({...saved.get(same),key,inherit:same});continue;}
       let pol;
       if(args.policies){
         const file=path.join(cache,args.policies,'level-'+lv+'.json.gz');
         if(!plans.has(file)){const raw=JSON.parse(zlib.gunzipSync(fs.readFileSync(file)));plans.set(file,new Map(raw.rows.map(r=>[[r.key,r.day,r.shell].join('|'),r.policy])));}
         pol=plans.get(file).get([key,di,shell].join('|'));
         if(pol===undefined)throw Error('missing policy '+key+' '+di);
       }else{
         let best=-Infinity;pol=0;
         for(let policy=0;policy<4;policy++){
           let s=0;for(const f of pilots)s+=sample(members(key,di,f.gear,f.actorU),di,shell,policy,f)[0];
           if(s>best+1e-10){best=s;pol=policy;}
         }
       }
       let sums=new Array(args.usage==='guardians'?16:globalThis.trackHolyNova?15:13).fill(0);let sq=0,refvalues=new Float64Array(n),bins=new Float64Array(8);
       for(let j=0;j<n;j++){
         const f=confirm[j];const vals=sample(members(key,di,f.gear,f.actorU),di,shell,pol,f);
         for(let k=0;k<vals.length;k++)sums[k]+=vals[k];
         refvalues[j]=vals[0];
         const g=vals[0]-(key==='Ref'?vals[0]:saved.get('Ref').v[j]);sq+=g*g;bins[j%8]+=g;
       }
       const means=sums.map(x=>x/n);
       const baseline=key==='Ref'?means:saved.get('Ref').means;
       const gain=means[0]-baseline[0];
       const row={key,lv,day:di,shell,policy:pol,means,gain,se:Math.sqrt(Math.max(0,sq/n-gain*gain)/(n-1)),
         blocks:Array.from(bins,x=>x/(n/8))};
       saved.set(key,key==='Ref'?{...row,v:refvalues}:row);results.push(row);
     }
   }
 }
 const name=path.join(folder,'level-'+lv+'.json.gz');
 fs.writeFileSync(name+'.tmp',zlib.gzipSync(JSON.stringify({n,screen,seed,condition,rows:results}),{level:3}));
 fs.renameSync(name+'.tmp',name);
 console.log('level '+lv+' '+results.length+' paired subject/day/shell rows');
}
for(const lv of (args.levels||'1').split(',').map(Number))level(lv);
