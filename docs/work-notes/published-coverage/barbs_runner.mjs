/* Matched conditional Monte Carlo. Each skipped draw has identical cards and no SCC source on either side. */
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
import {result,windowFor,lockFields} from '../tier-adventure-days/field-trial/jobs.mjs';
import {barbsProfile} from '../tier-adventure-days/trial/barbs-profiles.mjs';
const args=Object.fromEntries(process.argv.slice(2).map(s=>s.split('=')));
const root=path.resolve(args.root),work=path.resolve(args.work),group=args.group,scene=args.region,lv=Number(args.lv);
const read=p=>JSON.parse(zlib.gunzipSync(fs.readFileSync(p)));
const source=args.input??(['official','purchases'].includes(group)?path.join(work,'inputs',group):path.join(root,group));
const data=read(path.join(source,'level-'+lv+'.json.gz')),world=read(path.join(source,'world.json.gz'));
const plans=read(path.join(work,args.anchored==='on'?'policies-on':'policies',group,scene,'level-'+lv+'.json.gz'));
const n=Number(args.n||128),start=Number(args.start||0),total=Number(args.total||n);
const absolute=args.absolute==='1';
const screen=Number(args.screen||0);
const fieldScreen=Number(args.fieldScreen??screen);
if(screen&&!absolute)throw Error('a rescreened policy requires absolute confirmation on all sampled cards');
const tier=1+Number(lv>=5)+Number(lv>=11)+Number(lv>=17);
const scenes=[...earlyScenes,...highScenes];
const modes=['legacy','on','off'];
const inputs=new Map(), helpers=new Map(), contexts=new Map();
const fieldRules=JSON.parse(fs.readFileSync(new URL('../tier-adventure-days/field-trial/field-settings.json',import.meta.url),'utf8'));
world.window=[...world.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0),1,1,1,1];
world.clericSet=new Set(world.clericList);world.field=fieldRules;
bindShelves(data,world);
const hasSCC=data.profiles.map(p=>Boolean(p.barbsPurchase)||['known','free','mastery','arcanum','shortBook','longBook'].some(k=>p[k]?.includes('Silvery Barbs')||p.barbsSource?.[k]?.includes('Silvery Barbs'))||
  Boolean(p.gear?.includes('sccEnspelledStaff')||p.publication?.equipment?.spell?.includes('Silvery Barbs')||p.publication?.chassis?.originalSpells?.some(q=>q.name==='Silvery Barbs')));
let counts=null;
function trace(kind,e){
  if(!counts)return;
  if(kind==='cast'){
    counts[e.caster===0?0:1]++;counts[{attack:2,check:3,save:4}[e.kind]]++;
    if(e.changed)counts[5]++;if(e.kind==='attack'&&e.before===20&&e.after<20)counts[6]++;
    if(e.payment==='slot')counts[7]++;else counts[8]++;
  }else if(kind==='granted-advantage')counts[9]++;
  else if(kind==='spent-advantage')counts[10]++;
  else if(kind==='legendary-spent')counts[11]++;
}
function context(mode,nova,isField){
  const k=mode+'|'+nova+'|'+isField;let w=contexts.get(k);
  if(!w){
    w={...world,sccBarbsMode:group==='purchases'?'on':mode,barbsTrace:trace,novaMode:nova,publishedSetting:scene==='standard'?'':scene};
    if(isField)w.window=[0];
    if(nova==='off'){
      w.spells={...world.spells};delete w.spells['Holy Nova'];w.clericSet=new Set(world.clericSet);w.clericSet.delete('Holy Nova');
    }
    contexts.set(k,w);
  }
  return w;
}
function actor(id,mode,nova,isField=false){
  const k=[id,mode,nova,Number(isField)].join('|');if(inputs.has(k))return inputs.get(k);
  let v=group==='purchases'?(data.profiles[id].barbsPurchase?.[mode]??data.profiles[id]):barbsProfile(data.profiles[id],'legacy');
  if(nova==='off'){
    const refund=v.cls==='Cleric'&&v.releasable.includes('Holy Nova');
    v={...v};for(const f of ['known','releasable','flex','longBook','shortBook','free','arcanum','mastery']){
      v[f]=v[f].filter(n=>n!=='Holy Nova');
      if(refund&&(f==='known'||f==='releasable')&&!v[f].includes('Banishment'))v[f].push('Banishment');
    }
  }
  const p=prepareProfiles([v],context(mode,nova,isField))[0];readyCombat(p);inputs.set(k,p);return p;
}
function strat(r,j,salt){
  const perm=mix(salt^Math.imul((r>>>6)+1,j+971)),pos=r&63;
  return (((pos*(1+2*(perm&31))+(perm>>>6))&63)+mix(perm^Math.imul(pos+1,7919))/4294967296)/64;
}
function fieldStrat(r,seed,salt){
  const pos=r&63,perm=mix(seed^Math.imul((r>>>6)+1,salt));
  return (((pos*(1+2*(perm&31))+(perm>>>6))&63)+mix(perm^Math.imul(pos+1,7919))/4294967296)/64;
}
function pick(rows,u){
  let acc=0;for(const [value,w] of rows){acc+=w;if(u<acc)return value;}return rows.at(-1)[0];
}
const gearBins=data.gearWeights.map((w,i)=>[i,w]);
function modeScore(p,id,isField){
  if(p.short==='Stars')return (isField?(id<3?p.mode==='圣杯':p.mode==='龙'):id%5===2||id===13?p.mode==='龙':id===15?p.mode==='圣杯':p.mode==='弓')?2:0;
  if(p.short==='Armorer')return (isField?(id>=12?p.mode==='潜入':p.mode==='守护'):id%5===2||id===18?p.mode==='潜入':p.mode==='守护')?2:0;
  if(p.short==='Land')return isField?['Fly','Invisibility','Wall of Stone','Web'].filter(n=>p.known.includes(n)).length:
    Number(p.known.some(n=>['Wall of Stone','Web','Fireball','Invisibility'].includes(n)));
  return p.ac*.005+p.speed*.001;
}
const chosenModes=new Map();
function member(key,win,g,u,id,isField=false){
  const ids=pick(data.families[key][win][g],u);
  if(ids.length===1)return ids[0];
  const tag=[isField,id,...ids].join('|');
  if(!chosenModes.has(tag))chosenModes.set(tag,ids.reduce((a,b)=>modeScore(data.profiles[b],id,isField)>modeScore(data.profiles[a],id,isField)?b:a));
  return chosenModes.get(tag);
}
function participants(p0,p4,f,pol,di,mode,nova){
  const w=context(mode,nova,false),ref=actor(f.ref,mode,nova);
  const hk=[f.ref,mode,nova].join('|');
  if(!helpers.has(hk)){const pair=['Guard','Guide'].map(job=>commoner(ref,job));pair.forEach(readyCombat);helpers.set(hk,pair);}
  const party=[actor(p0,mode,nova),...helpers.get(hk),actor(p4,mode,nova)];
  const d=new Day(w,party,lv,di,pol,'center',f.seed);
  for(const a of d.party){a.magicPrimary=f.enchanted;setup(a);}
  const [h,c,j1,j2,both]=scene==='standard'?scenes[di](d):settingDay(d,scene);
  const mass=w.cards[di].combat_points/100;
  const out=[mass*h+(1-mass)*c,h,c,j1,j2,both];
  if(!out.every(Number.isFinite))throw Error('invalid day '+[p0,p4,di,mode]);
  return out;
}
function sum(acc,values){for(let j=0;j<values.length;j++)acc[j]+=values[j];}
const arr=n=>new Array(n).fill(0);
function stats(x,p,delta){for(let j=0;j<delta.length;j++){x[j]+=delta[j];p[j]+=delta[j]*delta[j];}}
const days=[],fields=[];
const seeds=plans.daySeeds??[870251,group==='official'?1208749:431887],fsSeeds=plans.seeds??[1512201,8804107];
let simulated=0,skipped=0;
function dayFrames(di,shell,seed,amount,from){
  const salt=mix(seed^Math.imul(lv,2971215073)^Math.imul(di+1,805459861)),win=world.window[di];
  return Array.from({length:amount},(_,j)=>{
    const ix=from+j,g=pick(gearBins,strat(ix,7,salt)),ref=member('Ref',win,g,0,di);
    const f={g,ref,u:strat(ix,131,salt^0xba71b451),seed:mix(salt^Math.imul(ix+1,0x9e3779b1)),
      enchanted:g>0&&(tier===4||tier===3&&g!==2)&&strat(ix,31,salt^0xd1570651)<.5};
    f.p4=shell?member('Bard',win,g,strat(ix,47,salt^0x6d2b79f5),di):ref;return f;
  });
}
function choose(scores,order){
  let ix=order[0];for(const q of order)if(scores[q]>scores[ix]+1e-10)ix=q;
  return ix;
}
for(let di=(tier-1)*5;di<tier*5;di++)for(let rep=0;rep<2;rep++)for(let shell=0;shell<2;shell++){
  const plansHere=plans.days[rep],win=world.window[di],frame=dayFrames(di,shell,seeds[rep],n,start);
  const pilots=dayFrames(di,shell,group==='official'||!rep?290117:913991,screen,0);
  const fit=pilots.map(()=>new Map()),indexed=new Map();
  const memo=Array.from({length:n},()=>new Map());
  for(const key of plans.subjects){
    const entry=plansHere[[key,di,shell].join('|')];if(!entry)continue;
    const [pol,nova]=entry,du=arr(6),df=arr(6),sq=arr(6),sf=arr(6),uses=arr(12),legacy=arr(6);
    let chosen=[pol,pol,pol];
    if(screen){
      const sig=nova+JSON.stringify(data.families[key][win]);
      if(!indexed.has(sig)){
        const scores=modes.map(()=>arr(4));counts=null;
        for(let j=0;j<pilots.length;j++){
          const f=pilots[j],id=member(key,win,f.g,f.u,di),relevant=hasSCC[id]||hasSCC[f.p4],k=id+'|'+nova;
          let s=fit[j].get(k);
          if(!s){
            const run=m=>[0,1,2,3].map(q=>participants(id,f.p4,f,q,di,m,nova)[0]);
            const original=run('legacy');s=[original,relevant?run('on'):original,relevant?run('off'):original];
            fit[j].set(k,s);
          }
          for(let m=0;m<3;m++)sum(scores[m],s[m]);
        }
        indexed.set(sig,scores.map(s=>choose(s,[0,1,2,3])));
      }
      chosen=indexed.get(sig);
    }
    let at=0;
    for(let j=0;j<n;j++){
      const f=frame[j],p0=member(key,win,f.g,f.u,di);
      const relevant=hasSCC[p0]||hasSCC[f.p4];
      if(!relevant){skipped++;if(!absolute)continue;}else at++;
      const k=[p0,...chosen,nova].join('|'),cache=memo[j];let v=cache.get(k);
      if(!v){
        const trac=arr(12);const out=[];const reuse=new Map();
        for(let m=0;m<3;m++){
          const q=chosen[m];counts=m===1?trac:null;
          if(!relevant&&reuse.has(q)){out.push(reuse.get(q));continue;}
          const row=participants(p0,f.p4,f,q,di,modes[m],nova);out.push(row);reuse.set(q,row);
        }
        counts=null;v=[out[1].map((x,i)=>x-out[0][i]),out[2].map((x,i)=>x-out[0][i]),trac,out[0]];
        cache.set(k,v);simulated++;
      }
      stats(du,sq,v[0]);stats(df,sf,v[1]);sum(uses,v[2]);if(absolute)sum(legacy,v[3]);
    }
    days.push([key,di,shell,rep,at,du,df,sq,sf,uses,absolute?legacy:null,chosen]);
  }
}
for(let id=0;id<17;id++)for(let c=0;c<2;c++)for(const hold of lockFields.has(id)?[0,1]:[0])for(let rep=0;rep<2;rep++){
  const win=windowFor(tier,id,c),common=mix(fsSeeds[rep]^Math.imul(lv+1,2971215073)^Math.imul(2*id+c+1,805459861));
  const frame=Array.from({length:n},(_,j)=>{const ix=start+j;return [pick(gearBins,fieldStrat(ix,common,7121)),
    fieldStrat(ix,common^0xbb71bf41,17519),mix(common^Math.imul(ix+1,0x9e3779b1))];});
  const memo=Array.from({length:n},()=>new Map());
  const indexed=new Map();
  const psalt=mix(492713^Math.imul(lv+1,2971215073)^Math.imul(2*id+c+1,805459861));
  const training=id<3?Array.from({length:fieldScreen},(_,i)=>[pick(gearBins,fieldStrat(i,psalt,7121)),fieldStrat(i,psalt^0xbb71bf41,17519),mix(psalt^Math.imul(i+1,0x9e3779b1))]):[];
  const fit=training.map(()=>new Map());
  for(const key of plans.subjects){
    const p=plans.fields[[key,id,c,hold].join('|')];if(!p)continue;
    let up=0,off=0,sq=0,sf=0,at=0,base=0;const uses=arr(12);
    let chosen=[p[0],p[0],p[0]];
    if(training.length){
      const sig=JSON.stringify(data.families[key][win]);counts=null;
      if(!indexed.has(sig)){
        const scores=modes.map(()=>arr(3));
        for(let j=0;j<training.length;j++){
          const [g,u,s]=training[j],ix=member(key,win,g,u,id,true);let x=fit[j].get(ix);
          if(!x){
            const run=m=>[0,1,2].map(q=>result(actor(ix,m,'original',true),context(m,'original',true),lv,id,c,!!hold,q,s));
            const base=run('legacy');x=[base,hasSCC[ix]?run('on'):base,hasSCC[ix]?run('off'):base];fit[j].set(ix,x);
          }
          for(let m=0;m<3;m++)sum(scores[m],x[m]);
        }
        indexed.set(sig,scores.map(a=>choose(a,[2,0,1])));
      }
      chosen=indexed.get(sig);
    }
    for(let j=0;j<n;j++){
      const [g,u,seed]=frame[j],p0=member(key,win,g,u,id,true);
      const relevant=hasSCC[p0];if(!relevant){skipped++;if(!absolute)continue;}else at++;
      const k=[p0,...chosen].join('|'),cache=memo[j];let v=cache.get(k);
      if(!v){
        const trac=arr(12),out=[],reuse=new Map();
        for(let m=0;m<3;m++){
          const q=chosen[m];counts=m===1?trac:null;
          if(!relevant&&reuse.has(q)){out.push(reuse.get(q));continue;}
          const x=result(actor(p0,modes[m],'original',true),context(modes[m],'original',true),lv,id,c,!!hold,q,seed);
          out.push(x);reuse.set(q,x);
        }
        counts=null;v=[out[1]-out[0],out[2]-out[0],trac,out[0]];cache.set(k,v);simulated++;
      }
      up+=v[0];off+=v[1];sq+=v[0]**2;sf+=v[1]**2;sum(uses,v[2]);base+=v[3];
    }
    fields.push([key,id,c,hold,rep,at,up,off,sq,sf,uses,absolute?base:null,chosen]);
  }
}
const output=path.join(work,'batches',args.rev,group,scene,'level-'+lv+'-'+start+'-'+n+'.json.gz');
fs.mkdirSync(path.dirname(output),{recursive:true});
const temp=output+'.tmp-'+process.pid;
fs.writeFileSync(temp,zlib.gzipSync(JSON.stringify({group,scene,lv,n,start,total,absolute,anchor:plans.anchor??'legacy',screen,fieldScreen,days,fields,simulated,skipped}),{level:3}));fs.renameSync(temp,output);
console.log(group,scene,lv,start,n,'paired states',simulated,'identical without access',skipped);
