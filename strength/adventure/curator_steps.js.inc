  let readAt=null,openedAt=null;
  const keyInHand=()=>routeToStand.holder===traveler&&routeToStand.key&&routeToStand.passCard;
  action('read-roster',60,o=>routeToStand.study&&readAt===null&&o.now>=close&&o.now+60<=7470&&
    rightMoment(o,traveler,o.now,'V15')&&keyInHand()&&routeToStand.map?[{}]:[],{
    sourceRef:book+'029',resolve:()=>apply(),
    apply(ctx,d){readAt=clock();logPrivy(ctx,d);}
  });
  let attempts=0;
  action('hide-before-door',6,o=>rightMoment(o,traveler,7476+6*attempts,'north-turn')&&
    gateSteps===1&&attempts<2?[{}]:[],{
    sourceRef:book+'029',resolve:()=>{
      const [a,b]=routeToStand.pairs[attempts],use=routeToStand.study;
      need((readAt!==null)===use&&(!use||readAt<=7470),'unearned study');
      need([a,b].every(Number.isInteger)&&a>0&&a<=20&&(use?b>0&&b<=20:b===0),'stealth dice');
      return {ok:true,apply:true,payload:{a,b,success:Math.max(a,b)+5>=15},effects:[]};
    },apply(ctx,d){
      attempts++;if(d.payload.success)gateSteps++;logPrivy(ctx,d);
    }
  });
  action('unlock-gallery',6,o=>rightMoment(o,traveler,7494,'north-turn')&&
    gateSteps===2&&keyInHand()&&attempts===routeToStand.pairs.length?[{}]:[],{
    sourceRef:book+'02f',resolve:ctx=>{
      need(routeToStand.budget[0]===30&&routeToStand.post==='pedestal'&&openedAt===null,'wrong approach');
      return {...move(ctx,'west-lock'),payload:{feet:30,key:true,pass:true}};
    },apply(ctx,d){openedAt=clock();completeStep(ctx,d);}
  });
