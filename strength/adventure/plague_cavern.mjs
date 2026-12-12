// Opt-in 3B project cavern. Bodies, time, actions and inventory all belong to
// the original logistics host; only the encounter and its source effects live here.
import {readFileSync} from 'node:fs';
const source=JSON.parse(readFileSync(new URL('./plague-cavern-sources.json',import.meta.url)));
const ref=k=>source.rules[k].ref.sourceId;
const PROJECT='project:3B-cavern-v1', DAY=86400, ROUND=6;
const S='Thunderwing', X='Xanthoria', GUARDS=['behir-west','behir-east'];
const TEAM=['investigator-a','investigator-b'];
const NOTES='lichen-pages', BOOK='recipe-book', BUNNY='Bunny Blossom', BOY='boy-in-cage';
const CASE='isolated-regional-case', MOLD='L7 yellow mold';
const ROOMS=['cave','junction','kitchen','cove','grove-door','grove','out-of-contact'];
const FLIGHT={grove:'grove-door','grove-door':'cove',cove:'junction',kitchen:'junction',junction:'cave',cave:'forest-refuge'};
const NEED=(ok,msg)=>{if(!ok)throw Error(msg);};
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const reading=(subject,field,value)=>({kind:'observed',subject,field,value});
const SPELLS={'Magic Missile':120,'Eldritch Blast':120,'Fireball':150,'Fire Bolt':120,'Sacred Flame':60,Revivify:5};
const APPLY=()=>({ok:true,apply:true});
const GAPS=[
  'Project map and roster, not the CM chapter: displaced investigators are not Konrad or Rugga. Other chambers and their encounters are unbound.',
  'L9: constriction, swallow/parasites, full three-dimensional movement, wind and other alternative fog handling, and staff loot not simulated.',
  'L11: no full lair/legendary turns, other lich attack patterns, Danjak, treant, will-o’-wisps, or L4 spores. Brown mold is bound only for the threshold crossing.',
  'General opportunity attacks, reactions, forced movement, teleport and alternative extraction are unbound, not prohibited by RAW. Grove wards apply to any future travel binding.',
  'Bunny resurrection and clearing the forest are debts outside this itinerary; no free service, no chapter completion or rank.'
];

export function installCavernSites({places,edges,items,npc,npcRows,addNpc}){
  const x=places.cave.center[0];
  const coords={junction:[x+15,0],kitchen:[x+15,15],cove:[x+35,0],'grove-door':[x+55,0],grove:[x+75,0],
    'out-of-contact':[x-15,-15],'forest-refuge':[x-35,0],'new-lair':[x-335,0],'regional-isolation':[x-660,300]};
  for(const [id,center] of Object.entries(coords))places[id]={id,center,sourceRef:PROJECT};
  const links=Object.entries(FLIGHT).concat([['junction','kitchen'],['cave','out-of-contact']]);
  for(const [a,b] of links)for(const [from,to] of [[a,b],[b,a]])edges.push({id:from+'>'+to,from,to,sourceRef:PROJECT,
    feet:dist(places[from].center,places[to].center)});
  for(const from of [...Object.keys(FLIGHT),'forest-refuge'])edges.push({id:from+'>new-lair',from,to:'new-lair',sourceRef:PROJECT});
  const creatures={};
  function person(id,place,point,{max=4,hp=max,ac=10,save=[0,0,0,0,0,0],speed=30,type='Humanoid',key=PROJECT,dead=false,infected=false}={}){
    const sourceRef=key===PROJECT?PROJECT:ref(key);
    npcRows.push({...addNpc(id,place,point,{hp,infected}),identity:id});
    const a=npc.get(id);Object.assign(a,{dead,sourceRef});Object.assign(a.p,{hp:max,ac,save,speed});
    creatures[id]={type,diseaseImmune:false,sourceRef};
  }
  person(S,'cave',[0,10],{max:2,ac:15,speed:40,save:[-4,4,0,2,1,0],type:'Fey',key:'MM:Sprite'});
  for(const [i,id] of GUARDS.entries())person(id,'cove',[13,i===0?-9:9],{max:168,ac:17,speed:40,
    save:[6,3,4,-2,1,1],type:'Monstrosity',key:'MM:Behir'});
  person(X,'grove',[22,0],{max:225,ac:20,save:[0,3,9,8,11,9],type:'Undead',key:'CM:Lichen Lich'});
  person(BOY,'grove',[22,10]);
  person(BUNNY,'cove',[20,0],{max:1,hp:0,type:'Dragon',key:'CM:L9',dead:true});
  person(CASE,'regional-isolation',[0,0],{infected:true});
  for(const [i,id] of TEAM.entries())person(id,'junction',[i===0?-5:5,i===0?-5:5],{hp:2});
  items.push({id:BOOK,kind:'plain',uid:'Recipe Book|CM',zone:'kitchen',weightLb:1,sourceRef:ref('CM:L7')},
    {id:NOTES,kind:'plain',uid:'Last Pages|CM',zone:'grove',weightLb:0.1,sourceRef:ref('CM:Defeat')});
  return {creatures};
}

export function bindCavern(host){
  const {ids,adapter,adapters,body,member,party,poses,places,conditions,prone,position,zone,within,
    visible,ordinary,able,clock,dice,queue,observe,info,effect,note,inventory,dropNow,actualExhaust,session,disease,moving}=host;
  const schedule=(kind,at=clock(),extra={})=>queue({kind:'cavern:'+kind,at,...extra});
  const log=(kind,details)=>note('cavern:'+kind,details);
  const here=(id,z)=>zone(id)===z;
  const underground=z=>['junction','kitchen','cove','grove-door','grove'].includes(z);
  const connected=(a,b)=>a.zone===b.zone||!underground(a.zone)&&!underground(b.zone);
  const released=new Set(), breathSpent=new Set(), fogImmunity=new Map(), poisoned=new Map();
  const death=new Map(), zero=new Set(), dodge=new Map(), debts=[];
  let bond=null, comforted=false, fogClear=false, yellowMold=true, discoveredBook=false,
    burnedAt=null, showUsed=false, skipLich=false, shellUntil=0, enteredGrove=false, resistances=3,
    phase='alive', defeat=null, spriteState='available', agreement=null, sacrifice=null, seal=null,
    spread=null, recurrence=null, guardAt=null, extractedAt=null, tickAt=null, lichTarget=0;
  const allSafe=()=>TEAM.every(id=>here(id,'out-of-contact')&&able(id));
  const guardsGone=()=>GUARDS.every(id=>body(id).dead);
  const networkActive=()=>!body(X).dead||!body(S).dead;
  const measuredSpread=()=>{
    const transmission=disease().transmission();
    return {at:clock(),result:transmission.connected?'ongoing':'ceased',...transmission};
  };
  const knows=(id,subject,predicate)=>info.projectDecision(id).facts.some(x=>x.subject===subject&&x.predicate===predicate&&x.value===true);
  const learn=(ctx,id,subject,predicate,sense='sight')=>observe(ctx,id,[{sense,subject,predicate,value:true}]);
  const point=(id,payment=null,sourceRef=PROJECT)=>{
    const turn=session().currentTurn(id);
    NEED(turn?.kind==='exploration'&&!moving.has(id)&&ordinary(id),'needs actual stationary own action window');
    return {channel:'main',duration:0,occupancy:0,actionPoint:{turn:turn.id,sourceRef},payment};
  };
  const roll=(n,s)=>dice.sum(n,s);
  function save(id,ability,dc,allowLegendary=true){
    const a=body(id),first=dice.die(20),face=ability===1&&dodge.get(id)>clock()&&able(id)?Math.max(first,dice.die(20)):first,
      total=face+a.p.save[ability]-2*a.exhaust;
    const passed=total>=dc, legendary=allowLegendary&&!passed&&id===X&&resistances>0;
    if(legendary)resistances--;
    log('save',{id,ability,dc,face,total,passed:passed||legendary,legendary});return passed||legendary;
  }
  function markDead(id,cause){
    if(death.has(id))return;
    death.set(id,{at:clock(),cause});log('death',{id,cause});
  }
  function ensureZero(id){
    if(!zero.has(id)){zero.add(id);schedule('death-save',clock()+ROUND,{id});}
  }
  function hurt(ctx,id,amount,type,cause,critical=false){
    const a=body(id);if(!a||a.dead||!amount)return;
    if(id===S){log('phylactery-unharmed',{id,cause});return;}
    if(GUARDS.includes(id)&&type==='lightning'||id===X&&type==='poison')return;
    if(id===X&&['cold','necrotic'].includes(type))amount=Math.floor(amount/2);
    if(!amount)return;
    const before=a.hp;
    if(member(id)){
      if(a.hp>0)a.hit(amount,dice);
      else{
        // Native hit is only defined before 0 HP. Use the same body's actual
        // death counters for the distinct damage-at-zero rule.
        const remaining=Math.max(0,amount-a.temp);a.temp=Math.max(0,a.temp-amount);
        a.stable=false;a.failures+=critical?2:1;
        if(a.failures>=3||remaining>=a.p.hp)a.dead=true;
      }
      if(a.hp===0){prone.add(id);dropNow(id);if(!a.dead)ensureZero(id);}
      if(party.rests.state(id).active){
        const recovery=party.rests.interrupt(id,{kind:'damage',damage:amount,sourceRef:PROJECT});
        if(recovery)party.rests.apply(recovery);
      }
    }else{
      a.hp=Math.max(0,a.hp-amount);a.dead=a.hp===0;a.rev++;
      if(id===X&&a.con&&!a.dead&&!save(X,2,Math.min(30,Math.max(10,Math.floor(amount/2))),false))a.con=null;
    }
    log('damage',{id,cause,type,amount,before,after:a.hp,dead:a.dead,actionId:ctx.actionId});
    if(!a.dead)return;
    markDead(id,cause);
    if(GUARDS.includes(id)&&guardsGone())schedule('guard-reading');
    if(id===X&&phase==='alive'){
      a.con=null;phase='destroyed-body';
      const days=dice.die(10);defeat={at:clock(),days,due:clock()+days*DAY};
      log('temporary-defeat',defeat);
      schedule('spread',clock()+DAY);schedule('reformation',defeat.due);
    }
  }
  function attack(ctx,id,target,mod,n,s,flat,type,cause,melee=false){
    const a=body(id),b=body(target);if(b.dead)return;
    const close=within(id,target,5), adv=b.hp===0||prone.has(target)&&close;
    const disadv=conditions.get(id).has('Poisoned')||prone.has(target)&&!close||
      (dodge.get(target)>clock()&&able(target))||(!melee&&(ids.includes(id)?[...GUARDS,X]:ids)
        .some(other=>able(other)&&within(id,other,5)));
    const first=dice.die(20),second=adv!==disadv?dice.die(20):null;
    const face=second===null?first:adv?Math.max(first,second):Math.min(first,second);
    const critical=face===20||close&&b.hp===0;
    const hit=face===20||face!==1&&face+mod-2*a.exhaust>=b.p.ac;
    log('attack',{id,target,cause,face,hit,critical:hit&&critical});
    if(hit)hurt(ctx,target,roll(n*(critical?2:1),s)+flat,type,cause,critical);
  }
  function status(ctx,id,entry=false){
    if(!entry&&conditions.get(id).has('Poisoned')&&poisoned.has(id)){
      if(clock()<poisoned.get(id))hurt(ctx,id,roll(1,10),'poison','yellow-mold');
      if(clock()>=poisoned.get(id)||!body(id).dead&&save(id,2,15)){
        poisoned.delete(id);conditions.get(id).delete('Poisoned');
      }
    }
    if(here(id,'cove')&&!fogClear&&(fogImmunity.get(id)??-1)<=clock()&&!body(id).dead){
      if(save(id,2,16))fogImmunity.set(id,clock()+DAY);
      else{
        actualExhaust(ctx,id,1,'L9-fog');if(body(id).dead)markDead(id,'fog-exhaustion');
        if(here(S,'cove')&&spriteState==='available'){
          fogClear=true;body(S).incapacitated=true;body(S).rev++;
          schedule('sprite-recovers',clock()+60);log('fog-dispersed-by-sprite',{recoverAt:clock()+60});
        }
      }
    }
  }

  function transfer(from,to,ids,mode='movement'){
    return {kind:'transfer',mode,edgeId:from+'>'+to,from,to,ids,capacity:ids.length,loads:ids.map(id=>({id,units:1}))};
  }
  const shellActive=()=>clock()<shellUntil&&!!body(X).con;
  function path(id,d,{from,to,toPoint,feet}){
    NEED(!['forest-refuge','new-lair'].includes(to),'no bound pursuit through the forest refuge');
    NEED(!(from==='cove'&&to==='grove-door'&&!guardsGone()),'project stone choke point is occupied by the two behirs');
    if(to==='grove'&&shellActive())NEED(dist(toPoint,position(X).point)>10,'Antilife Shell blocks that movement');
    const followers=[];
    if(d.escort!==undefined){
      NEED(['junction>cave','cave>out-of-contact'].includes(from+'>'+to)&&TEAM.includes(d.escort)&&
        released.has(d.escort)&&able(d.escort)&&here(d.escort,from)&&within(id,d.escort,10),
        'escort needs the actual freed, reachable investigator and outward route');
      NEED(feet<=30-5*body(d.escort).exhaust,'investigator cannot keep pace');followers.push(d.escort);
    }
    if(d.withSprite!==undefined){
      NEED(d.withSprite===S&&id===bond&&spriteState==='available'&&able(S)&&here(S,from)&&within(id,S,30)&&
        to!==from&&Object.hasOwn(FLIGHT,to)&&(to!=='cove'||comforted),'Thunderwing is not following on this leg');followers.push(S);
    }
    return followers;
  }
  function walkEffects(ctx,m){
    if(m.passengers.some(id=>!able(id)||!here(id,m.from)))return {ok:false,reason:'the actual follower cannot finish this leg'};
    return {ok:true,apply:true,effects:[transfer(m.from,m.to,[ctx.actorId,...m.passengers])]};
  }
  function walkArrive(ctx,m){
    for(const id of m.passengers)poses.set(id,id===S?[0,10]:[id===TEAM[0]?-5:5,0]);
    if(ROOMS.includes(m.to)||ROOMS.includes(m.from))schedule('arrival',clock(),{id:ctx.actorId,to:m.to,from:m.from,actionId:ctx.actionId});
  }
  function activeTick(){
    if(tickAt===null){tickAt=clock()+ROUND;schedule('round',tickAt);}
  }
  function enemyRound(ctx){
    for(const id of ids)if(!body(id).dead)status(ctx,id);
    for(const g of GUARDS){
      if(body(g).dead)continue;
      const a=position(g).point;
      const targets=ids.filter(id=>able(id)&&here(id,'cove')).sort((u,v)=>dist(position(u).point,a)-dist(position(v).point,a));
      if(!targets.length)continue;
      const target=targets[0],b=position(target).point,len=dist(a,b);
      if(breathSpent.has(g)&&dice.die(6)>=5)breathSpent.delete(g);
      if(!breathSpent.has(g)&&len>0&&len<=20){
        breathSpent.add(g);const direction=[(b[0]-a[0])/len,(b[1]-a[1])/len],amount=roll(12,10);
        for(const id of ids.filter(id=>here(id,'cove')&&!body(id).dead)){
          const p=position(id).point.map((v,i)=>v-a[i]),along=p[0]*direction[0]+p[1]*direction[1];
          if(along>=0&&along<=20&&Math.abs(p[0]*direction[1]-p[1]*direction[0])<=2.5)
            hurt(ctx,id,save(id,1,16)?Math.floor(amount/2):amount,'lightning',g+':breath');
        }
      }else if(len<=10)attack(ctx,g,target,10,3,10,6,'piercing',g+':bite',true);
      else poses.set(g,a.map((v,i)=>v+(b[i]-v)*(len-8)/len-places.cove.center[i]));
    }
    if(phase==='alive'&&enteredGrove){
      const targets=ids.filter(id=>able(id)&&here(id,'grove')&&within(X,id,60));
      if(skipLich){skipLich=false;log('memento-turn-elapsed',{id:X});}
      else for(let n=0;n<4&&targets.length;n++){
        const id=targets[lichTarget++%targets.length];if(able(id))attack(ctx,X,id,9,4,6,0,'necrotic','Wither');
      }
    }
  }

  function itemAccess(id){
    if(id===BOOK)NEED(discoveredBook,'the hidden recipe book has not been found');
    if(id===NOTES)NEED(defeat,'no access to the lich’s final pages while she guards them');
  }
  const closeItem=(id,item)=>inventory.inspect(item)?.alive&&within(id,item,5);
  const revival=(id,target)=>{
    NEED(target!==S,'CM: Thunderwing cannot be restored after this sacrifice by any means');
    NEED(target!==BUNNY,'Revivify cannot restore these ruined remains; the promise needs a different route');
    const a=body(target),d=death.get(target);
    NEED(a?.dead&&a.exhaust<6&&d&&clock()-d.at<=60&&within(id,target,5)&&target!==X,
      'Revivify requires actual reachable, eligible remains within one minute');
  };
  function spellTarget(id,d){
    NEED(Object.hasOwn(SPELLS,d.spell),'unbound cavern spell effect');
    if(d.spell==='Revivify')return revival(id,d.target);
    if(d.spell==='Fireball'){
      const p=d.point,z=zone(id),center=places[z].center;
      NEED(['cove','grove'].includes(z)&&Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&
        dist(center,p)<=45&&dist(position(id).point,p)<=150,'unbound Fireball placement');return;
    }
    if(d.spell==='Fire Bolt'&&d.target===MOLD){
      NEED(yellowMold&&['junction','kitchen'].includes(zone(id)),'no exposed L7 patch here');return;
    }
    if(d.spell==='Fire Bolt'&&d.target===NOTES){
      itemAccess(NOTES);
      NEED(burnedAt===null&&inventory.inspect(NOTES).holder===null&&within(id,NOTES,120)&&visible(id,NOTES),
        'the actual intact pages must be laid down in range');return;
    }
    NEED([...GUARDS,X,S].includes(d.target)&&!body(d.target).dead&&
      (d.target!==X||phase==='alive')&&ROOMS.includes(zone(id))&&within(id,d.target,SPELLS[d.spell])&&
      visible(id,d.target),'no actual cavern target in range and sight');
  }
  const attackMod=id=>body(id).p.pb+body(id).p.prime;
  const claim=q=>{const {spell,route,rank,grantId}=q.cost;return {spell,route,rank,grantId};};
  function prices(id,d){
    spellTarget(id,d);
    const io=member(id).io;
    return io.enumerate({actorId:id,claim:{spell:d.spell,route:d.route,rank:d.rank,grantId:d.grantId}},io.snapshot());
  }
  adapters.push(adapter('cavern:cast',PROJECT,{
    castClaims:(id,d)=>prices(id,d).map(claim),
    precheck(o,d){
      const id=o.actorId,[q]=prices(id,d),print=source.rules['XPHB:'+d.spell].ref;
      NEED(q?.cost.channel==='main'&&q.cost.duration===6&&['path','pointer','sha256'].every(k=>q.cost.printRef[k]===print[k]),
        'no payable, source-matched cavern casting route');
      return point(id,{timing:'start',claim:claim(q)},print.sourceId);
    },
    resolve:APPLY,
    apply(ctx){effect(ctx,()=>{
      const id=ctx.actorId,d=ctx.attempt,target=d.target,rank=ctx.plan.payment.claim.rank;
      NEED(ctx.paid,'cavern spell has not paid through native IO');
      if(d.spell==='Revivify'){
        revival(id,target);const a=body(target);Object.assign(a,{dead:false,hp:1,failures:0,successes:0,stable:false});
        if(!member(target))a.rev++;death.delete(target);log('revivified',{id,target,actionId:ctx.actionId});return;
      }
      if(d.spell==='Fireball'){
        const damage=roll(5+rank,6),z=zone(id);
        for(const t of [...ids,...TEAM,...GUARDS,X,S,BOY])if(here(t,z)&&!body(t).dead&&dist(d.point,position(t).point)<=20){
          if(t===S){log('phylactery-unharmed',{id:S,cause:d.spell});continue;}
          hurt(ctx,t,save(t,1,8+attackMod(id))?Math.floor(damage/2):damage,'fire',d.spell);
        }
        return;
      }
      if(d.spell==='Fire Bolt'&&[NOTES,MOLD].includes(target)){
        // Project fragile object AC; any hit delivers fire. Ash remains at
        // the same actual inventory location; it can never be read again.
        const face=dice.die(20),hit=face!==1&&face+attackMod(id)-2*body(id).exhaust>=11;
        log('object-attack',{id,target,face,hit,actionId:ctx.actionId});
        if(hit&&target===NOTES){burnedAt=clock();log('pages-destroyed',{id,target,actionId:ctx.actionId});}
        if(hit&&target===MOLD){yellowMold=false;log('yellow-mold-destroyed',{id,actionId:ctx.actionId});}
        return;
      }
      if(target===S){log('phylactery-unharmed',{id:S,cause:d.spell});return;}
      if(d.spell==='Magic Missile'){hurt(ctx,target,roll(2+rank,4)+2+rank,'force',d.spell);return;}
      if(d.spell==='Sacred Flame'){
        if(!save(target,1,8+attackMod(id)))hurt(ctx,target,roll(3,8),'radiant',d.spell);return;
      }
      if(d.spell==='Fire Bolt'){attack(ctx,id,target,attackMod(id),3,10,0,'fire',d.spell);return;}
      const bonus=member(id).sourceInventory.some(g=>g.resource==='Agonizing Blast'&&g.acquisition?.cantrip==='Eldritch Blast|XPHB')?body(id).p.prime:0;
      for(let i=0;i<3;i++)attack(ctx,id,target,attackMod(id),1,10,bonus,'force',d.spell);
    });}
  }));

  function speech(id,target,max=30){
    NEED(inventory.forActor(id).read().canSpeak&&able(target)&&visible(id,target)&&within(id,target,max)&&
      !conditions.get(target).has('Deafened'),'no conversation with the actual present listener');
  }
  const handsOpen=id=>inventory.forActor(id).read().held.length===0;
  function check(id,d){
    switch(d.task){
      case 'welcome':speech(id,S);NEED(here(id,'cave')&&!bond&&spriteState==='available','no new meeting at L1');break;
      case 'comfort':speech(id,S);NEED(id===bond&&['junction','cove'].includes(zone(id)),'comfort Thunderwing at the cove approach');break;
      case 'release':speech(id,d.target,5);NEED(TEAM.includes(d.target)&&here(id,'junction')&&!released.has(d.target)&&
        inventory.forActor(id).read().freeHand,'not a reachable trapped project investigator');break;
      case 'search-kitchen':NEED(here(id,'kitchen')&&!discoveredBook,'not the unsearched L7 cache');break;
      case 'show-book':NEED(inventory.inspect(BOOK).holder===id&&inventory.inspect(BOOK).held&&here(id,'grove')&&able(X)&&visible(X,id)&&!showUsed,
        'actual held recipe book must reach the active lich, once');break;
      case 'see-bunny':NEED(here(id,'cove')&&visible(id,BUNNY)&&within(id,BUNNY,5)&&inventory.forActor(id).read().freeHand,
        'not in touch of Bunny Blossom’s remains');break;
      case 'read-pages':itemAccess(NOTES);NEED(phase==='destroyed-body'&&closeItem(id,NOTES)&&burnedAt===null,
        'no surviving final pages here to read');break;
      case 'ask':
        speech(id,S);NEED(phase==='destroyed-body'&&spriteState==='available'&&knows(id,NOTES,'living-phylactery'),
          'actual defeat, read notes and a present audience required');
        NEED(['forest-promise','bunny-promise','destroy-notes','demand'].includes(d.plea),'no persuasion roll or coercion substitute');
        if(d.plea==='forest-promise'||d.plea==='bunny-promise')NEED(d.commitment===(d.plea==='forest-promise'?'rid-forest-of-undead':`raise-${BUNNY}`),
          'speak the specific commitment, not a generic consent flag');
        if(d.plea==='bunny-promise')NEED(knows(id,S,'bunny-friend'),'need to know whom you are promising to raise');
        if(d.plea==='destroy-notes')NEED(burnedAt!==null&&visible(S,NOTES)&&within(S,NOTES,30),'show Thunderwing the actual ruined notes');
        break;
      case 'open-hands':NEED(spriteState==='willing'&&id===bond&&able(S)&&within(id,S,15)&&handsOpen(id)&&phase==='destroyed-body',
        'only the favored person, with two open hands and Thunderwing presently willing');break;
      case 'dodge':break;
      default:throw Error('unbound cavern activity');
    }
  }
  adapters.push(adapter('cavern:task',PROJECT,{
    precheck(o,d){const plan=point(o.actorId);check(o.actorId,d);return plan;},
    resolve:APPLY,
    apply(ctx){effect(ctx,()=>{
      const id=ctx.actorId,d=ctx.attempt;check(id,d);
      switch(d.task){
        case 'welcome':bond=id;learn(ctx,id,S,'bunny-friend','hearing');learn(ctx,id,S,'experiment-survivor','hearing');log('bond',{id});break;
        case 'comfort':comforted=true;log('coaxed',{id});break;
        case 'release':released.add(d.target);log('investigator-released',{id,target:d.target});break;
        case 'search-kitchen':discoveredBook=true;learn(ctx,id,BOOK,'concealed-recipe-book');log('recipe-found',{id});break;
        case 'show-book':showUsed=true;skipLich=true;log('memento-shown',{id});break;
        case 'see-bunny':learn(ctx,id,BUNNY,'visions-of-experiment');log('bunny-remains-touched',{id});break;
        case 'read-pages':learn(ctx,id,NOTES,'living-phylactery');log('notes-read',{id,actionId:ctx.actionId});break;
        case 'ask':
          if(d.plea==='demand'){
            spriteState='fleeing';conditions.get(S).add('Invisible');body(S).rev++;
            log('refused',{id,reason:'no acceptable grounds for voluntary sacrifice'});schedule('flight',clock()+ROUND);break;
          }
          agreement={at:clock(),by:id,grounds:d.plea,notes:NOTES};spriteState='willing';
          if(d.plea.endsWith('-promise'))debts.push({debtor:id,beneficiary:S,promise:d.commitment,acceptedAt:clock(),status:'owed'});
          log('consent',agreement);break;
        case 'open-hands':schedule('sacrifice',clock()+ROUND,{id});log('hands-offered',{id});break;
        case 'dodge':dodge.set(id,session().currentTurn(id).at+ROUND);break;
      }
    });}
  }));

  const canSacrifice=id=>phase==='destroyed-body'&&spriteState==='willing'&&id===bond&&able(id)&&able(S)&&
    within(id,S,15)&&handsOpen(id)&&!moving.has(id)&&clock()<defeat.due;
  const canMeasure=()=>defeat&&(!seal||clock()>=seal.at+DAY);
  const canConfirm=()=>seal&&spread?.result==='ceased'&&clock()>=defeat.due&&body(X).dead&&body(S).dead;
  function worldPlan(w){
    const effects=[];
    switch(w.kind){
      case 'cavern:flight':if(spriteState==='fleeing')effects.push(transfer(zone(S),FLIGHT[zone(S)],[S]));break;
      case 'cavern:guard-reading':if(guardsGone()&&guardAt===null)effects.push(reading('source-guard','threat','safely-suppressed'));break;
      case 'cavern:arrival':if(w.to==='out-of-contact'&&allSafe()&&extractedAt===null)
        effects.push(reading('investigators','evacuation','out-of-contact'));break;
      case 'cavern:sacrifice':if(canSacrifice(w.id))effects.push(reading('source','reservoir','severed'));break;
      case 'cavern:spread':if(canMeasure())effects.push(reading('region','spread',measuredSpread().result));break;
      case 'cavern:recurrence-check':if(canConfirm())effects.push(reading('source','recurrence','prevented'));break;
      case 'cavern:reformation':if(phase==='destroyed-body'&&!seal){
        effects.push(reading('source','recurrence','reformed'));
        if(zone(S)!==zone(X))effects.push(transfer(zone(X),zone(S),[X],'teleport'));
      }break;
      case 'cavern:relocate':if(phase==='reformed')effects.push(transfer(zone(X),'new-lair',[X]));break;
    }
    return {ok:true,apply:true,effects};
  }
  function worldApply(ctx,w){
    const id=w.id;
    switch(w.kind){
      case 'cavern:arrival':
        if(!here(id,w.to))return;
        if(w.to==='out-of-contact'&&allSafe()&&extractedAt===null){extractedAt=clock();log('team-extracted',{roster:TEAM,actionId:w.actionId});}
        if(w.to==='kitchen'&&w.from!=='kitchen'&&yellowMold&&able(id)&&!save(id,2,15)){
          hurt(ctx,id,roll(2,10),'poison','yellow-mold');conditions.get(id).add('Poisoned');poisoned.set(id,clock()+60);
        }
        if(w.to==='grove-door'&&w.from==='cove'){
          const n=roll(4,10);hurt(ctx,id,save(id,2,12)?Math.floor(n/2):n,'cold','brown-mold');
        }
        if(w.to==='grove'&&!enteredGrove){
          enteredGrove=true;body(BOY).hp=0;body(BOY).dead=true;body(BOY).rev++;markDead(BOY,'stolen-life-force');
          body(X).con={kind:'Antilife Shell'};shellUntil=clock()+3600;log('antilife-shell',{caster:X,until:shellUntil});
        }
        if(w.to==='cove'&&w.from!=='cove')status(ctx,id,true);
        if(['kitchen','grove','cove'].includes(w.to))activeTick();return;
      case 'cavern:round':
        tickAt=null;enemyRound(ctx);
        if(ids.some(id=>!body(id).dead&&(here(id,'cove')&&(!guardsGone()||!fogClear&&(fogImmunity.get(id)??-1)<=clock())||
          here(id,'grove')&&phase==='alive'||conditions.get(id).has('Poisoned')&&poisoned.has(id))))activeTick();return;
      case 'cavern:death-save':{
        const a=body(id);zero.delete(id);if(a.dead||a.hp>0)return;
        a.deathSave(dice);log('death-save',{id,hp:a.hp,dead:a.dead,stable:a.stable,failures:a.failures,successes:a.successes});
        if(a.dead)markDead(id,'failed-death-saves');
        else if(a.stable)schedule('stable-recovery',clock()+roll(1,4)*3600,{id});
        else if(a.hp===0)ensureZero(id);return;
      }
      case 'cavern:stable-recovery':{
        const a=body(id);if(!a.dead&&a.hp===0&&a.stable){a.hp=1;a.stable=false;a.failures=0;a.successes=0;log('stable-recovery',{id});}return;
      }
      case 'cavern:sprite-recovers':body(S).incapacitated=false;body(S).rev++;return;
      case 'cavern:guard-reading':if(guardsGone()&&guardAt===null){guardAt=clock();log('guard-cleared',{roster:GUARDS});}return;
      case 'cavern:flight':
        if(spriteState==='fleeing'){
          const to=FLIGHT[zone(S)];log('sprite-flight',{from:zone(S),to,invisible:true});
          poses.set(S,[0,10]);if(to==='forest-refuge')spriteState='in-refuge';else schedule('flight',clock()+ROUND);
        }return;
      case 'cavern:sacrifice':
        if(!canSacrifice(id)){log('sacrifice-not-completed',{id});return;}
        poses.set(S,position(id).point.map((v,i)=>v-places[zone(id)].center[i]));
        body(S).hp=0;body(S).dead=true;body(S).rev++;markDead(S,'voluntary-irrevocable-sacrifice');
        spriteState='sacrificed';phase='destroyed-permanently';sacrifice={at:clock(),inHandsOf:id};seal={at:clock(),cause:'body-and-phylactery-destroyed'};
        disease().sever(ctx);log('reservoir-severed',seal);schedule('spread',clock()+DAY);return;
      case 'cavern:spread':
        if(!canMeasure())return;
        spread=measuredSpread();log('next-day-spread',spread);
        if(spread.result==='ceased')schedule('recurrence-check',Math.max(clock(),defeat.due));return;
      case 'cavern:recurrence-check':
        if(canConfirm()){recurrence={at:clock(),result:'prevented'};log('recurrence-check',recurrence);}return;
      case 'cavern:reformation':
        if(phase==='destroyed-body'&&!seal){
          phase='reformed';body(X).dead=false;body(X).hp=body(X).p.hp;body(X).rev++;
          const p=poses.get(S);poses.set(X,[p[0]+5,p[1]]);
          recurrence={at:clock(),result:'reformed',by:S,location:zone(S),withinFeet:5};
          log('reformation',recurrence);schedule('relocate',clock()+60);
        }return;
      case 'cavern:relocate':if(phase==='reformed'){phase='reformed-away';poses.set(X,[0,0]);log('lich-relocated',{to:'new-lair'});}return;
      default:throw Error('unknown cavern event');
    }
  }
  return {connected,path,walkEffects,walkArrive,itemAccess,worldPlan,worldApply,networkActive,unbound:GAPS,
    view:id=>({spells:Object.keys(SPELLS),places:ROOMS,objects:[...(here(id,'kitchen')&&discoveredBook?[BOOK]:[]),
      ...(here(id,'grove')&&defeat?[burnedAt===null?NOTES:'ashes:'+NOTES]:[])],shell:here(id,'grove')&&shellActive()}),
    report:()=>({project:PROJECT,completeChapter:false,rankEligible:false,guardAt,extractedAt,
      investigators:TEAM.map(id=>({id,at:zone(id),hp:body(id).hp,dead:body(id).dead})),
      phase,defeat,sprite:{state:spriteState,at:zone(S),hp:body(S).hp,bond},agreement,sacrifice,seal,spread,recurrence,
      notes:{id:NOTES,available:!!defeat&&burnedAt===null,burnedAt},debts,
      regionalSource:!!seal&&spread?.result==='ceased'&&recurrence?.result==='prevented',unbound:GAPS})};
}
