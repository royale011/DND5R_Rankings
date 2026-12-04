/* Isolated replay of existing field 11, only in this Node process. No official
   source files or cached input are edited. Geometry and preparation changes
   are separated from the addition of the new cast. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {prepareProfiles,mix} from '../tier-adventure-days/trial/actors.mjs';
import {bindShelves} from './spell_permissions.mjs';
import {windowFor} from '../tier-adventure-days/field-trial/jobs.mjs';
import {summerReady,summerPlan,summerCast,betterArea} from './book-extra-wind.mjs';
const here=path.dirname(fileURLToPath(import.meta.url)),cache=path.resolve(here,'../../../tmp/published-coverage/release');
const jobsUrl=new URL('../tier-adventure-days/field-trial/jobs.mjs',import.meta.url);
const field=JSON.parse(fs.readFileSync(new URL('../tier-adventure-days/field-trial/field-settings.json',import.meta.url),'utf8'));
const code=fs.readFileSync(jobsUrl,'utf8'),jobsHash=crypto.createHash('sha256').update(code).digest('hex');
const params=Object.fromEntries(process.argv.slice(2).map(v=>v.split('=')));
const N=Number(params.n||512),origSeeds=[1512201,8804107],fieldId=11;
function gz(name){return JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(cache,name))));}
const world=gz('world.json.gz');world.field=field;world.window=[0];world.clericSet=new Set(world.clericList);world.publishedSetting='';
if(!world.spells['Summer Winds'])throw Error('Summer Winds missing from scoped spell database');
// The input snapshots predate the new dynamic permission table; update just
// this documented spell from its printed Cleric/Druid/Paladin/Ranger entry.
const printed={...world.spells['Summer Winds'],source:'CrookedMoon24',cleric:true};
world.spells['Summer Winds']={...printed,permissionBooks:{CrookedMoon24:printed},officialBase:false};
const seenDrops=new Map(),details=[],tiers=new Map();
const enc=x=>'"'+String(x).replaceAll('"','""')+'"';
function csv(file,rows){fs.writeFileSync(path.join(here,file),'\ufeff'+rows.map(r=>r.map(enc).join(',')).join('\n')+'\n');}
function indexAt(values,v){let sum=0;for(let i=0;i<values.length;i++){sum+=values[i];if(v<sum)return i;}return values.length-1;}
function uniform(sample,seed,salt){const b=sample>>>6,pos=sample&63,perm=mix(seed^Math.imul(b+1,salt));return (((pos*(1+2*(perm&31))+(perm>>>6))&63)+mix(perm^Math.imul(pos+1,7919))/4294967296)/64;}
function selected(row,roll,ps){
 const weights=row.map(v=>v[1]),group=row[indexAt(weights,roll)][0];return group.reduce((best,j)=>{
  const v=ps[j].ac*.005+ps[j].speed*.001,u=ps[best].ac*.005+ps[best].speed*.001;return v>u?j:best;},group[0]);
}
function scopedProfile(p,key){
 if(!p.publication)return p;
 const mapping=key.includes('/Theurgy/'),learned=mapping&&(p.known.has('Summer Winds')||p.longBook?.includes('Summer Winds')||p.shortBook?.includes('Summer Winds'));
 const raw=p.publication,named=new Set(raw.namedGrants??[]);
 if(learned)named.add('Summer Winds');
 return {...p,plans:new Map(),fieldPlans:new Map(),publication:{...raw,books:mapping?[raw.source]:['CrookedMoon24'],namedGrants:[...named]}};
}
function swap(p,key){
 if(p.known.has('Summer Winds'))return {card:p,drop:''};
 if(!p.publication||!(p.slots??[]).some((x,j)=>x>0&&j>=1))return {card:p,drop:''};
 if(!['Cleric','Druid','Paladin','Ranger'].includes(p.cls)&&!(p.cls==='Bard'&&p.level>=10)&&!(p.cls==='Wizard'&&key.includes('/Theurgy/')))return {card:p,drop:''};
 // This scenario deliberately buys one preparation before the adventuring
 // day. For the Wizard it must already be in the actual book for this sheet.
 if(!p.longBook?.includes('Summer Winds')&&!p.shortBook?.includes('Summer Winds')&&!p.flex.has('Summer Winds')&&!(p.cls==='Bard'&&p.level>=10))return {card:p,drop:''};
 if(p.cls==='Wizard'&&!p.longBook.includes('Summer Winds')&&!p.shortBook.includes('Summer Winds'))return {card:p,drop:''};
 const from=[...p.releasable].reverse().find(n=>p.known.has(n)&&!p.free.has(n)&&!p.arcanum.has(n)&&world.spells[n]?.level>0);
 if(!from)return {card:p,drop:''};
 const q={...p,known:new Set(p.known),releasable:new Set(p.releasable),plans:new Map(),fieldPlans:new Map()};
 q.known.delete(from);q.known.add('Summer Winds');q.releasable.delete(from);q.releasable.add('Summer Winds');
 return {card:q,drop:from};
}
function compiled(){
 const start=code.indexOf('  // Three injured crew can return to duty'),end=code.indexOf('\nfunction civil(',start);
 if(start<0||end<0)throw Error('field11 entry changed; inspect current source');
 let source=code.slice(0,start)+[
 "  return singleBookField(d,id,c,dc);","}",
 "function singleBookField(d,id,c,dc){",
 " const a=d.party[0],p=a.p,missing=scales(d.t,[6,15,27,45]),starting=missing,maximum=2*missing;",
 " const group=[0,1,2].map((j)=>({x:c?(j-1)*45:10,y:0,ally:true,target:{p:{hp:maximum},hp:starting,dead:false}}));",
 " const windAllowed=!!d.w.bookWindEnabled;let current=0;",
 " for(let round=0;round<3;round++){",
 "   fresh(d);let best=null,where=current;",
 "   for(const pos of [current,...group.map(v=>current+Math.sign(v.x-current)*Math.min(p.speed,Math.abs(v.x-current)))]){",
 "     const native=massPlan(a,group,pos,true,true,['Holy Nova','Mass Healing Word','Mass Cure Wounds','Mass Heal']);",
 "     const added=windAllowed&&auditWindReady(a)?auditWindPlan(a,group,pos,true):null;",
 "     const plan=auditChoose(native,added);if(plan&&(!best||plan.value>best.value)){best=plan;where=pos;}",
 "   }",
 "   const gaps=group.filter(v=>v.target.hp<v.target.p.hp).sort((x,y)=>x.target.hp-y.target.hp);if(!gaps.length)break;",
 "   if(best&&best.patients.length>=2&&best.value>Math.min(maximum-gaps[0].target.hp,8+p.prime)){",
 "     current=where;if(best.name==='Summer Winds'){auditWindCast(a,best,d.r);d.w.bookWindUsed++;}else groupCast(a,best,d.r);",
 "   }else{",
 "     const v=gaps[0];current+=Math.sign(v.x-current)*Math.min(p.speed,Math.abs(v.x-current));",
 "     let h=healing(a,d,v.target.hp,v.target.p.hp,Math.abs(current-v.x),true,true,true);if(a.lastMaxLoss)v.target.p.hp=Math.max(1,v.target.p.hp-a.lastMaxLoss);",
 "     if(!h&&Math.abs(current-v.x)<=5&&check(d,'Medicine',dc,{time:false}))h=1;v.target.hp=Math.min(v.target.p.hp,v.target.hp+h);",
 "   } endTurn(a);",
 " } return group.reduce((sum,v)=>sum+Math.max(0,v.target.hp-starting),0)/(3*missing);",
 "}"].join('\n')+code.slice(end);
 source=source.replace(/(from\s+['"])(\.\.?\/[^'"]+)(['"])/g,(_,left,spec,right)=>left+new URL(spec,jobsUrl).href+right);
 source="import {summerReady as auditWindReady,summerPlan as auditWindPlan,summerCast as auditWindCast,betterArea as auditChoose} from "+JSON.stringify(new URL('./book-extra-wind.mjs',import.meta.url).href)+";\n"+source;
 return import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
}
const {result}=await compiled();
const levels=params.levels?params.levels.split(',').map(Number):Array.from({length:20},(_,i)=>i+1);
for(const lv of levels){
 const raw=gz('level-'+lv+'.json.gz');bindShelves(raw,world);
 const std=prepareProfiles(raw.profiles,world),tier=lv<5?1:lv<11?2:lv<17?3:4;
 const wanted=Object.keys(raw.families).filter(k=>k.endsWith('/CrookedMoon24'));
 for(const key of wanted){
  const family=raw.families[key];if(!family){if(key.startsWith('Wizard/Theurgy/'))continue;throw Error(key);}
  const swaps=new Map(),printedProfiles=new Map();
  for(const c of [0,1]){
   const win=windowFor(tier,fieldId,c),weights=raw.gearWeights;let folded=[0,0,0,0,0,0];
   for(const seed of origSeeds){
    const common=mix(seed^Math.imul(lv+1,2971215073)^Math.imul(2*fieldId+c+1,805459861));
    const sums=[0,0,0,0],used=[0,0],delta=[];let nSwap=0;
    for(let j=0;j<N;j++){
     const ix=indexAt(weights,uniform(j,common,7121)),u=uniform(j,common^0xbb71bf41,17519);
     const profId=selected(family[win][ix],u,std),simseed=mix(common^Math.imul(j+1,0x9e3779b1));
     if(!printedProfiles.has(profId))printedProfiles.set(profId,scopedProfile(std[profId],key));
     const p=printedProfiles.get(profId);
     if(!swaps.has(profId))swaps.set(profId,swap(p,key));const repl=swaps.get(profId);
     if(repl.drop){nSwap++;const id=[key,lv,win,repl.drop].join('|');seenDrops.set(id,(seenDrops.get(id)??0)+1);}
     for(let phase=0;phase<4;phase++){
       const card=phase<2?p:repl.card;world.bookWindEnabled=(phase&1)===1;world.bookWindUsed=0;
       const val=result(card,world,lv,fieldId,c,false,0,simseed);sums[phase]+=val;
       if((phase&1)&&world.bookWindUsed)used[phase>>>1]++;
     }
    }
    for(let j=0;j<4;j++)folded[j]+=sums[j]/N/2;for(let j=0;j<2;j++)folded[4+j]+=used[j]/N/2;
    details.push([key,lv,tier,c?'分散45尺':'三人同向10尺',seed,N,...sums.map(x=>x/N),...used.map(x=>x/N),nSwap/N]);
   }
   const tag=[key,tier,c].join('|');if(!tiers.has(tag))tiers.set(tag,{n:0,v:Array(6).fill(0)});const r=tiers.get(tag);r.n++;for(let j=0;j<6;j++)r.v[j]+=folded[j];
  }
 }
 console.log('L'+lv+' paired');
}
csv('book-extra-wind-field-levels.csv',[['身份','等级','阶','位置','配对种子','样本','原准备不启用','原准备可施展','换备但不施展','换备且可施展','原卡实放比例','换备卡实放比例','实际更换准备份额'],...details]);
const summary=[];
for(const [tag,r] of tiers){const [key,t,c]=tag.split('|');const v=r.v.map(x=>x/r.n);
 summary.push([key,t,c==='0'?'同向':'分散',r.n,...v,(v[1]-v[0])*100,(v[3]-v[0])*100]);}
csv('book-extra-wind-field-tiers.csv',[['身份','阶','位置','等级数','原准备不启用','原准备可施展','换备但不施展','换备且可施展','原卡实放比例','换备卡实放比例','原卡增量百分点','换备净增百分点'],...summary]);
csv('book-extra-wind-replacements.csv',[['身份','等级','窗口','原有被换出法术','两个种子的选中样本'],...[...seenDrops].map(([k,v])=>[...k.split('|'),v])]);
console.log('field source sha256',jobsHash,'samples per seed',N);

