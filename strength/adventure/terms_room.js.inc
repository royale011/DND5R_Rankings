  // Only the Red Wizard's own observations are passed to assess. An
  // unobstructed route to a different room is not proof of final safety.
  const opt=w.proposal;
  const blows=[];
  let guarantee=null,answer=null,leaving=null,spellSlots=rules.Necromancer.row.spellcasting[0].spells['4'].slots;
  const present=id=>able(id)&&area(id)==='31'&&visible('phaia',id);
  const holdsKey=()=>held.get('phaia').has('phaia-key')&&gateState().owned('phaia').includes('phaia-key');
  const here=()=>!flight&&at('phaia')==='area31'&&able('phaia');
  const couldUse=(from,to)=>edges.some(e=>e.from===from&&e.to===to&&e.feet<=body('phaia').speed);
  function routes(){
    const key=here()&&holdsKey()&&couldUse('area31','g31-rim');
    const exit=opt.exit??'gatehouse';
    const list=[
      {id:'gatehouse',possible:key},
      {id:'other-gate',possible:key&&gateState().attunements('phaia-key').includes('Temples of Oppression')
        &&!gateState().portals().some(p=>p.active&&[p.from,p.to].includes('g31'))},
      {id:'court',possible:here()&&spellSlots>0&&place('area31').zone===place('area32').zone}
    ];
    return [...list.filter(e=>e.id===exit),...list.filter(e=>e.id!==exit)];
  }
  function snapshot(id,terms){
    const seen=pcIds.filter(present);
    const threatenedBy=[...new Set(blows.map(e=>e.by))];
    const openKey=seen.some(g=>[...held.get(g)].some(k=>gateState().owned(g).includes(k)));
    return {able:here(),canTalk:present(id),exits:routes(),seen,openKey,threatenedBy,
      strict:opt.strict,injury:{bloodied:body('phaia').hp*2<=body('phaia').maxHp,repeatedCouldDrop:blows.some(e=>present(e.by)&&e.amount>=body('phaia').hp)},
      terms,breach:false,confident:opt.confident};
  }
  function face(i){
    for(let j=0;j<64;j++){
      const address=['2E/word/v1',...w.opening.slice(1),i,j];
      const n=createHash('sha256').update(JSON.stringify(address)).digest().readUInt32LE();
      if(n<2**32-2**32%20)return 1+n%20;
    }
    throw Error('invalid social die');
  }
  function consider(id,terms){
    const evidence=snapshot(id,terms),decision=assess(evidence);
    const helped=!!guarantee&&guarantee.to===id&&guarantee.at<=clock()&&clock()<guarantee.at+6&&
      present(guarantee.actor)&&visible(guarantee.actor,id)&&dist(guarantee.actor,id)<=30;
    const a=body(id),skill='Persuasion',modifier=a.p.mod[skill]-2*a.exhaust,minimum=a.p.floor[skill];
    const faces=decision.answer==='hesitant'?[face(0),...(helped?[]:[face(1)])]:[];
    const verdict=influence({answer:decision.answer,hostile:true,assist:helped,
       intelligence:rules.Necromancer.row.int,modifier,minimum,faces});
    return {at:clock(),actor:id,evidence,...decision,helped,skill,modifier,minimum,faces,...verdict};
  }
  function social(ordinary,yes,npcAction){
    ordinary('support-terms',ref('Help'),o=>o.actorId==='cleric'&&ready(o.actorId)&&here()&&
       present(o.actorId)&&!guarantee&&!answer&&body(o.actorId).p.mod.Persuasion>=body(o.actorId).p.stat[5]+body(o.actorId).p.pb
       ?[{to:'warlock'}]:[],()=>yes(),ctx=>{
       guarantee={actor:ctx.actorId,to:ctx.attempt.to,at:clock()};
       note('support-terms',{...guarantee,description:'Offer to tend Kelson and leave the way clear. Confirm the key stays with its bearer.'});
    });
    ordinary('offer-terms',ref('Influence'),o=>['cleric','warlock','rogue'].includes(o.actorId)&&ready(o.actorId)&&
       here()&&present(o.actorId)&&!answer?[{terms:opt.terms}]:[],
      ctx=>yes([],{row:consider(ctx.actorId,ctx.attempt.terms)}),
      (_ctx,{payload})=>{answer=payload.row;note('consider-terms',answer);});
    // The movement and key are certified separately from the assessment.
    npcAction('withdraw-carefully','Disengage',id=>id==='phaia'&&leaving&&leaving!=='court'&&here()?[{}]:[],
       ()=>yes(),()=>note('withdraw-carefully',{actor:'phaia'}));
    npcAction('reach-field','area31',id=>id==='phaia'&&leaving&&leaving!=='court'&&here()&&
      holdsKey()&&couldUse('area31','g31-rim')?[{}]:[],
      ()=>yes([move(['phaia'],'area31','g31-rim')]),()=>note('reach-field',{actor:'phaia',feet:10}),'movement');
    npcAction('use-house','gatehouse',id=>id==='phaia'&&leaving==='gatehouse'&&at(id)==='g31-rim'&&holdsKey()?[{}]:[],
      ()=>yes([w.transport(['phaia'],'g31-rim','gatehouse')]),()=>{
        gateState().returnGatehouse('phaia','phaia-key','g31');departed('gatehouse');
      },'free');
    npcAction('usurp-aperture','black-gates',id=>id==='phaia'&&leaving==='other-gate'&&at(id)==='g31-rim'&&holdsKey()?[{}]:[],
      ()=>{const t=gateState().preparePortal('phaia','phaia-key','g31','g101');
        if(t.gap)throw Error('occupied aperture');return yes([],{ticket:t});},
      (_ctx,{payload})=>gateState().openPortal(payload.ticket),'free');
    npcAction('take-aperture','black-gates',id=>id==='phaia'&&leaving==='other-gate'&&at(id)==='g31-rim'&&holdsKey()&&body(id).speed>=15?
      gateState().portals().filter(g=>g.active&&g.creator===id&&g.to==='g101').map(g=>({portal:g.id})):[],
      ctx=>{const leg=gateState().crossing('phaia',ctx.attempt.portal,'g31');
        if(leg.blocked||leg.landing!=='g101-rim')throw Error('no gate');
        return yes([w.transport(['phaia'],'g31-rim','g101-rim')]);},
      ()=>departed('g101-rim'),'movement');
    npcAction('vanish-court','Dimension Door',id=>id==='phaia'&&leaving==='court'&&here()&&spellSlots>0&&
        place('area31').zone===place('area32').zone?[{}]:[],
      ()=>{const blocked=[...pcIds,...hostile.keys()].some(i=>at(i)==='area32'&&!body(i).dead);
        const loss=blocked?lane('blocked-door','phaia').sum(4,6):0;
        const hits=loss?[hit('phaia',loss,'force','Dimension Door',{by:'phaia'})]:[];
        return yes(blocked?stageHits(hits):[w.transport(['phaia'],'area31','area32')],{blocked,hits});},
      (_ctx,{payload})=>{spellSlots--;
        note('vanish-court',{actor:'phaia',slots:spellSlots,rank:4,feet:30,blocked:payload.blocked});
        if(payload.blocked){applyHits(payload.hits);return;}
        departed('area32');
      });
  }
  function departed(destination){
    flight=true;note('actual-departure',{destination,actor:'phaia',key:holdsKey(),released:!!pact,atGate:leaving});
  }
  function leave(){
    if(!here()||labAt===null||clock()<labAt+6)return;
    if(answer?.trust&&!pact&&clock()<=answer.at+6)return;
    const path=routes().find(r=>r.possible);
    if(!path)return;
    leaving=path.id;
    const ops=leaving==='court'?['vanish-court']:['withdraw-carefully','reach-field',
        ...(leaving==='gatehouse'?['use-house']:['usurp-aperture','take-aperture'])];
    act('phaia',ops);
    if(flight&&(at('phaia')!==({gatehouse:'gatehouse',court:'area32','other-gate':'g101-rim'})[leaving]||!able('phaia')))throw Error('no personal arrival');
    if(!flight)note('departure-unfinished',{actor:'phaia',route:leaving});
    leaving=null;
  }
