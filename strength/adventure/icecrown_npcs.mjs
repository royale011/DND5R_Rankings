// Private, seven-participant F2 lane. No completion or scoring authority.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {observeDuring} from './native-battle.mjs';
import {ownFace,barbsFace,barbsTest,dexHalf,singleSpellHealing,damageAfterBarrier,endTurn,simpleEnemySave,usedLegendary} from './f2-original.mjs';
import {board,ids,D,L,real,dream,portal} from './icecrown_geometry.mjs';
import {healerChoice,interruptChoice,sees,capable,automaticFailure,rendConditions} from './icecrown_policy.mjs';
const binding=JSON.parse(readFileSync(new URL('./icecrown-binding.json',import.meta.url)));
const src=binding.objects,ref=binding.refs.f2.ref,activeReaction=new WeakSet();
export const f2Trigger=a=>activeReaction.has(a);
const need=(x,m)=>{if(!x)throw Error(m);return x;};
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
function life(log){
  const maximum=src.dragon.hp.average;let hp=111,bonds='bound',dead=false;
  return {p:Object.freeze({hp:maximum}),temp:0,get hp(){return hp;},set hp(value){
    need(Number.isSafeInteger(value)&&value>=0&&value<=maximum&&(!dead||value===0),'invalid living dragon HP write');
    const from=hp;hp=value;if(!hp)dead=true;
    if(hp!==from)log('hp',{from,to:hp});
    if(hp>from&&hp===maximum&&bonds==='bound'){bonds='unbound';log('unbound',{from,to:hp});}
  },get bonds(){return bonds;},get dead(){return dead;}};
}
const transfer=(id,from,to)=>({kind:'transfer',mode:'teleport',ids:[id],from,to,capacity:1,loads:[{id,units:1}]});
export function f2Registry({day,party,roster,ownTurns,f2,certifyParty,ioCall}){
  need(roster.length===4&&roster.every((m,i)=>m.id===ids[i]&&m.actor.p.level===19&&m.actor.p.cls===ids[i]),'fixed F2 picks only');
  const {plan='mass',rounds=2,counters=true,resist=true,hostiles='printed',lichLR=true}=f2;
  const validBudget=n=>Number.isSafeInteger(n)&&n>=1&&n<=8;
  need(['dream','mass','heal','word','cure'].includes(plan)&&['printed','boundary'].includes(hostiles)&&validBudget(rounds)&&[counters,resist,lichLR].every(v=>typeof v==='boolean'),'unknown F2 comparison');
  const space=board(),members=new Map(roster.map(m=>[m.id,m])),positions=id=>space.zone(id);
  const journal=[];let owner=null,round=0,order=null,started=false,closed=false,opened=false,startTime=0,frame=[];
  const log=(kind,data={})=>journal.push({at:party.clock(),owner,round,kind,...data});
  const dragon=Object.assign(life(log),{lr:4,legend:3,restoration:2,special:{},sccDay:day,sccNear:new Map()});
  const prints=binding.monsterComponents;
  const monsters=L.map(id=>({id,m:{...src.lich,ac:src.lich.ac[0],save:['str','dex','con','int','wis','cha'].map(k=>Number(src.lich.save[k]??Math.floor((src.lich[k]-10)/2)))},
    hp:src.lich.hp.average,lr:4,chain:1,legend:3,react:true,shield:false,
    // XMM supplies required material. Carried, not a focus, not a PC item source.
    inventory:{canSpeak:true,freeHand:true,carried:[prints['Chain Lightning'].m],held:[]}}));
  const unit=id=>id===D?dragon:members.get(id)?.actor??monsters.find(e=>e.id===id);
  const able=id=>capable(unit(id));
  const visible=(from,to,range)=>sees(unit(from),unit(to),space.distance(from,to),range,
    from===D?src.dragon.senses:unit(from).m?.senses);
  function npcMayCast(e,spell){const c=prints[spell],inv=e.inventory;
    need(c&&Object.keys(c).every(k=>['v','s','m'].includes(k)),'unbound monster spell print');
    if(!capable(e)||!inv)return false;
    if(c.v&&(inv.canSpeak!==true||e.silenced||e.special?.silenced))return false;
    const hand=inv.freeHand===true,material=typeof c.m==='string'&&inv.held?.includes(c.m);
    if(c.m&&!material&&!(hand&&inv.carried?.includes(c.m)))return false;
    return !c.s||hand||material===true;
  }
  const snap=id=>{const a=unit(id),isDragon=id===D;const state={hp:a.hp,maxHp:isDragon?a.p.hp:a.m.hp.average,dead:a.hp===0,temp:a.temp??0,lr:a.lr,legend:a.legend,position:space.copy(id),sourceRef:binding.refs[isDragon?'dragon':'lich'].ref,...(isDragon?{bonds:a.bonds,restoration:a.restoration,opened}:{chain:a.chain,reaction:a.react,shield:a.shield})};return {state,version:hash(state)};};
  const actors=[D,...L].map(id=>({id,role:'npc',zone:real,identity:id,io:{snapshot:()=>snap(id)}}));
  const pending=new Map(),turns=new Map(ids.map(id=>[id,0]));
  function cross(id,to,preferred){const from=positions(id),prior=space.through(id,to,preferred);unit(id).away=to===dream;frame.push({adapterId:'4a-f2',effects:[transfer(id,from,to)]});return prior;}
  function expire(id){const p=pending.get(id);if(!p||turns.get(id)!==p.dueTurn)return;
    cross(id,real,p.site);pending.delete(id);log('return',{id,dueTurn:p.dueTurn,combatLane:!closed});}
  const offset=id=>Math.floor(order.findIndex(e=>e.id===id)*6/7);
  const atTurn=(r,id)=>startTime+(r-1)*6+offset(id);
  const adapter={id:'4a-f2',sourceRef:ref,edition:party.edition,testRefs:['tests/adventure_icecrown.mjs','tests/adventure_icecrown_boundaries.mjs'],propose:()=>[],
    world(ctx){const {id,ownRound}=ctx.attempt,p=pending.get(id);
      if(!cleared||!p||p.dueTurn!==ownRound)return {ok:true};
      need(ctx.now===atTurn(ownRound,id)&&space.zone(id)===dream&&ctx.positions.find(p=>p.id===id)?.at===dream,'lost continuation');
      return {ok:true,apply:true,effects:[transfer(id,dream,real)]};},
    apply(ctx){const {id,ownRound}=ctx.attempt;owner=id;round=ownRound;frame=[];
      for(const a of day.party)a.slotTurn=false;
      pcTurn(id,ctx.now);need(frame.length===1&&frame[0].effects[0].to===real,'expected own-turn-end return');frame=[];owner=null;}};
  function ticket(id,spell,rank){const m=members.get(id);if(!m||!able(id)||m.actor.slotTurn)return null;
    for(const g of m.sourceInventory.filter(g=>g.resource===spell&&g.families.includes('slot'))){
      const req={actorId:id,claim:{grantId:g.grantId,spell,route:'slot',...(rank&&{rank})}};
      const t=ioCall(m.actor,io=>{const s=io.snapshot(),q=io.enumerate(req,s)[0];return q&&{...q,expectedVersion:s.version};});
      if(t)return {req,t};
    }return null;
  }
  function pay(id,q){const a=unit(id);need(ioCall(a,io=>io.commit(q.req,q.t)),'stale or unfunded F2 payment');
    log('source-payment',{id,spell:q.t.cost.spell,rank:q.t.cost.rank,channel:q.t.cost.channel,grant:q.t.cost.grantId,path:q.t.path,version:q.t.expectedVersion});}
  // Called only AFTER declaration with actual components. Policy sees a visible
  // cast, not its name. Reserve responses while their own interrupts resolve.
  function stopped(caster,stack=new Set(members.has(caster)?[caster]:[])){
    if(!counters)return false;
    const pcs=members.has(caster),responders=pcs?L:ids;
    for(const id of responders){const a=unit(id);
      if(stack.has(id)||!interruptChoice({enabled:true,seesHostileCast:visible(id,caster,60),able:able(id),reaction:a.react}))continue;
      const pc=members.has(id);let q=null;
      if(pc){activeReaction.add(a);try{q=ticket(id,'Counterspell');}finally{activeReaction.delete(a);}if(!q)continue;}
      else if(!npcMayCast(a,'Counterspell'))continue;
      stack.add(id);const interrupted=stopped(id,stack);stack.delete(id);
      if(q&&!interrupted){activeReaction.add(a);try{pay(id,q);}finally{activeReaction.delete(a);}}
      a.react=false;
      if(interrupted){log('counter-interrupted',{id,caster});continue;}
      const target=unit(caster),dc=pc?a.p.dc:20;
      let saved=pcs?barbsTest(target,day.r,dc,target.p.save[2]):simpleEnemySave(day,target,dc,2,-1,false,{urgent:true,otherRecipients:dragon.dead?[]:[{
        target:dragon,distance:space.distance(id,D),visible:visible(id,D,60),nextTest:true,
        within:i=>visible(ids[i],D,60)&&dragon.sccNear.has(i)&&(day.sccTime??0)-dragon.sccNear.get(i)<60}]});
      if(!saved&&!pcs&&lichLR&&target.lr){target.lr--;usedLegendary(day,target);saved=true;log('lich-LR',{id:caster});}
      log('counter',{id,caster,dc,saved,distance:space.distance(id,caster)});if(!saved)return true;
    }return false;
  }
  function castHeal(id,spell,rank,spendMain){const a=unit(id),touch=spell==='Cure Wounds';
    if(dragon.dead||!(touch?space.distance(id,D)<=5:visible(id,D,60)))return false;
    const q=ticket(id,spell,rank);if(!q)return false;
    const bonus=q.t.cost.channel==='bonus';need(q.t.cost.duration===6&&(bonus||q.t.cost.channel==='main'),'unbound cast timing');
    if(!bonus)spendMain(spell);else need(a.bonus,'spent bonus action');
    if(stopped(id)){if(bonus)a.bonus=false;log('cast-interrupted',{id,spell});return true;}
    pay(id,q);const r=q.t.cost.rank,n=['Healing Word','Cure Wounds'].includes(spell)?2*r:0,s=spell==='Healing Word'?4:8;
    const max=n>0&&positions(id)===dream,rolled=n?(max?n*s:day.rd[a.sccIndex].sum(n,s)):0;
    const flat=n?a.p.prime:spell==='Mass Heal'?700:70+10*(r-6);
    const healed=singleSpellHealing(a,dragon,['slot',r],flat+rolled);
    if(!n)for(const k of ['blinded','deafened','poisoned'])if(dragon[k])dragon[k]=false;
    if(healed)dragon.sccNear.set(a.sccIndex,day.sccTime??0);
    log('heal',{id,spell,rank:q.t.cost.rank,range:space.distance(id,D),plane:positions(id),n,faces:n?s:0,max,rolled,flat,healed});return true;
  }
  function pcTurn(id,now){const a=unit(id);turns.set(id,round);ownTurns.nativeStart(a,now);a.round();
    if(!a.hp&&!a.dead)a.deathSave(day.rd[a.sccIndex]);
    const view=entered=>({able:able(id),seesPatient:visible(id,D,60)&&!dragon.dead,prepared:[...a.prepared],portal:opened&&!dragon.dead&&dragon.bonds==='bound',zone:positions(id),entered});
    let main=true,choice=healerChoice(view(false),plan),left=a.p.speed;
    const spendMain=what=>{need(main,'main already spent');main=false;log('main',{id,what});};
    const walk=next=>{while(left>=5){const p=next(id);if(!p||!space.move(id,p.x,p.y,left))break;
      left-=5;log('move',{id,to:space.copy(id),left});}};
    if(choice==='approach-door'){
      walk(space.stepToDoor);
      if(space.atDoor(id)){spendMain('Magic:enter');const site=cross(id,dream,{x:0,y:-1,w:1});pending.set(id,{dueTurn:round+1,site});
        log('Magic:enter',{id,site,dueTurn:round+1});choice=healerChoice(view(true),plan);}
      else choice=null;
    }
    if(choice==='Cure Wounds')walk(space.stepToTouch);
    if(id==='Rogue'&&able(id)&&hostiles==='printed'&&visible(id,D,60))walk(space.stepToTouch);
    if(choice&&choice!=='approach-door')castHeal(id,choice,choice==='Cure Wounds'?6:undefined,spendMain);
    expire(id);endTurn(a);
  }
  function hurtDragon(raw,type){const a=dragon;if(a.dead)return;
    const amount=damageAfterBarrier(a,raw),tmp=Math.min(amount,a.temp);a.temp-=tmp;
    a.hp=Math.max(0,a.hp-amount+tmp);log('dragon-damage',{type,raw,amount,tempSpent:tmp,hp:a.hp});}
  function lichTurn(e){e.legend=3;e.react=true;
    if(hostiles==='boundary'){log('controlled-omission',{id:e.id});return;}
    if(dragon.dead){log('blocked',{id:e.id,reason:'no living dragon; PC-only pursuit not bound'});return;}
    if(e.chain&&visible(e.id,D,150)&&npcMayCast(e,'Chain Lightning')){
      const mains=[D,...ids.filter(id=>!unit(id).dead&&visible(e.id,id,150))];let selected=[D];
      for(const m of mains){const others=[D,...ids].filter(id=>id!==m&&unit(id).hp>0&&visible(e.id,id,150)&&space.distance(m,id)<=30);
        const row=[m,...others.slice(0,3)];if(row.includes(D)&&row.length>selected.length)selected=row;}
      e.chain--;log('chain',{id:e.id,targets:selected});if(stopped(e.id))return;
      const raw=day.r.sum(10,8);
      for(const id of selected){if(id===D){const face=automaticFailure(dragon,'dex')?null:ownFace(dragon,day.r);let ok=face!==null&&face+Number(src.dragon.save.dex)>=20;
          if(!ok&&resist&&dragon.lr){dragon.lr--;ok=true;log('dragon-LR',{face});}
          log('dragon-save',{face,dc:20,ok,raw});hurtDragon(ok?Math.floor(raw/2):raw,'lightning');}
        else {const a=unit(id),automatic=automaticFailure(a,'dex');let passed=false;
          const amount=automatic?raw:dexHalf(day,a,raw,(mod,edge)=>passed=barbsTest(a,day.r,20,mod,edge));
          a.hit(amount,day.r);log('pc-damage',{id,raw,automatic,passed,amount});}}
    }else if(visible(e.id,D,120)){for(let n=0;n<3&&!dragon.dead;n++){
      const face=day.r.die(20),hit=face===20||face!==1&&face+12>=src.dragon.ac[0];log('Eldritch Burst',{id:e.id,face,hit});
      if(hit)hurtDragon(day.r.sum(face===20?8:4,12)+5,'force');}}
  }
  function rend(action='Multiattack'){const e=monsters.find(e=>e.hp>0&&visible(D,e.id,15));if(!e)return;
    const reach=space.distance(D,e.id),{advantage,disadvantage,criticalOnHit}=rendConditions(dragon,e,reach,visible(e.id,D,15));
    // Keep both reasons for the pending Barbs gift: an extra advantage cannot undo cancellation.
    const face=advantage&&disadvantage?barbsFace(dragon,day.r,0,true):ownFace(dragon,day.r,Number(advantage)-Number(disadvantage));
    const hits=()=>face===20||face!==1&&face+15>=e.m.ac+(e.shield?5:0);
    if(hits()&&able(e.id)&&e.react&&counters&&!e.shield&&npcMayCast(e,'Shield')){e.react=false;e.shield=!stopped(e.id);log('Shield',{id:e.id,active:e.shield});}
    const damage=hits()?day.r.sum(face===20||criticalOnHit?10:5,6)+9:0;
    e.hp=Math.max(0,e.hp-damage);log('Rend',{id:e.id,face,damage,action,reach});}
  function legendaryWindow(){if(owner!==D&&dragon.bonds==='unbound'&&able(D)&&dragon.legend>0&&monsters.some(e=>e.hp>0&&visible(D,e.id,15))){
    dragon.legend--;rend('Pounce');}}
  function dragonTurn(){dragon.legend=3;
    if(round===1&&dragon.bonds==='bound'){need(space.portalReach<=20,'portal beyond dragon');opened=true;log('open',{portal});}
    if(dragon.bonds==='unbound')for(let j=0;j<3;j++)rend();}

  // Host budget only: keep the initiative cursor, clock and pending stays.
  // A real clear is different: only already-due entrant turns survive exit.
  let limit=rounds,step=0,due=0,paused=false,cleared=false,session=null;
  function open(spec,start,placements){need(Object.keys(spec).length===2&&spec.zone===real&&spec.npcOperationId==='4a-f2','not registered F2 entry');
    certifyParty(day,start);
    if(!started){need(start===party.clock()&&placements.every(p=>p.at===real)&&roster.every(m=>!m.actor.away),'not an assembled F2 entry');
      started=true;startTime=due=start;const shared=day.r.die(20)+17;
      order=[...ids.map((id,i)=>({id,total:barbsFace(unit(id),day.rd[i])+unit(id).p.stat[1]})),{id:D,total:day.r.die(20)+14},...L.map(id=>({id,total:shared}))].sort((a,b)=>b.total-a.total);
      log('initiative',{order});
    }else{need(paused&&closed&&!cleared&&round<limit&&start===due-1,'not at resumable F2 boundary');closed=paused=false;}
    return {timingRef:ref,get due(){return due;},close(){closed=true;},step(now,placements){
      certifyParty(day,now);need(!closed&&now===due&&Math.abs(day.hours*3600-now)<1e-7,'not synchronized F2 boundary');
      for(const id of [...ids,D,...L])need(placements.find(p=>p.id===id)?.at===positions(id)&&(!members.has(id)||!!unit(id).away===(positions(id)===dream)),'lost F2 placement: '+id);
      round=1+Math.floor(step/7);owner=order[step%7].id;frame=[];const payments=[],at=journal.length;
      for(const a of day.party)a.slotTurn=false;
      const hasTurn=members.has(owner)?!unit(owner).dead:unit(owner).hp>0;
      observeDuring(roster.map(m=>({...m,payRef:party.edition+'#Actor.pay'})),payments,()=>{
        if(L.includes(owner))unit(owner).shield=false;
        if(members.has(owner))pcTurn(owner,now);else if(able(owner)){if(owner===D)dragonTurn();else lichTurn(unit(owner));}
        if(hasTurn)legendaryWindow();
      });
      const boundary={kind:'turn',round,actorId:owner};step++;
      cleared=step%7===0&&monsters.every(e=>e.hp===0);
      paused=!cleared&&step===limit*7;
      due=atTurn(1+Math.floor(step/7),order[step%7].id);
      const done=cleared||paused;
      return {boundary,payments,npcEvents:frame,events:journal.slice(at),done,result:done?{status:'unfinished',rankEligible:false}:null,timingRef:ref};}};
  }
  function attach(s){need(!session,'duplicate F2 clock');session=s;const advance=s.advanceTo.bind(s);
    // Let the real Session run the next round (or a shorter requested prefix).
    // Never let a large advance skip a suspended turn. Stage only genuine stays
    // after a clear, outside Session's synchronous mutation transaction.
    Object.defineProperty(s,'advanceTo',{value(to){need(Number.isSafeInteger(to)&&to>=s.now,'invalid F2 time');
      if(!started||cleared)return advance(to);
      while(!paused){const end=startTime+(Math.floor(step/7)+1)*6-1;
        advance(Math.min(to,end));
        if(cleared){for(const {id} of order){const p=pending.get(id);if(p)s.schedule({at:atTurn(p.dueTurn,id),sourceRef:ref,adapterId:'4a-f2',id,ownRound:p.dueTurn});}
          return to>s.now?advance(to):s.now;}
        if(to<=s.now||!s.nativeActive)break;
      }return s.now;}});
  }
  function resume(extraRounds){need(paused&&!cleared&&validBudget(extraRounds)&&Number.isSafeInteger((limit+extraRounds)*7),'invalid F2 resume');
    limit+=extraRounds;need(session.startNative({zone:real,npcOperationId:'4a-f2'}),'F2 continuation rejected');}
  return {open,attach,resume,get paused(){return paused;},actors,adapter,visible,space,dragon,monsters,journal,pending,atTurn};
}
