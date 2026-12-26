  // The authorization for the ritual precedes this interval. Keep the same
  // caster, native payment channels and remaining slots through admission.
  const entry = expedition, owner = entry.prep.runner;
  const cast = entry.casting, plan = entry.targets;
  need(team === 'learned' && names[ids.indexOf(owner)] === 'Wizard' &&
    entry.bird && cast.pet && cast.route === 'ritual' && cast.elapsed === 4200 &&
    cast.consumed === 1 && cast.remaining === 0 && entry.prep.resources.incense === 1000 &&
    cast.slots[0] === 2 && cast.slots[1] === 2, 'no familiar at camp');
  need(Array.isArray(plan) && plan.length && new Set(plan).size === plan.length &&
    plan.every(s => s === 'wizard' || s === 'owl'), 'unknown or repeated target');
  const field = 'project:1C-before-admission';
  // The bound equipment ledger remains a snapshot of the pre-gala
  // session. No second spell transaction in the museum can use it.
  let camp;
  const supply = createCastingInventory({
    actors:[{id:owner, hands:2, canSpeak:true, sourceRef:field}],
    items:[{id:'folio',kind:'spellbook',held:true,holder:owner,owner,sourceRef:field}],
    clock:()=>camp?.now??0,locate:()=> 'camp',withinReach:()=>true,accepts:()=>false
  });
  const prepare = m => m.id === owner ?
    {...m,lastLongRestFinished:null,inventory:supply.forActor(owner),
      scribing:{bookId:'folio',workZone:'camp',sourceRef:field}} :
    {...m,lastLongRestFinished:null,inventory:{read:()=>{
       const holdingEgg=session!==camp && session?.position(egg).holder===m.id;
       const holdingJade=session!==camp && session?.position(jade).holder===m.id;
       return {revision:Number(holdingEgg)+2*Number(holdingJade),holdingEgg,holdingJade};
    },allows:()=>false}};
  party=openParty({members:members.map(prepare),dice,clock,createInformationState,bindInformation});
  const mage=member(owner), caster=mage.actor;
  const spell='Mage Armor';
  const grant=mage.sourceInventory.find(g=>g.resource===spell && g.basis==='spellbook' &&
    g.families.includes('slot') && g.printRef.pointer==='/spell/216' &&
    g.printRef.sha256===entry.rules);
  need(grant && caster.prepared.has(spell) && caster.slots[0]===2,'unavailable armor');
  const claim={spell,route:'slot',grantId:grant.grantId,rank:1};
  const payment = [], armor = {
    ...stampPreflight(), id:'ward', propose:()=>[],
    precheck(o,d){
      const both = session.position('owl').at === 'camp' &&
        session.position(owner).at === 'camp';
      need(both && o.actorId === owner && plan[payment.length] === d.target &&
        caster.slots[0]>0 && clock()===payment.length*6, 'no touch or no slot');
      return {duration:6,channel:'main',payment:{timing:'success',claim}};
    },
    begin:yes,resolve:apply,
    apply(ctx){
      need(ctx.paid && !caster.con && session.position('owl').at==='camp','unpaid spell');
      payment.push([ctx.attempt.target,ctx.now,caster.slots[0]]);
    }
  };
  function stampPreflight(){return {edition:party.edition,testRefs:TEST,sourceRef:field};}
  camp=session=new AdventureSession({
    actors:[{id:owner,io:mage.io,identity:mage.identity,zone:'camp'}],
    entities:[{id:'owl',kind:'passenger',zone:'camp'}],
    sourceSnapshot:party.sourceSnapshot,zones:[{id:'camp',sourceRef:field}],
    knowledgeView:()=>[],geometry:{sense:()=>({at:'camp'})},adapters:[armor]
  });
  supply.bindSession(session);
  for(const target of plan){
    caster.round();
    const [q]=session.quotes(owner,{adapterId:'ward',target});
    need(q && q.duration===6,'no armor quote');
    session.start(q);
    session.advanceTo(clock()+6);
    endTurn(caster);
  }
  const count=session.audit().filter(e=>e.type==='payment' && e.accepted).length;
  need(count===plan.length && payment.length===count && session.assessment().scorable &&
        caster.slots[0]===2-count && !caster.con,'admission slots');
  // At most two separate spells, then one Magic action to dismiss. No
  // rest between clocks. The owl carries nothing into the pocket.
  const admission={payment,remaining:caster.slots[0],lead:cast.elapsed+clock()+6};
  session=undefined;
