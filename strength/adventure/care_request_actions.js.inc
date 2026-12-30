  // The player can ask even when there is no aid at all. No term in
  // this request says that the party has seen the chief's inventory.
  const assistance={asked:false,notice:null,transfer:null,spent:null};
  const chiefBottle='chief-draught';
  const medicineLeft=()=>stockpile.chiefPotion===1&&held(chiefBottle)==='Yeemik';
  const aidNear=i=>at(i)==='h6'&&here(i,'h6')&&permissions.accepted&&meeting()&&at('Yeemik')==='h6';
  const patientDose=(id,giver,kind,now)=>{
    const dice=dose(deal.seed),amount=2+dice[0]+dice[1],hp=actor(id).hp;
    const healed=npc.heal(id,amount,now);
    stockpile.chiefPotion=0;
    assistance.spent={giver,id,hp,dice,amount,healed,now,kind};
    record('care-dose',assistance.spent);
  };
  localTask('request-care','influence',i=>aidNear(i)&&!assistance.asked&&assistance.speaker===i,
    ctx=>apply([],answerCare({request:assistance.query,terms:assistance.terms,stock:medicineLeft(),
      consent:deal.care.consent,seed:deal.seed,by:ctx.actorId,bonus:equipped(ctx.actorId).mod.Persuasion})),
    (ctx,d)=>{
      assistance.asked=true;assistance.notice=d.payload.reply;
      record('care-reply',{...d.payload,by:ctx.actorId,start:ctx.startedAt});
    },6,'exclusive');
  localTask('collect-care','h6',i=>aidNear(i)&&assistance.notice==='take'&&assistance.assignee===i&&
       !assistance.transfer&&medicineLeft()&&roomFor(i)>=0.5,
    ctx=>apply([custody(chiefBottle,'Yeemik',ctx.actorId,'h6')]),
    ctx=>{assistance.collectedAt=ctx.startedAt;},
    18,'exclusive');
  localTask('care-local','potion',i=>aidNear(i)&&assistance.notice==='treat-here'&&
     !assistance.transfer&&medicineLeft()&&actor(i).hp<equipped(i).hp,
    ()=>apply([custody(chiefBottle,'Yeemik',null,'h6')]),
    ctx=>patientDose(ctx.actorId,'Yeemik','here',ctx.now),18,'exclusive');
  const hasSupply=id=>!!assistance.transfer&&!assistance.spent&&held(chiefBottle)===id;
  action('rescue-supply','potion',o=>{
    const id=o.actorId;
    if(!hasSupply(id)||!able(actor(id))||!treating||deal.care.use==='keep')return [];
    const t=treating.id;
    return treating.crew.includes(id)&&at(t)===at(id)&&!actor(t).hp&&!actor(t).dead?[{target:t}]:[];
  },ctx=>{
    const id=ctx.actorId,t=ctx.attempt.target;
    need(treating.id===t&&hasSupply(id)&&able(actor(id))&&at(t)===at(id),'lost contact');
    if(actor(t).hp||actor(t).dead)return no('patient changed');
    return apply([custody(chiefBottle,id,null,at(id))]);
  },{channel:'exclusive',duration:()=>deal.care.slow?12:6,onApply:ctx=>patientDose(ctx.attempt.target,ctx.actorId,'foot',ctx.now)});
