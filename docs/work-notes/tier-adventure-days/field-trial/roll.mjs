import fs from 'node:fs';
import zlib from 'node:zlib';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {mix,prepareProfiles} from '../trial/actors.mjs';
import {result,windowFor,lockFields} from './jobs.mjs';
import {bindShelves} from '../../published-coverage/spell_permissions.mjs';
const here=path.dirname(fileURLToPath(import.meta.url));
const cache=path.resolve(process.env.DND5R_TRIAL_CACHE||path.join(here,'../../../../tmp/tier-adventure-days'));
const read=n=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(cache,n))));
const world=read('world.json.gz');world.field=JSON.parse(fs.readFileSync(path.join(here,'field-settings.json'),'utf8'));
world.window=[0];world.clericSet=new Set(world.clericList);
const args=Object.fromEntries(process.argv.slice(2).map(a=>a.split('=')));
globalThis.trackHolyNova=args.usage==='nova';
world.publishedSetting=args.setting||'';
const n=Number(args.n||1024),screen=Number(args.screen||64),seeds=[1512201,8804107],training=492713;
const dest=path.join(cache,args.folder||'field-final');fs.mkdirSync(dest,{recursive:true});
function pickRow(weights,roll){let s=0;for(let i=0;i<weights.length;i++){s+=weights[i];if(roll<s)return i;}return weights.length-1;}
function uniform(sample,seed,salt){
  const b=sample>>>6,pos=sample&63,perm=mix(seed^Math.imul(b+1,salt));
  return (((pos*(1+2*(perm&31))+(perm>>>6))&63)+mix(perm^Math.imul(pos+1,7919))/4294967296)/64;
}
function modeChoice(p,id){
  if(p.short==='Stars')return id<3?(p.mode==='圣杯'?2:0):p.mode==='龙'?2:0;
  if(p.short==='Armorer')return id>=12?(p.mode==='潜入'?2:0):p.mode==='守护'?2:0;
  if(p.short==='Land')return ['Fly','Invisibility','Wall of Stone','Web'].filter(n=>p.known.has(n)).length;
  return p.ac*.005+p.speed*.001;
}
function doLevel(lv){
 const raw=read('level-'+lv+'.json.gz');bindShelves(raw,world);const p=prepareProfiles(raw.profiles,world);
 const keys=args.keys?args.keys.split('|'):Object.keys(raw.families);
 if(!keys.includes('Ref'))keys.unshift('Ref');
 const t=lv<5?1:lv<11?2:lv<17?3:4;
 const data=[];
 const fields=args.fields?args.fields.split(',').map(Number):world.field.fields.map((_,i)=>i);
 if(new Set(fields).size!==fields.length||fields.some(i=>!Number.isInteger(i)||i<0||i>=world.field.fields.length))throw Error('invalid field selection');
 for(const id of fields)for(let c=0;c<2;c++){
   const win=windowFor(t,id,c);
   for(const locked of (lockFields.has(id)?[false,true]:[false])){
     const seen=new Map(),choices=new Map();
     const point=(length,s)=>Array.from({length},(_,j)=>{
       const common=mix(s^Math.imul(lv+1,2971215073)^Math.imul(2*id+c+1,805459861));
       return [pickRow(raw.gearWeights,uniform(j,common,7121)),uniform(j,common^0xbb71bf41,17519),mix(common^Math.imul(j+1,0x9e3779b1))];
     });
     const paths=[point(screen,training),...seeds.map(s=>point(n,s))];
     let useRate=0,castMean=0;
     const sample=(families,arr,pol)=>{
       let sum=0,first,identical=true;
       let took=0,casts=0;
       if(globalThis.trackHolyNova)world.observePayments=v=>{took+=Number(v>0);casts+=v;};
       for(const [gear,choice,seed] of arr){
         const fam=families[gear];let total=0,candidates=fam.at(-1)[0];
         for(const [a,w] of fam){total+=w;if(choice<total){candidates=a;break;}}
         let ix=candidates[0];
         if(candidates.length>1){const k=candidates.join('.');if(!choices.has(k))choices.set(k,
           candidates.reduce((a,b)=>modeChoice(p[b],id)>modeChoice(p[a],id)?b:a));ix=choices.get(k);}
         const value=result(p[ix],world,lv,id,c,locked,pol,seed);
         sum+=value;
         if(id===15&&t===1&&c){if(first===undefined)first=value;else identical&&=value===first;}
       }
       useRate=took/arr.length;castMean=casts/arr.length;
       return first!==undefined&&identical?first:sum/arr.length;
     };
     for(const key of keys){
       const families=raw.families[key][win],signature=JSON.stringify(families);
       if(seen.has(signature)){const row=seen.get(signature);data.push([key,...row]);continue;}
       const standard=!world.publishedSetting||world.publishedSetting==='standard';
       const constant=!standard?null:(id===13&&t===4&&c||id===13&&t===1&&!c)?1:id===15&&t===4&&c?0:null;
       let pol=0,alpha,beta,ua=0,ub=0,ca=0,cb=0;
       if(constant!==null)alpha=beta=constant;
       else{
         if(id<3){let best=-Infinity;
           for(const candidate of [2,0,1]){const score=sample(families,paths[0],candidate);
             if(score>best+1e-12){best=score;pol=candidate;}}}
         alpha=sample(families,paths[1],pol);ua=useRate;ca=castMean;beta=sample(families,paths[2],pol);ub=useRate;cb=castMean;
       }
       const row=[lv,id,c,+locked,pol,alpha,beta];if(globalThis.trackHolyNova)row.push(ua,ub,ca,cb);
       seen.set(signature,row);data.push([key,...row]);
     }
   }
 }
 const file=path.join(dest,'level-'+lv+'.json.gz');
 fs.writeFileSync(file+'.tmp',zlib.gzipSync(JSON.stringify({n,screen,seeds,training,data}),{level:4}));fs.renameSync(file+'.tmp',file);
 console.log('L'+lv+' '+data.length+' independent functional field cells');
}
for(const lv of args.levels.split(',').map(Number))doLevel(lv);
