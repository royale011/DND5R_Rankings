/* A replay runs the original complete scenario with an actual subject, ordinary
   replacement and fixed Bard. Random streams for the compared seats are paired. */
import fs from 'node:fs';
import {prepareProfiles,commoner,Actor,mix} from './tier-adventure-days/trial/actors.mjs';
import {Day} from './tier-adventure-days/trial/actions.mjs';
import {readyCombat,setup} from './tier-adventure-days/trial/combat.mjs';
import {earlyScenes} from './tier-adventure-days/trial/scenes.mjs';
import {highScenes} from './tier-adventure-days/trial/high.mjs';
import {result,windowFor} from './tier-adventure-days/field-trial/jobs.mjs';
import {bindShelves} from './published-coverage/spell_permissions.mjs';
import {settingDay} from './published-coverage/setting_days.mjs';
const supplied=JSON.parse(fs.readFileSync(0,'utf8'));let spec=supplied;
const world={...spec.world,sccBarbsMode:spec.mode,vectorSccRange:spec.barbsRange??60,vectorArcana:spec.vectorArcana===true,publishedSetting:spec.region==='standard'?'':spec.region};
world.window=world.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0);
world.clericSet=new Set(world.clericList);
world.field=JSON.parse(fs.readFileSync(new URL('./tier-adventure-days/field-trial/field-settings.json',import.meta.url),'utf8'));
const rows=spec.profiles;
const indexed=Object.fromEntries(Object.entries(spec.identities).map(([role,k])=>[role,world.publishedTables?.[k]]));
bindShelves({lv:spec.level,profiles:rows,families:spec.families},{...world,publishedTables:world.publishedTables?indexed:null});
let trace=null,clock=0;
function snap(a){
  if(!a)return null;
  return {hp:a.hp,temporary_hp:a.temp,spell_slots:[...(a.slots??[])],concentration:a.con??null,bonus:!!a.bonus,
    reaction:!!a.react,hit_dice:a.hd,leadership_spent:a.special?.ktWarlord?.used??0,
    leadership_spent_this_turn:a.special?.ktWarlord?.turnSpent??0,expenditure:a.spent??0,dead:!!a.dead};
}
function record(e){if(trace&&trace.length<spec.traceLimit)trace.push({step:trace.length,time:clock,...e});}
world.vectorEvent=record;
world.barbsTrace=(kind,e)=>record({kind,action:'Silvery Barbs',actor:e.caster??null,target:e.target?.p?.vectorActor??null,
  observed:{kind:e.kind??null,before:e.before??null,after:e.after??null,changed:e.changed??null,payment:e.payment??null}});
for(const [method,action] of [['pay','spell payment'],['hit','suffer damage'],['round','begin owner turn'],['deathSave','death save'],['rest','complete rest']]){
  const old=Actor.prototype[method];
  Actor.prototype[method]=function(...args){
    const before=trace?snap(this):null;
    const value=old.apply(this,args);
    if(trace)record({kind:'transition',actor:this.vectorActor??this.p.vectorActor??this.p.cls,target:null,
      action:method==='pay'?args[0]:action,before,after:snap(this),cost:method==='pay'?args[1]:null,
      observed:method==='hit'?{incoming:args[0],hp_removed:before.hp-this.hp}:null});
    return value;
  };
}
const tick=Day.prototype.tick;
Day.prototype.tick=function(combat=false){const ret=tick.call(this,combat);clock+=combat?6:60;return ret;};
const rest=Day.prototype.rest;
Day.prototype.rest=function(option){
  if(spec.rest?.short==='forbid'||spec.rest?.max_short!=null&&this.rests>=spec.rest.max_short){
    record({kind:'choice',action:'short rest',actor:'party',outcome:'unavailable'});return false;
  }
  const before=this.rests,v=rest.call(this,option);
  if(this.rests>before)clock+=3600;
  return v;
};
const overnight=Day.prototype.overnight;
Day.prototype.overnight=function(){
  if(spec.rest?.long==='forbid'){record({kind:'choice',action:'long rest',actor:'party',outcome:'unavailable'});return false;}
  const v=overnight.call(this);clock+=28800;return v;
};
const actors=prepareProfiles(rows,world);actors.forEach(readyCombat);
const stages=[...earlyScenes,...highScenes],l=spec.level,t=Number(l>=5)+Number(l>=11)+Number(l>=17);
function stratum(i,j,seed){const h=mix(seed^Math.imul((i>>>6)+1,j+971)),q=i&63;return (((q*(1+2*(h&31))+(h>>>6))&63)+mix(h^Math.imul(q+1,7919))/4294967296)/64;}
function choose(arr,u){let n=0;for(const [value,p] of arr){n+=p;if(u<n)return value;}return arr.at(-1)[0];}
function form(ids,di){
  if(ids.length===1)return ids[0];
  function val(ix){const p=rows[ix];
    if(p.short==='Stars')return di%5===2||di===13?Number(p.mode==='龙'):di===15?Number(p.mode==='圣杯'):Number(p.mode==='弓');
    if(p.short==='Armorer')return Number(p.mode===(di%5===2||di===18?'潜入':'守护'));
    if(p.short==='Land')return Number(p.mode===(di%5===0?'热带':'温带'));
    return 0;
  }
  return ids.reduce((a,b)=>val(b)>val(a)?b:a);
}
function selected(key,win,stock,u,di){return actors[form(choose(spec.families[key][win][stock],u),di)];}
function fieldRoll(s,seat,ix,seed){
  const di=spec.task,branch=spec.branch,locked=spec.locked,w=windowFor(t+1,di,branch);
  const salt=mix(seed^Math.imul(l+1,2971215073)^Math.imul(2*di+branch+1,805459861));
  function uniform(salt,code){const b=ix>>>6,pos=ix&63,perm=mix(salt^Math.imul(b+1,code));return (((pos*(1+2*(perm&31))+(perm>>>6))&63)+mix(perm^Math.imul(pos+1,7919))/4294967296)/64;}
  const g=spec.stock??choose(spec.gear.map((v,i)=>[i,v]),uniform(salt,7121));
  const ids=choose(spec.families[seat][w][g],uniform(salt^0xbb71bf41,17519));
  function preference(ix){const p=actors[ix];if(p.short==='Stars')return di<3?(p.mode==='圣杯'?2:0):p.mode==='龙'?2:0;
    if(p.short==='Armorer')return di>=12?(p.mode==='潜入'?2:0):(p.mode==='守护'?2:0);
    if(p.short==='Land')return ['Fly','Invisibility','Wall of Stone','Web'].filter(n=>p.known.has(n)).length;
    return p.ac*.005+p.speed*.001;}
  const p=actors[ids.reduce((a,b)=>preference(b)>preference(a)?b:a)];
  const value=result(p,world,l,di,branch,locked,s,mix(salt^Math.imul(ix+1,0x9e3779b1)));
  return [value];
}
function dayRoll(policy,seat,ix,seed){
  const days=spec.days,first=days[0],salt=mix(seed^Math.imul(l,2971215073)^Math.imul(first+1,805459861));
  const gear=spec.stock??choose(spec.gear.map((v,i)=>[i,v]),stratum(ix,7,salt));
  const u0=stratum(ix,131,salt^0xba71b451),u4=stratum(ix,47,salt^0x6d2b79f5);
  const win=world.window[first],ref=selected('reference',win,gear,0,first),own=selected(seat,win,gear,u0,first);
  const rear=spec.team==='bard'?selected('bard',win,gear,u4,first):ref;
  const helpers=['Guard','Guide'].map(j=>commoner(ref,j));helpers.forEach(readyCombat);
  const bodies=[own,...helpers,rear];
  const enchant=gear>0&&(t===3||t===2&&gear!==2)&&stratum(ix,31,salt^0xd1570651)<.5;
  let previous=null;const values=[];
  for(let step=0;step<days.length;step++){
    const di=days[step],d=new Day(world,bodies,l,di,policy,'center',mix(salt^Math.imul(ix+1,0x9e3779b1)^Math.imul(step,271)));
    if(previous&&spec.carry){
      d.party=previous.party;d.hours=previous.hours;d.sccDawns=previous.sccDawns;d.sccTime=previous.sccTime;
      d.warlordEncounter=previous.warlordEncounter;
      for(const a of d.party){a.day=di;a.sccDay=d;}
      if(spec.rest?.between==='short')d.rest('safe');else if(spec.rest?.between==='long')d.overnight();
    }else for(const a of d.party){a.magicPrimary=enchant;setup(a);}
    d.party.forEach((a,j)=>a.vectorActor=[seat,'guard','guide',spec.team==='bard'?'fixed bard rear':'ordinary rear'][j]);
    const start=trace?d.party.map(snap):null;
    const [combat,civil,primary,secondary,both]=spec.region==='standard'?stages[di](d):settingDay(d,spec.region);
    const share=world.cards[di].combat_points/100;
    const metrics=[share*combat+(1-share)*civil,combat,civil,primary,secondary,both,d.rests,d.party[0].spent,
                   d.party[0].surgesUsed,d.jobs||0,d.gates||0,Number(d.damaged||0),Number(d.ring||0)];
    record({kind:'outcome',actor:'whole party',target:world.cards[di].name,action:'finish scenario',unit:'delivery fraction',
            before:start,after:trace?d.party.map(snap):null,outcome:metrics.slice(0,6)});
    values.push(...metrics);previous=d;
  }
  return values;
}
function evaluate(job){
  spec={...supplied,...job};
  const run=spec.kind==='field'?fieldRoll:dayRoll,seats=spec.seats??(spec.kind==='field'?['candidate','reference','bard']:['candidate','reference']);
  const all={};
  for(const seat of seats){
    const scores=[];
    for(const p of spec.policies){
      let v=0;
      for(let i=0;i<spec.screen;i++){
        const observed=run(p,seat,i,spec.train);
        if(spec.kind==='field'||spec.days.length===1)v+=observed[0];
        else for(let j=0;j<spec.days.length;j++)v+=observed[13*j]/spec.days.length;
      }
      scores.push([v,p]);
    }
    let policy=scores[0][1],best=scores[0][0];for(const [v,p] of scores.slice(1))if(v>best+1e-10){policy=p;best=v;}
    const sums=[],paths=[];
    for(let i=0;i<spec.samples;i++){
      trace=i<spec.traceSamples?[]:null;clock=0;
      const row=run(policy,seat,i,spec.seed);
      for(let j=0;j<row.length;j++)sums[j]=(sums[j]??0)+row[j];
      if(trace)paths.push(trace);trace=null;
    }
    all[seat]={policy,mean:sums.map(x=>x/spec.samples),traces:paths};
  }
  return {samples:spec.samples,seed:spec.seed,training_seed:spec.train,screen:spec.screen,seats:all};
}
console.log(JSON.stringify(supplied.jobs?supplied.jobs.map(evaluate):evaluate({})));
