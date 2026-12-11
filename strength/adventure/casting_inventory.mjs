// Shared physical/material authority. Give controllers only their inventory
// projection and Session declarations, never this service or a Tome issuer.
import {Actor} from './native.mjs';
import {check} from './live_actor.mjs';
const services=new WeakMap(),sessionCustody=new WeakMap(),actorCustody=new WeakMap(),freeze=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x);}return x;};
const copy=x=>freeze(structuredClone(x)),text=x=>typeof x==='string'&&x.length>0;

export function createCastingInventory({actors,items=[],clock,locate,withinReach,accepts,canSpeakAt=null}){
  check(typeof clock==='function'&&typeof locate==='function'&&typeof withinReach==='function'&&typeof accepts==='function','physical inventory needs world clock, location and reach authorities');
  check(canSpeakAt===null||typeof canSpeakAt==='function','verbal context needs a trusted pure callback');
  const people=new Map(),bodies=new Map(),stock=new Map(),creators=new Map(),views=new Map(),events=[];
  const wizardBooks=new Map(),bookOwners=new Set(),reservations=new Map(),evidenceTokens=new Map();
  const custodyOwner=Object.freeze({});let supplyAuthority=null;
  let revision=0,serial=0,quantitySerial=0,session=null;
  const now=()=>{const at=clock();check(!session||session.now===at,'competing inventory clock');return at;};
  const atActor=id=>session?session.position(id).at:locate(id);
  for(const raw of actors){
    check(text(raw.id)&&!people.has(raw.id)&&Number.isInteger(raw.hands)&&raw.hands>0&&typeof raw.canSpeak==='boolean'&&text(raw.sourceRef),'explicit physical actor required');
    people.set(raw.id,copy(raw));
  }
  const held=(id,except=null)=>[...stock.values()].filter(x=>x.alive&&x.holder===id&&x.held&&x.id!==except);
  const free=(id,except=null)=>people.get(id).hands-held(id,except).reduce((n,x)=>n+x.hands,0);
  const able=id=>{const a=bodies.get(id);return !!a&&a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated;};
  function exclusiveItem(id,host=session){
    check(host,'casting inventory must bind its actual Session before item operations or conjuration');
    let mirrored=false;
    try{host.position(id);mirrored=true;}catch(error){if(error.message!=='unknown entity: '+id)throw error;}
    check(!mirrored,'duplicate custody authority: casting inventory item is also a Session entity: '+id);
    const registered=sessionCustody.get(host)?.get(id);
    check(!registered||registered===custodyOwner,'duplicate custody authority: item registered by another casting inventory: '+id);
  }
  function insert(raw){
    check(text(raw.id)&&!raw.id.startsWith('book-of-shadows:')&&!raw.id.startsWith('rmi:')&&!Object.hasOwn(raw,'rmi')&&!stock.has(raw.id)&&
      ['plain','material','component-pouch','spellbook','spell-scroll','gold'].includes(raw.kind)&&text(raw.sourceRef),'invalid initial physical item');
    const item={quantity:1,valueCp:0,hands:1,held:false,holder:null,zone:null,...structuredClone(raw),alive:true};
    check(Number.isInteger(item.quantity)&&item.quantity>0&&Number.isInteger(item.valueCp)&&item.valueCp>=0&&Number.isInteger(item.hands)&&item.hands>0&&
      (item.holder===null?text(item.zone):people.has(item.holder)&&item.zone===null)&&(!item.held||item.holder!==null)&&
      (item.kind!=='material'||text(item.componentText)),'invalid item custody or component bundle');
    check(item.kind!=='spellbook'||people.has(item.owner)&&item.quantity===1,'spellbook needs its actual author');
    check(item.kind!=='spell-scroll'||text(item.spellUid)&&Number.isInteger(item.scrollLevel)&&item.scrollLevel>=1&&item.scrollLevel<=9&&
      item.uid===`Spell Scroll (Level ${item.scrollLevel})|XDMG`&&item.quantity===1,'one exact ordinary scroll per instance');
    check(item.kind!=='gold'||item.valueCp===100&&Number.isSafeInteger(item.quantity),'this physical coin lane is safe integer GP only');
    stock.set(item.id,item);
  }
  items.forEach(insert);for(const id of people.keys())check(free(id)>=0,'initial held items exceed actual hands');
  const place=x=>x.holder===null?x.zone:atActor(x.holder);
  function notify(kind,detail){
    revision++;events.push(copy({at:now(),kind,...detail}));
    if(detail.itemId&&stock.has(detail.itemId))stock.get(detail.itemId).stateRevision=revision;
    if(['give','drop','take'].includes(kind))for(const r of reservations.values())
      if([r.bookId,r.scrollId,r.goldId].includes(detail.itemId))r.disturbed=true;
    if(['give','drop','take'].includes(kind)){
      const x=stock.get(detail.itemId);
      if(x?.rmi){
        x.rmi.custodyRevision++;
        if(x.holder!==null&&x.holder!==x.rmi.creatorId)x.rmi.foreignCustody=true;
        const k=x.rmi.knowledge?.[x.rmi.creatorId];
        if(k&&!x.rmi.foreignCustody)k.custodyRevision=x.rmi.custodyRevision;
      }
    }
    for(const c of creators.values())c.changed();
  }
  function current(id){const c=creators.get(id);return c?.bookId?stock.get(c.bookId):null;}
  function retire(c,reason){
    const old=current(c.id);if(!old?.alive)return null;
    old.alive=false;old.holder=null;old.zone=null;old.held=false;old.endedAt=now();old.endReason=reason;c.bookId=null;return old.id;
  }
  // Environmental speech permission comes from the scene's actual same-clock
  // effects/geometry. It cannot grant voice or substitute Incapacitated for
  // Silence. No callback means the old explicit initial voice condition.
  function canSpeak(id){
    if(!people.get(id).canSpeak||!able(id))return false;
    if(canSpeakAt===null)return true;
    now();const permitted=canSpeakAt(id);
    check(typeof permitted==='boolean','execution gap: current verbal environment is unbound');
    return permitted;
  }
  function projection(id){
    now();
    return {revision,canSpeak:canSpeak(id),freeHand:free(id)>0,wearingArmor:people.get(id).wearingArmor===true,
      usingShield:held(id).some(x=>x.shield===true),
      held:held(id).map(x=>({id:x.id,kind:x.kind,quantity:x.quantity,valueCp:x.valueCp})),
      onPerson:[...stock.values()].filter(x=>x.alive&&x.holder===id).map(x=>({id:x.id,kind:x.kind,held:x.held,quantity:x.quantity,valueCp:x.valueCp}))};
  }
  function components(id,spell,c,grant){
    if(!able(id)||c.verbal&&!canSpeak(id))return null;
    const available=[...stock.values()].filter(x=>x.alive&&x.holder===id),hasFree=free(id)>0;
    const focus=current(id),ownBook=wizardBooks.get(id),book=ownBook&&stock.get(ownBook.bookId);
    const holdsWizardBook=!!book?.alive&&book.owner===id&&book.holder===id&&book.held&&ownBook.allowsFocus?.(spell,grant)===true;
    const holdsArtificerFocus=c.materials.some(m=>m.text==='Artificer spellcasting tool in hand')&&!!artificerFocus(id);
    const holdsFocus=!!focus?.alive&&focus.holder===id&&focus.held||holdsWizardBook||holdsArtificerFocus;
    const pouch=available.some(x=>x.kind==='component-pouch');
    const used=new Map(),consume=new Map();let materialHand=false;
    for(const m of c.materials){
      if(m.text==='Artificer spellcasting tool in hand'&&!m.consumed&&!m.minCp){
        if(!artificerFocus(id))return null;materialHand=true;continue;
      }
      if(m.focusOrPouchAllowed&&!m.consumed&&!m.minCp&&(holdsFocus||pouch&&hasFree)){
        materialHand=true;continue;
      }
      const quantity=m.quantity??1;
      if(!Number.isInteger(quantity)||quantity<1)return null;
      const item=available.find(x=>x.kind==='material'&&x.componentText===m.text&&x.valueCp>=(m.minCp??0)&&
        x.quantity-(used.get(x.id)??0)>=quantity&&(x.held||hasFree));
      if(!item)return null;
      materialHand=true;used.set(item.id,(used.get(item.id)??0)+quantity);
      if(m.consumed)consume.set(item.id,(consume.get(item.id)??0)+quantity);
    }
    if(c.somatic&&!hasFree&&!(c.materials.length&&materialHand))return null;
    return consume;
  }
  function artificerFocus(id){
    if(bodies.get(id)?.p.cls!=='Artificer')return null;
    const item=held(id).find(x=>["Tinker's Tools|XPHB","Thieves' Tools|XPHB"].includes(x.uid));
    if(item)return {id:item.id,uid:item.uid,held:true};
    const wand=held(id).find(x=>x.rmi?.creatorId===id&&x.rmi.focus===true);
    return wand?{id:wand.id,uid:wand.uid,held:true,rmi:{creatorId:id,featureRef:wand.rmi.featureRef}}:null;
  }
  const service={
    bindActor(id,actor){
      check(actor instanceof Actor&&actor.p.adventureActorId===id&&!bodies.has(id),'inventory actor must be the same unique native Actor');
      // A second service with different item IDs would otherwise create a
      // second hand/voice/custody state for this very same creature. Identity
      // is the actual Actor object, never a character name or episode ID.
      check(!actorCustody.has(actor),'actual Actor already has a physical inventory; migration is unbound');
      actorCustody.set(actor,{inventory:views.get(id),io:null});bodies.set(id,actor);
    },
    supplyTransactions(id,actor,host,{authority,uids,sourceRefs,authorize}){
      // The source provider owns content meaning and one opaque proof per
      // actual effect. This inventory alone owns content quantity and custody.
      const identity=()=>{
        const b=actorCustody.get(actor);
        check(actor instanceof Actor&&bodies.get(id)===actor&&actor.p.adventureActorId===id&&
          session===host&&b?.inventory===views.get(id)&&host.ownsActorIO(id,b.io),
          'supply transaction needs the original Actor/IO and bound Session');
      };
      identity();check(authority&&Object.isFrozen(authority)&&Array.isArray(uids)&&uids.length&&uids.every(text)&&
        new Set(uids).size===uids.length&&Array.isArray(sourceRefs)&&sourceRefs.length&&sourceRefs.every(text)&&typeof authorize==='function',
        'source-qualified supply definitions and private authority required');
      check(supplyAuthority===null||supplyAuthority===authority,'this physical inventory already has a different supply-content authority');
      supplyAuthority=authority;
      const allowed=new Set(uids),refs=sourceRefs.slice(),tickets=new WeakMap();
      const contents=c=>c&&allowed.has(c.uid)&&Number.isSafeInteger(c.amount)&&c.amount>=0&&text(c.unit)&&
        Number.isFinite(c.unitWeightLb)&&c.unitWeightLb>=0&&refs.includes(c.sourceRef);
      function valid(change){
        if(!change||!Array.isArray(change.updates)||!Array.isArray(change.create)||
          !text(change.actionId)||!text(change.reason))return false;
        const ids=new Set();
        for(const c of change.updates){
          if(!c||!text(c.id)||ids.has(c.id)||!contents(c.contents))return false;
          ids.add(c.id);const x=stock.get(c.id);
          if(!x?.alive||x.kind!=='plain'||!contents(x.contents))return false;
          exclusiveItem(x.id);
        }
        for(const x of change.create){
          if(!x||!text(x.id)||!x.id.startsWith('supply:')||ids.has(x.id)||stock.has(x.id)||x.kind!=='plain'||
            x.quantity!==1||!contents(x.contents)||!refs.includes(x.sourceRef)||
            !Number.isFinite(x.emptyWeightLb)||x.emptyWeightLb<0||!Number.isSafeInteger(x.hands)||x.hands<1||typeof x.held!=='boolean'||x.held&&x.holder!==id||
            !(x.holder===id&&x.zone===null||x.holder===null&&text(x.zone)))return false;
          exclusiveItem(x.id);ids.add(x.id);
        }
        return change.create.filter(x=>x.held).reduce((n,x)=>n+x.hands,0)<=free(id);
      }
      function approved(proof,change){
        const before=revision,at=now(),v=actorCustody.get(actor).io.snapshot().version;
        const result=authorize(proof,copy(change),Object.freeze({actor,session:host,actorId:id,at,revision}));
        check(revision===before&&now()===at&&actorCustody.get(actor).io.snapshot().version===v,
          'supply authorization must not mutate the actual state');
        return result===true;
      }
      return Object.freeze({
        prepare(proof,change){
          identity();const c=copy(change);
          if(!valid(c)||!approved(proof,c))return null;
          const t=Object.freeze({});tickets.set(t,{proof,change:c,at:now(),revision,
            version:actorCustody.get(actor).io.snapshot().version,used:false});return t;
        },
        commit(ticket){
          identity();const q=tickets.get(ticket);
          if(!q||q.used||q.at!==now()||q.revision!==revision||
            q.version!==actorCustody.get(actor).io.snapshot().version||!valid(q.change)||!approved(q.proof,q.change))return false;
          q.used=true;const changes=[];
          for(const c of q.change.updates){const x=stock.get(c.id),before=copy(x.contents);x.contents=structuredClone(c.contents);
            changes.push({itemId:x.id,before,after:copy(x.contents)});}
          for(const raw of q.change.create){const x={...structuredClone(raw),valueCp:0,alive:true};
            stock.set(x.id,x);sessionCustody.get(session).set(x.id,custodyOwner);}
          // Empty bottles/containers remain physical objects. Their contents
          // have reached zero; the container was not silently destroyed.
          notify('supply-transaction',{actorId:id,actionId:q.change.actionId,reason:q.change.reason,
            changes,created:q.change.create.map(x=>({itemId:x.id,contents:copy(x.contents)})),sourceRefs:refs});
          for(const id of [...q.change.updates.map(x=>x.id),...q.change.create.map(x=>x.id)])stock.get(id).stateRevision=revision;
          return true;
        }
      });
    },
    quantityPayments(id,actor,host,definition){
      const identity=()=>{
        const bound=actorCustody.get(actor);
        check(actor instanceof Actor&&bodies.get(id)===actor&&actor.p.adventureActorId===id&&
          session===host&&bound?.inventory===views.get(id)&&host.ownsActorIO(id,bound.io)&&
          host.position(id).kind==='actor','quantity payment needs the original Actor/IO and the same bound Session');
        return bound.io;
      };
      identity();
      check(definition&&text(definition.unit)&&Array.isArray(definition.uids)&&definition.uids.length>0&&definition.uids.every(text)&&
        Array.isArray(definition.sourceRefs)&&definition.sourceRefs.length>0&&definition.sourceRefs.every(text),
        'ordinary quantity needs an explicit source/unit definition');
      const def=copy(definition),tickets=new WeakMap();
      const reject=(reason,extra={})=>copy({status:'rejected',reason,...extra});
      const recognized=x=>x?.kind==='plain'&&def.uids.includes(x.uid);
      function available(itemId,quantity){
        if(!Number.isSafeInteger(quantity)||quantity<=0)return {status:'invalid',reason:'positive-safe-integer-quantity-required'};
        const x=stock.get(itemId);
        if(!x)return {status:'unavailable',reason:'no-current-stock',available:0};
        exclusiveItem(itemId);
        if(!recognized(x)||x.quantityUnit!==def.unit)return {status:'gap',reason:'ordinary-item-unit-or-source-unbound'};
        if(!Number.isSafeInteger(x.quantity)||x.quantity<0)return {status:'gap',reason:'current-quantity-unbound'};
        if(x.quantity===0)return {status:'unavailable',reason:'insufficient-quantity',available:0};
        if(!x.alive||x.holder!==id)return {status:'unavailable',reason:'not-in-current-personal-custody',available:0};
        if(x.quantity<quantity)return {status:'unavailable',reason:'insufficient-quantity',available:x.quantity};
        return {status:'available',available:x.quantity};
      }
      return Object.freeze({
        view(){
          identity();const at=now(),own=[...stock.values()].filter(x=>x.alive&&x.holder===id&&recognized(x));
          const stacks=own.map(x=>({itemId:x.id,quantity:x.quantity,quantityUnit:x.quantityUnit??null,held:x.held}));
          if(own.some(x=>x.quantityUnit!==def.unit||!Number.isSafeInteger(x.quantity)||x.quantity<0))
            return copy({status:'gap',actorId:id,at,unit:def.unit,reason:'current-ordinary-unit-quantity-unbound',stacks});
          const quantity=own.reduce((n,x)=>n+x.quantity,0);
          if(!Number.isSafeInteger(quantity))return copy({status:'gap',actorId:id,at,unit:def.unit,reason:'aggregate-quantity-unbound',stacks});
          return copy({status:'known',actorId:id,at,unit:def.unit,quantity,stacks,
            scope:'Ready personal stock only; no weapon, action, target or item-effect permission.'});
        },
        quote({itemId,quantity}={}){
          const io=identity(),at=now(),a=available(itemId,quantity);
          if(a.status!=='available')return copy(a);
          const version=io.snapshot().version;
          const ticket=Object.freeze({actorId:id,itemId,quantity,unit:def.unit,at});
          tickets.set(ticket,{itemId,quantity,at,revision,version,used:false});
          return Object.freeze({status:'quoted',ticket});
        },
        commit(ticket){
          const io=identity(),q=ticket&&typeof ticket==='object'?tickets.get(ticket):null;
          if(!q)return reject('unknown-quantity-ticket');
          if(q.used)return reject('quantity-ticket-already-used');
          if(now()!==q.at)return reject('stale-quantity-clock');
          if(revision!==q.revision)return reject('stale-inventory-version');
          if(io.snapshot().version!==q.version)return reject('stale-actor-io-version');
          const a=available(q.itemId,q.quantity);
          if(a.status!=='available')return reject(a.reason,{availability:a.status});
          // Every refusal is above this point. This is a resource transaction,
          // not an action or attack. The private scene validates its own action
          // first, then synchronously commits it only after this payment succeeds.
          const x=stock.get(q.itemId),before=x.quantity,zone=atActor(id);
          const receipt={id:`quantity:${++quantitySerial}`,actorId:id,itemId:x.id,uid:x.uid,unit:def.unit,
            quantity:q.quantity,before,after:before-q.quantity,at:q.at,originZone:zone,
            revisionBefore:revision,revisionAfter:revision+1,sourceRefs:def.sourceRefs,
            scope:'Expended from ready personal stock only; no attack/effect or permanent destruction is certified.'};
          x.quantity-=q.quantity;
          if(x.quantity===0){x.alive=false;x.holder=null;x.zone=null;x.held=false;x.readyStockExhausted=true;}
          q.used=true;
          notify('quantity-expended',{...receipt,itemId:x.id,sourceRef:def.sourceRefs[0]});
          return copy({status:'paid',receipt});
        },
        receipts(){identity();now();return copy(events.filter(e=>e.kind==='quantity-expended'&&e.actorId===id&&e.unit===def.unit));}
      });
    },
    custodyEvents(id,actor,host,assess){
      const identity=()=>{
        const bound=actorCustody.get(actor);
        check(actor instanceof Actor&&bodies.get(id)===actor&&actor.p.adventureActorId===id&&
          session===host&&bound?.inventory===views.get(id)&&host.ownsActorIO(id,bound.io)&&
          host.position(id).kind==='actor','custody event needs the original Actor/IO and the same bound Session');
      };
      identity();check(typeof assess==='function','private source custody assessment required');
      return Object.freeze({apply(...args){
        check(args.length===0,'custody event takes no player declaration or certified booleans');identity();
        const lifeState=()=>[actor.hp,actor.dead,actor.exhaust,actor.p.hp,actor.incapacitated,actor.special?.incapacitated];
        const at=now(),zone=atActor(id),before=revision,objects=held(id),life=lifeState();
        objects.forEach(x=>exclusiveItem(x.id));
        const context=Object.freeze({actor,session:host,actorId:id,at,zone,hands:people.get(id).hands,
          held:copy(objects.map(x=>({id:x.id,kind:x.kind,uid:x.uid??null,shield:x.shield===true,hands:x.hands,sourceRef:x.sourceRef})))});
        const decision=assess(context);
        identity();check(now()===at&&atActor(id)===zone&&revision===before&&lifeState().every((v,i)=>Object.is(v,life[i])),
          'custody providers must read the current state without changing it');
        check(decision&&['drop','unchanged','gap'].includes(decision.status),'invalid source custody decision');
        if(decision.status!=='drop')return copy({...decision,actorId:id,at,zone,ids:[]});
        const {ids,retainedIds,cause,sourceRefs}=decision;
        check(Array.isArray(ids)&&Array.isArray(retainedIds)&&text(cause)&&Array.isArray(sourceRefs)&&sourceRefs.length>0&&sourceRefs.every(text)&&
          ids.length+retainedIds.length===objects.length&&new Set([...ids,...retainedIds]).size===objects.length&&
          objects.every(x=>ids.includes(x.id)||retainedIds.includes(x.id))&&
          retainedIds.every(id=>objects.some(x=>x.id===id&&x.shield===true)),
          'every actual held item must be classified before automatic drops');
        check(held(id).length===objects.length&&objects.every(x=>stock.get(x.id)===x&&x.alive&&x.holder===id&&x.held),
          'held collection changed before custody event');
        // Mutate the complete classified set before notifying source grants.
        // An unknown shield or body was rejected above with no partial drop.
        for(const itemId of ids){const x=stock.get(itemId);x.holder=null;x.zone=zone;x.held=false;}
        for(const itemId of ids)notify('drop',{actorId:id,itemId,holder:null,held:false,zone,
          automatic:true,cause,sourceRef:sourceRefs[0],sourceRefs});
        return copy({status:'dropped',actorId:id,at,zone,ids,retainedIds,cause,sourceRefs,
          revisionBefore:before,revisionAfter:revision,
          scope:'Actual zone only; the scene still owns exact coordinates, falling/catching and hazards. No armor removal or AC change.'});
      }});
    },
    rmiBridge(id,actor){
      check(bodies.get(id)===actor,'RMI inventory requires the original bound Actor');
      return Object.freeze({key:custodyOwner,id,actor,
        now,hasSession:()=>session!==null,
        position:()=>atActor(id),
        toolsHeld:()=>held(id).some(x=>x.uid==="Tinker's Tools|XPHB"),
        toolWitness:()=>{const x=held(id).find(x=>x.uid==="Tinker's Tools|XPHB");return x?{id:x.id,revision:x.stateRevision??0}:null;},
        items:()=>[...stock.values()].filter(x=>x.rmi),
        item:itemId=>stock.get(itemId),
        held:itemId=>{const x=stock.get(itemId);return !!x?.alive&&x.holder===id&&x.held&&!!x.rmi;},
        touching(itemId){const x=stock.get(itemId);return !!x?.alive&&!!x.rmi&&
          (x.holder===id||withinReach({actorId:id,itemId,at:place(x)})===true);},
        create(item){
          check(session&&item.id.startsWith('rmi:')&&!stock.has(item.id)&&item.rmi?.creatorId===id,
            'RMI item needs a fresh source-created identity');exclusiveItem(item.id);
          const x={...structuredClone(item),kind:'rmi-item',quantity:1,valueCp:null,hands:1,held:false,
            holder:null,zone:atActor(id),alive:true};
          stock.set(x.id,x);sessionCustody.get(session).set(x.id,custodyOwner);
          notify('rmi-created',{actorId:id,itemId:x.id,uid:x.uid,sourceRef:x.sourceRef});return x;
        },
        retire(itemId,reason){
          const x=stock.get(itemId);check(x?.alive&&x.rmi,'only a live RMI instance can retire');
          const zone=place(x);x.alive=false;x.held=false;x.holder=null;x.zone=zone;
          notify('rmi-retired',{actorId:id,itemId,reason,sourceRef:x.sourceRef});
        },
        changed(kind,detail){notify(kind,{actorId:id,...detail});}
      });
    },
    bindWizard(id,actor,bookId,contains,allowsFocus){
      const b=stock.get(bookId);
      check(bodies.get(id)===actor&&actor.p.cls==='Wizard'&&!wizardBooks.has(id)&&!bookOwners.has(bookId)&&
        b?.alive&&b.kind==='spellbook'&&b.owner===id&&typeof contains==='function','one real personal Wizard book required');
      check(allowsFocus===undefined||typeof allowsFocus==='function','source-owned Wizard focus permission required');
      wizardBooks.set(id,{bookId,contains,allowsFocus});bookOwners.add(bookId);
      const owned=x=>x?.alive&&x.holder===id;
      const available=x=>x?.kind==='gold'?x.quantity-[...reservations.values()].filter(r=>r.goldId===x.id).reduce((n,r)=>n+r.gold,0):0;
      const inspect=()=>({bookId,zone:atActor(id),onPerson:owned(b),readable:owned(b)&&(b.held||free(id)>0),
        scrolls:[...stock.values()].filter(x=>owned(x)&&x.kind==='spell-scroll').map(x=>copy(x)),
        gold:[...stock.values()].filter(x=>owned(x)&&x.kind==='gold').map(x=>({id:x.id,available:available(x),quantity:x.quantity}))});
      function legal(scrollId,goldId,gold){
        exclusiveItem(bookId);
        const s=stock.get(scrollId),g=stock.get(goldId);
        return able(id)&&owned(b)&&owned(s)&&s.kind==='spell-scroll'&&owned(g)&&g.kind==='gold'&&
          free(id)>0&&available(g)>=gold&&! [...reservations.values()].some(r=>r.scrollId===scrollId||r.bookId===bookId);
      }
      const handles=new WeakMap();
      return Object.freeze({inspect:()=>copy(inspect()),
        canStart:(s,g,n)=>Number.isSafeInteger(n)&&n>0&&legal(s,g,n),
        reserve(scrollId,goldId,gold,actionId){
          check(legal(scrollId,goldId,gold),'physical scroll/book/gold no longer available');
          const token=Object.freeze({}),r={actorId:id,bookId,scrollId,goldId,gold,actionId,started:now(),zone:atActor(id),
            auditStart:session.audit().length,disturbed:false};
          reservations.set(token,r);handles.set(token,r);
          notify('copy-reserved',{...r,auditStart:undefined});return token;
        },
        continuous(token){
          const r=handles.get(token),s=r&&stock.get(r.scrollId),g=r&&stock.get(r.goldId);
          return !!r&&reservations.has(token)&&!r.disturbed&&able(id)&&free(id)>0&&owned(b)&&owned(s)&&owned(g)&&g.quantity>=r.gold&&
            atActor(id)===r.zone&&!session.audit().slice(r.auditStart).some(e=>
              e.after?.[id]?.state.incapacitated||e.after?.[id]?.state.dead||e.after?.[id]?.state.hp<=0||
              e.effects?.some(x=>x.kind==='transfer'&&x.ids.includes(id)));
        },
        complete(token,commitContent){
          check(this.continuous(token),'copy materials/custody changed during dedicated work');
          const r=handles.get(token),s=stock.get(r.scrollId),g=stock.get(r.goldId);
          // All physical checks precede the synchronous content transaction.
          // commitContent accepts only the already-decided opaque source proof.
          commitContent();
          g.quantity-=r.gold;if(!g.quantity){g.alive=false;g.holder=null;g.held=false;}
          s.alive=false;s.holder=null;s.zone=null;s.held=false;
          reservations.delete(token);handles.delete(token);
          notify('scroll-copy-paid',{actorId:id,bookId,scrollId:s.id,goldId:g.id,gold:r.gold,actionId:r.actionId});
        },
        unresolved(token,reason){
          const r=handles.get(token);check(r&&reservations.has(token),'no unfinished copy reservation');
          r.disturbed=true;r.reason=reason;
          notify('scroll-copy-unresolved',{actorId:id,bookId,scrollId:r.scrollId,goldId:r.goldId,goldReserved:r.gold,
            actionId:r.actionId,reason});
        }
      });
    },
    bind(id,actor,featureRef,changed){
      check(bodies.get(id)===actor&&actor.p.cls==='Warlock'&&!creators.has(id)&&
        featureRef?.name==='Pact of the Tome'&&typeof changed==='function','unbound or duplicate Tome creator');
      const descriptor=Object.getOwnPropertyDescriptor(actor,'dead');
      check(descriptor?.configurable===true&&typeof descriptor.value==='boolean','unreviewed creator life state');
      const c={id,actor,featureRef,changed,bookId:null,dead:actor.dead};creators.set(id,c);
      Object.defineProperty(actor,'dead',{enumerable:true,configurable:false,get:()=>c.dead,set(value){
        check(typeof value==='boolean','invalid creator life state');const previous=c.dead;c.dead=value;
        if(value&&!previous){const bookId=retire(c,'creator-death');notify('creator-death',{creator:id,bookId,sourceRef:featureRef.sourceId});}
      }});
      return freeze({
        state(){const b=current(id);return b?copy({id:b.id,creator:id,generation:b.generation,choices:b.choices,
          onPerson:b.alive&&b.holder===id,held:b.alive&&b.holder===id&&b.held,sourceRef:featureRef.sourceId,restEventId:b.restEventId}):null;},
        canConjure(){exclusiveItem(`book-of-shadows:${id}:${serial+1}`);const old=current(id);return !c.dead&&actor.hp>0&&free(id,old?.id)>0;},
        conjure(choices,event){
          check(!c.dead&&actor.hp>0&&free(id,current(id)?.id)>0,'no living creator hand for the new book');
          exclusiveItem(`book-of-shadows:${id}:${serial+1}`);
          const oldId=retire(c,'replaced'),idNew=`book-of-shadows:${id}:${++serial}`;
          const b={id:idNew,kind:'book-of-shadows',creator:id,generation:serial,choices:structuredClone(choices),restEventId:event.id,
            holder:id,zone:null,held:true,hands:1,quantity:1,valueCp:0,alive:true,sourceRef:featureRef.sourceId};
          stock.set(idNew,b);c.bookId=idNew;
          sessionCustody.get(session).set(idNew,custodyOwner);
          notify('conjured-book',{creator:id,bookId:idNew,oldId,restEventId:event.id,sourceRef:featureRef.sourceId});return copy(b);
        }
      });
    }
  };
  function forActor(id){
    check(people.has(id),'unknown inventory actor');if(views.has(id))return views.get(id);
    const view=Object.freeze({read:()=>copy(projection(id)),allows:(spell,c,g)=>components(id,spell,c,g)!==null,
      artificerFocus:()=>copy(artificerFocus(id)),
      armorHistory(actorId=id){
        check(actorId===id,'armor history belongs to this actual inventory actor');
        return copy({actorId:id,donCount:0,since:'this inventory authority was constructed',initialSourceRef:people.get(id).sourceRef,
          scope:'Ordinary armor is fixed by the initial actor input; this service has no ordinary armor don/doff operation. Any future such operation must update this actual counter.'});
      },
      readableBook(owner,g){
        const w=wizardBooks.get(id),b=w&&stock.get(w.bookId);
        return owner===id&&!!w&&!!b?.alive&&b.owner===id&&b.holder===id&&(b.held||free(id)>0)&&w.contains(g.resource);
      },
      spend(req,pay){
        if(req.actorId!==id||req.expectedRevision!==revision)return false;
        const costs=components(id,req.spell,req.components,req.grant);if(costs===null||!pay())return false;
        for(const [itemId,n] of costs){const x=stock.get(itemId);x.quantity-=n;if(!x.quantity){x.alive=false;x.holder=null;x.zone=null;x.held=false;}}
        if(costs.size)notify('consumed-materials',{actorId:id,spell:req.spell,items:[...costs].map(([itemId,quantity])=>({itemId,quantity}))});
        return true;
      }});
    views.set(id,view);services.set(view,{service,id});return view;
  }
  function adapters({edition,sourceRef,testRefs,timing}){
    check(text(edition)&&text(sourceRef)&&Array.isArray(testRefs)&&testRefs.length&&typeof timing==='function','source-qualified inventory action timing required');
    const kinds=['hold','stow','give','drop','take'];
    const legal=(id,kind,d)=>{
      const x=stock.get(d.itemId);if(!x?.alive||!able(id))return false;
      exclusiveItem(x.id);
      if(kind==='take')return x.holder===null&&withinReach({actorId:id,itemId:x.id,at:place(x)})===true&&free(id)>=x.hands;
      if(x.holder!==id)return false;
      if(kind==='hold')return !x.held&&free(id)>=x.hands;
      if(kind==='stow')return x.held;
      if(kind==='drop')return x.held||free(id)>=x.hands;
      return (x.held||free(id)>=x.hands)&&people.has(d.to)&&d.to!==id&&able(d.to)&&free(d.to)>=x.hands&&
        withinReach({actorId:id,recipientId:d.to,at:atActor(d.to)})===true&&accepts(d.to,x.id)===true;
    };
    return kinds.map(kind=>({id:'inventory:'+kind,edition,sourceRef,testRefs,
      propose(o){return [...stock.values()].filter(x=>x.alive).flatMap(x=>kind==='give'?[...people.keys()].filter(to=>legal(o.actorId,kind,{itemId:x.id,to})).map(to=>({itemId:x.id,to})):
        legal(o.actorId,kind,{itemId:x.id})?[{itemId:x.id}]:[]);},
      precheck(o,d){check(legal(o.actorId,kind,d),'no current physical item operation');const t=timing({actorId:o.actorId,kind,itemId:d.itemId,now:o.now});
        check(t&&['main','free','exclusive'].includes(t.channel)&&Number.isSafeInteger(t.duration)&&t.duration>=0,'unbound item interaction timing');
        return {...t,payment:null};},begin:()=>({ok:true}),
      resolve(ctx){return legal(ctx.actorId,kind,ctx.attempt)?{ok:true,apply:true}:{ok:false,reason:'item, hand or physical contact changed'};},
      apply(ctx){check(ctx.phase==='resolve'&&ctx.now===clock()&&legal(ctx.actorId,kind,ctx.attempt),'unexecuted inventory mutation');
        const x=stock.get(ctx.attempt.itemId);
        if(kind==='hold'||kind==='stow')x.held=kind==='hold';
        else if(kind==='drop'){x.holder=null;x.zone=atActor(ctx.actorId);x.held=false;}
        else if(kind==='take'){x.holder=ctx.actorId;x.zone=null;x.held=true;}
        else{x.holder=ctx.attempt.to;x.zone=null;x.held=true;}
        notify(kind,{actionId:ctx.actionId,actorId:ctx.actorId,itemId:x.id,holder:x.holder,held:x.held,zone:x.zone,sourceRef});}
    }));
  }
  // A capability for this exact item identity, never a copied custody row.
  // It may be enrolled before bindSession, but observations using it require
  // this inventory's actual, unique Actor/IO/Session binding. The closure also
  // rejects JSON, spread copies, changed IDs and another inventory/episode.
  function evidenceIdentity(id){
    const item=stock.get(id);check(item,'unknown inventory evidence item: '+id);
    if(evidenceTokens.has(id))return evidenceTokens.get(id);
    const token=Object.freeze({id:item.id,sourceRef:item.sourceRef,
      verify(host,claim,bound){return claim===token&&stock.get(id)===item&&
        !!host&&typeof host.position==='function'&&typeof host.ownsActorIO==='function'&&
        (session===null||session===host)&&(!bound||session===host);}});
    evidenceTokens.set(id,token);return token;
  }
  function bindSession(host){
    check(session===null&&host&&typeof host.position==='function'&&typeof host.ownsActorIO==='function'&&host.now===clock(),'one actual Session clock and enrolled IO identity required');
    for(const id of people.keys()){
      const actor=bodies.get(id),binding=actor&&actorCustody.get(actor);
      check(actor&&host.position(id).kind==='actor'&&host.position(id).at===locate(id),'unbound physical actor or competing location authority');
      check(binding?.inventory===views.get(id)&&binding.io&&host.ownsActorIO(id,binding.io),
        'physical inventory Actor/IO is not the Session enrolled subject');
    }
    for(const id of stock.keys())exclusiveItem(id,host);
    const claims=sessionCustody.get(host)??new Map();
    for(const id of stock.keys())claims.set(id,custodyOwner);
    sessionCustody.set(host,claims);
    session=host;
  }
  return Object.freeze({forActor,adapters,bindSession,evidenceIdentity,inspect:id=>stock.has(id)?copy(stock.get(id)):null,history:()=>copy(events),
    scope:'Sole custody/material state for this casting inventory; Session schedules actions and owns actor positions. Do not also enroll these items as Session entities or use a copied item JSON as a card-delivery ledger. Initial voice and optional pure same-clock canSpeakAt permission, cooperative acceptance and timing are explicit scene inputs. Actual Silence geometry/duration, forced theft, transport capacity and general spell effects need their own source bindings.'});
}

// Internal integration endpoint. A copied JSON object or a boolean book flag
// is not an inventory service and cannot mint a source-book lifetime.
export function bindTomeCustody({inventory,actor,featureRef,changed}){
  const bound=services.get(inventory);check(bound&&bound.id===actor.p.adventureActorId,'Tome requires the actual shared casting inventory');
  return bound.service.bind(bound.id,actor,featureRef,changed);
}
export const hasCastingInventory=inventory=>services.has(inventory);
export function bindCastingActor(inventory,actor){
  const bound=services.get(inventory);
  if(bound)bound.service.bindActor(bound.id,actor);
  else{
    // The Party's existing plain component adapter is also its chosen IO
    // inventory. It cannot later be silently replaced by a physical service.
    check(actor instanceof Actor&&!actorCustody.has(actor),'actual Actor already has a physical inventory; migration is unbound');
    actorCustody.set(actor,{inventory,io:null});
  }
}
export function bindCastingIO(inventory,actor,io){
  const binding=actorCustody.get(actor);
  check(binding?.inventory===inventory&&binding.io===null&&Object.isFrozen(io)&&
    ['snapshot','enumerate','commit'].every(k=>typeof io[k]==='function'),
    'casting inventory requires its original, unique Party IO facade');
  binding.io=io;
}
// Authority-only bridge. It returns references to this one physical stock;
// never hand it to a controller or create a second holder/position ledger.
export function bindRmiInventory(inventory,actor){
  const b=services.get(inventory);check(b&&b.id===actor.p.adventureActorId,'RMI needs the actual shared casting inventory');
  return b.service.rmiBridge(b.id,actor);
}
// Authority-only ordinary-unit capability. No raw stock references, no
// materials/charges/kit uses/RMI access, and no controller or action authority.
export function bindQuantityInventory({inventory,actor,session,definition}){
  const b=services.get(inventory);check(b&&b.id===actor.p.adventureActorId,'quantity payment needs the actual inventory view');
  return b.service.quantityPayments(b.id,actor,session,definition);
}
// Effect-provider-only supply lifetime lane. The provider must authenticate
// its actual paid/completed action with an opaque proof; never expose the
// capability or authorize callback to a controller. No custody is mirrored.
export function bindSupplyInventory({inventory,actor,session,definition}){
  const b=services.get(inventory);check(b&&b.id===actor.p.adventureActorId,'supply transaction needs the actual inventory view');
  return b.service.supplyTransactions(b.id,actor,session,definition);
}
// Authority-only endpoint. Do not give the assessment callback or returned
// capability to a player/controller, and never mirror these objects in Session.
export function bindCustodyEventInventory({inventory,actor,session,assess}){
  const b=services.get(inventory);check(b&&b.id===actor.p.adventureActorId,'custody event needs the actual inventory view');
  return b.service.custodyEvents(b.id,actor,session,assess);
}
export function bindWizardBookCustody({inventory,actor,bookId,contains,allowsFocus}){
  const bound=services.get(inventory);check(bound&&bound.id===actor.p.adventureActorId,'Wizard book needs the unique actual casting inventory');
  return bound.service.bindWizard(bound.id,actor,bookId,contains,allowsFocus);
}
