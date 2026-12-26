  // Receipt-only control. Access to V15 does not itself enable the
  // vent. Both patrols must actually be occupied for this entire gap.
  const routeToStand=rr.detour,privy=[];
  let gateSteps=0;
  const rightMoment=(o,id,when,where)=>o.actorId===id&&o.now===when&&o.visible.at===where&&briefed&&peered;
  const logPrivy=(ctx,d)=>privy.push([clock(),ctx.actorId,ctx.attempt.adapterId,at(ctx.actorId),armorHeld(),defense(),d.payload??null]);
  const bothStalls=()=>at(guide)==='V15'&&at(traveler)==='V15'&&able(guide)&&able(traveler)&&pos('loan-bag').holder===guide;
  action('meet-stalls',6,o=>routeToStand.trade&&rightMoment(o,guide,close,'V15')&&bothStalls()?[{}]:[],{
    sourceRef:book+'06b',resolve:()=>apply(),apply:logPrivy
  });
  action('unpack-at-stalls',6,o=>rightMoment(o,guide,close+6,'V15')&&bothStalls()&&
    privy.at(-1)?.[2]==='meet-stalls'&&armorHeld()==='loan-bag'?[{}]:[],{
    sourceRef:CARD,resolve:()=>({ok:true,apply:true,effects:[custody(suit,'V15','loan-bag',guide)]}),apply:logPrivy
  });
  action('give-at-stalls',6,o=>rightMoment(o,guide,close+12,'V15')&&bothStalls()&&
    armorHeld()===guide&&privy.at(-1)?.[2]==='unpack-at-stalls'?[{}]:[],{
    sourceRef:CARD,resolve:()=>({ok:true,apply:true,effects:[custody(suit,'V15',guide,traveler)]}),apply:logPrivy
  });
  action('dress-at-stalls',60,o=>rightMoment(o,traveler,close+18,'V15')&&
    !rr.ward&&!fitted&&armorHeld()===traveler&&privy.at(-1)?.[2]==='give-at-stalls'?[{}]:[],{
    sourceRef:CARD,resolve:()=>{need(armorHeld()===traveler,'armor lost');return apply();},
    apply(ctx,d){fitted=true;logPrivy(ctx,d);}
  });
  const completeStep=(ctx,d)=>{gateSteps++;logPrivy(ctx,d);};
  action('stage-aisle',6,o=>rightMoment(o,traveler,7470,'V15')&&!gateSteps?[{}]:[],{
    sourceRef:book+'06a',resolve:ctx=>{
      need(clearance&&defense()===rr.actualArmor&&pos('outer-1').holder===null,'no descent arrangement');
      return move(ctx,'north-turn');
    },apply:completeStep
  });
  let checksAtCorner=0;
  action('hide-at-turn',6,o=>rightMoment(o,traveler,7476+6*checksAtCorner,'north-turn')&&gateSteps===1?[{}]:[],{
    sourceRef:book+'029',resolve:()=>{
      const face=routeToStand.hide[checksAtCorner];
      need(Number.isInteger(face)&&face>0&&face<=20&&checksAtCorner<2,'no check');
      return {ok:true,apply:true,payload:{face,success:face+5>=15},effects:[]};
    },apply(ctx,d){
      checksAtCorner++;if(d.payload.success)gateSteps++;
      logPrivy(ctx,d);
    }
  });
  action('pass-aisle',6,o=>rightMoment(o,traveler,7488,'north-turn')&&gateSteps===2?[{}]:[],{
    sourceRef:book+'063',resolve:ctx=>{
      const check=routeToStand.climb[0],feet=routeToStand.budget;
      need(feet[0]===40+20*Number(check>=10)&&feet[0]<=60,'first climb');
      return {...move(ctx,'inner-wall'),payload:{check,feet:feet[0],dash:feet[0]>30}};
    },apply:completeStep
  });
  action('through-aperture',6,o=>rightMoment(o,traveler,7494,'inner-wall')&&gateSteps===3?[{}]:[],{
    sourceRef:book+'063',resolve:ctx=>{
      const faces=routeToStand.climb,fee=routeToStand.budget;
      need(faces.length===1+Number(faces[0]<10)&&faces.at(-1)>=10&&fee[1]===40+20*Number(faces.length===2)&&
        fee[1]<=60&&[20,25].includes(fee[2]),'invalid transit');
      return {...move(ctx,'vent'),payload:{check:faces[1]??null,feet:fee[1],dash:true}};
    },apply:completeStep
  });
