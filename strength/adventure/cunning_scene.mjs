// A quiet, explicit mechanism episode. This is not a completed adventure or
// a source for market availability. The casting adapter proves payment only.
import {openParty} from './party_source.mjs';
import {Actor,Dice} from './native.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {AdventureSession} from './cunning-session.mjs';
import {registerOwnTurns} from './cunning-own-turns.mjs';
const levels=[1,2,10,11,16,17,19,20],ref='fixture:quiet-cunning-episode';
const need=(ok,m)=>{if(!ok)throw Error(m);};

export function recoveryEpisode({seed=920,history='unused',voice=true,heldItems=false,deadline=null}={}) {
  need(['unused','used','unknown'].includes(history),'unknown episode history');
  let session;
  const clock=()=>session?.now??0,ids=levels.map(n=>'warlock-'+n);
  const items=ids.flatMap(id=>[{id:'pouch:'+id,kind:'component-pouch',holder:id,sourceRef:ref+'#declared-pouch'},
    ...(heldItems?[0,1].map(n=>({id:`plain:${id}:${n}`,kind:'plain',holder:id,held:true,sourceRef:ref+'#declared-plain-objects'})):[])]);
  const inventory=createCastingInventory({clock,locate:()=> 'camp',withinReach:()=>true,accepts:()=>false,
    actors:ids.map(id=>({id,hands:2,canSpeak:voice,wearingArmor:false,sourceRef:ref})),items});
  const dice=new Dice(seed),party=openParty({clock,dice,members:levels.map(level=>({id:'warlock-'+level,
    pick:`Warlock:${level}:0:0:0:0`,inventory:inventory.forActor('warlock-'+level),lastLongRestFinished:null,
    ...(level>=2&&history!=='unknown'?{cunningHistory:{usedSinceLastLongRest:history==='used',sourceRef:ref+'#explicit-initial-use'}}:{})})),
    createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const people=new Map(party.actors.map(m=>[m.id,m]));
  need(party.actors.every(m=>m.actor instanceof Actor),'actual source Actors required');
  const turns=registerOwnTurns(party);
  const payment={id:'cunning:spell-payment',edition:party.edition,sourceRef:ref,testRefs:['tests/adventure_cunning.mjs'],
    propose:()=>[],precheck(o,d){
      const m=people.get(o.actorId);need(m&&!party.rests.state(m.id).active,'not an awake payment window');
      const claim={spell:d.spell,grantId:d.grantId,route:d.route,rank:d.rank};
      const q=m.io.enumerate({actorId:m.id,claim},m.io.snapshot()).find(q=>q.cost.rank===d.rank);
      need(q&&['main','bonus'].includes(q.cost.channel)&&q.cost.duration===6,'unbound payment timing');
      return {channel:q.cost.channel,duration:6,payment:{timing:'start',claim}};
    },begin:()=>({ok:true}),resolve:()=>({ok:true,information:[]})};
  const interruption={id:'cunning:interrupt-boundary',edition:party.edition,sourceRef:ref,testRefs:['tests/adventure_cunning.mjs'],
    propose:()=>[],precheck(){throw Error('authority-only episode event');},begin:()=>({ok:false}),resolve:()=>({ok:false}),
    world(ctx){need(people.has(ctx.attempt.actor),'unknown actual person');
      return {ok:true,interruptActors:[ctx.attempt.actor],reason:'declared external interruption of the actual rite'};}};
  const injury={id:'cunning:damage-boundary',edition:party.edition,sourceRef:ref,testRefs:['tests/adventure_cunning.mjs'],
    propose:()=>[],precheck(){throw Error('authority-only damage boundary');},begin:()=>({ok:false}),resolve:()=>({ok:false}),
    world(ctx){need(people.has(ctx.attempt.actor),'unknown actual person');return {ok:true,apply:true};},
    apply(ctx){const m=people.get(ctx.attempt.actor);need(m.actor.hp>1&&m.actor.temp===0,'bounded surviving one-point damage only');
      m.actor.hit(1,dice,true);}};
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'camp'})),
    sourceSnapshot:party.sourceSnapshot,turnAuthority:turns,deadline,
    knowledgeView:id=>party.information.projectDecision(id).facts,
    geometry:{sense:()=>({place:'quiet camp; no hidden target or enemy statistic'})},zones:[{id:'camp',sourceRef:ref}],
    adapters:[payment,interruption,injury,...party.actors.flatMap(m=>m.magicalCunning?.adapters??[])]});
  inventory.bindSession(session);
  function ownTurn(id){
    if(session.currentTurn(id))return session.currentTurn(id);
    const at=session.nextOwnTurnAt(id);
    session.scheduleOwnTurn({actorId:id,at,sourceRef:ref+'#six-second-own-window'});
    session.advanceTo(at);return session.currentTurn(id);
  }
  function payOne(id,{route='slot'}={}) {
    const m=people.get(id);need(m,'unknown source person');ownTurn(id);
    const possible=m.sourceInventory.flatMap(g=>{
      if(!g.grantId||!g.families?.includes(route))return [];
      const req={actorId:id,claim:{spell:g.resource,grantId:g.grantId,route}};
      return m.io.enumerate(req,m.io.snapshot()).filter(q=>['main','bonus'].includes(q.cost.channel)&&q.cost.duration===6)
        .map(q=>({spell:g.resource,grantId:g.grantId,route,rank:q.cost.rank}));
    });
    need(possible.length,'no actual prepared main-action transaction for this source route');
    const choice=possible[0],q=session.quotes(id,{adapterId:payment.id,...choice})[0];need(q,'no legal payment quote');
    const before=m.io.snapshot(),actionId=session.start(q);session.advanceTo(clock()+q.duration);
    return {actionId,choice,before,after:m.io.snapshot(),scope:'Actual source payment, not target effect'};
  }
  function startRite(id){
    const q=session.quotes(id,{adapterId:'magical-cunning:'+id})[0];need(q,'no current rite quote');
    return {quote:q,actionId:session.start(q),due:clock()+q.duration};
  }
  return Object.freeze({party,session,inventory,dice,people,ownTurn,payOne,startRite,
    scope:'Explicit initial use/supply and bounded recovery episode; not original-module acquisition or complete adventuring results'});
}
