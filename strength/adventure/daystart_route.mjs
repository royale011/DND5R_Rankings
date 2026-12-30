// WDMM maps 22 and 23. These are conditional itineraries, not a claim
// that every party reaches the same staircase with the same possessions.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';
import {daybook,walk} from './daystart.mjs';

export const routes={
  hall:[['s',8],['s',15],['s',6],['s',2]],    // 19 south aisle, then west to 29
  spiral:[['s',4],['s',20]],  // approach, 50 ft descent at a reserved 2:1 run
  crypt:[['s',9],['s',9],['s',24]], // west from stair, south, east through 30b
  south:[['s',2],['s',7],['s',8],['s',1],['s',7]],    // southern edge of 31a through 35
  empty:[['s',13],['s',2],['s',7]], // 36a east door instead of the stairs
  lower:[['s',1],['s',1],['s',3],['s',6]], // through the door, N, W, N
  upper:[['d',3],['s',4]],    // from the safe square to the west passage
  riddle:[['s',12]]
};

export function approach({h,q,now,round,perform,m,armor}){
  const plan=q.road;
  const members=Object.fromEntries(h.party.actors.map(({id})=>[id,()=>m(id).actor]));
  const pc=id=>members[id]();
  const ids=Object.keys(members);
  const die=(size,...key)=>face(q.seed,size,'daystart',...key);
  const wisdom=ids.map(id=>die(20,'sleep',id));
  const passes=ids.map((id,i)=>wisdom[i]+pc(id).p.save[4]>=15);
  if(plan.camp==='36a' && !passes.every(Boolean)){
    return {status:'unresolved',reason:'prior-day-required',wisdom,passes};
  }
  const evidence=Object.fromEntries(ids.map(id=>[id,{source:'rest',witness:plan.camp,
    eligible:true,completed:true,benefited:true}]));
  const stock={
    offering:{owner:'wizard',left:Number(plan.item),origin:'WDMM16b.PotionOfInvisibility'},
    lamp:{owner:'warlock',left:10,origin:'XPHB.ScholarsPack'},
    patron:{owner:'warlock',left:1,origin:'XPHB.ContactPatron'}
  };
  const snapshot=()=>ids.map(id=>{
    const a=pc(id);
    return [id,a.hp,a.hd,a.slots.slice(),!!a.di,a.con||''];
  });
  const book=daybook({now,wait:h.waitOutside,members,evidence,stock,snapshot});
  const {pass,mark,use,check}=book;
  const stop=reason=>({...book.close('unresolved'),reason});
  const move=(key,pace=30)=>{
    const leg=walk(q.grid,routes[key],pace);
    pass(key,leg.moves*6,{...leg,pace});
  };
  const cast=(id,tag,rank)=>{
    const start=now();
    round(id,()=>perform(id,tag,x=>x.rank===rank));
    mark(tag,{id,rank,start});
  };
  const rogue=pc('rogue'),war=pc('warlock'),wiz=pc('wizard');
  for(const id of ids) {
    const a=pc(id);
    assert.ok(a.p.level===17 && a.p.hp===a.hp && a.hd===17 && a.p.speed>=30 && !a.con);
    assert.deepEqual(a.slots,a.p.slots);
  }
  assert.equal(h.opening().rite,'ready');
  assert.ok(h.kit('warlock').items.some(x=>x[0]==="Scholar's Pack"));
  assert.ok(h.kit('rogue').items.some(x=>x[0]==="Burglar's Pack"));
  assert.ok(h.baggage().find(x=>x.id==='wizard').mass+50<=h.kit('wizard').normal100);
  if(plan.camp==='36a')mark('far-realm',{wisdom,passes});
  // First activity after the accepted long rest. All other hands start as on the sheets.
  armor();
  assert.equal(wiz.slots[0],3);
  pass('armor',6);
  if(plan.camp==='19'){
    move('hall');pass('door-29',6);
    move('spiral');move('crypt');pass('door-31a',6);
    move('south');
  } else {assert.equal(plan.camp,'36a');move('empty');}
  pass('door-35',6);
  if(!plan.item)return stop('no-verified-offering');
  // In hand before touching. No second item is granted after payment.
  pass('draw',6);
  const touch=now();
  pass('request',6);
  use('offering','wizard','35');
  const open=now();
  assert.ok(open-touch<=10);
  const lead=plan.lead;
  const order=[lead,...ids.filter(id=>id!==lead)];
  const target=pc(lead);
  const rune={lead,card:plan.card,before:target.hp,slots:target.slots.slice()};
  use('lamp','warlock','library');
  pass('light',12);
  const lit=now();
  for (const [i,id] of order.entries()){
    pass('gate',6,{id});
    assert.ok(now()-open<=60);
    if(i)continue;
    if(plan.card==='restore'){
      // Halaster boon. Mage Armor has expended a recoverable slot,
      // so the no-slots resistance alternative is expressly unavailable.
      assert.equal(lead,'wizard');
      assert.equal(wiz.slots[0],3);
      for(let k=0;k<6;k++)wiz.slots[k]=wiz.p.slots[k];
      rune.returned=1;
    } else {
      const fire=plan.card==='fire';
      assert.ok(fire||plan.card==='force');
      const save=die(20,'save',plan.card),mod=target.p.save[fire?1:2];
      const dice=Array.from({length:fire?10:20},(_,j)=>die(fire?10:6,'damage',plan.card,j));
      const raw=dice.reduce((a,b)=>a+b,0),ok=save+mod>=22;
      assert.equal(target.p.cls,'Rogue');
      // Evasion applies to the Dexterity half save only, never Constitution.
      const loss=fire?(ok?0:Math.floor(raw/2)):(ok?Math.floor(raw/2):raw);
      target.hit(loss,null);
      Object.assign(rune,{save,mod,dice,raw,ok,loss});
    }
    rune.after=target.hp;
    assert.ok(target.hp>0);
    mark('rune',rune);
  }
  check('arrival');
  // Each check is paid, even a reliable one. Two lit walls, no spells
  // in the statue's room. The searcher has not read the GM map.
  const inspect=(tag,skill,n)=>{
    const floor=rogue.p.floor[skill]??1,mod=rogue.p.mod[skill];
    const rolls=[];
    for(let i=0;i<n;i++){
      const roll=die(20,tag,i);
      round('rogue',()=>perform('rogue',skill==='Perception'?'search-tile':'inspect-ward'));
      rolls.push([roll,Math.max(floor,roll)+mod]);
    }
    mark(tag,{floor,mod,rolls});
    return rolls.every(([,total])=>total>=20);
  };
  if(!inspect('frescoes','Perception',6))return stop('secret-door');
  pass('open-2',6);
  pass('test-gravity',6); // one loose ball bearing, observed rising into the room
  // A creature held down at the threshold is explicitly exempt from falling.
  // Cast from INSIDE 2. Nearby willing targets are still within touch.
  const depart=now();
  cast('warlock','library-flight',5);
  assert.equal(war.con,'Fly');
  mark('passengers',{ids:['warlock','rogue','wizard']});
  pass('shelves',6);
  if(!inspect('bookcases','Perception',4))return stop('second-door');
  pass('open-6a',6);
  if(!inspect('copper','Investigation',1))return stop('lightning');
  // The scout recognises the 20-foot square. Companions can be told
  // the route but do not inherit advantage on a save.
  pass('report',6);
  // The party can see the scout before separating. The western lane
  // is precisely the route just indicated. No extra light in 10b.
  const both=plan.flights===2;
  const cross=group=>{
    for(const id of group) {
      mark('cross',{id});
      // The marked route is clear even at ordinary speed with Dash.
      // End a turn inside the safe area, then leave the hall.
      for(const key of ['lower','upper']){
        const leg=walk(q.grid,routes[key],60);
        if(leg.moves!==1)return false;
        move(key,60);
      }
      pass('clear-mouth',6);
    }
    return true;
  };
  if(!cross(['rogue','wizard']))return stop('cannot-cross');
  if(both){
    // Return to the near threshold. Both first passengers have landed.
    // The last companion holds the caster down while they renew Fly.
    pass('back-to-2',6);
    war.con='';
    cast('warlock','library-flight',5);
    assert.equal(war.con,'Fly');
    mark('passengers',{ids:['warlock','cleric']});
    pass('second-wave',6);
  } else {
    assert.equal(plan.flights,1);
    // Sensitivity only. The hovering caster escorts the last person
    // along the short corridor with the pack rope. Never grant a fourth target.
    pass('back-to-2',6);
    pass('held-down',30);
  }
  if(!cross(['cleric','warlock']))return stop('cannot-cross');
  assert.ok(now()-depart<600);
  war.con='';
  mark('land');
  move('riddle');
  pass('riddle-mouth',6);
  check('at7');
  if(!plan.memory){
    use('patron','warlock','7');
    h.patron();
    mark('patron',{reply:plan.reply});
    if(plan.reply==='unclear'){
      if(!plan.query)return stop('riddle-unanswered');
      const who=pc('cleric').di?'cleric':'wizard';
      cast(who,'riddle-'+who,4);
      if(plan.query!=='clear')return stop('answer-ambiguous');
    }else assert.equal(plan.reply,'answer');
  } else mark('memory',{witness:'6.11'});
  if(plan.pause){
    h.applyFieldRest();
    mark('pause');
  }
  // Health is visible only now. No information from the forthcoming volley.
  if(plan.tend && pc('cleric').prepared.has('Cure Wounds') && rogue.p.hp-rogue.hp>=20){
    cast('cleric','tend-scout',rogue.p.hp-rogue.hp>=45?3:2);
  }
  if(plan.early){
    h.startRite();
    pass('rite-7',60);
    h.finishRite();
    assert.equal(h.opening().rite,'used');
  }
  round('warlock',()=>perform('warlock','extinguish'));
  mark('oil',{lit,burn:now()-lit});
  assert.ok(now()-lit<21600);
  const answerAt=now();
  pass('answer',6);
  for(const id of ids)pass('pillar-8',6,{id});
  assert.ok(now()-answerAt<=60 && now()<28800);
  check('at8');
  return {...book.close('continued'),receipts:h.opening(),muster:h.prep()};
}
