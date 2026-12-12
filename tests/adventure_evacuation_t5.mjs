import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
const lib=n=>import(pathToFileURL(process.argv[2]+'/'+n+'.mjs'));
const {openT5}=await lib('evacuation_t5'), {choose}=await lib('evacuation_t5_policy');
const roster=Array.from({length:1000},(_,i)=>'column-'+String(i+1).padStart(4,'0'));
const guards=['wizard','rogue','warlock','cleric'];
function start(opts){
  const episode=openT5(opts),{control}=episode,a=episode.authority,s=a.session;
  const events=(adapterId,type)=>s.audit().filter(e=>e.adapterId===adapterId&&e.type===type);
  const advance=n=>a.advance(s.now+n);
  function begin(id,kind,detail={}){
    a.window();const c=control(id),h=c.candidates().find(h=>h.kind===kind&&Object.entries(detail).every(([k,v])=>h[k]===v));
    assert.ok(h,`no ${kind} for ${id} at ${s.now}`);return c.execute(h);
  }
  function act(id,kind,detail={},type='completion'){
    const {actionId,due}=begin(id,kind,detail);a.advance(due);
    const e=s.audit().findLast(e=>e.actionId===actionId);assert.equal(e.type,type,e.reason);return e;
  }
  function demand(id='wizard'){const e=act(id,'hail');assert.equal(e.channel,'main');assert.equal(e.elapsed,6);advance(1);assert.equal(a.inspect().price,500);}
  function promise(){demand();act('rogue','promise-dragon');advance(2);assert.ok(a.inspect().debt.outstanding);}
  function descend(id,i){const e=act(id,'descend',{track:i});return e.startedAt+e.occupancy;}
  function landing(id){act(id,'cross');advance(1);}
  function finish(main){a.advance(opts?.deadline??88000);const r=a.contract();assert.equal(r.status,'incomplete');assert.equal(r.scorable,false);assert.equal(r.value,null);
    const [g,m]=r.parts;assert.deepEqual(g.weight,[55,1]);assert.equal(g.value,null);assert.deepEqual(m.weight,[45,1]);assert.equal(m.value,main,JSON.stringify(m));}
  return {a,s,control,events,advance,begin,act,demand,promise,descend,landing,finish};
}

test('同一名册：许诺→神回话→开且抑制→8落地→5入营→4→5；真实合同无整题值',()=>{
  const t=start(),{a,s,act,advance,events}=t;
  assert.deepEqual(s.verificationHeader().groups['main-column'],roster);
  assert.deepEqual(s.verificationHeader().times,{'evacuation-start':0});assert.equal(events('order','world')[0].at,0);
  const before=a.party.actors.map(m=>m.io.snapshot().state);
  for(const m of a.party.actors){assert.equal(m.actor.p.level,17);assert.ok(s.ownsActorIO(m.id,m.io));assert.ok(guards.includes(m.id));assert.equal(m.actor.hp,m.actor.p.hp-3);}
  t.demand('cleric');act('warlock','promise-dragon');assert.equal(a.inspect().debt,null);advance(1);
  const accepted=a.inspect();assert.equal(accepted.debt.debtor,'warlock');assert.equal(accepted.debt.creditor,'Gzemnid');assert.equal(accepted.open,false);
  advance(1);const opened=a.inspect();assert.equal(opened.until,s.now+600);assert.ok(opened.open&&opened.suppressed);assert.equal(opened.eaten.length,0);
  const arriv=[t.descend('rogue',0),t.descend('wizard',1)];assert.equal(arriv[0],arriv[1]);assert.ok(arriv[0]>s.now+6);a.advance(arriv[0]);
  for(const id of ['rogue','wizard'])t.landing(id);
  const land=events('install-landing','world');assert.deepEqual(land.flatMap(e=>e.changes.map(c=>c.id)).filter(x=>x.startsWith('column')),roster.slice(0,8));
  assert.equal(new Set(land.flatMap(e=>e.information[0].files.map(f=>f.across))).size,10);
  assert.deepEqual(a.inspect().accepted.delivered,[]);
  for(const id of ['rogue','wizard']){const walk=act(id,'walk-to-line');assert.equal(walk.information[0].feet,30);act(id,'request-entry');}
  const st=a.inspect();assert.equal(st.position.length,1000);assert.equal(new Set(st.position.map(p=>p.id)).size,1000);
  assert.ok(st.position.every(p=>p.alive));assert.deepEqual(st.accepted.delivered,roster.slice(0,5));assert.deepEqual(st.refused,roster.slice(5,8));
  for(const id of roster.slice(0,8)){
    const history=s.audit().flatMap(e=>(e.changes??[]).filter(c=>c.id===id).map(c=>[e.at,e.adapterId,c.from,c.at]));
    const steps=['descend','reach-sill','cross','install-landing','walk-to-line',...(st.accepted.delivered.includes(id)?['request-entry']:[])];
    assert.deepEqual(history.map(x=>x[1]),steps);assert.ok(history.slice(1).every(([at,,from],i)=>at>history[i][0]&&history[i][3]===from));
  }
  act('rogue','leave-camp',{target:roster[0]});assert.equal(a.inspect().accepted.delivered.length,4);
  act('rogue','request-reentry',{target:roster[0]});assert.deepEqual(a.inspect().firstAdmissions,st.firstAdmissions);
  assert.deepEqual(a.inspect().accepted.delivered,roster.slice(0,5));t.finish(.005);assert.ok(a.inspect().debt.outstanding);assert.equal(a.inspect().open,false);
  a.party.actors.forEach((m,i)=>{const st=m.io.snapshot().state;assert.equal(st.hp,before[i].hp);assert.deepEqual(st.slots,before[i].slots);assert.deepEqual(st.inventory,before[i].inventory);});
});

for(const [id,price,face] of [['wizard',500,19],['warlock',250,19]])test(`真实DC20检定后另行接受并吞食 ${price} 个不同ID`,()=>{
  const t=start({seed:924}),{a,act,advance,s}=t;t.demand('rogue');const e=act(id,'bargain'),r=e.information[0];
  assert.equal(r.dc,20);assert.deepEqual(r.faces,[face]);assert.equal(r.modifier,a.party.actors.find(m=>m.id===id).actor.p.mod.Persuasion);
  assert.equal(r.total,r.modifier+face);assert.equal(r.success,price===250);
  assert.equal(a.inspect().price,price);assert.equal(a.inspect().agreement,null);assert.deepEqual(a.inspect().eaten,[]);
  act('cleric','accept-price');advance(1);const deal=a.inspect();assert.equal(deal.agreement.price,price);assert.ok(!deal.open&&!deal.suppressed);assert.equal(deal.eaten.length,0);
  advance(6);assert.equal(a.inspect().eaten.length,25);assert.equal(a.inspect().open,false);
  advance(6*(price/25-1));assert.equal(a.inspect().open,false);assert.equal(a.inspect().phase,'settled');advance(1);
  const paid=a.inspect(),victims=roster.slice(8,8+price);assert.deepEqual(paid.eaten,victims);assert.equal(new Set(paid.eaten).size,price);
  assert.deepEqual(paid.position.filter(p=>!p.alive).map(p=>p.id),victims);assert.ok(paid.open&&paid.suppressed&&!paid.debt);
  const due=t.descend('cleric',0);a.advance(due);t.landing('cleric');act('cleric','walk-to-line');act('cleric','request-entry');
  assert.deepEqual(a.inspect().accepted.delivered,roster.slice(0,4));a.advance(paid.until);assert.deepEqual(a.inspect().eaten,victims);
  assert.ok(victims.every(id=>s.position(id).at==='consumed'));t.finish(.004);
});

test('未同意：降价失败可拒约；替餐也会被神拒绝；上路不等于越界',()=>{
  const t=start({mealPolicy:'none'});t.demand();t.act('wizard','bargain');t.act('cleric','promise-dragon');t.advance(2);
  const st=t.a.inspect();assert.equal(st.agreement,null);assert.equal(st.debt,null);assert.equal(st.eaten.length,0);
  t.act('rogue','decline');const due=t.descend('cleric',1);t.a.advance(due);t.act('cleric','cross',{},'failure');assert.equal(t.a.inspect().phase,'declined');t.finish(0);
});
for(const opts of [{opens:false},{suppresses:false},{doorSeconds:6}])test('通道反例：'+JSON.stringify(opts),()=>{
  const t=start(opts);t.promise();const due=t.descend('warlock',1);t.a.advance(due);t.act('warlock','cross',{},'failure');
  assert.equal(t.events('install-landing','world').length,0);assert.ok(t.a.inspect().position.every(p=>p.alive));t.finish(0);
});

test('窗口不重置：第86400秒真的接收，不属一天内',()=>{
  const t=start();t.a.advance(85000);t.promise();const due=t.descend('rogue',0);t.a.advance(due);t.landing('rogue');t.act('rogue','walk-to-line');
  t.a.advance(86394);t.act('rogue','request-entry');const st=t.a.inspect();assert.deepEqual(st.firstAdmissions,roster.slice(0,4).map(id=>[id,86400]));
  assert.deepEqual(st.accepted.delivered,[]);assert.equal(st.position.filter(p=>p.at==='reception').length,4);t.finish(0);
});

test('本人当前票；不能自报付款/开门；静默/听不见/无真菌视线/无地形',()=>{
  const t=start({silent:['rogue'],deaf:['wizard'],surveyed:false});const c=t.control('warlock');const h=c.candidates().find(h=>h.kind==='hail');
  for(const id of ['wizard','rogue'])assert.ok(!t.control(id).candidates().some(x=>x.kind==='hail'));
  assert.throws(()=>t.control('cleric').execute(h));for(const fake of [JSON.parse(JSON.stringify(h)),{...h,paid:true},{kind:'god-acts'}])assert.throws(()=>c.execute(fake));
  t.advance(1);assert.throws(()=>c.execute(h));t.advance(5);t.demand('warlock');assert.equal(t.control('wizard').view().facts.length,0);
  assert.ok(!c.candidates().some(h=>h.kind==='descend'));t.finish(null);
  const blind=start({eyestalkSight:false});assert.ok(!blind.control('warlock').candidates().some(h=>h.kind==='hail'));
});

test('同情报同政策；营地实际拒收后才等待',()=>{
  function run(capacity){const t=start({capacity});t.promise();const due=t.descend('rogue',0);t.a.advance(due);t.landing('rogue');t.act('rogue','walk-to-line');
    t.a.window();const c=t.control('rogue'),view=c.view(),choices=c.candidates(),picked=choose(view,choices);assert.equal(picked.kind,'request-entry');
    t.a.advance(c.execute(picked).due);t.a.window();return {view,choices,after:c.view(),next:choose(c.view(),c.candidates()),offered:c.candidates()};}
  const no=run(0),yes=run(5);assert.deepEqual(no.view,yes.view);assert.deepEqual(no.choices,yes.choices);assert.deepEqual(no.next,null);
  assert.ok(no.after.facts.some(f=>f.subject==='camp'&&f.value==='refused'));assert.ok(no.offered.some(h=>h.kind==='request-entry'));
  assert.ok(!yes.after.facts.some(f=>f.subject==='camp'&&f.value==='refused'));
});

test('同一刻两人交涉：旧的半价基数同意不变成四分之一付款',()=>{
  const t=start();t.demand();t.begin('warlock','bargain');const pending=t.begin('rogue','accept-price');t.a.advance(pending.due);
  assert.equal(t.a.inspect().price,250);assert.equal(t.a.inspect().agreement,null);assert.equal(t.events('accept-price','failure').at(-1).reason,'contact or terms changed');
  t.act('rogue','accept-price',{price:250});t.advance(1);assert.equal(t.a.inspect().agreement.price,250);
});

test('已同意但未吃完不放行；开通与关闭在世界原时间生效',()=>{
  const t=start({doorSeconds:9});t.a.advance(t.descend('rogue',0));t.demand();t.act('warlock','accept-price');t.advance(7);
  assert.equal(t.a.inspect().eaten.length,25);t.act('rogue','cross',{},'failure');assert.equal(t.events('cross','completion').length,0);
  t.advance(6*18-1);assert.equal(t.a.inspect().phase,'feeding');t.advance(1);assert.equal(t.a.inspect().phase,'settled');t.advance(1);
  assert.ok(t.a.inspect().open);t.advance(3);t.act('rogue','cross',{},'failure');assert.ok(!t.a.inspect().open);assert.equal(t.a.inspect().eaten.length,500);t.finish(0);
});

test('X01下令后掉队或落点阻塞：保留各自存活位置；另一护送者在接收线实际接手',()=>{
  const t=start({restAtHalf:[roster[0]],blockedLandings:[roster[1]],capacity:8}),{a,s}=t;t.promise();
  const due=t.descend('rogue',0);t.descend('warlock',1);t.advance(6);assert.equal(t.control('rogue').view().visible.walkedFeet,30);
  a.advance(due);assert.equal(s.position(roster[0]).at,'track-1:rest-landing');assert.ok(!t.control('rogue').candidates().some(h=>h.kind==='hail'));
  t.landing('rogue');t.landing('warlock');assert.equal(s.position(roster[1]).at,'track-1:over');
  for(const id of ['rogue','warlock'])t.act(id,'walk-to-line');
  t.act('warlock','request-entry',{track:0});t.act('rogue','request-entry',{track:1});
  const st=a.inspect();assert.deepEqual(st.accepted.delivered,roster.slice(2,8));assert.ok(st.position.every(p=>p.alive));t.finish(.006);
});

test('关门不把已过界的人拉回来；已落地仍须走到接收方',()=>{
  const t=start({doorSeconds:7});t.a.advance(t.descend('rogue',0));t.demand();t.act('cleric','promise-dragon');t.advance(2);t.landing('rogue');
  assert.equal(t.a.inspect().open,false);assert.deepEqual(t.a.inspect().accepted.delivered,[]);t.act('rogue','walk-to-line');t.act('rogue','request-entry');t.finish(.004);
});

// Replay the disputed route with actual bodies, not a pre-positioned line.
function intake(opts,withNeighbour=false){
  const t=start(opts),c=t.control('rogue');
  if(opts.silent?.includes('rogue'))assert.ok(!c.candidates().some(h=>h.kind==='hail'));
  t.demand('cleric');t.act('warlock','promise-dragon');t.advance(2);
  const due=t.descend('rogue',0);if(withNeighbour)t.descend('wizard',1);
  t.a.advance(due);
  for(const id of withNeighbour?['rogue','wizard']:['rogue']){t.landing(id);t.act(id,'walk-to-line');}
  t.a.window();assert.deepEqual(t.a.inspect().firstAdmissions,[]);
  for(const id of roster.slice(0,4))assert.equal(t.s.position(id).at,'track-1:line');
  return t;
}
const entry=(c,i=0)=>c.candidates().filter(h=>h.kind==='request-entry'&&h.track===i);
const replies=c=>c.view().facts.filter(f=>f.subject==='camp');

test('禁声本人只能实际示意；同一手势报价不预知营地是否理解',()=>{
  const before=[];
  for(const understands of [true,false]){
    const t=intake({silent:['rogue'],deskUnderstandsGesture:understands}),c=t.control('rogue');
    const view=c.view(),choices=c.candidates(),h=choose(view,choices);
    before.push({view,choices,h});assert.deepEqual(entry(c).map(h=>h.method),['gesture']);
    assert.equal(h.method,'gesture');assert.equal(view.own.state.inventory.canSpeak,false);assert.ok(view.own.state.inventory.freeHand);
    const q=c.execute(h);t.a.advance(q.due-1);assert.deepEqual(replies(c),[]);assert.deepEqual(t.a.inspect().firstAdmissions,[]);
    t.a.advance(q.due);const e=t.events('request-entry','completion').at(-1);
    assert.equal(e.information[0].method,'gesture');assert.equal(e.at,238);assert.equal(e.elapsed,6);
    assert.equal(replies(c).at(-1).value,understands?'admitted':'refused');
    assert.deepEqual(t.a.inspect().accepted.delivered,understands?roster.slice(0,4):[]);
    if(!understands){assert.equal(e.information[0].reason,'unrecognized gesture');assert.equal(choose(c.view(),c.candidates()),null);}
  }
  assert.deepEqual(before[0],before[1]);
});

test('双手固定且禁声：本人不能发请求；另一线法师为原四人申请离入',()=>{
  const t=intake({silent:['rogue'],handsBound:['rogue']},true),c=t.control('rogue');
  const noDesk=()=>assert.ok(!c.candidates().some(h=>['request-entry','leave-camp','request-reentry'].includes(h.kind)));
  noDesk();assert.deepEqual(entry(t.control('cleric')),[]);assert.deepEqual(replies(c),[]);
  t.act('wizard','request-entry',{track:0,method:'speech'});noDesk();
  const st=t.a.inspect();assert.deepEqual(st.accepted.delivered,roster.slice(0,4));
  t.act('wizard','leave-camp',{target:roster[0],method:'gesture'});noDesk();
  assert.deepEqual(t.a.inspect().accepted.delivered,roster.slice(1,4));
  t.act('wizard','request-reentry',{target:roster[0],method:'gesture'});
  assert.deepEqual(t.a.inspect().firstAdmissions,st.firstAdmissions);t.finish(.004);
});

test('接收员不可见时按本人到指定桌的实际听距；不要求请求者能听答话',()=>{
  const none=intake({deskHearingFeet:4,deskSightUntil:0});assert.deepEqual(entry(none.control('rogue')),[]);
  assert.deepEqual(replies(none.control('rogue')),[]);none.finish(0);
  const t=intake({deskHearingFeet:5,deskSightUntil:0,deaf:['rogue']},true),c=t.control('rogue');
  assert.deepEqual(entry(c).map(h=>h.method),['speech']);assert.deepEqual(entry(c,1),[]);
  t.act('rogue','request-entry',{method:'speech'});assert.deepEqual(replies(c),[]);t.finish(.004);
});

test('动作中遮住接收员视线：付满六秒，不换成言语、不冒充收件',()=>{
  for(const kind of ['request-entry','leave-camp','request-reentry']){
    const prior=['request-entry','leave-camp','request-reentry'].indexOf(kind);
    const t=intake({deskSightUntil:235+prior*6}),c=t.control('rogue');
    if(prior>=1)t.act('rogue','request-entry',{method:'speech'});
    if(prior===2)t.act('rogue','leave-camp',{target:roster[0],method:'speech'});
    const before=t.a.inspect(),facts=replies(c);
    const e=t.act('rogue',kind,{method:'gesture',...(prior?{target:roster[0]}:{})},'failure');
    assert.equal(e.reason,'request channel lost');assert.equal(e.elapsed,6);assert.equal(e.channel,'main');
    assert.deepEqual(t.a.inspect().position,before.position);assert.deepEqual(t.a.inspect().firstAdmissions,before.firstAdmissions);
    assert.deepEqual(replies(c),facts);t.a.window();
    assert.deepEqual([...new Set(c.candidates().filter(h=>h.kind===kind).map(h=>h.method))],['speech']);
  }
});
