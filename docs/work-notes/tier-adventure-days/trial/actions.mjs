import {Dice,Actor,SK,STAT,clip,mix} from './actors.mjs';
import {isWarlord} from '../../published-coverage/warlord_runtime.mjs';
import {beforeSkill,afterSkill,directSkill} from '../../published-coverage/source_actions_delta3.mjs';
import {linkParty,prepareRites,move as expansionMove,afterSkill as afterExpansionSkill,psi as expansionPsi,ill as expansionIll,kindred as expansionKindred} from '../../published-coverage/parity_actions.mjs';
import {singleSpellHealing} from './healing.mjs';
import {spendBarbsAdv} from './published-spells.mjs';
import {advanceBarbs,attachBarbs,barbsFace} from './barbs.mjs';
import {honed,honeyed,feyGuidance,paidChoice} from '../../published-coverage/official_feat_runtime.mjs';
const muscle=new Set(['Athletics','Stealth','Survival','Perception','Intimidation']);
import {taskCantrip,hasScout,callWildScout} from '../../published-coverage/task_permissions.mjs';
const casters=new Set(['Cleric','Druid','Wizard','Sorcerer','Warlock','Bard','Artificer']);
const needed=(list,x)=>list?.includes(x);
export const all=[0,1,2,3];
export class Day {
  constructor(world,profiles,lv,day,policy,condition,seed) {
    this.w=world;this.lv=lv;this.t=lv<5?1:lv<11?2:lv<17?3:4;this.id=day;
    this.policy=policy;this.condition=condition;this.envSeed=seed;
    this.r=new Dice(seed);this.rd=profiles.map((_,i)=>new Dice(seed^(0x94d0796*(i+1))));
    this.party=profiles.map(p=>new Actor(p,world,day,world.window[day],policy));
    attachBarbs(this);
    this.publicParty=profiles.some(p=>p.publication);
    this.warlordActive=this.party.some(isWarlord);
    this.featParty=profiles.some(p=>paidChoice(p)==='Fey Pact');
    for(let i=0;i<4;i++){const a=this.party[i];if(a.p.short==='Diviner')a.portent=Array.from({length:a.p.level>=14?3:2},()=>this.rd[i].die(20));}
    this.alarm=0;this.hours=0;this.long=false;this.rests=0;this.loss=0;
    this.job1=false;this.job2=false;this.at=0;this.credit=new Set();linkParty(this);
    const prep=world.cards?.[day]?.briefing;
    const prepMinutes=world.preparationMinutes?.[day]??(world.window[day]>=2||world.window[day]===1&&prep==='事前简报'?1:0);
    if(lv>=17&&prepMinutes)expansionPsi.prepareForesight(this,prepMinutes,{gather:true});
    if(prepMinutes&&this.parityActive)prepareRites(this,prepMinutes);
  }
  tick(inCombat=false){this.at++;this.parityLastTickSeconds=inCombat||this.sccField?6:60;advanceBarbs(this,this.parityLastTickSeconds);if(!inCombat)for(const a of this.party)a.round();}
  assigned(i,job){if(i===0&&job)this.credit.add(job);}
  choices(ids=all){return ids.filter(i=>this.party[i].hp>0);}
  cast(ids,n,opt={}) {
    let best=null,cost=100;
    for(const i of ids){
      const a=this.party[i];const pay=a.can(n,opt.min||0,opt);
      if(!pay)continue;
      const price=pay[0]==='wish'||pay[0]==='grand'||pay[0]==='wishArcanum'?19:
        pay[0]==='intervention'?8:pay[0]==='lesserSpellSurge'?pay[1]+.05:pay[0]==='slot'?pay[1]+.1:pay[0]==='arcanum'?pay[1]+.2:.05;
      if(price<cost){cost=price;best=[i,pay];}
    }
    if(!best||cost>(opt.budget??25))return null;
    this.party[best[0]].pay(n,best[1]);this.assigned(best[0],opt.job);
    return {i:best[0],rank:best[1][1],type:best[1][0]};
  }
  magic(ids,names,opt={}){for(const n of names){const q=this.cast(ids,n,opt);if(q)return q;}return null;}
  skillValue(i,s,dc,brief=true){
    const a=this.party[i],p=a.p;let m=p.mod[s]||0;
    if(p.cls==='Barbarian'&&p.level>=3&&a.rages&&muscle.has(s)&&s!=='Athletics')m=Math.max(m,p.stat[0]+(p.trained.has(s)?p.pb:0));
    if(p.floor[s]+m>=dc)return 1;
    let chance=clip((21+m-dc)/20);
    if(p.adv[s]||brief&&p.tags.has('identity')&&s==='Deception')chance=1-(1-chance)**2;
    if(a.wind)chance+=.16;if(a.genius)chance+=.13;
    if(p.short==='Soulknife'&&a.psi&&p.trained.has(s))chance+=.11;
    if(p.short==='Chronurgy'||p.short==='Diviner')chance+=.12;
    return Math.min(.995,chance);
  }
  best(ids,s,dc,brief=true){
    let best=-1,v=-1;
    for(const i of ids){if(this.party[i].hp<=0)continue;const q=this.skillValue(i,s,dc,brief);
      if(q>v){v=q;best=i;}}
    return best;
  }
  check(ids,s,dc,opt={}) {
    if(this.parityActive&&this.parityLastTickSeconds>=60&&opt.time!==false)
      for(const [j,b] of this.party.entries())if(!ids.includes(j)&&b.p.cls==='Psion'&&b.special.pubUsed?.psionicEnergy>=Math.ceil((b.p.publication?.chassis.energy?.[0]||4)/2))
        expansionPsi.restoration(b,{minutes:1});
    const i=this.best(ids,s,dc,opt.time!==false);
    if(i<0)return false;
    const a=this.party[i],p=a.p,d=this.rd[i],before=opt.time!==false;
    if(p.publication){
      const replaced=directSkill(this,ids,i,s,dc,opt);
      if(replaced!=null){if(replaced)this.assigned(i,opt.job);return replaced;}
    }
    if(this.parityActive)expansionPsi.declareSkill(this,i,s,opt);
    let mod=p.mod[s]||0,floor=p.floor[s]||1,edge=Number(!!p.adv[s])+(opt.edge||0);
    if(this.parityActive)mod+=expansionIll.vitalize(this,ids,i,dc,s);
    if(this.parityActive){mod+=expansionPsi.precognition(a);edge+=expansionKindred.checkEdge(a,s);}
    if(p.publication){const b=checkEdge(a,s,this.publicSite||{});if(b){edge+=b.edge;mod+=b.training;}}
    if(this.publicParty){const b=beforeSkill(this,ids,i,s,dc,opt);edge+=b.edge;mod+=b.mod;floor=Math.max(floor,b.floor);}
    if(s==='Stealth'&&p.gear.has('soft')&&opt.steps)edge++;
    if(s==='Stealth'&&p.cls==='Paladin')edge--;
    if(p.cls==='Barbarian'&&p.level>=3&&a.rages>0&&muscle.has(s)&&a.bonus&&!a.con&&(s==='Athletics'||p.stat[0]>(p.stat[STAT[({Stealth:'dex',Survival:'wis',Perception:'wis',Intimidation:'cha'})[s]]||0]))){
      if(!a.rageOn){a.rageOn=true;a.rages--;a.bonus=false;}
      mod=Math.max(mod,p.stat[0]+(p.trained.has(s)?p.pb:0));edge++;
      if(p.level>=18)floor=Math.max(floor,10+2*p.stat[0]-mod);
    }
    for(const [kind,name,skills,size,limited] of p.skillTraits){
      if(!skills.includes(s)||kind==='skilldie'||name==='Chronal Shift')continue;
      if(limited&&before&&!a.used.has(name)&&a.schoolUses<2){
        if(name==='Dragon'&&a.wild<=0||name==='Peerless Athlete'&&a.channel<=0)continue;
        if(name==='Dragon')a.wild--;if(name==='Peerless Athlete')a.channel--;
        a.used.add(name);a.schoolUses++;if(kind==='skilladv')edge++;else floor=Math.max(floor,size);
      }
    }
    let boost=0;
    if(before&&opt.help!==false){
      const helper=ids.find(j=>j!==i&&this.party[j].hp>0&&this.party[j].p.trained.has(s));
      if(helper!==undefined)edge++;
      const guid=ids.find(j=>this.party[j].hp>0&&paidChoice(this.party[j].p)!=='Fey Pact'&&taskCantrip(this.party[j].p,'Guidance',this.party[j].window)&&!this.party[j].con&&!this.party[j].rageOn);
      if(guid!==undefined){boost+=this.rd[guid].die(4);this.party[guid].con='Guidance';}
      else if(this.featParty)boost+=feyGuidance(this,ids,s,before);
    }
    if(s==='Stealth'&&ids.some(j=>this.party[j].con==='Pass without Trace'))boost+=10;
    let inspiration=0,portent=0;
    if(before)for(const j of ids){
      const b=this.party[j];if(j!==i&&b.hp>0&&b.inspire&&b.bonus&&b.p.inspire&&dc>floor+mod+boost){
        b.inspire--;b.bonus=false;inspiration=b.p.inspire;break;
      }
    }
    for(const j of ids){const b=this.party[j];if(!b.portent||b.hp<=0||floor+mod+boost>=dc)continue;
      const eligible=b.portent.filter(n=>n+mod+boost>=dc);
      if(eligible.length){portent=Math.min(...eligible);b.portent.splice(b.portent.indexOf(portent),1);break;}}
    if(a.special.barbsAdv&&spendBarbsAdv(a))edge++;
    const face=barbsFace(a,d,edge,(opt.edge||0)<0||s==='Stealth'&&p.cls==='Paladin');
    let total=Math.max(portent||face,floor)+mod+boost-2*a.exhaust;
    if(total<dc&&inspiration)total+=d.die(inspiration);
    if(total<dc&&paidChoice(p)==='Tactical Combatant')total=honed(a,dc,total,d);
    else if(total<dc&&a.wind){const n=d.die(10);if(total+n>=dc){a.wind--;total+=n;}}
    if(total<dc&&a.psi>0&&p.short==='Soulknife'&&p.trained.has(s)){
      const n=d.die(6+2*[5,11,17].filter(k=>p.level>=k).length);if(total+n>=dc){a.psi--;total+=n;}
    }
    if(total<dc&&p.short==='Fiend'&&p.level>=6&&a.schoolUses<Math.max(1,p.stat[5])){a.schoolUses++;total+=d.die(10);}
    if(total<dc&&a.maneuver&&p.skillTraits.some(v=>v[0]==='skilldie'&&v[2].includes(s))){a.maneuver--;total+=d.die(p.level>=18?12:p.level>=10?10:8);}
    if(total<dc&&p.short==='Lore'&&p.level>=14&&a.inspire){const n=d.die(p.inspire);if(total+n>=dc){total+=n;a.inspire--;}}
    for(const j of ids){const b=this.party[j];
      if(b.hp<=0)continue;
      if(total<dc&&b.genius>0&&b.react&&total+b.p.prime>=dc){b.genius--;b.react=false;total+=b.p.prime;}
    }
    if(total<dc&&p.short==='Chronurgy'&&p.level>=14&&a.react&&a.exhaust<1){total=dc;a.exhaust++;a.react=false;}
    if(total<dc&&p.short==='Chronurgy'&&p.level>=3&&a.react&&a.schoolUses<2){a.schoolUses++;a.react=false;total=d.die(20)+mod+boost;}
    if(total<dc&&p.cls==='Rogue'&&p.level===20&&!a.used.has('luck')&&20+mod+boost>=dc){a.used.add('luck');total=20+mod+boost;}
    if(p.publication)total=onRoll(a,s,dc,total,d,this.publicSite||{});
    if(this.publicParty)total=afterSkill(this,ids,i,s,dc,total,{...opt,face:portent||face});
    if(this.parityActive)total=afterExpansionSkill(this,ids,i,s,dc,total,{...opt,face:portent||face});
    if(paidChoice(p)==='Fey Pact')total=honeyed(a,s,dc,total,mod,floor,edge,boost,d);
    const success=total>=dc;
    if(success)this.assigned(i,opt.job);
    for(const j of ids)if(this.party[j].con==='Guidance')this.party[j].con='';
    return success;
  }
  scout(ids,dc,opt={}){
    this.tick();
    if(opt.visible&&this.policy!==2&&this.magic(ids,['Arcane Eye','Clairvoyance'],{budget:7,material:true,job:opt.job}))return true;
    let fam=opt.visible&&ids.some(i=>hasScout(this.party[i]));
    if(!fam&&opt.visible&&opt.time!==false&&this.policy!==2){
      fam=ids.some(i=>callWildScout(this.party[i]));
    }
    if(!fam&&opt.visible&&opt.time!==false&&this.policy!==2&&(this.window>0||this.w.window[this.id]>0||opt.minutes>=1)){
      const available=ids.filter(i=>!this.party[i].con&&this.party[i].prepared.has('Flock of Familiars'));
      if(available.length)fam=!!this.cast(available,'Flock of Familiars',{budget:4});
    }
    return this.check(ids,opt.track?'Survival':'Investigation',dc,{edge:fam?1:0,...opt})||
      (!!opt.fallback&&this.check(ids,'Perception',dc+2,opt));
  }
  stealth(ids,dc,quiet=true,job=''){
    this.tick();
    if(this.policy!==2&&quiet&&!ids.some(j=>this.party[j].con==='Pass without Trace'))this.cast(ids,'Pass without Trace',{budget:5,job});
    const ok=this.check(ids,'Stealth',dc,{steps:true,job});
    if(!ok)this.alarm++;
    return ok;
  }
  lock(ids,dc,quiet,job=''){
    this.tick();
    if(this.policy===1&&!quiet&&this.cast(ids,'Knock',{budget:8,job})){this.alarm++;return true;}
    const worker=this.best(ids,'Tools',dc,quiet);
    if(this.check(ids,'Tools',dc,{job,time:quiet}))return true;
    if(!quiet&&this.cast(ids.filter(i=>i!==worker),'Knock',{job})){this.alarm++;return true;}
    return false;
  }
  talk(ids,dc,proof=0,job=''){
    this.tick();
    return this.check(ids,'Persuasion',dc,{edge:proof,job});
  }
  send(ids,dc,job=''){
    this.tick();
    return !!this.cast(ids,'Sending',{job})||ids.some(i=>this.party[i].p.gear.has('stones'))&&this.r.die(2)===1||this.check(ids,'Survival',dc,{job});
  }
  move(ids,dist,n=1,job=''){
    this.tick();const living=this.choices(ids);if(!living.length)return false;
    for(const i of living){
      const a=this.party[i],p=a.p;
      const dash=p.speed*(n===1&&(['Monk','Rogue'].includes(p.cls)&&p.level>=2)?3:2);
      if(dash>=dist&&n===1){this.assigned(i,job);return true;}
      if(this.parityActive&&(n===1||living.length>=n)&&expansionMove(this,i,dist,{travellers:n,allowsBonusDash:true})){this.assigned(i,job);return true;}
      if(n===1&&p.flags.teleport?.some(v=>p.speed+parseInt(v)>=dist)){
        if(p.short==='Sorrow Knight'){
          if(!a.bonus||!a.wind)continue;a.bonus=false;a.wind--;a.hp=Math.min(p.hp,a.hp+this.rd[i].die(10)+p.level);
        }else{if(a.used.has('jump'))continue;a.used.add('jump');}
        this.assigned(i,job);return true;
      }
    }
    if(n<=2&&dist<=500&&this.cast(living,'Dimension Door',{job}))return true;
    if(n<=1&&dist<=90&&this.cast(living,'Misty Step',{job}))return true;
    const movers=living.filter(i=>{
      const p=this.party[i].p;
      const fast=(p.cls==='Monk'||p.cls==='Rogue')&&p.level>=2;
      return dist<=p.speed*(fast?5:3)&&(n===1||p.stat[0]>=1||living.length>=n);
    });
    return movers.length>0&&this.check(movers,'Athletics',12+Math.ceil((dist-50)/15),{job,time:false});
  }
  rest(option='cost'){
    const need=this.party.some(a=>a.hp<a.p.hp*.75||a.p.cls==='Warlock'&&a.slots.some((v,i)=>v<a.p.slots[i])||
      a.p.cls==='Fighter'&&a.p.level>=2&&!a.surge||a.p.cls==='Monk'&&a.focus<a.p.level*.6);
    if(this.condition==='rush'&&option!=='safe')return false;
    if(option!=='safe'&&this.policy!==3&&(!need||this.policy===2))return false;
    if(option!=='safe')this.alarm++;
    this.rests++;this.hours++;advanceBarbs(this,3600);for(const a of this.party)a.rest(false,this.r);
    if(this.party.some(a=>a.p.publication?.chassis.restFive))afterRestParty(this);
    return true;
  }
  overnight(){this.hours+=8;this.long=true;this.sccDawns=(this.sccDawns??0)+1;advanceBarbs(this,28800);for(const a of this.party)a.rest(true,this.r);}
  heal(ids,target,maximum=false){
    this.tick();const patient=this.party[target];
    for(const i of this.choices(ids)){
      const a=this.party[i];if(a.lay&&a.bonus){const amt=Math.min(a.lay,patient.p.hp-patient.hp);if(amt>0){a.lay-=amt;a.bonus=false;patient.hp+=amt;return true;}}
    }
    for(const n of ['Healing Word','Cure Wounds','Heal']){
      const b=this.cast(ids,n);if(!b)continue;
      const a=this.party[b.i],d=this.rd[b.i],sides=n==='Healing Word'?4:8;
      const max=maximum||a.p.short==='Life'&&a.p.level>=17;
      const points=n==='Heal'?70+10*(b.rank-6):(max?2*b.rank*sides:d.sum(2*b.rank,sides))+a.p.prime;
      return singleSpellHealing(a,patient,[b.type,b.rank],points,n==='Heal'?points:2*b.rank*sides+a.p.prime)>0;
    }
    for(const i of this.choices(ids)){
      const a=this.party[i];if(!a.p.publication||patient.dead)continue;
      const route=healChoice(a,5,patient.p.hp-patient.hp,true,a.bonus,this.rd[i],patient.p.hp,patient.hp);
      if(route){const healed=route.run(patient);patient.hp=Math.min(patient.p.hp,patient.hp+healed);return true;}
    }
    return false;
  }
}
import {checkEdge,onRoll,afterRestParty,healChoice} from '../../published-coverage/typed_actions.mjs';
