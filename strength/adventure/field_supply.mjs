// Optional civil fragments. Session owns positions, physical notes and rubble;
// the existing Actor inventory owns the tribute. This module owns only the NPC
// decisions, personal discoveries and consequences of completed work.
import {bindQuantityInventory,hasCastingInventory} from './casting_inventory.mjs';
import {check} from './live_actor.mjs';

const cellKind=new Map([['13:0:1','umbrage'],['13:1:3','sentinel'],['13:1:4','minchar'],['15:1:1','rubble']]);
const meatUid='field:meat', project='project:field-civil-fragment-v1';
const text=s=>typeof s==='string' && s.length>0;
const refused=(status,reason)=>({status,reason});
const done=(record,effects=[])=>({record,effects});
export const civilKind=({job,branch,tier})=>cellKind.get(`${job}:${branch}:${tier}`);

export function createFieldSupply(input,rules){
  if(!input)return null;
  const scene=structuredClone(input),{kind,edges=[],clues=[]}=scene;
  check([...cellKind.values()].includes(kind) && (scene.before===undefined || Number.isSafeInteger(scene.before) && scene.before>0),
    'invalid civil fragment or deadline');
  check(new Set(edges.map(e=>e.id)).size===edges.length && edges.every(e=>[e.id,e.from,e.to].every(text) && e.from!==e.to &&
    Number.isSafeInteger(e.feet) && e.feet>0),'invalid civil routes');
  check(new Set(clues.map(c=>c.id)).size===clues.length && clues.every(c=>[c.id,c.zone,c.words].every(text)), 'invalid civil clues');
  const routes=new Map(edges.map(e=>[e.id,e]));
  const ref=k=>{const r=rules[k];return `${r.source}:${r.path}#${r.pointer}`;};
  const learned=new Map(),terms=new Set();
  const work=new Set(scene.chunks??[]), budgets=new Map();
  let signed=null,received=null,departed=null,released=null,bond=null,followed=null,host;

  function attach(session,members){
    host=session;
    const entity=(id,type)=>{check(text(id) && host.position(id).kind===type,`missing civil ${type}: ${id}`);};
    if(kind==='umbrage'){
      const {manticore,adabra,harbin,note,flight,meatLb}=scene;
      check(new Set([manticore,adabra,harbin]).size===3 && Number.isSafeInteger(meatLb) && meatLb>0 &&
        routes.has(flight),'invalid Umbrage Hill actors, flight or meat measure');
      for(const id of [manticore,adabra,harbin])entity(id,'passenger');
      entity(note,'item');check(host.position(note).holder===adabra,'the unsigned note must start with Adabra');
      for(const {m,inventory} of members)if(hasCastingInventory(inventory)){
        const bind=definition=>bindQuantityInventory({inventory,actor:m.actor,session,definition});
        budgets.set(m.id,{gp:bind({kind:'gold',unit:'gp',uids:['GP'],sourceRefs:[ref('tribute'),ref('coins')]}),
          meat:bind({unit:'lb',uids:[meatUid],sourceRefs:[ref('tribute'),project]})});
      }
    }else if(kind==='sentinel'){
      entity(scene.sentinel,'passenger');check(text(scene.destination),'missing Sentinel destination');
    }else if(kind==='minchar'){
      entity(scene.minchar,'passenger');check(text(scene.chamber) && host.position(scene.minchar).at===scene.chamber,
        'Minchar must start in the bound chamber');
    }else{
      const {pile,heap,rehandle,workSeconds}=scene;
      check(text(pile) && text(heap) && pile!==heap && Number.isSafeInteger(workSeconds) && workSeconds>0 &&
        work.size>0 && work.size===scene.chunks.length && routes.get(rehandle)?.from===pile && routes.get(rehandle)?.to===heap,
        'invalid rubble workload');
      for(const id of work){entity(id,'item');check(host.position(id).at===pile && host.position(id).holder===null,'rubble must actually block the work site');}
    }
  }
  const applies=cell=>civilKind(cell)===kind;
  const live=()=>host.now<(scene.before??Infinity);
  const position=id=>host.position(id);
  const location=id=>position(id).at;
  const who=ctx=>ctx.m.id;
  const knowledge=id=>learned.get(id)??new Map();
  const physical=ctx=>ctx.m.io.snapshot().state.inventory;
  const voice=ctx=>physical(ctx).canSpeak===true;
  const hand=ctx=>physical(ctx).freeHand===true;
  const atContact=(ctx,seen,id,need)=>location(who(ctx))===location(id) && seen.contacts?.some(c=>c.id===id && c[need]===true);
  const canTalk=(ctx,seen,id)=>voice(ctx) && atContact(ctx,seen,id,'talk');
  const canStudy=(id,seen,c)=>location(id)===c.zone && seen.clues?.includes(c.id);
  const accessible=(ctx,seen,id)=>atContact(ctx,seen,id,'touch');
  const speed=(ctx,lead)=>{
    const pace=Math.max(0,ctx.m.actor.p.speed-5*ctx.m.actor.exhaust);
    return lead?Math.min(pace,30):pace;
  };
  function available(ctx,medium){
    const ledger=budgets.get(who(ctx))?.[medium];
    const stock=ledger?.view();
    if(stock?.status!=='known')return null;
    let left=medium==='gp'?25:scene.meatLb;
    const stacks=[];
    const free=hand(ctx);
    for(const row of stock.stacks){
      if(!row.held && !free)continue;
      const quantity=Math.min(left,row.quantity);
      if(quantity>0){stacks.push({itemId:row.itemId,quantity});left-=quantity;}
      if(!left)break;
    }
    return {ledger,stacks,ready:!left};
  }
  function view(ctx,seen){
    const id=who(ctx), known=knowledge(id), cues=[], rows=[];
    const add=(kind,fields={})=>rows.push({kind,...fields});
    if(!live() || received || released || followed?.to===scene.destination && followed && location(scene.sentinel)===scene.destination)return {cues,rows};
    if(kind==='minchar' || kind==='sentinel'){
      for(const c of clues)if(!known.has(c.id) && canStudy(id,seen,c)){
        cues.push({kind:'clue',ref:c.id});add('study',{ref:c.id});
      }
      for(const [ref,words] of known)cues.push({kind:'recalled-words',ref,words});
    }
    if(kind==='umbrage'){
      if(!departed && canTalk(ctx,seen,scene.manticore) && !terms.has(id))add('open-tribute');
      if(!departed && terms.has(id)){
        cues.push({kind:'willing-terms',target:scene.manticore,gp:25,meatLb:scene.meatLb});
        if(accessible(ctx,seen,scene.manticore))for(const medium of ['meat','gp'])
          if(available(ctx,medium)?.ready)add('pay-tribute',{medium});
      }
      if(departed && !signed && hand(ctx) && canTalk(ctx,seen,scene.adabra) && accessible(ctx,seen,scene.adabra))add('ask-for-signature');
      if(signed && position(scene.note).holder===id){
        cues.push({kind:'signed-note',item:scene.note});
        if(hand(ctx) && accessible(ctx,seen,scene.harbin))add('deliver-note');
      }
    }else if(kind==='minchar' && location(id)===scene.chamber && location(scene.minchar)===scene.chamber){
      // Candidate declarations do not test the secret. Reports may be wrong.
      for(const ref of known.keys()){
        if(voice(ctx))add('perform-passphrase',{ref,method:'speak'});
        if(seen.sign===true && hand(ctx))add('perform-passphrase',{ref,method:'sign'});
      }
    }else if(kind==='sentinel' && !bond && canTalk(ctx,seen,scene.sentinel)){
      for(const ref of known.keys())add('say-name',{ref});
    }else if(kind==='rubble' && location(id)===scene.pile && hand(ctx)){
      for(const item of work)if(seen.work?.includes(item) && location(item)===scene.pile && position(item).holder===null)
        add('clear-stone',{item});
    }
    for(const edge of edges)if(speed(ctx,false)>0 && edge.from===location(id) && seen.exits?.includes(edge.id) && edge.id!==scene.flight && edge.id!==scene.rehandle){
      add('field-walk',{edge:edge.id});
      if(kind==='sentinel' && bond?.actorId===id && atContact(ctx,seen,scene.sentinel,'follow'))add('lead-sentinel',{edge:edge.id});
    }
    return {cues,rows};
  }
  function duration(ctx,d){
    if(d.kind==='clear-stone')return scene.workSeconds;
    if(d.kind==='pay-tribute')return Math.max(6,Math.ceil(6*routes.get(scene.flight).feet/50));
    const lead=d.kind==='lead-sentinel';
    if(d.kind!=='field-walk' && !lead)return 6;
    // Authored short walking segments, not overland pace or combat paths.
    return Math.ceil(6*routes.get(d.edge).feet/speed(ctx,lead))+(lead?6:0);
  }
  function transfer(e,edgeId,ids){
    const edge=routes.get(edgeId);
    if(!e.edges.some(x=>x.id===edgeId && x.from===edge.from && x.to===edge.to) || ids.some(id=>location(id)!==edge.from || position(id).holder!==null))return null;
    const holders=new Map(e.positions.map(p=>[p.id,p.holder]));
    const loads=e.positions.filter(p=>{let id=p.id;while(holders.get(id)!==null)id=holders.get(id);return ids.includes(id);})
      .map(({id})=>({id,units:Number(ids.includes(id))}));
    return {kind:'transfer',mode:'movement',edgeId,from:edge.from,to:edge.to,ids,capacity:ids.length,loads};
  }
  const effect=(e,kind,sourceRef,extra={})=>({kind,actorId:e.actorId,at:e.now,actionId:e.actionId,sourceRef,...extra});
  function resolve(ctx,seen,e){
    const d=e.attempt,id=e.actorId;
    if(!live())return refused('incomplete','civil window closed');
    const legal=view(ctx,seen).rows.some(row=>Object.keys(row).length===Object.keys(d).length && Object.keys(row).every(k=>row[k]===d[k]));
    if(!legal){
      if(d.kind==='pay-tribute' && !departed && terms.has(id) && accessible(ctx,seen,scene.manticore))
        return refused(available(ctx,d.medium)?'payment-unavailable':'missing-premise','tribute no longer available in personal custody');
      return refused('incomplete','contact, location, hands or another civil premise changed');
    }
    if(duration(ctx,d)>e.now-e.startedAt)return refused('incomplete','not enough time for current movement');
    const custody=(to,holder)=>({kind:'custody',entityId:scene.note,fromHolder:holder,toHolder:to,at:location(id)});
    switch(d.kind){
      case 'open-tribute': return done(effect(e,'terms-accepted',ref('tribute'),{target:scene.manticore}));
      case 'pay-tribute': {
        const move=transfer(e,scene.flight,[scene.manticore]);
        if(!move)return refused('missing-premise','manticore departure route not bound');
        return done(effect(e,'departed',ref('tribute'),{target:scene.manticore,medium:d.medium,to:move.to}),[move]);
      }
      case 'ask-for-signature':
        if(position(scene.note).holder!==scene.adabra)return refused('incomplete','Adabra lacks the original note');
        return done(effect(e,'signed',ref('adabra-note'),{signer:scene.adabra,item:scene.note}),[custody(id,scene.adabra)]);
      case 'deliver-note': return done(effect(e,'received',ref('harbin'),{recipient:scene.harbin,item:scene.note}),[custody(scene.harbin,id)]);
      case 'study': return done(effect(e,'learned',project,{ref:d.ref,words:clues.find(c=>c.id===d.ref).words}));
      case 'perform-passphrase':
        if(knowledge(id).get(d.ref)!=='Know my hunger')return refused('incomplete','performed words did not end the restraint');
        return done(effect(e,'released',ref('minchar-release'),{target:scene.minchar,method:d.method}));
      case 'say-name':
        if(knowledge(id).get(d.ref)!=='Hamukai')return refused('incomplete','the Sentinel did not recognize the name');
        return done(effect(e,'bonded',ref('sentinel'),{target:scene.sentinel}));
      case 'field-walk': case 'lead-sentinel': case 'clear-stone': {
        const rock=d.kind==='clear-stone', lead=d.kind==='lead-sentinel';
        const move=transfer(e,rock?scene.rehandle:d.edge,rock?[d.item]:lead?[id,scene.sentinel]:[id]);
        if(!move)return refused('missing-premise','actual movement edge or mover unbound');
        return done(effect(e,rock?'stone-cleared':lead?'followed':'walked',rock?ref('rubble'):lead?ref('sentinel'):project,
          {to:move.to,...(rock?{item:d.item}:lead?{target:scene.sentinel}:{})}),[move]);
      }
    }
    throw new Error('unknown civil declaration');
  }
  function apply(ctx,record){
    const id=who(ctx);
    switch(record.kind){
      case 'terms-accepted': terms.add(id);break;
      case 'departed': {
        const payment=available(ctx,record.medium);
        check(payment?.ready,'validated tribute unavailable during commit');
        // Session already staged departure. Each real stack debit advances the
        // inventory revision, so quote the next only after the prior debit.
        for(const row of payment.stacks){
          const q=payment.ledger.quote(row);check(q.status==='quoted','invalid tribute quote');
          const paid=payment.ledger.commit(q.ticket);check(paid.status==='paid','invalid tribute payment');
          ctx.a.payments.push(paid.receipt);
        }
        departed=record;break;
      }
      case 'signed': signed=record;break;
      case 'received': received=record;break;
      case 'learned': {const facts=knowledge(id);facts.set(record.ref,record.words);learned.set(id,facts);break;}
      case 'released': released=record;break;
      case 'bonded': bond=record;break;
      case 'followed': followed=record;break;
    }
    ctx.a.civilRefusal=null;
    ctx.a.effects.push(record);
  }
  function outcome(ctx){
    const id=who(ctx), refusal=ctx.a.civilRefusal;
    if(kind==='umbrage'){
      if(received)return {status:'delivered',departed,signed,received};
      if(signed || departed)return {status:'incomplete',departed,signed,received};
      if(refusal)return refusal;
      if(!terms.has(id))return refused('missing-premise','no witnessed terms');
      if(!accessible(ctx,ctx.sense(id).civil??{},scene.manticore))return refused('incomplete','no current way to offer the tribute');
      const stock=['gp','meat'].map(unit=>available(ctx,unit));
      if(stock.some(s=>s?.ready))return {status:'incomplete'};
      if(stock.some(s=>!s))return refused('missing-premise','personal tribute inventory not fully bound');
      return refused('payment-unavailable','willing terms, but no accessible full tribute');
    }
    if(kind==='minchar')return released?{status:'performed',bound:false,released}:refusal??
      {status:knowledge(id).size?'incomplete':'missing-premise',bound:true};
    if(kind==='sentinel')return followed?.to===scene.destination && location(scene.sentinel)===scene.destination?
      {status:'performed',bond,followed}:refusal??{status:knowledge(id).size || bond?'incomplete':'missing-premise',bond,followed};
    const cleared=[...work].filter(item=>location(item)===scene.heap && position(item).holder===null);
    return {status:cleared.length===work.size?'cleared':'incomplete',cleared,remaining:[...work].filter(id=>!cleared.includes(id))};
  }
  return {attach,applies,view,duration,resolve,apply,outcome};
}
