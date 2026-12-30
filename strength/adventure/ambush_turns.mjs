// PaBTSO 1A authority. The enrolled native party, IO, RNG and Session clock
// persist through both encounters. Fixed tactics are a route, not a class census.
import {readFileSync} from 'node:fs';
import {Actor,attackRoll,healAmount} from './native-battle.mjs';
import {healingWordTarget} from './ambush_policy.mjs';
const data=JSON.parse(readFileSync(new URL('./ambush-binding.json',import.meta.url)));
export const ref=k=>data.refs[k].ref;
export const picks=data.picks;
export const selected=p=>structuredClone(data.qualified[p]);
export const item=k=>structuredClone(data.gear[k]);
export const REF='project:1A-cleared-trail-road-H6-return-v1';
export const TEST=['tests/adventure_ambush.mjs','tests/adventure_ambush_policy.mjs','tests/adventure_ambush_healing.mjs'];
export const need=(ok,m)=>{if(!ok)throw Error(m);return ok;};
export const able=a=>a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated;
export const obs=(subject,field,value)=>({kind:'observed',subject,field,value});
export const health=a=>({hp:a.hp,dead:a.dead,stable:a.stable,failures:a.failures,successes:a.successes});
const dist=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
const near=(a,b,d=5)=>dist(a,b)<=d+1e-8;
const towards=(a,b,n)=>{const d=dist(a,b);return d<=n?[...b]:a.map((v,i)=>v+(b[i]-v)*n/d);};
const pcStart=[[-5,-5,0],[-5,5,0],[0,-5,0],[0,5,0]];
const entry=[0,0,0],stairsBottom=[20,0,0],stairsTop=[30,0,10];
// The 40-ft external corridor ends at entry. Every interior leg uses the
// same staircase route, including bearers and the loaded return journey.
function roomRoute(a,b){
  if(a[2]===b[2])return [{point:b,feet:dist(a,b)}];
  const route=[],start=a[2]===0?stairsBottom:a[2]===10?stairsTop:a;
  if(start!==a)route.push({point:start,feet:dist(a,start)});
  const end=b[2]===0?stairsBottom:b[2]===10?stairsTop:b;
  route.push({point:end,feet:2*Math.abs(start[2]-end[2])});
  if(end!==b)route.push({point:b,feet:dist(end,b)});
  return route;
}
const roomPath=(a,b)=>roomRoute(a,b).reduce((n,leg)=>n+leg.feet,0);
function advanceRoom(from,to,budget,reach=5){
  let point=[...from],left=Math.max(0,Math.min(budget,roomPath(from,to)-reach)),feet=0;
  for(const leg of roomRoute(from,to)){
    if(left<=0)break;
    const used=Math.min(left,leg.feet);
    point=leg.feet===0?[...leg.point]:point.map((v,i)=>v+(leg.point[i]-v)*used/leg.feet);
    feet+=used;left-=used;if(used<leg.feet)break;
  }
  return {point,feet};
}
const fullHealth=hp=>({hp,dead:false,stable:false,failures:0,successes:0,temp:0});

// Actual root identities and carried items, with the mechanism's capacity units.
export function transfer(from,to,ids,positions,weight=()=>0,capacity=null){
  const by=new Map(positions.map(p=>[p.id,p]));
  const roots=new Set(ids),loads=positions.filter(p=>{let r=p;while(r.holder!==null)r=by.get(r.holder);return roots.has(r.id);})
    .map(p=>({id:p.id,units:weight(p.id)}));
  return {kind:'transfer',mode:'movement',from,to,edgeId:`${from}>${to}`,ids,loads,
    capacity:capacity??loads.reduce((n,r)=>n+r.units,0)};
}

export function ambushRegistry(day,roster,{edition,stock,sourceStatus,lightUntil,policy,held,position}){
  const ids=roster.map(m=>m.id),pc=pcStart.map(p=>[...p]);
  const guide={...fullHealth(1),p:{hp:data.monsters.guide.hp,cls:'NPC'},bound:true,prone:false,transport:null,
    xy:[30,0,10],rescuedAt:null};
  let frame=null,current=null,threat=false,refusal=false,loss=false,guideZone='h6';
  const encounters={road:{started:false,finished:false},h6:{started:false,finished:false}};
  const life=new Map(),deathTurns=new Map(),prone=new Set(),knocked=new Map(),dropped=new Map();
  // A separate source for KO: writing another incapacitation flag cannot
  // overwrite it, and ending KO cannot erase another source's control.
  for(const [i,a] of day.party.entries()){
    let independent=!!a.incapacitated;
    Object.defineProperty(a,'incapacitated',{enumerable:true,configurable:false,
      get:()=>independent||knocked.has(ids[i]),set:value=>{independent=!!value;}});
  }
  let rogueWeapon='Shortbow';
  const road=Array.from({length:4},(_,i)=>make('Goblin',`road-goblin-${i+1}`,'junction',[15,[-10,-5,5,10][i],0]));
  const den=[...Array.from({length:5},(_,i)=>make('Goblin',`den-goblin-${i+1}`,'h6',[15+(i%2)*5,(i-2)*5,0])),
    make('Goblin Boss','Errk','h6',[30,5,10]),make('Goblin Boss','Yeemik','h6',[30,0,10])];
  const support=['driver1','driver2','bearer1','bearer2','horse1','horse2'].map(id=>{
    const m=data.monsters[id.startsWith('horse')?'Draft Horse':'Commoner'];
    return {id,m,...fullHealth(m.hp),p:{hp:m.hp,cls:'NPC'},special:{},point:[0,0,0],zone:id.startsWith('bearer')?'junction':'approach'};
  });
  const extraActors=support.map(a=>npc(a.id,a.m.name,a.zone,()=>({...health(a),incapacitated:!able(a),strength:a.m.strength,speed:a.m.speed,zone:a.zone,point:[...a.point]})));
  extraActors.push(npc('guide','Sildar Hallwinter','h6',()=>({...health(guide),incapacitated:!able(guide),bound:guide.bound,
    prone:guide.prone,transport:guide.transport,zone:guideZone,point:[...guide.xy],armor:null,weapon:null,ac:10,sourceRef:ref('guide')})));
  function npc(id,identity,zone,state){return {id,identity,role:'npc',zone,io:{enumerate:()=>[],commit:()=>false,
    snapshot(){const v=state();return {version:JSON.stringify(v),state:v};}}};}
  function make(name,id,zone,xy){
    const m=data.monsters[name],e={m,hp:m.hp,stopped:0,sealed:false,sight:true,lr:0};
    const row={id,name,zone,xy,e,escaped:false,speedUntil:null,reaction:true,javelins:name==='Goblin Boss'?2:0};
    row.actor=npc(id,name,zone,()=>({hp:e.hp,dead:e.hp<=0,active:e.hp>0&&!row.escaped,escaped:row.escaped,
      initiative:e.order??null,point:[...row.xy],sourceRef:ref(name),javelins:row.javelins}));
    return row;
  }
  const all=[...road,...den],byFoe=new Map(all.map(r=>[r.e,r]));
  const local=()=>current==='road'?road:den.concat(road.filter(r=>r.zone==='h6'));
  const active=()=>local().filter(r=>r.e.hp>0&&!r.escaped);
  const bodies=()=>[...roster.map(m=>[m.id,m.actor]),['guide',guide]];
  const events=(detail,effects=[],id='ambush-source')=>frame.events.push({adapterId:id,effects,detail});
  const own=(index,id,action,path,fn,channel='main')=>{
    need(frame.boundary.kind==='turn'&&frame.boundary.index===index&&!frame.used.has(channel),'unbound duplicate own action');
    frame.used.add(channel);
    const detail=fn();frame.events.push({adapterId:'ambush-source',actorId:id,
      payment:{paid:true,claim:action,path,timing:'native-own-turn',cost:{[channel]:1,...(['Disengage and Dash','Withdraw to hostage'].includes(action)&&{bonus:1})}},effects:[],
      detail:{action,sourceRef:path,...detail}});
  };
  function endKnockout(id,now,reason){
    const ko=knocked.get(id);if(!ko)return null;
    knocked.delete(id);
    const note={action:'knockout-ended',id,reason,at:now,startedAt:ko.startedAt,sourceRef:ref('life')};
    if(frame)events(note);return note;
  }
  function heal(id,points,now){
    const a=bodies().find(([n])=>n===id)?.[1];need(a,'unknown healing recipient');
    const healed=healAmount(a,points);
    if(healed>0)endKnockout(id,now,'regained-hit-points');
    return healed;
  }
  function trackLife(now,notes=[]){
    for(const [id,a] of bodies()){
      if(a.hp>0||a.dead||!a.stable){life.delete(id);continue;}
      a.successes=0;a.failures=0;
      if(!life.has(id)){const hours=day.r.die(4);life.set(id,now+hours*3600);notes.push({action:'stable-recovery-scheduled',id,hours,due:life.get(id),sourceRef:ref('life')});}
    }
    return notes;
  }
  function recover(now,nativeActive=false){
    const notes=[];
    // Native initiative owns every combat death save. A delayed stable/KO
    // event may still occur during a later fight; it must not mint extra turns.
    if(nativeActive)deathTurns.clear();
    for(const [id,a] of nativeActive?[]:bodies()){
      if(a.hp!==0||a.stable||a.dead){deathTurns.delete(id);continue;}
      if(!deathTurns.has(id))deathTurns.set(id,now+6);
      if(deathTurns.get(id)<=now){
        const before=health(a),i=ids.indexOf(id);
        Actor.prototype.deathSave.call(a,i<0?day.r:day.rd[i]);
        if(a.stable){a.successes=0;a.failures=0;}
        notes.push({action:'post-combat-death-save',id,before,after:health(a),sourceRef:ref('life')});
        if(a.hp===0&&!a.dead&&!a.stable)deathTurns.set(id,now+6);else deathTurns.delete(id);
      }
    }
    trackLife(now,notes);
    for(const [id,t] of life)if(t<=now){
      const a=bodies().find(([n])=>n===id)[1],before=health(a);heal(id,1,now);life.delete(id);
      notes.push({action:'stable-recovery',id,before,after:health(a),sourceRef:ref('life')});
    }
    for(const [id,ko] of knocked)if(ko.until<=now)notes.push(endKnockout(id,now,'completed-knockout-rest'));
    return notes;
  }
  function pcDefense(i){
    const m=roster[i],a=m.actor,q=data.qualified[picks[day.lv][i]];
    need(q?.profileRef===m.selection&&!q.modifiers.length&&!a.barrierPool&&!a.prayer&&!a.rageOn&&!a.con,
      'unbound 1A PC defense/ongoing effect');
  }
  function harm(i,amount,critical){
    pcDefense(i);
    const a=day.party[i],before=health(a);
    if(current==='road'&&a.hp>0&&amount-a.temp>=a.hp){
      // All four use melee Scimitars and choose the reviewed XPHB knockout.
      // The encounter's defeat development is robbery, never invented death.
      a.temp=0;a.hp=1;prone.add(ids[i]);knocked.set(ids[i],{startedAt:frame.now,until:frame.now+3600});
    }else if(a.hp>0){a.hit(amount,day.rd[i]);if(a.hp===0)prone.add(ids[i]);}
    else if(amount>0&&!a.dead){
      a.temp-=Math.min(a.temp,amount);
      if(a.stable){a.stable=false;a.successes=0;a.failures=0;}
      a.failures+=critical?2:1;a.dead=amount>=a.p.hp||a.failures>=3;
    }
    if(i===3&&before.hp>0&&!able(a)&&held(rogueWeapon)===ids[i]){
      dropped.set(rogueWeapon,{owner:ids[i],zone:current==='road'?'junction':'h6',point:[...pc[i]]});
      frame.events.push({adapterId:'ambush-source',effects:[{kind:'custody',entityId:rogueWeapon,fromHolder:ids[i],toHolder:null,at:current==='road'?'junction':'h6'}],
        detail:{action:'drop-held-weapon',id:ids[i],weapon:rogueWeapon,point:[...pc[i]],sourceRef:ref('unconscious')}});
    }
    return {target:ids[i],amount,before,after:health(a),knockedOut:knocked.has(ids[i])};
  }
  function hitPC(r,i,round){
    const a=day.party[i],range=dist(r.xy,pc[i]),melee=range<=5+1e-8;
    if(!melee&&r.name!=='Goblin Boss')return;
    if(!melee&&(range>120||r.javelins===0))return;
    const n=r.name==='Goblin Boss'&&melee?2:1,attacks=[];
    for(let j=0;j<n;j++){
      if(!able(a))break;
      const disadvantage=j===1||!melee&&(range>30||prone.has(ids[i])),advantage=prone.has(ids[i])&&melee;
      const edge=advantage===disadvantage?0:advantage?1:-1;
      const first=day.r.die(20),second=edge?day.r.die(20):first,face=edge>0?Math.max(first,second):edge<0?Math.min(first,second):first;
      const bonus=melee?4:2,ac=a.p.ac,hit=face===20||face!==1&&face+bonus>=ac,critical=face===20;
      if(!melee)r.javelins--;
      const amount=hit?day.r.sum(critical?2:1,6)+(melee?2:0):0;
      attacks.push({face,edge,bonus,ac,hit,critical,range,targetProne:prone.has(ids[i]),...harm(i,amount,critical)});
    }
    own(frame.boundary.index,r.id,n===2?'Multiattack':melee?'Scimitar':'Javelin',ref(r.name),()=>({round,attacks}));
  }
  function enemyMove(r,t){
    if(near(r.xy,t))return;
    const speed=r.e.m.speed-(r.speedUntil===null?0:10),from=[...r.xy];
    const moved=advanceRoom(r.xy,t,speed);r.xy=moved.point;
    events({action:'enemy-movement',id:r.id,from,to:[...r.xy],feet:moved.feet,limit:speed,stairs:from[2]!==r.xy[2]});
  }
  function enemyTurn(_,e,round){
    if(e===guide){
      const before=health(guide);Actor.prototype.deathSave.call(guide,day.r);
      if(JSON.stringify(before)!==JSON.stringify(health(guide)))events({action:'guide-death-save',before,after:health(guide),sourceRef:ref('life')});
      return true;
    }
    const r=byFoe.get(e);need(r,'foreign NPC');
    r.reaction=true;if(e.hp<=0||r.escaped)return true;
    if(current==='road'&&active().length===1){
      // Keep the living goblin's state. Its real next turn pays Disengage +
      // Dash; two slowed turns can be needed to reach the 60-ft trail exit.
      const speed=e.m.speed-(r.speedUntil===null?0:10),from=[...r.xy],goal=[60,0,0];
      own(frame.boundary.index,r.id,'Disengage and Dash',ref('Goblin'),()=>{
        r.xy=towards(r.xy,goal,speed*2);const escaped=near(r.xy,goal,0);
        if(escaped){r.escaped=true;e.sceneDeparted=true;r.zone='trail';r.arrivalAt=frame.now+6000;
          frame.events.push({adapterId:'ambush-source',effects:[transfer('junction','trail',[r.id],frame.positions)],
            detail:{action:'escaped-road',id:r.id,hp:e.hp,arrivalAt:r.arrivalAt}});}
        return {from,to:r.xy,feet:dist(from,r.xy),speed,escaped,bonus:1,main:1,rules:[ref('Dash'),ref('Disengage')]};
      });return true;
    }
    if(current==='h6'&&r.id==='Yeemik'&&guide.bound&&!guide.dead){
      if(guide.xy[2]>0&&(threat||den.filter(x=>x.e.hp<=0).length>=2)&&!near(r.xy,guide.xy)){
        own(frame.boundary.index,r.id,'Withdraw to hostage',ref('Goblin Boss'),()=>{
          const from=[...r.xy],speed=r.e.m.speed-(r.speedUntil===null?0:10),moved=advanceRoom(r.xy,guide.xy,2*speed,0);
          r.xy=moved.point;
          return {from,to:r.xy,feet:moved.feet,speed,bonus:1,main:1,rules:[ref('Dash'),ref('Disengage')]};
        });return true;
      }
      if(!threat&&den.filter(x=>x.e.hp<=0).length>=2){
        own(frame.boundary.index,r.id,'Threaten hostage',ref('h6'),()=>{threat=true;return {hostage:'guide',height:10};});return true;
      }
      if(threat&&!refusal)return true;
      if(refusal&&guide.xy[2]>0){
        own(frame.boundary.index,r.id,'Push Sildar',ref('h6'),()=>{
          const amount=day.r.die(6),before=health(guide);guide.hp=Math.max(0,guide.hp-amount);guide.prone=true;guide.xy=[30,0,0];
          guide.dead=amount-before.hp>=guide.p.hp;return {height:10,amount,before,after:health(guide)};
        });return true;
      }
    }
    const targets=day.party.flatMap((a,i)=>able(a)?[i]:[]).sort((a,b)=>dist(r.xy,pc[a])-dist(r.xy,pc[b]));
    if(!targets.length)return true;
    const i=targets[0];
    if(r.xy[2]>0&&r.javelins>0&&!refusal){hitPC(r,i,round);return true;}
    enemyMove(r,pc[i]);hitPC(r,i,round);return true;
  }
  function targetAfterRedirect(t,i){
    if(t.name!=='Goblin Boss'||!t.reaction)return t;
    const other=active().find(r=>r!==t&&near(r.xy,t.xy));
    if(!other)return t;
    const from=t.xy;t.xy=other.xy;other.xy=from;t.reaction=false;
    events({action:'Redirect Attack',id:t.id,target:other.id,attacker:ids[i],sourceRef:ref('Goblin Boss')});return other;
  }
  function damage(t,amount){const before=t.e.hp;t.e.hp=Math.max(0,before-amount);return {target:t.id,amount,hpBefore:before,hpAfter:t.e.hp};}
  function cast(i,name,rank){
    const a=day.party[i],family=rank?'slot':'cantrip',q=a.can(name,rank,{adventureFamily:family});
    if(!q||q[0]!==family)return null;need(a.pay(name,q),'unpaid 1A native effect');return q[1];
  }
  function pcTurn(_,i){
    const a=day.party[i],p=a.p,d=day.rd[i];if(!able(a))return true;
    let movement=p.speed;
    if(prone.has(ids[i])){prone.delete(ids[i]);movement-=p.speed/2;events({action:'stand',id:ids[i],movement:p.speed/2,sourceRef:ref('Prone')});}
    if(threat&&!refusal){
      if(policy==='parley'){events({action:'parley-unbound',id:ids[i],sourceRef:ref('h6')});encounters.h6.gap='Yeemik negotiation, Klarg head and ransom are outside this route';return true;}
      refusal=true;events({action:'refuse-parley',id:ids[i],sourceRef:ref('h6')});
    }
    if(i===1){
      const patients=[...day.party.map((t,j)=>({t,id:ids[j],xy:pc[j]})),...(current==='h6'?[{t:guide,id:'guide',xy:guide.xy}]:[])];
      // Project only the source-observable ally casualty state. Road KO is the
      // witnessed, tagged melee knockout, not any positive-HP incapacitation.
      // No knockout expiry or stable-recovery roll is part of this policy input.
      const target=healingWordTarget(patients.map(({t,id,xy})=>({id,visible:true,alive:!t.dead,canRegainHP:t.hp<t.p.hp,
        down:t.hp===0,knockedOut:knocked.has(id),feet:dist(pc[i],xy)})));
      const patient=patients.find(r=>r.id===target);
      if(patient&&a.bonus){
        const rank=cast(i,'Healing Word',1);
        if(rank){const points=d.sum(rank*2,4)+p.prime,before=health(patient.t),healed=heal(patient.id,points,frame.now);
          events({action:'Healing Word',id:ids[i],target:patient.id,channel:'bonus',rank,points,healed,before,after:health(patient.t),sourceRef:ref('Healing Word')});}
      }
    }
    let t=active().sort((a,b)=>dist(pc[i],a.xy)-dist(pc[i],b.xy))[0];
    if(!t){
      // With the room clear, a reachable kit is a real paid main action.
      if(current==='h6'&&i===3&&guide.hp===0&&!guide.dead&&!guide.stable){
        const from=[...pc[i]];pc[i]=towards(pc[i],guide.xy,movement);
        events({action:'approach-hostage',id:ids[i],from,to:[...pc[i]],feet:dist(from,pc[i]),speed:p.speed,remainingMovement:movement});
        if(near(pc[i],guide.xy)){
          const kit=stock.kit>0&&held("Healer's Kit")===ids[i];
          own(i,ids[i],kit?"Healer's Kit":'Medicine',ref(kit?"Healer's Kit":'life'),()=>{
            let face=null,modifier=null,passed=true;
            if(kit)stock.kit--;
            else {modifier=p.mod.Medicine;need(Number.isFinite(modifier),'unbound Medicine modifier');face=d.die(20);passed=face+modifier>=10;}
            if(passed){guide.stable=true;guide.failures=0;guide.successes=0;}
            return {target:'guide',remaining:stock.kit,face,modifier,dc:kit?null:10,passed};
          });
        }
      }
      return true;
    }
    const range=dist(pc[i],t.xy),edge=active().some(r=>near(r.xy,pc[i]))?-1:0;
    if(i===3){
      const melee=range<=5,name=melee?'Rapier':'Shortbow';
      let wielded=held(name)===ids[i];
      const zone=current==='road'?'junction':'h6',drop=dropped.get(name),place=position(name);
      // Never use matching local coordinates from a different room. The
      // custody effect is validated against this exact synchronous snapshot
      // before treating the free interaction as part of the attack turn.
      if(wielded)dropped.delete(name); // already committed custody only
      if(!wielded&&place?.holder===null&&place.at===zone&&drop?.zone===zone&&drop.owner===ids[i]&&near(pc[i],drop.point)){
        wielded=true;
        frame.events.push({adapterId:'ambush-source',effects:[{kind:'custody',entityId:name,fromHolder:null,toHolder:ids[i],at:zone}],
          detail:{action:'retrieve-dropped-weapon',id:ids[i],weapon:name,objectInteraction:1,sourceRef:ref('turn')}});
      }
      if(range>(melee?5:80)||!wielded||!melee&&(stock.arrows<=0||held('Arrows (20)')!==ids[i]))return true;
      rogueWeapon=name;
      own(i,ids[i],name,ref(name),()=>{
        if(!melee)stock.arrows--;t=targetAfterRedirect(t,i);
        const adv=melee?0:edge,h=attackRoll(d,p.stat[1]+p.pb,t.e.m.ac,adv,20,a,t.e);
        const sneak=!!h&&adv>=0&&day.party.some((b,j)=>j!==i&&able(b)&&near(pc[j],t.xy));
        return {target:t.id,range:dist(pc[i],t.xy),hit:!!h,critical:h===2,sneak,edge:adv,arrows:stock.arrows,
          damage:h?damage(t,d.sum(h,melee?8:6)+p.stat[1]+(sneak?d.sum(h,6):0)):null};
      });return true;
    }
    if(i===0&&range<=120){const rank=cast(i,'Magic Missile',1);
      if(rank){own(i,ids[i],'Magic Missile',ref('Magic Missile'),()=>{const darts=Array.from({length:rank+2},()=>d.die(4)+1);
        return {target:t.id,rank,range,darts,damage:damage(t,darts.reduce((n,x)=>n+x,0))};});return true;}}
    const name=['Ray of Frost','Sacred Flame','Eldritch Blast'][i];
    if(range>(i===2?120:60)||cast(i,name,0)===null)return true;
    own(i,ids[i],name,ref(name),()=>{
      if(i!==1)t=targetAfterRedirect(t,i);
      const face=i===1?day.r.die(20):null,h=i===1?Number(face+t.e.m.save[1]<p.dc):attackRoll(d,p.prime+p.pb,t.e.m.ac,edge,20,a,t.e);
      if(h&&i===0)t.speedUntil=i;
      return {target:t.id,range:dist(pc[i],t.xy),hit:!!h,critical:h===2,edge:i===1?null:edge,
        save:i===1?{face,modifier:t.e.m.save[1],dc:p.dc}:null,damage:h?damage(t,d.sum(h,i===2?10:8)):null};
    });return true;
  }
  const adapter={id:'ambush-source',edition,sourceRef:ref('road'),testRefs:TEST,observes:['cargo','safe','hostage'],propose:()=>[]};
  function open(which,zone,now,positions){
    need(['road','h6'].includes(which)&&zone===(which==='road'?'junction':'h6')&&!encounters[which].started,'unbound/repeated 1A encounter');
    need(sourceStatus(),'unseen or uncertified 1A source');
    need(which==='road'||lightUntil()>now,'H6 requires a paid, active light source');
    need(roster.every(m=>positions.some(p=>p.id===m.id&&p.at===zone)),'split party not bound');
    for(let i=0;i<4;i++)pcDefense(i);
    current=which;encounters[which].started=true;pcStart.forEach((p,i)=>pc[i]=[...p]);
    const rs=local(),foes=rs.map(r=>r.e);
    if(which==='h6'){guide.sceneFriendly=true;guide.m=data.monsters.guide;guide.stopped=0;guide.sealed=false;guide.sight=true;foes.push(guide);}
    for(const e of foes)delete e.order;
    const arena={sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),
      sightRef:ref(which),canSeeAttacker:()=>true,certify:({now:t})=>which==='road'||lightUntil()>t};
    return {arena,foes,options:{rounds:32,reach:30},dispatch:{sceneInitiative:true,surprised:()=>which==='road',onTurn:pcTurn,enemyAction:enemyTurn,sceneSafe:()=>active().length===0,
      finished(){
        if(encounters[which].gap)return true;
        const unsettled=bodies().some(([id,a])=>(id!=='guide'||which==='h6')&&a.hp===0&&!a.dead&&!a.stable);
        if(unsettled)return false;
        if(!day.party.some(able)||!active().length){encounters[which].finished=true;loss=!day.party.some(able);
          encounters[which].lost=loss;return true;}
        return false;
      }},
      before(boundary,now,positions){
        frame={boundary,now,positions,events:[],used:new Set(),before:bodies().map(([id,a])=>[id,health(a)])};
        if(boundary.kind==='encounter')events({action:'encounter-start',room:which,initial:rs.filter(r=>!r.escaped&&r.e.hp>0).map(r=>r.id),
          surprise:which==='road',sourceRef:ref(which),guide:which==='h6'?health(guide):null});
        if(boundary.kind==='turn'&&boundary.index<4)for(const r of all)if(r.speedUntil===boundary.index)r.speedUntil=null;
      },after(){
        for(const [id,before] of frame.before){const a=bodies().find(([n])=>n===id)[1];
          if(before.hp===0&&id===ids[frame.boundary.index]&&JSON.stringify(before)!==JSON.stringify(health(a)))
            events({action:'native-death-save',id,before,after:health(a),sourceRef:ref('life')});}
        for(const n of trackLife(frame.now))events(n);
        const es=frame.events;frame=null;return es;
      }};
  }
  return Object.freeze({actors:[...all.map(r=>r.actor),...extraActors],adapters:[adapter],open,
    guide,support,prone,health,trackLife,recover,lifeDue:()=>Math.min(Infinity,...life.values(),...[...knocked.values()].map(k=>k.until),...deathTurns.values()),
    knockout:id=>knocked.has(id),endKnockout,heal,
    adjacent:(from,to)=>{const a=pc[ids.indexOf(from)],b=to==='guide'?guide.xy:pc[ids.indexOf(to)];return !!a&&!!b&&near(a,b);},
    pickups:(id,zone)=>[...dropped].filter(([name,d])=>d.owner===id&&d.zone===zone&&position(name)?.at===zone&&position(name)?.holder===null&&near(pc[ids.indexOf(id)],d.point)).map(([name])=>name),
    lifeFingerprint:()=>JSON.stringify(bodies().map(([id,a])=>[id,health(a)])),
    lifeReadings:()=>({recoveries:[...life],deathTurns:[...deathTurns]}),
    runners:()=>road.filter(r=>r.escaped&&r.zone==='trail'),
    arriveRunner(id){const r=road.find(r=>r.id===id);need(r&&r.escaped&&r.zone==='trail','missing real runner');r.zone='h6';r.escaped=false;r.e.sceneDeparted=false;r.xy=[15,-15,0];r.speedUntil=null;},
    status:()=>({road:{...encounters.road},h6:{...encounters.h6},threat,refusal,guide:{...health(guide),bound:guide.bound,transport:guide.transport,rescuedAt:guide.rescuedAt},
      enemies:all.map(r=>({id:r.id,zone:r.zone,hp:r.e.hp,escaped:r.escaped,alive:r.e.hp>0})),active:current?active().map(r=>r.id):[]}),
    atGuide:i=>near(pc[i],guide.xy),approachGuide:i=>{pc[i]=[...guide.xy];prone.delete(ids[i]);},
    guideFeet:i=>roomPath(pc[i],guide.xy),
    entryFeet:id=>40+roomPath(entry,pcStart[ids.indexOf(id)]),
    exitFeet:id=>40+roomPath(id==='guide'?guide.xy:ids.includes(id)?pc[ids.indexOf(id)]:support.find(a=>a.id===id).point,entry),
    bearerApproachFeet:()=>40+roomPath(entry,guide.xy),
    loadLitter(){guide.transport='litter';for(const a of support.filter(a=>a.id.startsWith('bearer'))){a.zone='h6';a.point=[...guide.xy];}},
    standingDelay:movers=>movers.some(id=>prone.has(id))?3:0,
    relocated(to,movers){
      for(const id of movers){const i=ids.indexOf(id);if(i>=0){pc[i]=to==='h6'||to==='junction'&&!encounters.road.started?[...pcStart[i]]:[0,0,0];prone.delete(id);}
        const a=support.find(a=>a.id===id);if(a){a.zone=to;a.point=[0,0,0];}}
      if(movers.includes('guide')){guideZone=to;guide.xy=[0,0,0];}
    },
    setRescued:now=>{guide.bound=false;guide.rescuedAt=now;},
  });
}
