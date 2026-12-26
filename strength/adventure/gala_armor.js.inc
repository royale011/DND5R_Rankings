  let armorTicket;
  {
  // The prearranged role is fixed before any rolls. Both actors are in
  // the same private room before admission. There is no second Wizard.
  const wardPlan=['three'], entry=expedition, owner='examined';
  need(team==='patrol' && !entry.bird && names[0]==='Wizard' &&
    names[3]==='Ranger' && entry.prep.runner==='three' &&
    entry.ward.target==='three' && entry.ward.noArmor && entry.ward.consents &&
    entry.ward.lead===600 && entry.ward.duration===28800, 'unqualified ward');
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
    g.printRef.sha256===entry.ward.source);
  need(grant && caster.prepared.has(spell) && caster.slots[0]===2,'unavailable armor');
  const claim={spell,route:'slot',grantId:grant.grantId,rank:1};
  const payment = [], armor = {
    ...stampPreflight(), id:'ward', propose:()=>[],
    precheck(o,d){
      const both = session.position('three').at === 'camp' &&
        session.position(owner).at === 'camp';
      need(both && o.actorId === owner && wardPlan[payment.length] === d.target &&
        caster.slots[0]>0 && clock()===payment.length*6, 'no touch or no slot');
      return {duration:6,channel:'main',payment:{timing:'success',claim}};
    },
    begin:yes,resolve:apply,
    apply(ctx){
      need(ctx.paid && !caster.con && session.position('three').at==='camp','unpaid spell');
      payment.push([ctx.attempt.target,ctx.now,caster.slots[0]]);
    }
  };
  function stampPreflight(){return {edition:party.edition,testRefs:TEST,sourceRef:field};}
  camp=session=new AdventureSession({
    actors:[{id:owner,io:mage.io,identity:mage.identity,zone:'camp'},
      {id:'three',io:member('three').io,identity:member('three').identity,zone:'camp'}],
    entities:[],
    sourceSnapshot:party.sourceSnapshot,zones:[{id:'camp',sourceRef:field}],
    knowledgeView:()=>[],geometry:{sense:()=>({at:'camp'})},adapters:[armor]
  });
  supply.bindSession(session);
  for(const target of wardPlan){
    caster.round();
    const [q]=session.quotes(owner,{adapterId:'ward',target});
    need(q && q.duration===6,'no armor quote');
    session.start(q);
    session.advanceTo(clock()+6);
    endTurn(caster);
  }
  const count=session.audit().filter(e=>e.type==='payment' && e.accepted).length;
  need(count===wardPlan.length && payment.length===count && session.assessment().scorable &&
        caster.slots[0]===2-count && !caster.con,'admission slots');
  armorTicket={payment,ac:13+member('three').actor.p.stat[1],
    begins:-entry.ward.lead,ends:entry.ward.duration-entry.ward.lead,remaining:caster.slots[0]};
  need(armorTicket.ac===16&&armorTicket.ends>=end&&armorTicket.remaining===1,'missing ward');
  session=undefined;
  }
