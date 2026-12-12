// Controlled 6.1 only. This referee owns geometry and private knowledge; the
// policy receives a projection, never the scene or the native world.
import {perform as civilPerform} from './controlled_civil.mjs';
import {choose,interviewQuestions} from './witness_trial_policy.mjs';

const FIXTURE='project:controlled-witness-v1';
const GAP='限本题的近处证词、指定传感位置及当面送达；未穷举其他语言、情报特性、施法来源和传递方法。';
const DEAD='Speak with Dead', CLAIR='Clairvoyance', EYE='Arcane Eye';
const KEY='routing glyph', COMMON='Common', DESK='registrar';
const equipmentKeys={[DEAD]:'witness-dead',[CLAIR]:'witness-clair',[EYE]:'witness-eye'};
const result=(observed,attempt,why,gap=GAP)=>({observed,attempt,why,gap});
const seconds=({number,unit})=>number*({action:6,minute:60,hour:3600}[unit]);
const lifetime=r=>seconds({number:r.duration[0].duration.amount,unit:r.duration[0].duration.type});
const feet=r=>r.range.distance.amount*(r.range.distance.type==='miles'?5280:1);
const itemName=rank=>`Spell Scroll (Level ${rank})`;
const samePrint=(p,r)=>p&&p.path+'#'+p.pointer===r.ref&&p.sha256===r.documentSha256;

export function equipment(rule,{kit,level}) {
  if(!kit||level<5||level>=17)return [];
  const scroll=spell=>{
    const rank=rule(spell).row.level, {ref,row}=rule(itemName(rank));
    if(row.source!=='XDMG'||row.spellScrollLevel!==rank)throw Error('unreviewed witness scroll');
    return {id:'exp:'+equipmentKeys[spell],uid:row.name+'|XDMG',label:row.name,kind:'spell-scroll',
      holder:'Wizard',scrollLevel:rank,spellUid:spell+'|XPHB',sourceRef:ref};
  };
  if(level>=11)return [scroll(DEAD),scroll(EYE)];
  const focus=rule(CLAIR).row.components.m;
  return [scroll(CLAIR),{id:'exp:witness-glass-eye',label:'glass eye',kind:'material',holder:'Wizard',
    componentText:focus.text,valueCp:focus.cost,sense:'sight',sourceRef:rule(CLAIR).ref}];
}

// A prior targeting, not just a successful conversation, starts the clock.
export function corpseBlock(body,{at,distance,reach,clear}) {
  if(!body.present||!clear||distance>reach)return '遗体不在可触及的施法路径和射程内';
  if(!body.mouth)return '遗体没有嘴';
  if(body.undeadAtDeath)return '死时是不死生物';
  if(body.lastTargetAt!==null&&at-body.lastTargetAt<10*86400)return '十天内已经被此法术指定';
  return null;
}

export function canExchange(a,b,open) {
  return open&&Math.abs(a.x-b.x)<=15&&a.speaks&&a.hears&&b.speaks&&b.hears&&a.language===b.language;
}

export function answerCorpse(session,{at,question,understood}) {
  if(at>=session.until)return {session,status:'expired'};
  if(session.asked>=5)return {session,status:'limit'};
  // Count attempted audible questions in this bounded interview. Neither
  // an unknown language nor context supplied by the caster creates memory.
  const next={...session,asked:session.asked+1};
  if(!understood)return {session:next,status:'no-language'};
  if((session.antagonistic||session.recognizesEnemy)&&question===KEY)return {session:next,status:'withheld'};
  const memory=session.memory.find(m=>m.key===question&&m.at<=session.diedAt);
  return memory?{session:next,status:'answered',memory}:{session:next,status:'unknown'};
}

function readScroll(w,id,spell) {
  const a=w.actor(id), {row}=w.rule(spell), rank=row.level, item=w.civil.read(equipmentKeys[spell]);
  const printed=w.rule(itemName(rank)), list=w.rule('witness list: '+spell);
  const state=w.member(id).io.snapshot().state;
  if(!w.able(id)||state.rageOn||item?.holder!==id||item.kind!=='spell-scroll'||item.quantity!==1||item.spellUid!==spell+'|XPHB'||
    item.scrollLevel!==rank||item.uid!==printed.row.name+'|XDMG'||item.sourceRef!==printed.ref||
    !list.row.class.some(c=>c.source==='XPHB'&&c.name===a.p.cls)||row.components.v&&!state.inventory.canSpeak||
    w.civil.free(id)<Number(!item.held)+Number(!!row.components.s))return null;
  // Maximum from class progression, not current unspent slots.
  return {item,rank,needsCheck:rank>state.maxSlots.findLastIndex(n=>n>0)+1,listRef:list.ref};
}

function glassEye(w,id) {
  const focus=w.civil.read('witness-glass-eye'), m=w.rule(CLAIR).row.components.m;
  return focus?.holder===id&&focus.kind==='material'&&focus.sense==='sight'&&
    focus.valueCp>=m.cost&&focus.componentText===m.text?focus:null;
}

function slotQuote(w,id,spell) {
  const r=w.rule(spell), duration=seconds(r.row.time[0]);
  // The native transaction also checks hands, V/S/M and available slots.
  if(spell===CLAIR&&!glassEye(w,id))return null;
  return w.options(id,spell,'slot').find(q=>{
    const c=q.ticket.cost;
    return samePrint(c.printRef,r)&&c.duration===duration&&c.channel===(duration===6?'main':'exclusive');
  })??null;
}

function slotOffer(w,id,spell) {
  if(slotQuote(w,id,spell))return true;
  // The previous turn's paid-slot flag can still appear in a snapshot here.
  // An offer is not payment: the actual turn always needs a fresh quote.
  const m=w.member(id), {state:s}=m.io.snapshot(), r=w.rule(spell);
  return s.slotTurn&&s.prepared.includes(spell)&&s.slots.some((n,i)=>n>0&&i+1>=r.row.level)&&
    (spell!==CLAIR||!!glassEye(w,id))&&m.sourceInventory.some(g=>g.resource===spell&&g.families?.includes('slot')&&samePrint(g.printRef,r));
}

function activate(c,offer,target,valid,impact) {
  const {w}=c, {id,spell,route}=offer, scroll=route==='scroll';
  const a=w.actor(id), r=w.rule(spell), duration=seconds(r.row.time[0]), long=duration>6;
  const concentrated=!!r.row.duration[0].concentration, marker='witness-casting:'+spell;
  const quote=()=>scroll?readScroll(w,id,spell):slotQuote(w,id,spell);
  if(!valid()||((long||concentrated)&&a.con))return 'no-route';
  const started=w.at();let worked=0, paid=false, cast=false, drew=false;
  function pay(q) {
    if(!q)return false;
    if(!scroll) {
      if(!w.member(id).io.commit(q.req,q.ticket))return false;
      const focus=spell===CLAIR?glassEye(w,id):null;
      w.emit('payment',{id,spell,rank:q.ticket.cost.rank,route,channel:q.ticket.cost.channel,slots:a.slots,source:r.ref,
        ...(focus?{focus:focus.id,valueCp:focus.valueCp,consumed:false}:{})});
      paid=true;return true;
    }
    const castOK=!q.needsCheck||w.rollCheck(id,'Spellcasting Ability',a.p.cls==='Wizard'?3:4,10+q.rank,'read witness scroll');
    if(!w.civil.update(equipmentKeys[spell],id,item=>{item.alive=false;item.held=false;}))return false;
    w.emit('item-debit',{id,spell,item:q.item.id,remaining:0,cast:castOK,source:q.item.sourceRef,list:q.listRef});
    w.emit('payment',{id,spell,rank:q.rank,route,item:q.item.id,slots:a.slots,material:'scroll-exemption',source:r.ref});
    paid=true;return castOK;
  }
  for(let i=0;i<duration/6;i++) {
    let acted=false;
    w.round({[id]:()=>{
      if(!valid()||long&&((i===0&&a.con)||(i>0&&a.con!==marker)))return;
      const q=quote();
      if(!q||!w.useMain(id,long?'Magic: witness casting':'Magic: '+spell,{spell,target,source:w.rule('witness Magic').ref}))return;
      if(scroll&&!q.item.held) {
        if(!w.civil.update(equipmentKeys[spell],id,item=>{item.held=true;}))return;
        drew=true;w.emit('witness-scroll-in-hand',{id,item:q.item.id});
      }
      if(long&&i===0)a.con=marker;
      acted=true;worked+=6;
      if(worked===duration)cast=pay(quote());
      if(!long&&cast)impact(w.at());
    }},()=>{
      // Real controlled damage and concentration save, not a scripted loss.
      if(acted&&long&&c.jolt&&worked===120)w.hit(id,2,'loose bell-housing');
    });
    if(!acted||long&&a.con!==marker)break;
  }
  if(a.con===marker)a.con='';
  if(worked)w.emit('witness-casting',{id,spell,route,started,worked,required:duration,paid,cast,source:r.ref});
  if(!paid) {
    // Don't stow an interrupted reader's unspent scroll without an action.
    if(drew)w.emit('witness-scroll-retained',{id,item:'exp:'+equipmentKeys[spell]});
    return worked?'interrupted':'no-route';
  }
  if(cast&&long)impact(w.at());
  return 'performed'; // Also covers a failed check with the scroll spent.
}

function fixture(w,tier,option) {
  const origin=w.s(w.subject).x, alt=option==='alternate', structural=w.variant==='structural';
  const near=tier===2?origin+1320:origin+145;
  const publicSite=tier===2?{x:near,obvious:true,description:'封闭钟廊中可指明的窗后位置'}:
    {creation:origin+25,grille:origin+35,description:'屋顶通气孔和内侧巡检廊'};
  const person={id:'dock-watch',x:origin+20,language:COMMON,hears:true,speaks:true,present:tier===2&&alt};
  const body={id:'mortuary-watch',x:origin+20,language:COMMON,hears:true,speaks:true,present:tier===3&&!alt,
    mouth:true,undeadAtDeath:false,lastTargetAt:null};
  const desk={id:DESK,x:origin+10,language:COMMON,hears:true,speaks:true};
  const mark=w.dice.die(6), memory=[], received=new Map();
  const observe=(observer,view,{clear,range,light=true,darkvision=0})=>{
    const d=Math.abs(view.x-observer.x);
    if(!clear||d>range||!light&&d>darkvision)return null;
    const fact={key:KEY,glyph:mark,at:w.at(),from:view.id};
    w.emit('witness-observed',{who:observer.id,...fact,x:observer.x});return fact;
  };
  const localPanel={id:'quay semaphore',x:origin+27}, farPanel={id:'inspection board',x:near};
  w.emit('witness-world-mark',{source:FIXTURE,glyph:mark,local:localPanel.x,remote:near});
  // The local display flashes inside the guard's hooded viewing port, then
  // goes dark. In this fixture the PC arrival area cannot see into that hood.
  const witness=person.present?person:body.present?body:null;
  if(witness) {
    const clear=Math.abs(witness.x-(origin+20))<=3&&(tier===3||!structural);
    const fact=observe(witness,localPanel,{clear,range:30});
    if(fact)memory.push(fact);
    memory.push({key:'station',value:'quay watch',at:w.at(),from:witness.id});
  }
  const diedAt=body.present?w.at():null;
  if(body.present)w.emit('witness-death',{whose:body.id,x:body.x,source:FIXTURE});
  const retain=(id,fact,via,from)=>{
    if(!fact||fact.key!==KEY)return;
    received.set(id,fact);w.emit('witness-received',{id,glyph:fact.glyph,via,from});
  };
  const liveActor=id=>({id,x:w.s(id).x,language:COMMON,hears:w.able(id),speaks:w.member(id).io.snapshot().state.inventory.canSpeak});
  const step=(id,x,range)=>Math.abs(w.s(id).x-x)<=range||w.walk(id,x-Math.sign(x-w.s(id).x)*range);
  const visit=(id,x,range,fn)=>{
    for(let i=0;i<4;i++) {
      let reached=false;
      w.round({[id]:()=>{if(step(id,x,range)){reached=true;fn();}}});
      if(reached||!w.able(id))return reached;
    }
    return false;
  };
  const report=id=>{
    if(received.has(id))visit(id,desk.x,15,()=>{
      if(!canExchange(liveActor(id),desk,true)||!w.useMain(id,'register witnessed glyph',{to:DESK}))return;
      retain(DESK,received.get(id),'spoken report',id);
    });
    return received.get(DESK)?.glyph===mark;
  };
  return {w,structural,origin,publicSite,person,body,diedAt,memory,observe,farPanel,retain,liveActor,visit,report,
    jolt:tier===2&&structural&&!alt};
}

function interview(c,{id}) {
  const {w,person}=c;
  let acted=false;
  c.visit(id,person.x,15,()=>{
    if(!canExchange(c.liveActor(id),person,true)||!w.useMain(id,'Influence',{target:person.id,source:w.rule('witness Influence').ref}))return;
    acted=true;
    // The dock watch wants to assist whether or not they saw the display.
    w.emit('witness-answer',{speaker:person.id,status:c.memory.some(m=>m.key===KEY)?'answered':'unknown',willing:true});
    c.retain(id,c.memory.find(m=>m.key===KEY),'living testimony',person.id);
  });
  return acted?'performed':'no-opportunity';
}

function dead(c,offer) {
  const {w,body}=c, {id}=offer, r=w.rule(DEAD).row, reach=feet(r);
  const eligible=()=>!corpseBlock(body,{at:w.at(),distance:Math.abs(body.x-w.s(id).x),reach,clear:true});
  if(!eligible()&&!c.visit(id,body.x,reach,()=>{}))return 'no-opportunity';
  let session;
  const attempt=activate(c,offer,body.id,eligible,at=>{
    body.lastTargetAt=at;
    session={until:at+lifetime(r),diedAt:c.diedAt,asked:0,memory:c.memory,
      antagonistic:false,recognizesEnemy:c.structural};
    w.emit('witness-animation',{id,corpse:body.id,until:session.until,limit:5,source:w.rule(DEAD).ref});
  });
  if(!session)return attempt;
  for(const question of interviewQuestions({brief:KEY})) {
    w.round({[id]:()=>{
      const speaker=c.liveActor(id);
      if(!speaker.speaks||Math.abs(speaker.x-body.x)>15||!w.useMain(id,'interview corpse',{body:body.id,question}))return;
      const answer=answerCorpse(session,{at:w.at(),question,understood:canExchange(speaker,body,true)});
      session=answer.session;
      w.emit('witness-answer',{speaker:body.id,to:id,question,status:answer.status,asked:session.asked,until:session.until});
      c.retain(id,answer.memory,'corpse testimony',body.id);
    }});
  }
  return attempt;
}

function remote(c,offer) {
  const {w,publicSite:site,farPanel}=c, {id,spell}=offer, r=w.rule(spell).row;
  const eye=spell===EYE, initial=eye?site.creation:site.x, a=w.actor(id);
  const valid=()=>Math.abs(w.s(id).x-initial)<=feet(r)&&(eye?w.s(id).x<=site.grille:site.obvious);
  let sensor=null;
  const attempt=activate(c,offer,initial,valid,at=>{
    sensor={id:spell,x:initial,until:at+lifetime(r)};a.con=spell;
    w.fillFocus(id,spell,[id],lifetime(r));
    w.emit('witness-sensor',{caster:id,spell,x:initial,until:sensor.until,sense:'sight',source:w.rule(spell).ref});
  });
  if(!sensor)return attempt;
  const active=()=>w.able(id)&&a.con===spell&&w.at()<sensor.until;
  const clear=()=>eye?sensor.x>c.origin+65:!c.structural;
  // Dark glyph shape, not hue. Arcane Eye's printed Darkvision is 30 feet.
  const look=()=>active()?c.observe(sensor,farPanel,{clear:clear(),range:30,light:!eye,darkvision:eye?30:0}):null;
  let fact=look();
  if(eye) {
    const gates=[{x:site.grille,inches:2},{x:c.origin+65,inches:c.structural?0.5:2}];
    // Fixed scouting direction along the vent. Only an actual observation
    // or collision changes the search, not knowledge of the hidden board.
    for(let i=0;i<4&&active()&&!fact;i++) {
      let blocked=false;
      w.round({[id]:()=>{
        if(!active()||!a.bonus)return;
        const from=sensor.x, to=from+30;
        const gate=gates.find(g=>from<g.x&&to>=g.x&&g.inches<1);
        a.bonus=false;sensor.x=gate?gate.x-1:to;blocked=!!gate;
        w.emit('witness-eye-motion',{id,from,to:sensor.x,channel:'bonus',blocked,openingInches:gate?.inches??null,source:w.rule('witness Bonus Action').ref});
      }});
      fact=look();if(blocked)break;
    }
  }
  if(!active())return 'interrupted';
  w.emit('witness-sight',{id,spell,x:sensor.x,clear:clear(),seen:!!fact,...(eye?{source:w.rule('witness Darkvision').ref}:{})});
  c.retain(id,fact,'sensor to caster',spell);return attempt;
}

function middle(w,tier,option) {
  const c=fixture(w,tier,option), spell=tier===2?CLAIR:EYE, offers=[], unsupported=[];
  const add=fields=>offers.push({id:'option-'+offers.length,...fields});
  const spellOffers=(id,name,method,reachable)=>{
    const a=w.actor(id), row=w.rule(name).row;
    const safe=!row.duration[0].concentration||!a.con;
    add({actor:id,method,route:'slot',available:safe&&slotOffer(w,id,name),reachable,spell:name});
    add({actor:id,method,route:'scroll',available:safe&&!!readScroll(w,id,name),reachable,spell:name});
    if(!reachable)return;
    const feature=name===DEAD?'Whispers of the Grave':name===EYE?'Visions of Distant Realms':null;
    for(const g of w.member(id).sourceInventory) {
      // A generic slot grant also advertises the ritual payment interface.
      // Only a printing with the Ritual tag actually opens that route.
      const other=g.families?.some(f=>f!=='slot'&&(f!=='ritual'||row.meta?.ritual===true));
      if(g.resource===name&&(g.basis==='whispers'||other))
        unsupported.push({id,spell:name,source:g.ruleRef??g.sourceRef});
      else if(feature&&g.resource===feature)unsupported.push({id,spell:name,source:w.rule('witness '+feature).ref});
    }
    if(name!==EYE&&w.features(id,'Divine Intervention')) {
      // This parent opens without explicit intervention usage history.
      // The feature is real; a guaranteed use is not inferred.
      unsupported.push({id,spell:name,source:w.rule('witness Divine Intervention').ref});
    }
  };
  for(const id of w.acting.filter(w.able)) {
    add({actor:id,method:'interview',route:'speech',available:c.person.present,reachable:c.person.present});
    if(tier===3)spellOffers(id,DEAD,'corpse',!corpseBlock(c.body,{at:w.at(),distance:0,reach:feet(w.rule(DEAD).row),clear:true}));
    const start=tier===2?c.publicSite.x:c.publicSite.creation, x=w.s(id).x;
    spellOffers(id,spell,tier===2?'clairvoyance':'eye',Math.abs(start-x)<=feet(w.rule(spell).row)&&
      (tier===2?c.publicSite.obvious:x<=c.publicSite.grille));
  }
  const view={site:c.publicSite,notice:{living:c.person.present,mortuaryReleased:c.body.present},offers};
  const declared=choose(view);w.emit('witness-intent',{view,declared,source:FIXTURE});
  const picked=offers.find(o=>o.id===declared);
  if(!picked) {
    if(unsupported.length) {
      w.emit('witness-unbound-access',{paths:unsupported});
      return result(null,'unimplemented','有相关特性记录，但本场没有绑定这些付款或使用史。');
    }
    return offers.some(o=>o.available)?result(null,'no-opportunity','有可用办法，但当前没有适用射程、位置或见证对象。'):
      result(null,'no-route','现有人员、准备和实物中没有可执行的本题付款或问询路线。');
  }
  const use={...picked,id:picked.actor};
  const attempt=picked.method==='interview'?interview(c,use):picked.method==='corpse'?dead(c,use):remote(c,use);
  if(attempt==='interrupted')return result(null,attempt,'长时施法或传感专注中断，未完成该次观察。');
  if(attempt==='no-opportunity')return result(null,attempt,'原操作者未能到达或建立合法通信。');
  if(attempt==='no-route')return result(null,attempt,'实际动作开始前未通过目标或付款复验。');
  const observed=c.report(picked.actor);
  return result(observed,'performed',observed?'登记人确实收到来自实际目击或传感的正确路标。':
    '执行了本次路线，但没有把正确且可核对的路标送达登记人。');
}

export function perform(w,{tier,option,scenario}) {
  if(scenario!=='6.1'||![1,2,3,4].includes(tier))return result(null,'unimplemented','本插件仅处理四阶的 6.1 受控题。');
  if(tier===2||tier===3)return middle(w,tier,option);
  // Preserve civil events, time and observed (even T1's false with no cast).
  const start=w.log.length, r=civilPerform(w,scenario,tier,option), events=w.log.slice(start);
  const active=events.some(e=>e.kind==='payment'||e.kind==='item-cast');
  const interrupted=tier===4&&events.some(e=>e.kind==='action'&&e.spell==='Scrying');
  return {...r,attempt:active?'performed':interrupted?'interrupted':'no-route',
    gap:tier===1?'沿用动物目击和现有传话；其他动物、使魔与交流未穷举。':'沿用亲访地点探知；生物目标、敌方反制和其他高阶路线未穷举。'};
}
