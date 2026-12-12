// Optional XPHB Wizard book route for the first receiving appointment only.
// No hidden load, future hazard or dice input is used by the preparation policy.
const SPELL='Detect Magic';
const ADAPTER='relay-ritual-magic', ALARM='relay-ritual-alarm';
export const SCHEDULE='firstCargoLeadAfterReady';
export const FIXTURE='project:spell-day-ritual-appointment';
const need=(x,msg)=>{if(!x)throw Error(msg);};
const pin=(ref,row)=>ref?.path===row.path&&ref.pointer===row.pointer&&ref.sha256===row.documentSha256;

export function receivedLead(facts) {
  const report=facts.filter(f=>f.subject==='waybill'&&f.provenance?.via==='speech');
  const notice=report.find(f=>f.predicate===SCHEDULE);
  const demand=report.some(f=>f.predicate==='arcaneSurveyRequested'&&f.value===true);
  return demand&&Number.isSafeInteger(notice?.value)&&notice.value>=0 ? notice.value : null;
}

export function bookRitual({arm,operator,reader,inventory,clock,session,zone,facts,act,advance,meta,ref,rules,timing,endTurn,onComplete,log}) {
  const a=operator.actor, id=operator.id, turn=timing.turnSeconds, required=timing.castSeconds;
  need(required>turn&&required%turn===0,'unbound longer casting time');
  const grants=operator.sourceInventory.filter(g=>g.resource===SPELL&&g.basis==='wizard-ritual'&&g.families?.includes('ritual')&&
    pin(g.printRef,rules[SPELL])&&pin(g.ruleRef,rules['Ritual Adept']));
  const claims=grants.map(g=>({spell:SPELL,route:'ritual',grantId:g.grantId,rank:1}));
  const readable=()=>inventory.forActor(id).readableBook(id,{resource:SPELL});
  function price(claim){
    const snap=operator.io.snapshot();
    return operator.io.enumerate({actorId:id,claim},snap).find(({cost:c})=>c.route==='ritual'&&c.slotRank===null&&
      c.channel==='exclusive'&&c.duration===required&&c.cast.timing.extraSeconds===timing.extraSeconds&&
      c.cast.timing.requiresCastingConcentration&&c.cast.timing.action==='Magic'&&!c.cast.components.materials.length&&
      pin(c.printRef,rules[SPELL])&&pin(c.ruleRef,rules['Ritual Adept']));
  }
  const option=()=>claims.map(claim=>({claim,q:price(claim)})).find(p=>p.q);
  const lead=()=>receivedLead(facts(id));
  const plansRitual=()=>arm!=='slot-control'&&(lead()??-1)>=required&&!!option();
  let casting=null, cancelled=null, interruption=null;
  const maintains=()=>a.con===SPELL&&zone(id)==='camp';
  const adapter={...meta,id:ADAPTER,sourceRef:ref('Longer Casting Times'),
    precheck:(o,d)=>{
      need(casting&&o.actorId===id&&zone(id)==='camp'&&d.index===casting.turns.length&&
        o.now===casting.start+d.index*turn&&o.now+turn<=casting.arrival&&
        (d.index===0||maintains())&&price(casting.claim),'not a legal next ritual Magic action');
      return {channel:'main',duration:turn,onInterrupt:true,payment:d.index===required/turn-1?
        {timing:'success',claim:casting.claim}:null};
    },begin:ctx=>({ok:true,apply:ctx.attempt.index===0}),
    resolve:()=>({ok:maintains()&&!!price(casting.claim),reason:'concentration, book or components lost',apply:true}),
    interrupt:()=>({ok:true,apply:true}),apply:ctx=>{
      if(ctx.phase==='begin') {a.con=SPELL;return;}
      if(ctx.phase==='interrupt') {if(a.con===SPELL)a.con='';cancelled=ctx.actionId;return;}
      casting.turns.push({action:ctx.actionId,start:ctx.startedAt,end:ctx.now,channel:'main',actionType:'Magic'});
      if(casting.turns.length===required/turn){
        need(ctx.paid,'ritual effect without final-turn payment');
        onComplete(ctx.now+timing.effectSeconds);
      }
    }};
  // Explicit diagnostic fixture: an unexpected audible safety signal, on which
  // this caster opts to relinquish Concentration. Neither damage nor a save.
  const alarm={...meta,id:ALARM,sourceRef:FIXTURE,
    world:()=>({ok:true,apply:true,interruptActors:casting&&maintains()?[id]:[],reason:'wizard aborts on safety alarm'}),
    apply:ctx=>{interruption={at:ctx.now,event:ctx.actionId,reason:'voluntary-concentration-end-on-safety-alarm'};
      log('ritual-safety-alarm',interruption);}};

  function perform(chosen,arrival){
    const s=session(), start=clock(), turns=[], slotsBefore=a.slots.slice(), previousConcentration=a.con;
    casting={claim:chosen.claim,start,arrival,turns};
    // The last-turn interruption checks that a quoted payment is not a payment.
    if(arm==='ritual-interrupted')s.schedule({adapterId:ALARM,at:arrival-turn/2,sourceRef:FIXTURE});
    let payment=null;
    try {
      for(let index=0;index<required/turn;index++){
        if((index>0&&!maintains())||!price(chosen.claim))break;
        a.round();
        try {
          const [q]=s.quotes(id,{adapterId:ADAPTER,index});
          if(!q)break;
          const action=s.start(q);
          advance(turn);
          const e=s.trace(5).find(e=>e.actionId===action&&['completion','failure','interruption'].includes(e.type));
          need(e,'missing ritual action outcome');
          if(e.type!=='completion')break;
          if(index===required/turn-1){
            const p=s.trace(5).find(e=>e.type==='payment'&&e.actionId===action&&e.accepted&&e.phase==='success');
            need(p,'missing native ritual payment');
            const c=chosen.q.cost;
            payment={action,at:p.at,phase:p.phase,spell:SPELL,rank:c.rank,slotRank:c.slotRank,route:c.route,
              grant:chosen.claim.grantId,printing:c.printRef,rule:c.ruleRef,components:c.cast.components};
          }
        } finally {endTurn(a);}
      }
    } finally {casting=null;if(!payment&&a.con===SPELL)a.con='';}
    const slotsAfter=a.slots.slice();
    need(slotsBefore.every((x,i)=>x===slotsAfter[i]),'ritual changed native slots');
    const result={status:payment?'completed':'casting-interrupted',start,end:interruption?.at??clock(),turns,previousConcentration,
      interruption:interruption?{...interruption,cancelledAction:cancelled}:null,payment,slotsBefore,slotsAfter};
    log('book-ritual',result);return result;
  }

  function beforeFirstCargo(){
    const ready=clock(), seconds=lead();
    if(seconds===null)return {ready,arrival:ready,lead:null,status:'no-notice',casting:null};
    const arrival=ready+seconds;
    log('first-cargo-appointment',{ready,arrival,lead:seconds,source:FIXTURE});
    let status, result=null, custodyAction=null;
    if(arm==='book-unavailable'&&seconds>=required){
      // Same carried book and contents; an actual custody transaction removes
      // access after preparation. The witness keeps it for this trial.
      custodyAction=act(id,{adapterId:'inventory:give',to:reader,itemId:'own-book'});
      need(!readable(),'handoff left the operator able to read the book');
    }
    if(arm==='slot-control')status='slot-control';
    else if(seconds<required)status='insufficient-lead';
    else if(!operator.access().longBook.includes(SPELL))status='not-in-represented-book';
    else if(!readable())status='book-unavailable';
    else if(!option())status='no-native-ritual-price';
    else {
      advance(arrival-required-clock());
      const chosen=option();
      if(chosen){result=perform(chosen,arrival);status=result.status;}
      else status='no-native-ritual-price';
    }
    advance(arrival-clock());
    return {ready,arrival,lead:seconds,status,casting:result,custodyAction};
  }
  return {adapters:[adapter,alarm],plansRitual,beforeFirstCargo};
}
