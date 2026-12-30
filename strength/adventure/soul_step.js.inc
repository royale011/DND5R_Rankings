  let cleared=false,armed=null,spentCross=false,ticket=null;
  ordinary('confirm-shelter',REF,o=>paid&&!cleared&&o.actorId===rescuer&&at(rescuer)==='gatehouse'&&syrannaAvailable?[{}]:[],
    ()=>yes(),()=>{
      // A promise of containment is not a second chance to interrogate Phaia.
      cleared=proposal.confirmed&&at('phaia')==='gatehouse';
      notes('shelter',{cleared,called:true});
    },{kind:'exclusive',duration:6});
  ordinary('prepare-step',REF,o=>o.actorId===funeral&&at(funeral)==='g33-rim'&&bound&&
    !armed&&body(funeral).react&&body(funeral).p.speed>=5&&channel(funeral,'main')?[{}]:[],
    ()=>yes(),()=>{
      armed={at:clock(),turn:current(funeral).id};
      notes('step-ready',{...armed,gate:'g33',to:'g31'});
    });
  ordinary('step-through',ref('black-gates'),o=>{
    if(o.actorId!==funeral||!ticket||!armed||spentCross||!body(funeral).react||
      !channel(funeral,'reaction')||current(funeral)?.id!==armed.turn||at(funeral)!=='g33-rim'||
      at(rescuer)!=='g33-rim'||!turnLease||turnLease.actorId!==rescuer||clock()>=armed.at+6)return [];
    return gates.portals().filter(p=>p.active&&p.creator===rescuer&&p.from==='g33'&&p.to==='g31'&&
      p.createdAt===clock()&&p.createdAt>=armed.at&&full.visible(funeral,rescuer)&&
      !gates.crossing(funeral,p.id,'g33').blocked).map(p=>({portal:p.id,opportunityId:ticket,channel:'reaction'}));
  },ctx=>{
    need(ctx.opportunity?.id===ticket,'wrong gate trigger');
    const leg=gates.crossing(funeral,ctx.attempt.portal,'g33');
    need(leg.landing==='g31-rim'&&!leg.blocked&&!leg.applyOnArrival&&body(funeral).p.speed>=5,'no landing');
    return yes([moveEffect([funeral],'g33-rim',leg.landing,'teleport')],{leg});
  },(ctx,{payload})=>{
     body(funeral).react=false;spentCross=true;
     notes('step-used',{actor:funeral,feet:5,opportunity:ctx.opportunity.id,portal:payload.leg.portal,turn:armed.turn});
     queue.push({event:'approach-arrival',actor:funeral,route:payload.leg});
  },{kind:'reaction'});
