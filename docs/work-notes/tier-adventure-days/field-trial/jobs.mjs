import {Actor,Dice,clip,preparedFormulas} from '../trial/actors.mjs';
import {Day} from '../trial/actions.mjs';
import {healChoice,mitigate} from '../../published-coverage/typed_actions.mjs';
import {fieldAid,saveAdjust} from '../../published-coverage/source_actions_delta3.mjs';
import {site,settingDuty} from '../../published-coverage/setting_days.mjs';
import {siteChange} from '../../published-coverage/concentration.mjs';
import * as wl from '../../published-coverage/warlord_runtime.mjs';
import * as wf from '../../published-coverage/warlord_fields.mjs';
import {summerReady,summerPlan,betterArea} from '../../published-coverage/book-extra-wind.mjs';
import {massPlan,groupCast,blessHealed,barrier,damageAfterBarrier,placePrayer,resolvePrayer,endTurn} from '../trial/healing.mjs';
import {barbs} from '../trial/published-spells.mjs';
import {advanceBarbs,attachBarbs,barbsAvailable,barbsFace,barbsFieldSave,barbsTest,sccSuccess,usedLegendary} from '../trial/barbs.mjs';
import {barbsMode} from '../trial/barbs-profiles.mjs';
import {mobileControl} from '../../published-coverage/field_control.mjs';
import {fieldControl as expansionControl,fieldControlTarget} from '../../published-coverage/parity_field_control.mjs';
import {usesOf} from '../trial/spell-usage.mjs';
import {plainAbility,paidChoice} from '../../published-coverage/official_feat_runtime.mjs';
import {linkParty as linkExpansion,prepareRites,move as expansionMove,psi as expansionPsi,pug as expansionPug,kindred as expansionKindred,saveEdge as expansionSaveEdge,afterSave as expansionSave,beforeInjury as expansionInjury,afterInjury as expansionInjured} from '../../published-coverage/parity_actions.mjs';
const solo=[0],attr={str:0,dex:1,con:2,int:3,wis:4,cha:5};
const scales=(tier,a)=>a[tier-1];
const prefs=[
 ['Aid','Death Ward','Wall of Force','Healing Word','Warding Bond'],
 ['Healing Word','Heal','Dimension Door','Cure Wounds','Death Ward'],
 ['Aid','Wall of Stone','Healing Word','Dimension Door','Fly'],
 ['Enhance Ability','Foresight'],['Bless','Foresight'],['Bless','Foresight'],
 ['Shield','Death Ward','Freedom of Movement'],['Web','Wall of Force','Hypnotic Pattern','Hold Monster','Command'],
 ['Dispel Magic','Counterspell','Silence'],['Bless','Faerie Fire','Foresight'],['Dimension Door','Fly','Freedom of Movement','Water Breathing'],
 ['Mass Healing Word','Aura of Vitality','Healing Spirit','Cure Wounds','Heal'],
 ['Arcane Eye','Speak with Dead','Detect Thoughts','Clairvoyance','Scrying','Comprehend Languages'],
 ['Tongues','Zone of Truth','Detect Thoughts','Speak with Animals','Sending'],
 ['Pass without Trace','Water Breathing','Dispel Magic','Fly','Knock'],
 ['Fabricate','Create Food and Water','Create or Destroy Water','Stone Shape','Goodberry'],
 ['Sending','Dimension Door','Teleport','Plane Shift','Arcane Eye','Dispel Magic','Gate']
];
export const lockFields=new Set([0,1,2,3,4,5]);
for(const i of [0,1,2,11])prefs[i].push('Holy Nova','Mass Healing Word','Mass Cure Wounds','Mass Heal');
for(const i of [0,2])prefs[i].push('Prayer of Mending','Tortoise Shell');
prefs[6].push('Tortoise Shell');prefs[7].push('Searing Orb',"Leomund's Lamentable Belaborment");
prefs[8].push('Buzzing Bee','Insidious Rhythm');prefs[15].push('Conjure Tools');
for(const i of [0,2,4,5])prefs[i].push('Motivational Speech');
prefs[1].push('Vortex Warp');prefs[10].push('Kinetic Jaunt','Air Bubble');
prefs[12].push('Flock of Familiars');prefs[14].push('Air Bubble');
export function fieldPlan(p,idx,win){
  p.fieldPlans??=new Map();let k=idx*4+win;if(p.fieldPlans.has(k))return p.fieldPlans.get(k);
  const names=new Set(p.known),wanted=p.publication?.books?.includes('CrookedMoon24')&&[0,1,2,11].includes(idx)?
    ['Summer Winds',...prefs[idx]]:prefs[idx];
  const can=win===3?p.longBook:win===2?p.shortBook:[];
  const capacity=win===3?(p.fullLongPreparation||['Cleric','Druid','Wizard','Artificer'].includes(p.cls)?p.prepCapacity:1):win===2&&p.cls==='Wizard'&&p.level>=5?1:0;
  const add=wanted.filter(n=>can.includes(n)&&!names.has(n)).slice(0,capacity);
  const drop=[...p.releasable].filter(n=>!wanted.includes(n)).reverse();
  const other=p.prepCapacity-p.releasable.size;
  for(let i=0;i<Math.min(add.length,other+drop.length);i++){
    if(i>=other)names.delete(drop[i-other]);names.add(add[i]);
  }
  p.fieldPlans.set(k,names);return names;
}
export function windowFor(t,id,c){
  if(id>=12)return c?(id===12||id===15||id===16?3:2):(id===13?1:0);
  if(id<3)return c?1:0;
  return c?0:1;
}
function fresh(d){d.tick();return d.party[0];}
function cast(d,n,opt={}){const a=d.party[0],pay=a.can(n,0,opt);if(!pay)return null;a.pay(n,pay);return pay;}
function bestSpell(d,names,opt={}){for(const name of names){const q=cast(d,name,opt);if(q)return [name,q[1]];}return null;}
function check(d,ability,dc,opt={}){return d.check(solo,ability,dc,opt);}
function chance(d,b,dc){return d.r.die(20)+b>=dc;}
function reachable(a,dist){return a.p.speed+5>=dist;}
function save(d,index,dc,a=d.party[0]){
  const p=a.p;let roll=barbsFace(a,d.r,d.parityActive?expansionSaveEdge(a,index):0);let amount=roll+p.save[index]-2*(d.parityActive?expansionPug.effectiveExhaust(a):a.exhaust);
  if(p.publication)amount=saveAdjust(d,0,index,dc,amount,d.r,{solo:true});
  if(d.parityActive)amount=expansionSave(d,0,roll,amount-roll,dc,{attribute:index});
  if(amount<dc&&p.cls==='Fighter'&&p.level>=9&&!a.used.has('indomitable')){a.used.add('indomitable');amount=d.r.die(20)+p.save[index]+p.level;}
  if(amount<dc&&p.cls==='Monk'&&p.level>=14&&a.focus){a.focus--;amount=d.r.die(20)+p.save[index];}
  if(amount<dc&&a.genius&&a.react&&amount+p.prime>=dc){a.genius--;a.react=false;amount+=p.prime;}
  return amount>=dc;
}
function packet(d,q,mode,ac,mod,edge=false){
  if(mode==='attack'||!q.saveDice[0]){
    const a=d.r.die(20);let b=edge?Math.min(a,d.r.die(20)):a;
    if(b===1||b!==20&&b+q.hit<ac)return 0;
    if(d.sccSelfShield&&b!==20&&b+q.hit<ac+5){
      const defender=d.party[0],shield=defender.react&&defender.can('Shield',0,{offTurn:true});
      if(shield){defender.pay('Shield',shield);defender.react=false;return 0;}
    }
    if(barbsMode(d.w)==='legacy'&&d.barbsRange!==false&&d.party[0].prepared.has('Silvery Barbs'))
      b=barbs(d,d.r,-1,b,solo);
    else if(d.canBarb&&barbsMode(d.w)==='on'){
      const e={kind:'attack',face:b,ids:solo,success:true,hostile:true,critical:b===20,urgent:d.sccUrgent,
        turnOwner:-1,distance:d.sccFieldDistance,otherRecipients:d.sccProtected??[],test:f=>f===20||f!==1&&f+q.hit>=ac};
      b=sccSuccess(d,e);
    }
    if(b===1||b!==20&&b+q.hit<ac)return 0;
    const r=d.r.sum(q.roll[0]*(b===20?2:1),q.roll[1])+q.roll[2];
    return r+(q.extraRolls||[]).reduce((sum,[n,s,f])=>sum+d.r.sum(n*(b===20?2:1),s)+f,0);
  }
  let harm=d.r.sum(q.saveDice[0],q.saveDice[1]);if(barbsTest(d.sccPacketTarget,d.r,q.dc,mod))harm=Math.floor(harm/2);return harm;
}
function healing(a,d,h,cap,dist,main,bonus,moved=false,standUp=false){
  a.lastHealSpell=0;
  a.lastMaxLoss=0;
  const p=a.p,missing=cap-h;if(!missing)return 0;
  const remainingMove=moved?0:p.speed,touch=dist<=remainingMove+5;
  const printedDistance=Math.max(5,dist-remainingMove);
  const published=p.publication?[healChoice(a,printedDistance,missing,main,bonus,d.r,cap,h),wl.isWarlord(a)?
    wl.fieldAid(a,printedDistance,missing,main,bonus,d.r,{targetAtZero:h===0}):fieldAid(a,printedDistance,missing,main,bonus,d.r)]
    .filter(Boolean).sort((x,y)=>y.value-x.value)[0]:null;
  if(bonus&&a.bonus&&touch&&a.lay){const hp=Math.min(a.lay,standUp?1:missing);a.lay-=hp;a.bonus=false;return hp;}
  if(standUp&&d.policy===2&&a.bonus&&bonus&&touch&&p.gear.has('potion')&&!a.used.has('potion')){
    a.used.add('potion');a.bonus=false;return Math.min(missing,d.r.sum(2,4)+2);
  }
  if(bonus&&a.bonus&&a.healPool&&dist<=(p.short==='Celestial'?60:120)){
    const n=Math.min(a.healPool,p.short==='Celestial'?Math.max(1,p.stat[5]):Math.ceil(p.level/2));
    a.healPool-=n;a.bonus=false;return Math.min(missing,d.r.sum(n,6));
  }
  let best=null;
  for(const [name,base,fixed,sides,rng,isBA] of [['Healing Word',1,0,4,60,true],['Cure Wounds',1,0,8,5,false],['Heal',6,70,0,60,false],['Power Word Heal',9,999,0,60,false],['Mass Heal',9,700,0,60,false]]){
    if(rng+remainingMove<dist||rng===5&&!touch)continue;
    const pay=a.can(name);if(!pay)continue;
    const ba=isBA&&!['intervention','grand','wish','wishArcanum'].includes(pay[0]);
    if(ba?!(a.bonus&&bonus):!main)continue;
    const rank=pay[1],flat=fixed?fixed+(name==='Heal'?10*(rank-6):0):p.prime;
    const dice=sides?rank*2:0,life=p.short==='Life'&&pay[0]==='slot'?rank+2:0;
    const expected=standUp?(ba?2:1):Math.min(missing,flat+life+dice*(sides+1)/2);
    if(!best||expected>best.expected)best={expected,name,pay,ba,sides,dice,flat:flat+life};
  }
  if(published&&published.value>(best?.expected??0))return Math.min(missing,published.run());
  if(best){a.pay(best.name,best.pay);a.lastHealSpell=best.pay[1];if(best.ba)a.bonus=false;
    return Math.min(missing,best.flat+(p.short==='Life'&&p.level>=17||p.short==='Grave'&&h===0?best.dice*best.sides:d.r.sum(best.dice,best.sides||1)));}
  if(bonus&&a.bonus&&touch&&p.gear.has('potion')&&!a.used.has('potion')){a.used.add('potion');a.bonus=false;return Math.min(missing,d.r.sum(2,4)+2);}
  if(main&&a.channel&&p.cls==='Cleric'&&dist<=remainingMove+30){
    a.channel--;const n=1+[7,13,18].filter(x=>p.level>=x).length;
    return Math.min(missing,(p.short==='Life'&&p.level>=17||p.short==='Grave'&&h===0?8*n:d.r.sum(n,8))+p.stat[4]);}
  return 0;
}
function guard(d,q,id,c,locked){
  const a=d.party[0],p=a.p,t=d.t,clock=id===0?3:id===1?2:3, n=id===2?2:1;
  const maximum=scales(t,[[11,18],[28,40],[52,70],[85,137]])[c];
  const hp=Array.from({length:n},()=>id===1?0:Math.ceil(maximum*(id===0?.75:.65))),temp=hp.map(()=>0);
  const caps=hp.map(()=>maximum),arrived=hp.map(()=>false);let rescuedOnTurn=false,gap;
  const failures=hp.map(()=>0);let upright=true,wall=false,twilight=false,cannon=p.short==='Artillerist'&&d.window>0;
  let deathward=false,aid=false,advance=0,tortoise=false;let ward=p.short==='Abjurer'&&p.level>=6?2*p.level+p.prime:0;
  const dist= c?scales(t,[25,45,65,90]):scales(t,[10,15,25,40]);
  const patients=hp.map((_,j)=>({
    p:{get hp(){return caps[j];}},get hp(){return hp[j];},set hp(n){hp[j]=n;if(n>0)failures[j]=0;},
    get dead(){return failures[j]>=3;},get temp(){return temp[j];},set temp(n){temp[j]=n;},barrierPool:0
  }));
  gap=dist;
  if(d.warlordActive&&id!==1&&d.window>0)wf.fieldPreparation(a,patients,d.r,{minutes:1,mainAvailable:true});
  const external=!!c;
  function act(round,pre){
    if(a.hp<=0){twilight=false;wall=false;return;}
    a.round();let main=pre||!locked;
    try{
    if(!pre&&!locked)gap=Math.max(5,gap-p.speed);
    let effective=pre?5:gap;
    // One group may have a full action left at the deadline. Movement already
    // taken cannot also be added to a touch or ranged spell a second time.
    if(id===1&&!pre&&!locked&&effective>5&&(d.policy>=2||effective>60)){
      if(a.bonus&&['Rogue','Monk'].includes(p.cls)&&p.level>=2){a.bonus=false;gap=Math.max(5,gap-p.speed);}
      else if(main&&round===0){gap=Math.max(5,gap-p.speed);main=false;}
      effective=gap;
    }
    if(main&&!wall&&!locked&&external&&id!==1&&d.policy===0){
      if(bestSpell(d,['Wall of Force','Wall of Stone'])){wall=true;main=false;}
    }
    if(id!==1&&d.policy===0&&effective<=30&&p.short==='Twilight'&&a.channel&&main&&!twilight){
      a.channel--;twilight=true;main=false;
    }else if(id!==1&&d.policy===0&&effective<=10&&p.short==='Artillerist'&&!cannon&&main&&!a.used.has('cannon')){
      a.used.add('cannon');cannon=true;main=false;
    }
    if(main&&!aid&&(id!==1||!pre&&hp[0]===0)&&(pre||d.policy===1)&&effective<=30){
      const q=cast(d,'Aid');if(q){aid=true;for(let j=0;j<n;j++){caps[j]+=5*(q[1]-1);hp[j]+=5*(q[1]-1);}main=false;}
    }
    if(main&&!deathward&&id===0&&effective<=5){
      if(cast(d,'Death Ward')){deathward=true;main=false;}
    }
    if(pre&&main&&d.policy===1&&id!==1){
      const q=cast(d,'Motivational Speech');
      if(q){for(let j=0;j<n;j++)temp[j]=Math.max(temp[j],5*(q[1]-2));main=false;}
    }
    if(pre&&main&&id!==1&&d.policy===0&&effective<=5&&!a.con){
      const q=cast(d,'Tortoise Shell');if(q){tortoise=true;main=false;}
    }
    if(main&&id!==1&&d.policy===1&&effective<=60&&!patients.some(pt=>pt.prayer)){
      const q=a.can('Prayer of Mending');
      if(q&&placePrayer(a,q,patients[0],()=>[
        {target:a,x:0},...patients.map((pt,j)=>({target:pt,x:gap+j*10}))]))main=false;
    }
    if(!pre&&id!==0&&main&&effective>5&&d.policy===1){
      if(a.p.flags.carry?.length||cast(d,'Dimension Door')){advance++;main=false;effective=gap=5;}
    }
    if((twilight&&effective<=30||cannon&&effective<=10&&a.bonus&&d.policy!==2)&&id!==1){
      const amount=twilight?p.level+d.r.die(6):d.r.sum(p.level>=9?2:1,8)+Math.max(1,p.prime);
      if(!twilight)a.bonus=false;for(let j=0;j<n;j++)temp[j]=Math.max(temp[j],amount);
    }
    if(id!==1&&d.policy!==2&&p.short==='World Tree'&&p.level>=3&&!locked&&effective<=10){
      if(!a.rageOn&&a.rages&&a.bonus){a.rages--;a.rageOn=true;a.bonus=false;}
      else if(a.rageOn)temp[0]=Math.max(temp[0],d.r.sum(a.tab['Rage Damage']||2,6));
    }
    if(id!==1&&d.policy!==2&&p.short==='Glamour'&&a.inspire&&a.bonus&&effective<=60){a.inspire--;a.bonus=false;for(let i=0;i<n;i++)temp[i]=Math.max(temp[i],2*d.r.die(p.inspire));}
    if(pre)return;
    const target=hp.length===1||hp[0]<=hp[1]?0:1;
    if(failures[target]<3&&hp[target]<caps[target]){
      const before=a.bonus;
      const nearby=patients.map((p,j)=>({target:p,x:effective+j*10}));
      const mass=betterArea(massPlan(a,nearby,0,main,true,['Holy Nova','Mass Cure Wounds','Mass Healing Word','Mass Heal']),summerPlan(a,nearby,0,main));
      const one=Math.min(caps[target]-hp[target],a.lay||Math.max(1,p.prime)+8);
      if(mass&&mass.patients.length>1&&mass.value>one){
        groupCast(a,mass,d.r);if(!mass.ba)main=false;
      }else{
        const h=healing(a,d,hp[target],caps[target],effective+(target?10:0),main,true,true,id===1);
        if(a.lastMaxLoss)caps[target]=Math.max(1,caps[target]-a.lastMaxLoss);
        hp[target]=Math.min(caps[target],hp[target]+h);if(h>0){failures[target]=0;blessHealed(a,patients[target],h,a.lastHealSpell);if(before===a.bonus)main=false;}
      }
      if(id!==1&&d.policy!==2)barrier(a);
    }
    if(main&&id===1&&hp[0]>0&&effective<=90&&cast(d,'Vortex Warp')){advance++;main=false;}
    if(id!==0&&main&&effective<=5)advance++;
    }finally{endTurn(a);}
  }
  if(d.window>0)act(-1,true);
  const init=barbsFace(a,d.rd[0])+p.stat[1]-d.r.die(20)-q.init;
  const before=init>0||init===0&&d.r.die(2)===1;
  for(let r=0;r<clock;r++){
    advanceBarbs(d,6);
    if(before)act(r,false);
    for(let j=0;j<n;j++){
      if(arrived[j])continue;
      // The conscious courier has their own 30 feet of movement to reach
      // safety. A faraway Healing Word does not need the healer to carry them.
      if(id===1&&hp[j]>0&&failures[j]<3){rescuedOnTurn=true;continue;}
      if(hp[j]<=0){if(id===1&&r===0)continue;const v=barbsFace(patients[j],d.r);if(v===20){hp[j]=1;failures[j]=0;}else if(v<10)failures[j]+=v===1?2:1;continue;}
      // One visible shot at the fixed work point or a source-centred pulse.
      d.barbsRange=gap+j*10<=60;
      d.sccPacketTarget=patients[j];
      if(d.canBarb){
        const patientDistance=gap+j*10;
        // Ranged guards fire from 30 feet beyond the escort. A melee combatant engages 5 feet beyond it.
        const offset=/spike|ray|bolt|beam|bow|javelin/i.test(q.attack)?30:5;
        d.sccFieldDistance=patientDistance+offset;d.sccUrgent=hp[j]<=caps[j]/2;
        d.sccProtected=[{target:patients[j],distance:patientDistance,nextTest:hp[j]>0&&hp[j]<=(q.roll[0]*(q.roll[1]+1)/2+q.roll[2])}];
      }
      let dmg=wall&&external?0:packet(d,q,external?'attack':'save',14+(j===0&&tortoise&&a.con==='Tortoise Shell'?(id===0?3:1):0),2);
      if(a.react&&p.short==='Psi Warrior'&&a.psi&&dist<=30){a.psi--;a.react=false;dmg=Math.max(0,dmg-d.r.die(6+2*[5,11,17].filter(k=>p.level>=k).length)-p.stat[3]);}
      if(a.react&&ward&&dist<=30&&dmg){const take=Math.min(dmg,ward);dmg-=take;ward-=take;a.react=false;}
      if(a.react&&['Redemption','Crown'].includes(p.short)&&p.level>=7&&dist<=(p.short==='Redemption'&&p.level>=18?30:p.short==='Redemption'?10:5)){
        a.react=false;a.hit(dmg,d.r);dmg=0;
      }
      dmg=damageAfterBarrier(patients[j],dmg);
      const beforeHit=hp[j],used=Math.min(dmg,temp[j]);temp[j]-=used;hp[j]-=dmg-used;
      if(hp[j]<=0){if(deathward&&j===0){hp[j]=1;deathward=false;}else{if(-hp[j]>=caps[j])failures[j]=3;hp[j]=0;upright=false;}}
      if(d.warlordActive&&beforeHit>0&&hp[j]===0)wf.fieldZero(a,patients[j],dist,{justDropped:true,killedOutright:failures[j]>=3});
      if(patients[j].prayer)resolvePrayer(patients[j],dmg,d.r);
      if(id===2&&hp[j]>0&&r>=j+1)arrived[j]=true;
    }
    if(!before&&a.hp>0)act(r,false);
  }
  if(id===0)return Number(upright&&hp[0]>0&&a.hp>0);
  if(id===1)return Number(rescuedOnTurn||hp[0]>0&&failures[0]<3&&advance>0);
  if(t===3&&c===1)return .5*Number(arrived[0])+.5*Number((advance>0||arrived[1])&&a.hp>0);
  return arrived.filter(Boolean).length/n;
}
function shares(d,q,id,c,locked){
  const a=d.party[0],p=a.p,t=d.t,dice=d.r;
  const distances=c?[5,scales(t,[20,30,40,55]),scales(t,[30,50,70,90])]:[5,8,10];
  const n=3;let prep=d.window>0,action=prep||!locked;
  const dry=d.envSeed%4===0;
  const mods=[2,2,2];const aware=p.flags.initiative||[];
  if(id===3){
    const rival=dice.die(20)+q.init;let shared=0;
    let gifts=0;
    if(!dry&&prep&&p.short==='Chronurgy'&&a.prepared.has('Gift of Alacrity')){
      // The briefed crew can meet for one minute before taking their positions.
      const q=a.can('Gift of Alacrity');if(q&&q[1]<=2){a.pay('Gift of Alacrity',q);gifts=1;}
    }
    if(aware.includes('3/bard')&&a.inspire&&!dry){a.inspire--;shared=dice.die(p.inspire);}
    if(d.warlordActive){
      const totals=mods.map((m,j)=>dice.die(20)+m+(distances[j]<=30?shared:0));
      const after=wf.fieldInitiative(a,totals,distances,rival,dice);
      return Number(after.filter(x=>x>rival||x===rival&&dice.die(2)===1).length>=(c?3:2));
    }
    let ahead=0;for(let j=0;j<n;j++){
      const add=(!dry&&aware.includes('3/d4')?dice.die(4):0)+(aware.includes('3/pb')&&distances[j]<=(p.level>=18?30:10)?p.pb:0)+(distances[j]<=30?shared:0);
      const x=dice.die(20)+mods[j]+add+(j<gifts?dice.die(8):0)-rival;if(x>0||x===0&&dice.die(2)===1)ahead++;
    }
    if(!locked&&['Fighter','Artificer'].includes(p.cls)&&ahead<n&&dice.die(20)+p.stat[1]+p.pb>rival)ahead++;
    // Two crews need a majority before the alarm; the other scene needs all three.
    return Number(ahead>=(c?3:2));
  }
  const speech=q.attr==='wis'&&!dry&&prep?cast(d,'Motivational Speech'):null;
  const blessed=action&&!dry&&!locked&&!!cast(d,'Bless');
  const bond=p.short==='Peace'&&!dry&&(prep||!blessed&&action);
  const will=p.short==='Watchers'&&p.level>=3&&['wis','int','cha'].includes(q.attr)&&!dry&&(prep||action&&!blessed);
  const chosen=id===5?[dice.die(3)-1]:[0,1,2];let good=0,reaction=true;
  const warEdges=d.warlordActive?wf.fieldSavingEdges(a,distances,q,dice,{id,ownerAlsoAffected:id===4&&!c,sameEffect:distances.map(z=>id===4&&!c&&z<=30)}):[];
  for(const j of chosen){
    const dist=distances[j],aura=p.cls==='Paladin'&&p.level>=6&&dist<=(p.level>=18?30:10)?Math.max(1,p.stat[5]):0;
    let bonus=2+aura+(blessed&&(prep||dist<=30)?dice.die(4):0)+(bond&&j<p.pb&&dist<=30?dice.die(4):0);
    const inspiration=!dry&&a.inspire>0&&j<(prep?2:1);if(inspiration)a.inspire--;
    let roll=0;
    if(a.portent?.length&&!dry){
      const opts=a.portent.filter(f=>f+bonus>=q.dc);if(opts.length){roll=Math.min(...opts);a.portent.splice(a.portent.indexOf(roll),1);}
    }
    if(!roll){roll=dice.die(20);if(warEdges[j]||will||speech&&dist<=60||p.short==='Zealot'&&p.level>=10&&!dry)roll=Math.max(roll,dice.die(20));}
    let v=roll+bonus;if(v<q.dc&&inspiration)v+=dice.die(p.inspire);
    if(v<q.dc&&!dry&&reaction){
      if(p.short==='Chronurgy'&&p.level>=14&&dist<=60){v=q.dc;reaction=false;}
      else if(a.genius&&dist<=30&&v+p.prime>=q.dc){v+=p.prime;reaction=false;}
      else if(p.short==='Chronurgy'&&dist<=30){v=dice.die(20)+bonus;reaction=false;}
      else if(p.short==='Wild Magic'&&p.cls==='Sorcerer'&&p.level>=6&&dist<=60){v+=dice.die(4);reaction=false;}
    }
    if(v>=q.dc)good++;
  }
  return Number(good>=(id===5?1:c?3:2));
}

function battleJob(d,q,id,c){
  const a=d.party[0],p=a.p,t=d.t;const dc=scales(t,[12,15,17,19]);
  const dist=c?scales(t,[50,75,95,120]):scales(t,[35,50,60,65]);
  d.sccFieldDistance=dist;
  if(id===6){
    const start=Math.ceil(p.hp*(c?.38:.55));a.hp=start;let mainFree=true;
    if(d.window&&p.cls==='Barbarian'&&a.rages){a.rages--;a.rageOn=true;}
    if(d.window&&p.short==='Abjurer')a.temp=2*p.level+p.prime;
    if(d.window&&!a.con&&a.can('Tortoise Shell'))cast(d,'Tortoise Shell');
    for(let r=0;r<2;r++){
      a.round();const external=c===0||!q.saveDice[0];let ac=p.ac+(a.con==='Tortoise Shell'?3:0);
      const foe=d.parityActive?fieldControlTarget(d,q):null;
      if(foe&&p.cls==='Pugilist')expansionPug.prepare(a,[foe],{rounds:2,urgent:r===1});
      d.sccSelfShield=external;d.sccPacketTarget=a;d.sccUrgent=a.hp<=p.hp*.5;
      if(external&&p.short==='Sorrow Knight'&&p.level>=18&&a.surge&&!a.special.mantle){
        a.surge--;a.special.mantle=10;
      }
      let amount=packet(d,q,external?'attack':'save',ac,p.save[attr[q.attr]]);
      if(external&&a.rageOn&&['piercing','slashing','bludgeoning'].includes(q.attackType))amount=Math.floor(amount/2);
      if(external&&p.cls==='Rogue'&&p.level>=5&&a.react){amount=Math.floor(amount/2);a.react=false;}
      if(p.cls==='Monk'&&p.level>=3&&a.react&&(q.attackType==='piercing'||q.attackType==='slashing'||q.attackType==='bludgeoning'||p.level>=13))
        {amount=Math.max(0,amount-d.r.die(10)-p.level-p.stat[1]);a.react=false;}
      if(amount&&external&&p.short==='Sorrow Knight'&&a.react&&a.special.mantle){
        a.react=false;amount=0;
      }
      if(p.short==='Sorrow Knight'&&p.level>=15&&['necrotic','psychic'].includes(external?q.attackType:q.saveType))amount=Math.floor(amount/2);
      if(d.parityActive&&foe){const kind=external?q.attackType:q.saveType??q.hazard;
        const old=a.hp,previous=a.temp;
        amount=expansionInjury(d,0,external?foe:null,kind,amount,{attack:external},null);
        expansionKindred.applyDamage(a,d.r,amount,kind);
        expansionInjured(d,0,null,old,Math.max(0,old-a.hp)+Math.max(0,previous-a.temp),{});
      }else a.hit(amount,d.r);
      if(!a.hp)return 0;
      if(r===0&&a.hp<p.hp/3){const before=a.bonus,h=healing(a,d,a.hp,p.hp,0,true,true);a.hp+=h;if(h&&before===a.bonus)mainFree=false;}
    }
    return mainFree?1:.5;
  }
  if(id===7){
    const stationary=!!c,mindImmune=t===3&&c===0,hasLR=t===4&&c===1;
    let resists=hasLR?1:0,approach=dist;
    for(let turn=0;turn<2;turn++){
      fresh(d);let stopped=false;
      const reserve=()=>{if(!resists)return false;resists--;usedLegendary(d);return true;};
      const ordinaryMain=stationary&&['Hold Monster','Hypnotic Pattern','Command','Psychic Scream'].some(n=>a.can(n));
      const feature=p.publication?.parity?expansionControl(d,q,approach,{turn,stationary,mainAvailable:!ordinaryMain,
        resist:stationary?reserve:null,roll:barbsFace,save:barbsFieldSave}):null;
      if(feature?.moved){approach=feature.gap;a.fieldControlMoved=true;}
      if(feature?.stopped)return turn?.5:1;
      if(feature?.usedMain)continue;
      if(!stationary){
        if(cast(d,'Wall of Force')||cast(d,'Wall of Stone'))return 1;
        if(t!==3&&(cast(d,'Web')||cast(d,'Entangle')))stopped=!barbsFieldSave(d,scales(t,[1,3,5,7]),p.dc,{urgent:true});
        else{
          // In this branch the runner must use its action at the exit. Stop
          // there using the actual sheet and reach; keep the late second chance.
          const attackDC=8+p.pb+Math.max(p.stat[0],p.stat[1]);
          const str=scales(t,[1,3,5,7]),dex=scales(t,[1,3,5,7]);
          const old=approach;
          if(!feature?.moved&&(p.cls!=='Rogue'||p.level<5))approach=Math.max(5,approach-p.speed);
          a.fieldControlMoved=!!feature?.moved||approach<old;
          stopped=mobileControl(d,{...q,str,dex,dc:attackDC,dexFail:clip((attackDC-dex-1)/20)},approach,barbsFace,barbsFieldSave);
        }
      }else{
        if(!feature?.moved)approach=Math.max(5,approach-p.speed);
        const ranges={'Hold Monster':90,'Hypnotic Pattern':120,'Command':60,'Psychic Scream':90,"Leomund's Lamentable Belaborment":30};
        const eligible=Object.keys(ranges).filter(n=>ranges[n]>=approach&&(t===2||n!=="Leomund's Lamentable Belaborment"));
        const attempt=bestSpell(d,eligible);
        const context={urgent:true,distance:approach,turnOwner:0};
        if(attempt&&!mindImmune){
          const intSave=attempt[0]==='Psychic Scream'||attempt[0]==="Leomund's Lamentable Belaborment";
          stopped=!barbsFieldSave(d,intSave?scales(t,[0,1,2,4]):scales(t,[1,2,4,7]),p.dc,context);
        }else if(p.cls==='Monk'&&p.level>=5&&a.focus&&approach<=5){
          for(let j=0;j<p.atts;j++){
            const roll=barbsFace(a,d.r);
            if(roll===1||roll!==20&&roll+p.pb+p.stat[1]<q.ac)continue;
            a.focus--;stopped=!barbsFieldSave(d,scales(t,[2,4,6,9]),p.dc,context);break;
          }
        }else if(p.short==='Chronurgy'&&p.level>=6&&approach<=60&&(a.special.fieldStasis??0)<Math.max(1,p.stat[3])){
          a.special.fieldStasis=(a.special.fieldStasis??0)+1;
          stopped=!barbsFieldSave(d,scales(t,[2,4,6,9]),p.dc,context);
        }else if(p.short==='Enchanter'&&p.flags.stop?.some(v=>v.startsWith('mind/save'))&&approach<=10&&
                 !(q.condition??[]).includes('charmed')&&(a.special.fieldGaze??0)<Math.max(1,p.stat[3])){
          a.special.fieldGaze=(a.special.fieldGaze??0)+1;
          stopped=!barbsFieldSave(d,scales(t,[1,2,4,7]),p.dc,context);
        }else if(p.short==='Fiend'&&p.level>=14&&approach<=120&&!a.used.has('fieldHurl')){
          const roll=barbsFace(a,d.r);
          if(roll!==1&&(roll===20||roll+p.pb+p.prime>=q.ac)){
            a.used.add('fieldHurl');stopped=!barbsFieldSave(d,scales(t,[0,1,3,7]),p.dc,context);
          }
        }else if(p.short==='Rune Knight'&&p.flags.stop?.some(v=>v.startsWith('mind/save'))&&turn===1&&approach<=30&&a.react&&!a.used.has('fieldStoneRune')){
          // The Stone Rune is triggered at the end of the creature's turn and can cover its next action.
          a.react=false;a.used.add('fieldStoneRune');
          stopped=!barbsFieldSave(d,scales(t,[1,2,4,7]),8+p.pb+p.stat[2],context);
        }else if(p.short==='Sorrow Knight'&&p.level>=10&&a.sorrow){
          for(let j=0;j<p.atts&&!stopped&&a.sorrow;j++){const die=barbsFace(a,d.r);
            if(die===1||die!==20&&die+p.pb+Math.max(p.stat[0],p.stat[1])<q.ac)continue;
            a.sorrow--;stopped=!barbsFieldSave(d,scales(t,[1,2,4,7]),8+p.pb+p.stat[4],context);
          }
        }
        if(stopped&&resists){resists--;usedLegendary(d);stopped=false;}
      }
      if(stopped)return turn?0.5:1;
    }
    return 0;
  }
  if(id===8){
    if(t===3&&c===0){ // nonspell electronics: only physically interrupt the operator
      return Number(reachable(a,35)&&check(d,'Athletics',17,{time:false})||check(d,'Tools',19,{time:false}));
    }
    if(t===4&&c===1){ // Minchar: a known passphrase works in the room. An ordinary low slot cannot undo Imprisonment.
      const knows=d.envSeed%2===0;
      if(knows)return Number(p.speed>=30);
      const ninth=a.can('Dispel Magic',9);
      if(ninth&&ninth[0]==='slot'&&ninth[1]===9){a.pay('Dispel Magic',ninth);return 1;}
      return Number(d.scout(solo,20,{visible:false})&&check(d,'Insight',17));
    }
    if(!c){
      const slot=cast(d,'Counterspell');if(slot){a.react=false;const mod=scales(t,[1,3,5,8]);return Number(!barbsFieldSave(d,mod,p.dc,{turnOwner:-1}));}
      if(p.short==='Chronurgy'&&a.react&&a.prepared.has('Temporal Shunt')&&cast(d,'Temporal Shunt')){
        a.react=false;return Number(!barbsFieldSave(d,scales(t,[1,2,4,7]),p.dc,{turnOwner:-1}));
      }
      if(p.flags.interrupt?.length&&reachable(a,30))return Number(check(d,'Athletics',dc,{time:false}));
      return 0;
    }
    const rank=scales(t,[1,3,5,8]);const pay=cast(d,'Dispel Magic');
    if(pay)return Number(pay[1]>=rank||plainAbility(a,10+rank,p.prime+(p.short==='Abjurer'&&p.level>=10?p.pb:0),d.r));
    // A brief physical pressure window against the concentrating source.
    const acc=p.pb+Math.max(p.stat[0],p.stat[1],p.prime);let fail=false;
    let distracted=false;
    if(d.window){
      if(cast(d,'Buzzing Bee'))distracted=true;
      else if(cast(d,'Insidious Rhythm'))distracted=!barbsFieldSave(d,scales(t,[1,2,4,7]),p.dc);
      a.slotTurn=false;
    }
    for(let j=0;j<p.atts;j++){
      const die=barbsFace(a,d.r);if(die===20||die!==1&&die+acc>=q.ac){
        const dread=p.short==='Sorrow Knight'&&a.sorrow>0;
        if(dread)a.sorrow--;
        const con=scales(t,[2,4,6,8]),saved=barbsFieldSave(d,con,10,{edge:distracted||dread?-1:0});
        fail||=!saved;
      }
    }
    return Number(fail);
  }
  if(id===9){
    const allyMod=2+p.pb;const dice=d.r;let plus=0,edge=false;
    if(d.window&&cast(d,'Bless'))plus+=dice.die(4);
    if(p.short==='Peace'&&p.level>=3&&(!a.con||d.window>=2))plus+=dice.die(4);
    if(a.inspire&&d.window){a.inspire--;plus+=dice.die(p.inspire);}
    if(!c&&p.flags.teamhit?.length)edge=true;
    if(c&&p.cls==='Paladin'&&p.level>=6&&p.level>=18)plus+=Math.max(1,p.stat[5]);
    const warriorHelp=!c&&d.warlordActive?wf.fieldHelpAttack(a,dice,{eligibleAttack:true,enemyDist:30,allyDist:30,alreadyAdvantage:edge,initiateFirstAttack:true}):null;
    if(warriorHelp){edge=warriorHelp.advantage;plus+=warriorHelp.flat;}
    const n=dice.die(20),face=edge?Math.max(n,dice.die(20)):n;
    if(c){if(face+allyMod+plus<q.dc&&a.genius)plus+=p.prime;return Number(face+allyMod+plus>=q.dc);}
    if(warriorHelp)plus+=warriorHelp.afterVisibleRoll(q.ac-(face+allyMod+plus),face);
    return Number(face===20||face!==1&&face+allyMod+plus>=q.ac);
  }
  if(id===10){
    const group=c?3:1;
    if(t===4&&c){ // same-floor destination, gate is within the dungeon; outside-to-inside teleport is restricted
      return Number(p.speed>=40&&check(d,'Survival',17)||d.scout(solo,18,{visible:true})&&p.speed*3>=90);
    }
    if(t===2&&c&&!p.flags.terrain?.includes('swim')&&!cast(d,'Water Breathing',{ritual:true})){
      const bubble=a.can('Air Bubble',3);if(!bubble)return 0;a.pay('Air Bubble',bubble);
    }
    if(d.parityActive&&expansionMove(d,0,dist,{travellers:group,maxBoardingDistance:group===1?0:20,needsFlight:group===1}))return 1;
    if(!c&&d.move(solo,dist,1))return 1;
    if(d.warlordActive&&t===1&&c){
      const legs=[0,1,2].map(i=>({speed:30,distance:10*i,reaction:true,seesOrHears:true,willing:true}));
      const granted=wf.fieldTravel(a,legs,{d:d.r,routeAllowsWalking:true,mainAvailable:true});
      const arrived=granted.filter(r=>30+r.feet>=dist).length/3;
      if(arrived>0)return Math.max(arrived,p.speed>=40?.67:reachable(a,dist)?.33:0);
    }
    if(group===1&&bestSpell(d,['Dimension Door','Fly']))return 1;
    if(group===1&&p.speed<dist&&(p.speed+10)*2>=dist&&cast(d,'Kinetic Jaunt'))return 1;
    const fly=a.can('Fly',5);
    if(group===3&&fly&&['slot','lesserSpellSurge'].includes(fly[0])){a.pay('Fly',fly);return 1;}
    return p.speed>=40?.67:reachable(a,dist)?.33:0;
  }
  // Three injured crew can return to duty only if enough missing HP is restored.
  const missing=scales(t,[6,15,27,45]);let earned=0;
  // This task specifies a missing-HP budget for injured crew. Reaching them
  // before their death saves is the separate rescue field (id 1).
  const starting=missing,maximum=2*missing;
  if(summerReady(a)||p.known.has('Holy Nova')||a.can('Holy Nova')||a.can('Mass Healing Word')||a.can('Mass Cure Wounds')||a.can('Mass Heal')){
    const group=[0,1,2].map((j)=>({x:c?(j-1)*45:10,target:{p:{hp:maximum},hp:starting,dead:false}}));
    let current=0;
    for(let i=0;i<3;i++){
      fresh(d);
      let best=null,where=current;
      for(const pos of [current,...group.map(v=>current+Math.sign(v.x-current)*Math.min(p.speed,Math.abs(v.x-current)))]){
        const plan=betterArea(massPlan(a,group,pos,true,true,['Holy Nova','Mass Healing Word','Mass Cure Wounds','Mass Heal']),summerPlan(a,group,pos,true));
        if(plan&&(!best||plan.value>best.value)){best=plan;where=pos;}
      }
      const gaps=group.filter(v=>v.target.hp<v.target.p.hp).sort((x,y)=>x.target.hp-y.target.hp);
      if(!gaps.length)break;
      if(best&&best.patients.length>=2&&best.value>Math.min(maximum-gaps[0].target.hp,8+p.prime)){
        current=where;groupCast(a,best,d.r);
      }else{
        const v=gaps[0];current+=Math.sign(v.x-current)*Math.min(p.speed,Math.abs(v.x-current));
        let h=healing(a,d,v.target.hp,v.target.p.hp,Math.abs(current-v.x),true,true,true);
        if(a.lastMaxLoss)v.target.p.hp=Math.max(1,v.target.p.hp-a.lastMaxLoss);
        if(!h&&Math.abs(current-v.x)<=5&&check(d,'Medicine',dc,{time:false}))h=1;
        v.target.hp=Math.min(v.target.p.hp,v.target.hp+h);
      }
      endTurn(a);
    }
    return group.reduce((s,v)=>s+Math.max(0,v.target.hp-starting),0)/(3*missing);
  }
  for(let i=0;i<3;i++){
    fresh(d);let got=healing(a,d,starting,maximum,c?45:10,true,true);
    if(!got&&p.short==='Mercy'&&p.level>=3&&a.focus&&(!c||p.speed>=40)){a.focus--;got=d.r.die(6+2*[5,11,17].filter(v=>p.level>=v).length)+p.stat[4];}
    if(!got&&!c&&check(d,'Medicine',dc,{time:false}))got=1;
    earned+=Math.max(0,Math.min(got,missing))/missing;
  }
  return earned/3;
}
function civil(d,q,id,c){
  const a=d.party[0],p=a.p,t=d.t;const dc=scales(t,[12,15,17,19]);const r=d.r;
  const hasKit=p.cls==='Artificer'||p.cls==='Rogue'||p.gear.has('gloves');
  const read=()=>d.scout(solo,dc,{visible:true,fallback:false});
  const ask=()=>d.talk(solo,dc);const text=()=>!!bestSpell(d,['Comprehend Languages','Tongues'],{ritual:true})||check(d,'Investigation',dc+1);
  const swim=()=>p.flags.terrain?.includes('swim')||!!cast(d,'Water Breathing',{ritual:true})||!!cast(d,'Air Bubble');
  const checkTools=(value)=>hasKit&&check(d,'Tools',value,{time:false});
  if(id===12){
    if(t===1){const first=read();fresh(d);const second=c?ask()||!!cast(d,'Speak with Animals',{ritual:true}):check(d,'Perception',12);return (Number(first)+Number(second))/2;}
    if(t===2){const submerged=c?swim():true;fresh(d);const force=read(), map=submerged&&d.scout(solo,15,{visible:true});
      fresh(d);const traps=submerged&&check(d,'Investigation',16),order=(force||map)&&(ask()||!!cast(d,'Detect Thoughts'));
      return [force,map,traps,order].filter(Boolean).length/4;}
    if(t===3){const first=c?read():check(d,'Investigation',16);fresh(d);
      const second=c?(d.scout(solo,18,{visible:true})||!!cast(d,'Divination',{ritual:true})):
        (first||checkTools(17))&&(text()||check(d,'Insight',16));
      return (Number(first)+Number(second))/2;}
    const locate=read();fresh(d);
    if(!c)return (Number(locate)+Number(locate&&(ask()||!!cast(d,'Detect Thoughts'))))/2;
    const real=check(d,'Arcana',19)||!!cast(d,'True Seeing',{material:d.condition==='open'});
    return (Number(real)+Number(locate&&real))/2;
  }
  if(id===13){
    if(t===1){
      // The manticore accepts a known price and Adabra willingly signs the note.
      if(!c)return 1;
      const supplies=check(d,'Survival',13);
      return Number(supplies);
    }
    if(t===2){const proof=c?read():true;fresh(d);const first=ask();if(!c)return Number(first);
      fresh(d);return (Number(first)+Number(proof&&d.talk(solo,17)))/2;}
    if(t===3){const shared=c?check(d,'Investigation',16):text();fresh(d);
      if(c&&shared)return 1;return Number(shared&&ask()||d.talk(solo,dc+2));}
    if(c)return 1;
    const verify=check(d,'Insight',18)||!!cast(d,'Zone of Truth');
    fresh(d);const open=verify&&ask();fresh(d);
    return (Number(open)+Number(open&&(check(d,'Investigation',18)||!!cast(d,'Sending'))))/2;
  }
  if(id===14){
    if(t===1&&c){
      const strength=10+2*p.stat[0];
      const lift=check(d,'Athletics',12,{time:false});if(!lift)return 0;
      // One independent carrier, 30 ft to the waiting skiff; published paired carrying is a common alternative.
      const speed=strength<8?0:Math.max(0,p.speed-(strength>=18?10:strength>=12?20:30));
      return Math.min(1,3*speed/30);
    }
    if(t===2&&c){if(cast(d,'Fly')||p.gear.has('wings')||p.flags.terrain?.includes('flight'))return 1;
      const b=p.stat[1]+(p.cls==='Monk'?p.pb:0);return Number(chance(d,b,20)||check(d,'Athletics',17));}
    if(t===2&&!c&&!swim())return 0;
    if(t===3){
      if(!c)return Number(read()||checkTools(17));
      const found=d.stealth(solo,17)&&read();fresh(d);
      const override=check(d,'Investigation',18)&&ask();
      return Number(found||override);
    }
    if(t===4){const first=c?checkTools(18)||read():check(d,'Survival',19);fresh(d);
      const second=c?d.stealth(solo,19):check(d,'Perception',18)||!!cast(d,'True Seeing',{material:false});
      return (Number(first)+Number(first&&second))/2;}
    return Number(d.stealth(solo,13)&&d.lock(solo,13,true));
  }
  if(id===15){
    if(t===1&&!c||t===2&&!c){
      const special=c===0&&t===2&&(p.tags.has('forgecraft')||p.cls==='Artificer'||!!cast(d,'Fabricate')||
        !!cast(d,'Conjure Tools')&&chance(d,p.pb+p.stat[0],dc));
      fresh(d);const water=p.gear.has('jug')||!!bestSpell(d,['Create or Destroy Water','Create Food and Water'])||check(d,'Survival',dc);
      fresh(d);const other=t===1?(!!cast(d,'Goodberry')||check(d,'Survival',dc)):special||checkTools(dc);
      return (Number(water)+Number(other))/2;
    }
    if(t===1){const pay=a.can('Conjure Tools',3);if(pay&&pay[1]===3){a.pay('Conjure Tools',pay);return .4;}return .2;}
    if(t===2)return Number(check(d,'Nature',16)&&(check(d,'Survival',16)||!!cast(d,'Speak with Animals',{ritual:true})));
    if(t===3){if(c)return Number((p.gear.has('jug')||!!bestSpell(d,['Create Food and Water','Create or Destroy Water'])||check(d,'Survival',17))&&
        (p.cls==='Artificer'||check(d,'Tools',16)));
      const diagnose=check(d,'Arcana',17)||checkTools(17);fresh(d);
      return (Number(diagnose)+Number(diagnose&&(checkTools(18)||p.tags.has('forgecraft')||!!cast(d,'Mending'))))/2;}
    if(c)return 0; // A destroyed unique story item cannot be manufactured by mundane or normal spell replication.
    return Number(!!(checkTools(18)||cast(d,'Fabricate'))&&!!(p.gear.has('helm')||cast(d,'Teleport')||check(d,'Survival',19)));
  }
  if(t===1){if(!c)return Number(d.send(solo,12)||p.speed>=35);return Number(d.move(solo,65,1)&&check(d,'Athletics',12));}
  if(t===2){if(!c){const message=d.send(solo,16);fresh(d);return (Number(message)+Number(message&&!!(read()||cast(d,'Clairvoyance',{material:false}))))/2;}
    return swim()?Number(d.check(solo,'Survival',15)||!!cast(d,'Freedom of Movement')):0;}
  if(t===3){const found=d.scout(solo,17,{visible:true})||!!cast(d,'Locate Object');fresh(d);
    const gem=found&&(d.move(solo,80,1)||check(d,'Survival',17));if(!c)return Number(gem);
    const healed=healing(a,d,0,40,10,true,true)>0;return (Number(gem)+Number(found&&healed))/2;}
  // Project supplies a known ritual window, or the team is too late to acquire the censer.
  if(c){
    const attack=p.pb+Math.max(p.stat[0],p.stat[1],p.prime);
    let broken=false;for(let i=0;i<p.atts;i++){
      const roll=r.die(20);if(roll===20||roll!==1&&roll+attack>=q.ac)broken||=!chance(d,8,10);
    }
    return Number(broken)/2;
  }
  // In the supplied removal window the lich dies. Only the person holding the
  // censer within thirty feet can capture the soul; no extra Arcana roll is required.
  return Number(d.move(solo,85-30,1));
}
export function result(p,world,lv,id,c,locked,policy,seed){
  const t=lv<5?1:lv<11?2:lv<17?3:4,win=windowFor(t,id,c);
  // One assigned operator only. Use the same action methods as the four-seat
  // day but no phantom teammate, second concentration or source of inspiration.
  const d=Object.create(Day.prototype),a=new Actor(p,world,0,win,policy);
  d.publicParty=!!p.publication;
  d.warlordActive=wl.isWarlord(a);
  d.featParty=paidChoice(p)==='Fey Pact';
  Object.assign(d,{w:world,party:[a],lv,t,id:0,policy,condition:'center',window:win,envSeed:seed,
    r:new Dice(seed),rd:[new Dice(seed^0x94d0796)],at:0,alarm:0,credit:new Set()});
  if(p.short==='Diviner')a.portent=Array.from({length:lv>=14?3:2},()=>d.rd[0].die(20));
  [a.arcanum,a.prepared]=preparedFormulas(p,0,win,fieldPlan(p,id,win),prefs[id]);
  attachBarbs(d);d.sccField=true;d.canBarb=barbsMode(world)==='on'&&barbsAvailable(a);
  if(world.publishedSetting){d.publicSite=site(world.publishedSetting,t,id,c);siteChange(a,d.publicSite);}
  // Short independent duty at a known point of the adventuring day: one actual
  // highest slot plus a distinct <=3rd-level slot if present. Other slots paid elsewhere.
  const slots=a.slots.slice();a.slots.fill(0);const high=slots.findLastIndex(v=>v>0);
  if(high>=0){a.slots[high]++;slots[high]--;for(let i=Math.min(2,slots.length-1);i>=0;i--)if(slots[i]>0){a.slots[i]++;break;}}
  linkExpansion(d);
  const fieldMinutes=world.fieldPreparationMinutes?.[id]?.[c]??(win&&(id===0||id===2||id>=12||id>=3&&id<=5&&d.envSeed%4!==0)?1:0);
  if(lv>=17&&fieldMinutes)expansionPsi.prepareForesight(d,fieldMinutes,{ids:[0],gather:true});
  if(fieldMinutes&&d.parityActive)prepareRites(d,fieldMinutes);
  let q=world.field.threats[t-1][c];
  const localName=world.settingThreats?.[world.publishedSetting]?.[t-1]?.[(id+c)%5];
  const local=localName&&world.monsters?.[localName];
  if(local?.printedType)q={...q,name:local.printed,ac:local.ac,hit:local.hit,init:local.init,attack:local.attack,
                            attackType:local.printedType,roll:local.dice[0],extraRolls:local.dice.slice(1)};
  const publishedCase=world.publishedSetting?settingDuty(d,id,c):null;
  const v=publishedCase??(id<3?guard(d,q,id,c,locked):id<6?shares(d,q,id,c,locked):id<12?battleJob(d,q,id,c):civil(d,q,id,c));
  if(world.observePayments)world.observePayments(usesOf(a));
  if(!Number.isFinite(v)||v<0||v>1)throw Error('field unit '+[p.cls,lv,id,c,v]);
  return Number(v);
}
