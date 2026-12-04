/* Reuse a signed former absolute only on identical fixed cards and unchanged selected policies. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import {fileURLToPath} from 'node:url';
import {mix,prepareProfiles,commoner} from '../tier-adventure-days/trial/actors.mjs';
import {Day} from '../tier-adventure-days/trial/actions.mjs';
import {readyCombat,setup} from '../tier-adventure-days/trial/combat.mjs';
import {earlyScenes} from '../tier-adventure-days/trial/scenes.mjs';
import {highScenes} from '../tier-adventure-days/trial/high.mjs';
import {settingDay} from './setting_days.mjs';
import {bindShelves} from './spell_permissions.mjs';
const args=Object.fromEntries(process.argv.slice(2).map(s=>s.split('='))),lv=+args.lv,rep=+args.rep,n=+(args.n??512),screen=+(args.screen??48);
const read=p=>JSON.parse(zlib.gunzipSync(fs.readFileSync(p))),data=read(path.join(args.source,'level-'+lv+'.json.gz'));
const fixed=read(path.join(args.official,'level-'+lv+'.json.gz')),world=read(path.join(args.source,'world.json.gz'));
world.window=[...world.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0),1,1,1,1];
world.clericSet=new Set(world.clericList);world.publishedSetting=args.region==='standard'?'':args.region;
bindShelves(data,world);
const modes=['on','off','legacy','on'], worlds=modes.map((s,i)=>({...world,sccBarbsMode:s,sccStrict:i!==3})),scenes=[...earlyScenes,...highScenes];
const cells=read(args.cells),states=new Map(),forms=new Map(),helpers=new Map();let active;
for(const w of worlds)w.barbsTrace=(kind,e)=>{
 if(!active)return;if(kind==='cast'){active[e.caster===0?0:1]++;active[{attack:2,check:3,save:4}[e.kind]]++;
  if(e.changed)active[5]++;if(e.kind==='attack'&&e.before===20&&e.after<20)active[6]++;active[e.payment==='slot'?7:8]++;
 }else if(kind==='granted-advantage')active[9]++;else if(kind==='spent-advantage')active[10]++;else if(kind==='legendary-spent')active[11]++;
};
function src(id){return id<0?fixed.profiles[-id-1]:data.profiles[id];}
function actor(id,m){
 const tag=id+'|'+m;if(states.has(tag))return states.get(tag);
 const p=prepareProfiles([src(id)],worlds[m])[0];readyCombat(p);states.set(tag,p);return p;
}
function rawHas(id){
 const p=src(id);
 return ['known','free','arcanum','mastery','shortBook','longBook','flex'].some(k=>p[k]?.includes('Silvery Barbs'))||
    p.gear?.includes('sccEnspelledStaff')||p.publication?.equipment?.spell?.includes('Silvery Barbs')||
    p.publication?.chassis?.originalSpells?.some(r=>r.name==='Silvery Barbs');
}
function choose(rows,u){let w=0;for(const [ids,v] of rows){w+=v;if(u<w)return ids;}return rows.at(-1)[0];}
function score(p,di){
 if(p.short==='Stars')return di%5===2||di===13?(p.mode==='龙'?2:0):di===15?(p.mode==='圣杯'?2:0):(p.mode==='弓'?2:0);
 if(p.short==='Armorer')return di%5===2||di===18?(p.mode==='潜入'?2:0):(p.mode==='守护'?2:0);
 if(p.short==='Land')return Number(p.known.some(x=>['Wall of Stone','Web','Fireball','Invisibility'].includes(x)));
 return p.ac*.005+p.speed*.001;
}
function select(key,di,g,u,fixedBook=false){
 const pack=fixedBook?fixed:data,ids=choose(pack.families[key][world.window[di]][g],u);
 let i=ids[0];if(ids.length>1){const stamp=[fixedBook,di,...ids].join('|');i=forms.get(stamp);
  if(i===undefined){i=ids.reduce((a,b)=>score(pack.profiles[b],di)>score(pack.profiles[a],di)?b:a);forms.set(stamp,i);}}
 return fixedBook?-i-1:i;
}
function strat(r,j,s){const p=mix(s^Math.imul((r>>>6)+1,j+971)),q=r&63;return (((q*(1+2*(p&31))+(p>>>6))&63)+mix(p^Math.imul(q+1,7919))/4294967296)/64;}
const zero=q=>new Array(q).fill(0);
function frame(di,ix,seed,sh){
 const t=(lv>=5)+(lv>=11)+(lv>=17),salt=mix(seed^Math.imul(lv,2971215073)^Math.imul(di+1,805459861));let g=0,s=data.gearWeights[0];
 const ug=strat(ix,7,salt);while(g<3&&ug>=s)s+=data.gearWeights[++g];
 const ref=select('Ref',di,g,0),u=strat(ix,47,salt^0x6d2b79f5);
 const new4=sh?select('Bard',di,g,u,true):ref,old4=args.sameFixed==='1'?new4:sh?select('Bard',di,g,u):ref;
 const f={di,g,ref,old4,new4,u0:strat(ix,131,salt^0xba71b451),seed:mix(salt^Math.imul(ix+1,0x9e3779b1)),
   enchant:g>0&&(t===3||t===2&&g!==2)&&strat(ix,31,salt^0xd1570651)<.5,cache:new Map()};
 return f;
}
function run(f,p0,p4,policy,mode,trace=false){
 const stamp=[p0,p4,policy,mode].join('|');const cached=f.cache.get(stamp);if(cached&&(!trace||cached.trace))return cached;
 const w=worlds[mode],hk=f.ref+'|'+mode;
 if(!helpers.has(hk)){const h=['Guard','Guide'].map(j=>commoner(actor(f.ref,mode),j));h.forEach(readyCombat);helpers.set(hk,h);}
 const party=[actor(p0,mode),...helpers.get(hk),actor(p4,mode)],day=new Day(w,party,lv,f.di,policy,'center',f.seed);
 for(const a of day.party){a.magicPrimary=f.enchant;setup(a);}
 const counts=trace?zero(12):null;active=counts;const risks={turn:0,target:0};
 w.sccStrictAudit=kind=>{if(kind==='turn')risks.turn++;else risks.target++;};
 const [h,c,j1,j2,both]=args.region==='standard'?scenes[f.di](day):settingDay(day,args.region);active=null;
 const mass=w.cards[f.di].combat_points/100,v=mass*h+(1-mass)*c;
 const result={val:[v,h,c,j1,j2,both,day.rests,day.party[0].spent,day.party[0].surgesUsed,day.jobs||0,day.gates||0,Number(day.damaged||0),Number(day.ring||0)],trace:counts,risks};
 f.cache.set(stamp,result);return result;
}
const identityCache=new Map();
function identical(x,y){
 if(x===y)return true;
 const key=x+'|'+y;if(identityCache.has(key))return identityCache.get(key);
 const a=src(x),b=src(y);
 // The exhaustive actual-card census proves only these three spell lists can differ for Ref/Bard.
 const same=['known','releasable','free','arcanum','mastery','shortBook','longBook','flex','ritual'].every(k=>JSON.stringify(a[k]??[])===JSON.stringify(b[k]??[]));
 identityCache.set(key,same);return same;
}
const result=[];
for(const scene of Object.keys(cells.days).map(Number))for(const sh of [0,1]){
 const table=cells.days[scene][sh];if(!table)continue;
 const oldRef=table.Ref,officialAlias='Bard@fixed';
 if(!oldRef)throw Error('missing reference');
 const keys=Object.keys(table);
 const newly=new Map(),canonical=new Map(),train=Array.from({length:screen},(_,ix)=>frame(scene,ix,rep?913991:290117,sh));
 const frames=Array.from({length:n},(_,ix)=>frame(scene,ix,rep?431887:870251,sh));
 function subject(key,f,update){return key===officialAlias?select('Bard',scene,f.g,f.u0,update||args.sameFixed==='1'):select(key,scene,f.g,f.u0);}
 function effectiveAt(key,f){return !identical(subject(key,f,false),subject(key,f,true))||!identical(f.old4,f.new4);}
 function possible(key,f){const a=subject(key,f,true);return Boolean(rawHas(a)||rawHas(f.new4)||scene===18&&src(a).publication);}
 for(const key of keys){
  const old=table[key],sourcekey=key===officialAlias?'Bard':key;
  const sig=(key===officialAlias?'fixed|':'')+JSON.stringify(data.families[sourcekey][world.window[scene]]);
  if(canonical.has(sig)){newly.set(key,newly.get(canonical.get(sig)));continue;}
  canonical.set(sig,key);
  // With the same four cards and the same training calls, the recorded choice follows exactly.
  if(!train.some(f=>effectiveAt(key,f)||possible(key,f))){newly.set(key,old.policy);continue;}
  const scores=zero(4);
  for(const f of train)for(let j=0;j<4;j++)scores[j]+=run(f,subject(key,f,true),f.new4,j,0).val[0];
  let best=0;for(let j=1;j<4;j++)if(scores[j]>scores[best]+1e-10)best=j;
  newly.set(key,best);
 }
 train.length=0;
 const byKey=new Map(),refPolicy=newly.get('Ref');
 for(const key of ['Ref',...keys.filter(k=>k!=='Ref')]){
  const old=table[key],policy=newly.get(key),sourcekey=key===officialAlias?'Bard':key;
  const sig=(key===officialAlias?'fixed|':'')+JSON.stringify(data.families[sourcekey][world.window[scene]]);
  const equal=canonical.get(sig);
  if(equal!==key&&byKey.has(equal)){const row={...byKey.get(equal),key};byKey.set(key,row);result.push(row);continue;}
  const reuseCounter=args.sameFixed==='1'&&scene!==18&&policy===old.policy&&Array.isArray(old.off)&&Array.isArray(old.legacy);
  const replacements=[],draws=old.draws?old.draws.slice():policy!==old.policy?new Array(n):null;
  const sums=zero(13),dLegacy=zero(6),dOff=zero(6),uses=zero(12),bin=zero(8),strictDelta=zero(13);let dsq=0,changed=0,reused=0,positive=0,windowFlags=0,removedFlags=0,strictActual=0;
  for(let ix=0;ix<n;ix++){
    const f=frames[ix],po=subject(key,f,false),pn=subject(key,f,true),effect=effectiveAt(key,f),has=rawHas(pn)||rawHas(f.new4);
    const trial=possible(key,f)?run(f,pn,f.new4,policy,0,has):null;
    const ambiguity=trial&&(trial.risks.turn||trial.risks.target);
    const refTrial=possible('Ref',f)?run(f,f.ref,f.new4,refPolicy,0,rawHas(f.new4)):null;
    const refChanged=!identical(f.old4,f.new4)||refPolicy!==oldRef.policy||refTrial&&(refTrial.risks.turn||refTrial.risks.target);
    const rerun=effect||policy!==old.policy||ambiguity;
    if(ambiguity){
      windowFlags+=Number(trial.risks.turn>0);removedFlags+=Number(trial.risks.target>0);
      const previous=run(f,pn,f.new4,policy,3,Boolean(has)),intermediate=previous.val;
      if(intermediate.some((v,j)=>v!==trial.val[j])||has&&previous.trace.some((v,j)=>v!==trial.trace[j]))strictActual++;
      for(let j=0;j<13;j++)strictDelta[j]+=trial.val[j]-intermediate[j];
    }
    let a,b;
    if(rerun||refChanged){
      a=run(f,po,f.old4,old.policy,3).val;
      b=(rerun?(trial||run(f,pn,f.new4,policy,0,has)):{val:a}).val;
      if(rerun){changed++;if(draws)draws[ix]=b[0];else replacements.push([ix,b[0]]);for(let i=0;i<13;i++)sums[i]+=b[i]-a[i];}else reused++;
      const ro=run(f,f.ref,f.old4,oldRef.policy,3).val[0],rn=refChanged?run(f,f.ref,f.new4,refPolicy,0).val[0]:ro;
      const gOld=a[0]-ro,gNew=b[0]-rn;dsq+=gNew*gNew-gOld*gOld;bin[ix%8]+=gNew-gOld;
    }else reused++;
    if(has){
      positive++;const cur=run(f,pn,f.new4,policy,0,true);
      if(!reuseCounter){const off=run(f,pn,f.new4,policy,1).val,leg=run(f,pn,f.new4,policy,2).val;for(let j=0;j<6;j++){dOff[j]+=off[j]-cur.val[j];dLegacy[j]+=leg[j]-cur.val[j];}}
      for(let j=0;j<12;j++)uses[j]+=cur.trace[j];
    }
  }
  const means=old.means.map((v,i)=>v+sums[i]/n);
  const gain=key==='Ref'?0:means[0]-byKey.get('Ref').means[0];
  const oldMS=old.se*old.se*(n-1)+old.gain*old.gain;
  const se=key==='Ref'?0:Math.sqrt(Math.max(0,oldMS+dsq/n-gain*gain)/(n-1));
  const row={key,lv,day:scene,shell:sh,policy,means,gain,se,blocks:old.blocks.map((v,i)=>v+bin[i]/(n/8)),
     ...(draws?{draws}:{replacements}),strictDelta:strictDelta.map(x=>x/n),windowFlags,removedFlags,strictActual,oldPolicy:old.policy,refPolicy,oldRefPolicy:oldRef.policy,changed,reused,exposed:positive,observedSCC:uses,
     counterphasesReused:reuseCounter,off:reuseCounter?old.off:means.slice(0,6).map((x,i)=>x+dOff[i]/n),legacy:reuseCounter?old.legacy:means.slice(0,6).map((x,i)=>x+dLegacy[i]/n)};
  byKey.set(key,row);result.push(row);
 }
}
const output={n,screen,seed:rep?431887:870251,train:rep?913991:290117,level:lv,rows:result};
fs.mkdirSync(path.dirname(args.dest),{recursive:true});fs.writeFileSync(args.dest+'.new',zlib.gzipSync(JSON.stringify(output),{level:4}));fs.renameSync(args.dest+'.new',args.dest);
