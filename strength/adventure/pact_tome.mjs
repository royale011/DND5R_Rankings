// Source-owned Tome lane. It changes neither ordinary learned positions nor
// the legacy source projection. Its only recovery input is an actual current
// RestAuthority receipt, checked by the party's private window consumer.
import {check,digest} from './live_actor.mjs';
import {bindTomeCustody,hasCastingInventory} from './casting_inventory.mjs';
const freeze=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x);}return x;};
const unique=xs=>Object.freeze([...new Set(xs)]);

export function bindPactTome({sel,actor,inventory,baseAccess,grants,specs,catalog,clock,consumeWindow,gaps}){
  const evidence=sel.tome;if(!evidence)return null;
  check(actor.p.cls==='Warlock'&&evidence.selection.sourceId===sel.sourceId&&evidence.selection.exactPick&&
    evidence.invocations.known.filter(k=>k.name==='Pact of the Tome').length===1,'unbound invocation selection');
  const id=actor.p.adventureActorId,ref=freeze({...catalog.verifySource(evidence.featureRef),name:'Pact of the Tome'}),entries=new Map();
  for(const option of evidence.options){
    const g=grants.find(g=>g.resource===option.resource&&specs.get(g.id)?.basis==='pact-tome');
    check(g&&g.route==='prepared'&&g.acquisition==='eligible'&&g.sourceRef.sourceId===ref.sourceId,'missing exact Tome option grant');
    entries.set(option.uid,{...option,grant:g});
  }
  const addGap=reason=>gaps.add(JSON.stringify({actorId:id,profileRef:sel.sourceId,resource:'Pact of the Tome',sourceRef:ref,reason}));
  if(evidence.invocations.unresolvedPositions)addGap(`${evidence.invocations.unresolvedPositions} invocation positions and replacement history remain unresolved; not assumed unselected`);
  const classChoicesComplete=Array.isArray(evidence.selection.classCantrips)&&evidence.selection.classCantrips.length===evidence.selection.classCantripCapacity;
  if(!classChoicesComplete)addGap('class cantrip positions are unresolved; cannot validate Tome choices against all represented prepared sources');
  if(!hasCastingInventory(inventory)){
    addGap('Actual Book of Shadows custody/material authority is unbound; legacy projection is not an existing book');
    return null;
  }
  addGap('Tome payment/ownership only: no Guidance effect, familiar creature or generic long-cast/concentration effect implementation');
  let access=baseAccess(),revision=0,signature=null,commit=null,book;
  function refresh(){
    const base=baseAccess(),state=book?.state()??null,active=state?.onPerson===true;
    const selected=state?.choices??[],names=selected.map(uid=>entries.get(uid).resource);
    const key=digest([base.revision,state]);if(key===signature)return;
    signature=key;revision++;
    const current=new Set(names),prepared=active?names:[];
    access=freeze({...base,revision:base.revision+revision,
      prepared:unique([...base.prepared,...prepared]),fixedPrepared:unique([...base.fixedPrepared,...prepared]),
      grants:base.grants.map(g=>specs.get(g.id)?.basis==='pact-tome'?Object.freeze({...g,acquisition:current.has(g.resource)?'acquired':'eligible'}):g),
      pactBookPrepared:Object.freeze(prepared),pactBook:state,
      tomeInvocationRecord:evidence.invocations});
    if(commit)commit(access);
  }
  book=bindTomeCustody({inventory,actor,featureRef:ref,changed:refresh});refresh();
  function otherPrepared(){
    const base=baseAccess(),known=new Set(base.prepared);
    for(const g of base.grants)if(g.acquisition==='acquired'&&specs.get(g.id)?.basis==='class-cantrip')known.add(g.resource);
    for(const n of base.classCantrips??[])known.add(n);
    for(const n of Object.keys(sel.sourcePacket?.independentOrigins??{}))known.add(n);
    return known;
  }
  function conjure(event,{cantrips,rituals,...extra}={}){
    check(!evidence.invocations.unresolvedPositions&&classChoicesComplete,
      'unresolved initial choices could grant already-prepared spells; complete source choices are required');
    check(!Object.keys(extra).length&&Array.isArray(cantrips)&&cantrips.length===3&&Array.isArray(rituals)&&rituals.length===2,
      'Tome requires exactly three cantrips and two level-one rituals');
    const chosen=[...cantrips,...rituals],blocked=otherPrepared();
    check(new Set(chosen).size===5&&chosen.every(uid=>entries.has(uid)),'duplicate or unsupported Tome spell printing');
    check(cantrips.every(uid=>entries.get(uid).level===0)&&rituals.every(uid=>entries.get(uid).level===1&&entries.get(uid).ritual),'wrong Tome spell levels or ritual tag');
    check(chosen.every(uid=>!blocked.has(entries.get(uid).resource)),'another effective source already prepares a chosen spell');
    // Chain says 'learn' while Tome excludes already-prepared spells. The
    // unimplemented Chain lane is not evidence of absent preparation. Keep
    // only this overlap unresolved, before spending the rest or replacing a book.
    check(!(chosen.includes('Find Familiar|XPHB')&&evidence.invocations.known.some(x=>x.name==='Pact of the Chain')),
      'execution gap: Pact of the Chain / Tome Find Familiar preparation overlap needs its own source interpretation');
    check(book.canConjure(),'book must appear in a living creator\'s available hand');
    // Replacement removes the old book before the new choices grant spells.
    // Eligibility above therefore excludes the old Tome lane, but no other
    // source. Invalid declarations have not consumed a receipt or destroyed it.
    consumeWindow(event);const created=book.conjure(chosen,event);
    return freeze({bookId:created.id,creator:id,at:clock(),restEventId:event.id,choices:chosen,sourceRef:ref});
  }
  return Object.freeze({
    get access(){return access;},setCommit(fn){check(commit===null&&typeof fn==='function','duplicate Tome commit binding');commit=fn;},
    refresh,conjure,
    permits(g){const state=book.state();return specs.get(g.id)?.basis==='pact-tome'&&state?.onPerson===true&&
      state.choices.some(uid=>entries.get(uid).grant.id===g.id)&&access.prepared.includes(g.resource);},
    receipt(g){check(this.permits(g),'Tome spell not currently granted');return freeze({...book.state(),featureRef:ref,invocationSource:evidence.invocations.recordId});},
    view:()=>freeze({invocations:evidence.invocations,book:book.state(),historicalBookIntent:evidence.historicalBookIntent,
      status:book.state()?'source-book-recorded':'no-current-authenticated-book',rankEligible:false,
      scope:'Actual source Tome acquisition/book/preparation/native payment; no spell effects.'})
  });
}
