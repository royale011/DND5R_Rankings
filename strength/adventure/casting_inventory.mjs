// Shared physical/material authority. Give controllers only their inventory
// projection and Session declarations, never this service or a Tome issuer.
import {Actor} from './native.mjs';
import {check} from './live_actor.mjs';
const services=new WeakMap(),freeze=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x);}return x;};
const copy=x=>freeze(structuredClone(x)),text=x=>typeof x==='string'&&x.length>0;

export function createCastingInventory({actors,items=[],clock,locate,withinReach,accepts}){
  check(typeof clock==='function'&&typeof locate==='function'&&typeof withinReach==='function'&&typeof accepts==='function','physical inventory needs world clock, location and reach authorities');
  const people=new Map(),bodies=new Map(),stock=new Map(),creators=new Map(),views=new Map(),events=[];
  let revision=0,serial=0,session=null;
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
  }
  function insert(raw){
    check(text(raw.id)&&!raw.id.startsWith('book-of-shadows:')&&!stock.has(raw.id)&&['plain','material','component-pouch'].includes(raw.kind)&&text(raw.sourceRef),'invalid initial physical item');
    const item={quantity:1,valueCp:0,hands:1,held:false,holder:null,zone:null,...structuredClone(raw),alive:true};
    check(Number.isInteger(item.quantity)&&item.quantity>0&&Number.isInteger(item.valueCp)&&item.valueCp>=0&&Number.isInteger(item.hands)&&item.hands>0&&
      (item.holder===null?text(item.zone):people.has(item.holder)&&item.zone===null)&&(!item.held||item.holder!==null)&&
      (item.kind!=='material'||text(item.componentText)),'invalid item custody or component bundle');
    stock.set(item.id,item);
  }
  items.forEach(insert);for(const id of people.keys())check(free(id)>=0,'initial held items exceed actual hands');
  const place=x=>x.holder===null?x.zone:atActor(x.holder);
  function notify(kind,detail){
    revision++;events.push(copy({at:now(),kind,...detail}));
    for(const c of creators.values())c.changed();
  }
  function current(id){const c=creators.get(id);return c?.bookId?stock.get(c.bookId):null;}
  function retire(c,reason){
    const old=current(c.id);if(!old?.alive)return null;
    old.alive=false;old.holder=null;old.zone=null;old.held=false;old.endedAt=now();old.endReason=reason;c.bookId=null;return old.id;
  }
  function projection(id){
    now();
    return {revision,canSpeak:people.get(id).canSpeak&&able(id),freeHand:free(id)>0,wearingArmor:people.get(id).wearingArmor===true,
      usingShield:held(id).some(x=>x.shield===true),
      held:held(id).map(x=>({id:x.id,kind:x.kind,quantity:x.quantity,valueCp:x.valueCp})),
      onPerson:[...stock.values()].filter(x=>x.alive&&x.holder===id).map(x=>({id:x.id,kind:x.kind,held:x.held,quantity:x.quantity,valueCp:x.valueCp}))};
  }
  function components(id,spell,c){
    if(!able(id)||c.verbal&&!people.get(id).canSpeak)return null;
    const available=[...stock.values()].filter(x=>x.alive&&x.holder===id),hasFree=free(id)>0;
    const focus=current(id),holdsFocus=!!focus?.alive&&focus.holder===id&&focus.held;
    const pouch=available.some(x=>x.kind==='component-pouch');
    const used=new Map(),consume=new Map();let materialHand=false;
    for(const m of c.materials){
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
  const service={
    bindActor(id,actor){check(actor instanceof Actor&&actor.p.adventureActorId===id&&!bodies.has(id),'inventory actor must be the same unique native Actor');bodies.set(id,actor);},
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
          notify('conjured-book',{creator:id,bookId:idNew,oldId,restEventId:event.id,sourceRef:featureRef.sourceId});return copy(b);
        }
      });
    }
  };
  function forActor(id){
    check(people.has(id),'unknown inventory actor');if(views.has(id))return views.get(id);
    const view=Object.freeze({read:()=>copy(projection(id)),allows:(spell,c)=>components(id,spell,c)!==null,
      spend(req,pay){
        if(req.actorId!==id||req.expectedRevision!==revision)return false;
        const costs=components(id,req.spell,req.components);if(costs===null||!pay())return false;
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
  function bindSession(host){
    check(session===null&&host&&typeof host.position==='function'&&host.now===clock(),'one actual Session clock required');
    for(const id of people.keys())check(bodies.has(id)&&host.position(id).kind==='actor'&&host.position(id).at===locate(id),'unbound physical actor or competing location authority');
    for(const id of stock.keys())exclusiveItem(id,host);
    session=host;
  }
  return Object.freeze({forActor,adapters,bindSession,inspect:id=>stock.has(id)?copy(stock.get(id)):null,history:()=>copy(events),
    scope:'Sole custody/material state for this casting inventory; Session schedules actions and owns actor positions. Do not also enroll these items as Session entities or use a copied item JSON as a card-delivery ledger. Initial voice conditions, cooperative acceptance and timing are explicit scene inputs; dynamic Silence, forced theft, item transport capacity and general spell effects need their own source bindings.'});
}

// Internal integration endpoint. A copied JSON object or a boolean book flag
// is not an inventory service and cannot mint a source-book lifetime.
export function bindTomeCustody({inventory,actor,featureRef,changed}){
  const bound=services.get(inventory);check(bound&&bound.id===actor.p.adventureActorId,'Tome requires the actual shared casting inventory');
  return bound.service.bind(bound.id,actor,featureRef,changed);
}
export const hasCastingInventory=inventory=>services.has(inventory);
export function bindCastingActor(inventory,actor){const bound=services.get(inventory);if(bound)bound.service.bindActor(bound.id,actor);}
