/* An isolated four-seat, two-environment run on the signed 606d3e event runtime. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import crypto from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';

const here=path.dirname(fileURLToPath(import.meta.url));
const tmp=path.resolve(here,'../../../tmp/published-coverage');
const work=path.join(tmp,'setting-damage');
const rt=p=>import(pathToFileURL(path.join(work,'runtime',p)).href);
const {commoner,prepareProfiles,mix}=await rt('tier-adventure-days/trial/actors.mjs');
const {Day}=await rt('tier-adventure-days/trial/actions.mjs');
const {battle,enemy,readyCombat,setup}=await rt('tier-adventure-days/trial/combat.mjs');
const {site}=await rt('published-coverage/setting_days.mjs');
const {siteChange}=await rt('published-coverage/concentration.mjs');
const {restCompanion}=await rt('published-coverage/commanded_turn.mjs');
const {bindShelves}=await rt('published-coverage/spell_permissions.mjs');
const read=f=>JSON.parse(f.endsWith('.gz')?zlib.gunzipSync(fs.readFileSync(f)):fs.readFileSync(f,'utf8'));
const [lv,n,...seeds]=process.argv.slice(2).map(Number),t=1+Number(lv>=5)+Number(lv>=11)+Number(lv>=17);
if(!lv||!n||seeds.length!==2)throw Error('Expected level n seed1 seed2');
const digest=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const runner=digest(fileURLToPath(import.meta.url));
const stamp=[path.join(work,'panels.json'),path.join(work,'roster.json'),path.join(work,'cards-'+lv+'.json.gz'),path.join(work,'runtime/tier-adventure-days/trial/combat.mjs')].map(digest);
const regions=Object.fromEntries(Object.entries(read(path.join(work,'roster.json'))).filter(([key])=>key.startsWith(lv+'/')).map(([k,v])=>[k.split('/')[1],v]));
const tables=read(path.join(work,'cards-'+lv+'.json.gz')),panels=read(path.join(work,'panels.json'));
const world=read(path.join(tmp,'production/world.json.gz'));
world.clericSet=new Set(world.clericList);
world.window=world.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0);
const families=new Map();
for(const [store,data] of Object.entries(tables)){
 const extra=store==='production'?world:read(path.join(tmp,store,'world.json.gz'));
 const w={...world,spells:{...world.spells,...extra.spells},publishedTables:extra.publishedTables,printedRays:extra.printedRays,defaultRays:extra.defaultRays};
 Object.assign(world.spells,extra.spells);bindShelves(data,w);
 const profiles=prepareProfiles(data.profiles,w);profiles.forEach(readyCombat);
 for(const [key,f] of Object.entries(data.families))families.set(key,{f,profiles,store});
}
const sampleSpace=new Map();
function acquire(k,brief,u,di){
 const {f,profiles}=families.get(k),key=k+'|'+brief+'|'+di;
 if(!sampleSpace.has(key)){
   const rows=[];let acc=0;
   for(const [ids,w] of f[brief][0]){
     const rank=p=>p.short==='Stars'?Number(p.mode==='弓'):p.short==='Armorer'?Number(p.mode==='守护'):p.ac*.005+p.speed*.001;
     const a=ids.reduce((v,id)=>rank(profiles[id])>rank(profiles[v])?id:v);
     rows.push([profiles[a],acc+=w]);
   }
   sampleSpace.set(key,rows);
 }
 const rows=sampleSpace.get(key);
 return rows.find(([,cum])=>u<cum)?.[0]??rows.at(-1)[0];
}
const unit=v=>(v>>>0)/4294967296;
function draw(j,n,seed,salt){
 // One independent stratified profile sample per confirmation. The uniform
 // values are shared by both branches, both shells, actor and replacements.
 const step=(mix(seed^salt)%n)|1;
 return (((step*j+mix(salt^seed^7853))&(n-1))+unit(mix(seed^Math.imul(j+1,salt))))/n;
}
if((n&(n-1))!==0)throw Error('Use dyadic strata');
function frame(w,seed,j){
 const salt=mix(seed^Math.imul(lv+1,36007)^Math.imul(w.w+1,67897));
 const key=mix(salt^Math.imul(j+1,0x9e3779b1));
 const di=(t-1)*5+w.slot,u=draw(j,n,salt,716509),v=draw(j,n,salt,765319);
 const ref=acquire('Ref',w.brief,u,di),bard=acquire('Bard',w.brief,v,di);
 let guard,guide;
 if(helpers.has(ref))[guard,guide]=helpers.get(ref);
 else{guard=commoner(ref,'Guard');guide=commoner(ref,'Guide');readyCombat(guard);readyCombat(guide);helpers.set(ref,[guard,guide]);}
 return {di,u,ref,bard,guard,guide,key,siteCase:(key>>>4)&1,
         gate8:(j+(mix(salt^5717)&7))&7,gate4:(j+(mix(salt^712113)&3))&3};
}
const helpers=new WeakMap();
function reserve(a,key,seat){
 const half=(v,s)=>Math.floor(v/2)+(v%2&&((mix(key^Math.imul(seat+1,9091)^s)>>>6)&1)?1:0);
 a.slots=a.slots.map((v,i)=>half(v,i+21));
 for(const [i,k] of ['rages','wild','inspire','focus','channel','surge','lay'].entries())
   if(Number.isFinite(a[k]))a[k]=half(a[k],i+81);
 if(a.p.publication?.chassis.psi){const n=a.p.publication.chassis.psi;a.special.pubUsed.psi=n-half(n,113);}
 if(a.di&&!half(1,351))a.di=false;
}
function context(w,mode,f){
 const a=mode===1;
 const state=a?site(w.env,t,w.slot,f.siteCase):{setting:'standard'};
 // The general twin receives an actual independent statue only at an overnight
 // site with sculpture. A transportable signed body belongs to the character.
 state.statue=a&&w.env==='arcavios'?!!state.statue&&w.brief===3:
   w.brief===3&&[1,4,7].includes(w.w)&&f.gate4===0;
 state.completedRest=w.brief===3;
 // A dawn withdrawal exposes a Kindred to direct sunlight when shelter has
 // actually failed. Ordinary outdoor encounters can also have direct sunlight.
 state.directSunlight=a&&w.env==='night'?w.w===7&&f.gate4<2:
    [1,6].includes(w.w)&&f.gate4<2;
 // The parties do not have donors on tap. At this stage the printed willing
 // donor must be present, have an unspent hit die, and elect to spend it.
 state.donorDie=w.env==='night'&&a&&w.slot===3&&w.brief>0&&f.gate4<2;
 state.deviceLost=!!(a&&w.env==='modern'&&w.slot===4&&f.gate4===0);
 return state;
}
function battleWindow(hero,w,mode,shell,f){
 const state=context(w,mode,f),gap=mode?w.localGap:w.genericGap,m=mode?w.local:w.generic;
 world.window[f.di]=w.brief;
 const members=[hero,f.guard,f.guide,shell?f.bard:f.ref];
 const day=new Day(world,members,lv,f.di,w.pay?1:2,'center',f.key);
 day.publicSite=state;
 for(const [i,a] of day.party.entries()){
   setup(a);
   const ownTablet=a.p.publication?.rules.some(r=>r.name==='Technological Savant');
   // A personally attuned spellbook can travel. The presence of a functioning
   // hardwired pair, or of an additional local terminal, is an independent gate.
   const gearSite=ownTablet?{...state,kit:!!state.kit||f.gate4!==0,deviceLost:!!state.deviceLost}:state;
   siteChange(a,gearSite);
   if(!w.pay)reserve(a,f.key,i);
   if(a.p.publication?.chassis.ancient&&state.completedRest)
      restCompanion(a,true,{...a.special});
   if(a.p.cls==='Kindred'){
     // Signed central supply is half the pool. A qualifying willing feed may
     // restore one actually expended point, capped by the size of that pool.
     if(state.donorDie){const ch=a.p.publication.chassis,base=Math.floor((ch.blood||0)/2);
       if(base>0)a.special.pubUsed.blood=-1;}
   }
 }
 const partyPosition=[0,0,0,0];
 let active=-1,forceBody=false;
 const earned=[0,0,0,0],alive=[];
 // All direct writes to enemy HP count, including Power Word Kill. The
 // published body marker reclassifies a loss only after that HP has changed.
 for(let j=0;j<w.count;j++){
   const e={m,hp:m.hp,lr:m.lr,stopped:0,sealed:false,reactions:0,sight:true,nearParty:gap<=30,windowX:gap};
   let hp=e.hp,selfMark=0,bodyMark=0;
   Object.defineProperty(e,'hp',{get(){return hp;},set(next){const d=hp-next;hp=next;
     earned[active===0?(forceBody?1:0):active>0&&active<4?2:3]+=d;}});
   e.lossLedger={get self(){return selfMark;},set self(v){selfMark=v;},
     get body(){return bodyMark;},set body(v){if(active===0&&!forceBody){earned[0]-=v-bodyMark;earned[1]+=v-bodyMark;}bodyMark=v;}};
   alive.push(e);
 }
 day.windowDefender=i=>{active=i;forceBody=false;};
 const options={ids:[0,1,2,3],rounds:w.rounds,reach:gap,urgent:!!w.pay,healer:true,
   phase(d,index,r,foes){
     forceBody=index>=8&&index<16;
     active=index<4?index:forceBody?index-8:-1;
     const target=index>=16?foes[index-16]:foes.find(z=>z.hp>0);
     if(index>=16&&target?.oathCurse)active=d.party.indexOf(target.oathCurse.owner);
     d.combatReach=index<4?Math.abs((target?.windowX??gap)-partyPosition[index]):gap;
     if(index<4&&state.directSunlight&&d.party[index].p.cls==='Kindred'&&!d.party[index].dead){
        const actor=d.party[index];actor.hit(5,d.rd[index]);
     }
   },
   position(d,index,r,foes,nativeNear){
     const a=d.party[index],p=a.p,foeX=foes[0].windowX,initial=Math.abs(foeX-partyPosition[index]);
     const ghost=p.publication?.rules.some(v=>v.name==='Technovirus')&&foes[0].m.type==='humanoid'&&
       !foes[0].m.immune.includes('psychic');
     const front=nativeNear||ghost||['Barbarian','Monk','Paladin','Guard','Illrigger','Captain','Champion','Warden'].includes(p.cls)||p.short==='Bladesinger'||p.publication?.chassis.fists;
     const desired=front?5:Math.min(60,initial);
     partyPosition[index]+=Math.sign(foeX-partyPosition[index])*Math.min(p.speed,Math.max(0,initial-desired));
     if(ghost&&state.link&&state.device&&initial>p.speed+5&&a.bonus&&!a.used.has('windowWireWalk')&&
       p.publication.rules.some(v=>v.name==='Wire Walk')&&w.env==='modern'&&f.gate4===0){
       // The surveyed socket at the far end is both visible and at melee range
       // of this particular target. A generic nearby network is insufficient.
       a.bonus=false;a.used.add('windowWireWalk');a.spent++;partyPosition[index]=foeX-5;
     }
     const remaining=Math.abs(foeX-partyPosition[index]);d.combatReach=remaining;a.windowTargetGap=remaining;
     return !!(front&&remaining<=5);
   },
   windowReachable(d,e,ids,r){
     const live=ids.filter(i=>d.party[i].hp>0);
     if(!live.length)return [];
     // Printed ordinary attack, plus the native spell/breath route where the
     // signed combat runtime actually offers it. No generic cross-room melee.
     let range=e.m.windowReach;
     if(['Mage','Archmage','Flameskull','Thayan Apprentice'].includes(e.m.name)&&!e.blast)range=Math.max(range,60);
     const closest=live.reduce((a,b)=>Math.abs(partyPosition[a]-e.windowX)<=Math.abs(partyPosition[b]-e.windowX)?a:b);
     const targetX=partyPosition[closest],delta=targetX-e.windowX;
     if(e.windowMoved!==r){
       e.windowX+=Math.sign(delta)*Math.min(e.m.windowSpeed,Math.max(0,Math.abs(delta)-range));
       e.windowMoved=r;
     }
     e.nearParty=live.some(i=>Math.abs(e.windowX-partyPosition[i])<=5);
     d.combatReach=Math.abs(e.windowX-partyPosition[closest]);
     return live.filter(i=>Math.abs(partyPosition[i]-e.windowX)<=range);
   },
   bodyOwner(i){active=i;forceBody=true;},
 };
 const result=battle(day,alive,options);
 const loss=m.hp*w.count-result.hp,accounted=earned.reduce((s,x)=>s+x,0);
 if(Math.abs(accounted-loss)>1e-7)throw Error('Damage reconciliation '+[accounted,loss]);
 return [loss/(m.hp*w.count*w.rounds),...earned,day.party[0].spent,loss,result.turns];
}
const output={},seats=v=>Array.from({length:v},()=>[]);
for(const [env,roles] of Object.entries(regions)){
 const out={},keys=Object.keys(roles);
 for(const k of keys)out[k]=seats(8);
 const deck=panels[env+'/'+t];
 for(const w of deck){
    for(const [ri,seed] of seeds.entries()){
      const frames=Array.from({length:n},(_,j)=>frame(w,seed,j));
      // Aliases can only share if every paid card and permission is identical.
      const same=new Map();
      for(const k of keys){
        const entry=families.get(k),sig=entry.store+JSON.stringify(entry.f[w.brief][0]);
        if(same.has(sig)){out[k][w.w][ri]=same.get(sig);continue;}
        const summary=[];
        for(let mode=0;mode<2;mode++){
           const byShell=[];
           for(let shell=0;shell<2;shell++){
             const sums=new Array(8).fill(0);
             for(const f of frames){
               const actor=acquire(k,w.brief,f.u,f.di),v=battleWindow(actor,w,mode,shell,f);
               for(let ix=0;ix<v.length;ix++)sums[ix]+=v[ix]/n;
             }
             byShell.push(sums);
           }
           summary.push(byShell);
        }
        same.set(sig,summary);out[k][w.w][ri]=summary;
      }
    }
 }
 output[env]=out;
}
const file=path.join(work,'samples','level-'+lv+'.json.gz');
fs.writeFileSync(file+'.part',zlib.gzipSync(JSON.stringify({lv,n,seeds,runner,stamp,regions:output}),{level:3}));
fs.renameSync(file+'.part',file);
console.log('L'+lv+' '+Object.keys(output).length+' region(s), n='+n+' twice');
