const facts=a=>a?.p?.publication?.helianaFunded;
const chef=a=>facts(a)?.identity.startsWith('Bard/');
const bio=a=>facts(a)?.identity.startsWith('Wizard/');
const status=a=>a.special.heliana;
const diceOf=a=>6+2*[5,10,15].filter(l=>a.p.level>=l).length;
function event(a,name,extra={}){a.w.vectorEvent?.({kind:'paid subclass',actor:a.vectorActor??a.p.cls,action:name,...extra});}
export function init(a){
  if(!facts(a))return;
  const prepared=a.window>=2,flavour=a.policy===1?'Sour':a.policy===3?'Umami':'Sweet';
  a.special.heliana={filled:bio(a)&&a.p.level>=14&&prepared,active:'',expiry:0,base:a.p,relapse:0,exhaust:0,
    treats:chef(a)&&prepared?Math.max(1,a.p.stat[5]):0,flavour,previousTreat:[],recovered:false,split:0};
  a.helStats={first:0,firstReady:0,next:0,nextReady:0,afterDose:0,afterDoseReady:0,consumed:0,restCrafts:0,usedLastFight:false};
}
export function battle(day,ids){
  for(const i of ids){
    const a=day.party[i];if(!bio(a)||a.p.level<14||a.hp<=0)continue;
    const s=status(a),h=a.helStats;
    if(!h.first){h.first++;h.firstReady+=Number(s.filled);}
    else{h.next++;h.nextReady+=Number(s.filled);if(h.usedLastFight){h.afterDose++;h.afterDoseReady+=Number(s.filled);}}
    h.usedLastFight=false;
  }
}
export function metrics(a){const h=a.helStats??{};return ['first','firstReady','next','nextReady','afterDose','afterDoseReady','consumed','restCrafts'].map(k=>h[k]??0);}
function projection(a,form){
  const s=status(a),z=s.base,stat=[...z.stat],save=[...z.save],mod={...z.mod};
  const p={...z,stat,save,mod,adv:{...z.adv},publication:{...z.publication,weapon:[...z.publication.weapon]}};
  p.speed=Math.max(0,p.speed-5*s.exhaust);
  if(!form)return p;
  const oriented=form==='Brutish'?0:1,delta=Math.max(0,stat[3]-stat[oriented]);
  stat[oriented]+=delta;save[oriented]+=delta;
  if(oriented===0)mod.Athletics+=delta;
  else{mod.Stealth+=delta;mod.Tools+=delta;}
  if(form==='Swift'){p.speed*=2;if(!a.storyHaste)p.ac+=2;p.ac+=delta;}
  else{
    p.atts=Math.max(2,p.atts);
    p.publication.weapon[0]??={name:'Dagger',hit:p.pb+stat[1],flat:stat[1],range:20,longRange:60,dice:1,die:4,type:'piercing',crit:20,edge:0};
    p.publication.weapon[1]={name:'Brutish appendage',hit:p.pb+stat[0],flat:stat[0],range:5,longRange:5,dice:2,die:10,type:'slashing',crit:20,edge:0};
  }
  return p;
}
export function elapsed(day){
  for(const a of day.party??[]){
    const s=a.special?.heliana;if(!s)continue;
    if(s.active&&(day.sccTime??0)>=s.expiry){
      s.active='';s.exhaust++;a.exhaust++;s.relapse=(day.sccTime??0)<s.expiry+6?(a.special.ownerTurns??0)+1:0;
      if(s.relapse){a.react=false;a.bonus=false;}
      a.p=projection(a,'');event(a,'Endocrine Overload / relapse',{outcome:{exhaustion:a.exhaust,next_turn:s.relapse}});
    }
  }
}
export function activate(a,d){
  const s=a?.special?.heliana;if(!s?.filled||s.active||!a.bonus||a.hp<=0||lethargic(a))return false;
  const name=facts(a).style;if(!['Swift','Brutish'].includes(name))return false;
  s.filled=false;s.active=name;s.expiry=(d.sccTime??0)+60;a.bonus=false;a.spent++;a.p=projection(a,name);
  a.helStats.consumed++;a.helStats.usedLastFight=true;
  event(a,'Endocrine Overload / '+name,{cost:{bonus:1,stored_capsule:1},outcome:{expiry:s.expiry}});return true;
}
export function lethargic(a){const s=a?.special?.heliana;return !!s?.relapse&&(a.special.ownerTurns??0)<=s.relapse;}
export const swift=a=>a?.special?.heliana?.active==='Swift';
export function extraAttack(a){return swift(a)&&!a.storyHaste;}
export function fatigue(a){return a?.special?.heliana?.exhaust??0;}
export function abilityEdge(a,attr){const f=a?.special?.heliana?.active;return Number(f==='Swift'&&attr===1||f==='Brutish'&&(attr===0||attr===2));}
export function merge(old,positive){return positive?(old<0?0:1):old;}
export function proneEdge(a){return Number(facts(a)?.improvements?.includes('Third Leg'));}
export function start(a,d){
  const s=a?.special?.heliana;if(!s)return;
  if(facts(a).style==='Slow Cooking')a.temp=Math.max(a.temp,a.p.pb);
  if(s.active==='Brutish')a.temp=Math.max(a.temp,Math.max(2,2*a.p.stat[3]));
}
export function initiative(a,r){return facts(a)?.improvements?.includes('Spidersense')?r.die(4):0;}
function recover(a,r){
  const s=status(a);
  if(facts(a).style!=='Patissier'||s.recovered||a.inspire<=0)return;
  const choices=[];
  for(let i=0;i<Math.min(5,a.slots.length);i++)for(let j=a.slots[i];j<(a.p.slots[i]??0);j++)choices.push(i+1);
  if(!choices.length)return;
  s.recovered=true;a.inspire--;a.spent++;const budget=r.die(diceOf(a)),best=[[]];
  for(const rank of choices.sort((x,y)=>y-x))for(let rem=budget;rem>=rank;rem--){
    if(!best[rem]&&best[rem-rank])best[rem]=[...best[rem-rank],rank];
  }
  const paid=best.findLast(Array.isArray);
  for(const rank of paid)a.slots[rank-1]++;
  event(a,'Patissier / recovered spell slots',{cost:{inspiration:1},outcome:{budget,restored:paid}});
}
export function rest(a,long,d){
  if(!facts(a))return;
  const s=status(a);
  if(long){s.recovered=false;s.split=0;s.exhaust=Math.max(0,s.exhaust-1);s.relapse=0;}
  if(bio(a)&&a.p.level>=14){if(!s.filled)a.helStats.restCrafts++;s.filled=true;}
  if(chef(a)){s.treats=Math.max(1,a.p.stat[5]);if(!long)recover(a,d);}
  a.p=projection(a,'');
}
export function cast(a,n,pay){
  if(!bio(a))return;
  a.special.bioHeal=null;
  if(!pay||pay[1]<=0||!a.w.bioSpellNames?.includes(n))return;
  // For hostile spells the caster is the expressly legal beneficiary. When
  // a real friendly spell target is supplied below, only the unspent pulse remains.
  a.special.bioHeal={name:n,amount:2*pay[1],used:false};
  if(a.hp<a.p.hp){const got=Math.min(a.p.hp-a.hp,2*pay[1]);a.hp+=got;a.special.bioHeal.used=true;event(a,'Biostimulation',{outcome:{restored_hp:got}});}
}
export function patient(a,t){
  const p=a.special?.bioHeal;if(!p||p.used||!t||t.dead||t.hp>=t.p.hp)return;
  const got=Math.min(t.p.hp-t.hp,p.amount);t.hp+=got;p.used=true;event(a,'Biostimulation',{outcome:{restored_hp:got,patient:t.vectorActor??null}});
}
export function focus(a,n){
  if(!bio(a)||a.p.level<10||a.special.heliana.split>=Math.max(1,a.p.stat[3])||!a.prepared.has(n))return false;
  a.special.heliana.split++;a.spent++;event(a,'Spell Splitter',{cost:{use:1},outcome:{also_target_self:n}});return true;
}
export function flavourAtRest(a,field){
  if(!chef(a))return;
  const s=status(a);if(field===4||field===5)s.flavour='Salty';else if(field===6)s.flavour='Umami';
}
export function feed(day,i,live,near,options,hit,attack,damage){
  const a=day.party[i],s=a?.special?.heliana;if(!s||!chef(a)||!s.treats||!a.bonus||!a.inspire||!live.length)return;
  const targets=(day.battleIds??[i]).filter(j=>{
    const ally=day.party[j];
    return ally.hp>0&&!ally.dead&&!ally.away&&ally.react&&(i===j||(day.combatReach??30)<=60||Math.abs(i-j)<=1)&&
      !(ally.special.foodUntil>=(ally.special.ownerTurns??0))&&(s.flavour!=='Sweet'||ally.temp<a.p.stat[5]+3);
  }).sort((j,k)=>Number(j===i)-Number(k===i));
  if(!targets.length)return;
  a.bonus=false;a.inspire--;a.spent++;
  for(const j of targets.slice(0,s.treats)){
    const ally=day.party[j];ally.react=false;s.treats--;
    const die=diceOf(a);ally.special.food=s.flavour;ally.special.foodDie=die;ally.special.foodUntil=(ally.special.ownerTurns??0)+1;
    if(s.flavour==='Sweet'){ally.temp=Math.max(ally.temp,day.rd[i].die(die)+a.p.stat[5]);}
    if(a.p.level>=14&&live[0].hp>0){
      const t=live[0];attack(day,j,t,!!near,{extra:'single',ally:false,round:options.round||1});
    }
  }
  event(a,'Petit Fours',{cost:{bonus:1,inspiration:1},outcome:{flavour:s.flavour}});
}
export function food(a,f){return a?.special?.food===f&&(a.special.foodUntil??-1)>=(a.special.ownerTurns??0);}
