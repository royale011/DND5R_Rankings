  // The bay and its two approaches already exist on the session map.
  // The officer at the gala is not a custodian of the party's kit.
  const planName=rr.storage.method, visit=rr.storage.visit;
  const park=planName==='cache';
  const suit='studded', porter='supply-worker', stepsInBay=[],contacts=[];
  const armorHeld=()=>pos(suit).holder;
  const wearing=()=>fitted && armorHeld()===traveler;
  let fitted=false,lastLook=null,contact=null,heard=null,threshold=false;
  gear.push({kind:'item',id:suit,holder:'loan-bag'},
            {kind:'passenger',id:porter,zone:visit?.from??'ore'});
  const saw=(kind,who)=>stepsInBay.push([clock(),kind,who]);
  const meet=(kind,who)=>{
    contacts.push([clock(),kind,who]);
    if(visit.notices==='people' && !contact){
      contact={at:clock(),who,kind};
      encounter??={at:clock(),actors:[who],status:'staff-contact',sourceRef:book+'069',
          reason:'observed in the passage; staff response still open'};
    }
  };
  const record=(ctx,d)=>{
    const op=ctx.attempt.adapterId;
    saw(op,ctx.actorId);
    if(op==='check-shift')heard=d.payload;
    if(op==='examine-bay'){
      lastLook={at:clock(),busy:d.payload.busy};
      saw(d.payload.busy?'occupied':'quiet',ctx.actorId);
    }
    if(op==='fit-suit')fitted=true;
    if(op==='enter-bay'&&(at(porter)==='bay'||threshold))meet('entrant',ctx.actorId);
  };
  if(visit){
    const {from,arrival,stay,notices}=visit;
    need(['gallery','ore'].includes(from)&&['supplies','loose','people'].includes(notices)
       &&Number.isSafeInteger(arrival)&&arrival>0&&stay>=12&&arrival+stay<7506,'unregistered visit');
    world('bay-arrival',CARD,ctx=>{
      need(at(porter)===from,'wrong approach');
      const full=at(guide)==='bay'&&at(traveler)==='bay';
      return {ok:true,apply:true,effects:full?[]:[transfer(ctx,porter,'bay')],payload:{full}};
    },(ctx,d)=>{
      threshold=d.payload.full;
      saw(threshold?'threshold':'fetch',from);
      for(const who of [traveler,guide])if(at(who)==='bay')meet('present',who);
    });
    world('collect-property',CARD,ctx=>{
      if(threshold)return {ok:true,apply:true,payload:{found:false,waiting:true}};
      need(at(porter)==='bay','worker has left');
      const found=notices!=='supplies' && at(suit)==='bay' && armorHeld()===null &&
        at(guide)!=='bay' && at(traveler)!=='bay';
      return {ok:true,apply:true,effects:found?[custody(suit,'bay',null,porter)]:[],payload:{found}};
    },(ctx,d)=>saw(d.payload.waiting?'waiting':d.payload.found?'collected':'supplies',porter));
    world('bay-leave',CARD,ctx=>{
      if(threshold)return {ok:true,apply:true,effects:[]};
      need(at(porter)==='bay','no visit');
      return {ok:true,apply:true,effects:[transfer(ctx,porter,from)]};
    },()=>{threshold=false;saw('departed',from);});
    timed(arrival,'bay-arrival',CARD);
    timed(arrival+6,'collect-property',CARD);
    timed(arrival+stay,'bay-leave',CARD);
  }
  const within=(id)=>at(id)==='bay'&&actualDoor(id)&&able(id);
  const beforeClose=o=>o.now+6<close;
  action('check-shift',6,o=>o.actorId===traveler&&o.visible.at==='gallery'&&
      at(guide)==='gallery'&&actualDoor(guide)&&actualDoor(traveler)&&briefed&&
      o.now===close-300&&!heard?[{}]:[],{sourceRef:CARD,
    resolve:()=>({ok:true,apply:true,payload:rr.storage.notice??{until:null}}),apply:record});
  action('examine-bay',6,o=>o.actorId===traveler&&o.visible.at==='gallery'&&
    beforeClose(o)&&actualDoor(traveler)&&briefed?[{}]:[],{sourceRef:book+'069',
    resolve:()=>({ok:true,apply:true,payload:{busy:threshold||at(porter)==='bay'}}),apply:record});
  action('enter-bay',6,o=>[guide,traveler].includes(o.actorId)&&o.visible.at==='gallery'&&
    beforeClose(o)&&actualDoor(o.actorId)&&briefed?[{}]:[],{
    sourceRef:book+'02a',resolve:ctx=>move(ctx,'bay'),apply(ctx,d){onMove(ctx,d);record(ctx,d);}});
  action('fetch-suit',6,o=>o.actorId===guide&&within(guide)&&beforeClose(o)&&
    at('loan-bag')==='bay'&&pos('loan-bag').holder===guide&&armorHeld()==='loan-bag'?[{}]:[],{
    sourceRef:CARD,resolve:()=>({ok:true,apply:true,effects:[custody(suit,'bay','loan-bag',guide)]}),apply:record});
  action('hand-suit',6,o=>o.actorId===guide&&within(guide)&&within(traveler)&&
     beforeClose(o)&&armorHeld()===guide?[{}]:[],{
    sourceRef:CARD,resolve:()=>({ok:true,apply:true,effects:[custody(suit,'bay',guide,traveler)]}),apply:record});
  action('stage-suit',6,o=>o.actorId===guide&&within(guide)&&beforeClose(o)&&
      armorHeld()===guide?[{}]:[],{
    sourceRef:CARD,resolve:()=>({ok:true,apply:true,effects:[custody(suit,'bay',guide,null)]}),apply:record});
  action('leave-bay',6,o=>o.actorId===guide&&within(guide)&&beforeClose(o)&&armorHeld()!==guide?[{}]:[],{
    sourceRef:book+'069',resolve:ctx=>move(ctx,'gallery'),apply(ctx,d){onMove(ctx,d);record(ctx,d);}});
  action('tell-site',6,o=>o.actorId===guide&&o.visible.at==='gallery'&&beforeClose(o)&&
    at(traveler)==='gallery'&&actualDoor(traveler)?[{}]:[],{sourceRef:CARD,resolve:apply,apply:record});
  action('take-post',60,o=>o.actorId===guide&&o.visible.at==='gallery'&&briefed&&
    actualDoor(guide)&&o.now+60<close?[{}]:[],{
    sourceRef:book+'02a',resolve:ctx=>move(ctx,'V15'),apply:record});
  action('recover-suit',6,o=>o.actorId===traveler&&within(traveler)&&o.now>=close&&
    park?[{}]:[],{sourceRef:CARD,resolve:()=>{
      const found=armorHeld()===null && at(suit)==='bay';
      return {ok:true,apply:true,effects:found?[custody(suit,'bay',null,traveler)]:[],payload:{found}};
    },apply(ctx,d){record(ctx,d);saw(d.payload.found?'recovered':'absent',traveler);}});
  action('fit-suit',60,o=>o.actorId===traveler&&within(traveler)&&o.now>=close&&
    !rr.ward&&!fitted&&armorHeld()===traveler?[{}]:[],{
    sourceRef:CARD,resolve:()=>{need(within(traveler)&&armorHeld()===traveler,'lost armor');return apply();},apply:record});
  const defense=()=>{
    need(!rr.ward||!fitted,'overlapping formulas');
    return (rr.ward?13:wearing()?12:10)+pc.p.stat[1];
  };
  const storage=()=>({events:stepsInBay,contacts,contact,at:pos(suit),porter:pos(porter),
                     fitted,armor:defense(),lastLook,heard});
