// A second account does not run the battle. Its spell transactions go
// through its own Actor.can, native IO and Actor.pay under a separate dispatch.
const {observeDuring,Dice}=await load('native-battle.mjs');
const {digest:sealState}=await load('live_actor.mjs');
let sample=null;
// Only calls on a second account should reach this fallback while
// its payment is being observed. No such call is authorised.
const uniform=Dice.prototype.uniform;
Dice.prototype.uniform=function(){
  if(sample?.other)throw new Error('unexpected dice in payment');
  return uniform.call(this);
};
const emitTiming={create:0,pay:0,bind:0,settle:0,executions:0};
const tick=()=>Number(process.hrtime.bigint());
function openSecond(q){
  const h=openMountain({seed:q.seed,picks:q.picks,ruler:q.ruler,policy:'observe',variant:'book',
    returnFixture:'expedition',pace:'ordinary',trail:{plan:'outfitted'}});
  return h;
}
const resourcesOf=h=>h.day.party.map(a=>[a.hp,a.p.ac,a.wind,a.surge,[...a.slots],a.pact??0,a.successes,a.failures]);

function parallel(first,peer,query,second){
  const id=ids[query.hero],a=first.party.actors[query.hero],b=second.party.actors[query.hero];
  const starts=resourcesOf(second),sub=peer.hero;
  assert.equal(query.hero,sub);
  assert.notEqual(a.selection,b.selection);
  assert.deepEqual(resourcesOf(first),starts);
  for(let i=0;i<4;i++){
    const one=first.party.actors[i],two=second.party.actors[i];
    assert.deepEqual(one.io.snapshot().state,two.io.snapshot().state);
    assert.deepEqual(one.actor.p.save,two.actor.p.save);
    if(i!==sub)assert.equal(one.selection,two.selection);
  }
  const initialA=a.access(),initialB=b.access();
  const from=sealState([a.selection,id]),to=sealState([b.selection,id]);
  const account=trackCasts(second,peer.picks);
  const companions=second.party.actors;
  const original=first.party.actors;
  const payments=[];
  // One physical ledger for the common scene. It is read, never edited,
  // by the second binding. Keep a separate inventory, spell and charge
  // authorizer. Indirect grip use and any other mismatch still veto reuse.
  const livePositions=first.session.position.bind(first.session);
  const ledger=second.session.position.bind(second.session);
  const itemIds=new Set();
  for(const [i,r] of second.referee.gear.rows.entries()){
    const twin=first.referee.gear.rows[i];
    for(const kind of ["ranged","blade","ammo","armor","shield","focus","book"]){
      assert.equal(r[kind],twin[kind]);
      if(r[kind]){
        assert.deepEqual(ledger(r[kind]),livePositions(r[kind]));
        itemIds.add(r[kind]);
      }
    }
  }
  Object.defineProperty(second.session,'position',{value:key=>{
      assert.ok(itemIds.has(key),'unknown item in shared scene');
      return livePositions(key);
  }});
  function authorize(i,charge){
    const t=tick();
    const one=original[i].actor,two=companions[i].actor;
    const [spell,price]=charge;
    const [family,rank]=price;
    assert.equal(family,"slot");
    assert.ok(!one.con && !two.con && !one.rageOn && !two.rageOn,'unreviewed ongoing effects');
    assert.deepEqual(one.slots,two.slots);
    assert.deepEqual(one.used,two.used);
    assert.equal(one.spent,two.spent);
    assert.ok(!one.slotTurn,'unknown same-turn reuse');
    // Live availability is a common input. Never assign slot counts, prepared
    // spells, granted identities, access versions or a list of paid uses.
    for(const key of ['hp','temp','prone','stable','successes','failures','dead','bonus','react','slotTurn']){
       assert.ok(!one[key]||typeof one[key]!=='object','unknown mutable status');
       two[key]=one[key];
    }
    const hands=second.referee.hands.get(ids[i]);hands.clear();
    for(const item of first.referee.hands.get(ids[i])){
       assert.ok(itemIds.has(item)&&livePositions(item).holder===ids[i]);
       hands.add(item);
    }
    const row=second.referee.gear.rows[i],quiver=first.referee.gear.rows[i];
    assert.equal(row.ammo,quiver.ammo);
    assert.ok(quiver.arrows>=0&&quiver.arrows<=row.arrows);
    row.arrows=quiver.arrows;
    const inventory=original[i].io.snapshot().state.inventory;
    assert.deepEqual(inventory,companions[i].io.snapshot().state.inventory,'different custody');
    const m=companions[i];
    const count=sample.bag.length;
    sample.other=true;
    const selected=observeDuring([{actor:two,id:m.id,sourceRef:m.selection,
      payRef:issued.edition+':runtime/standard/tier-adventure-days/trial/actors.mjs#Actor.pay'}],payments,()=>{
        const q=two.can(spell,0,{adventureFamily:family});
        assert.deepEqual(q,price);
        return two.pay(spell,q);
    });
    sample.other=false;
    assert.equal(selected,true);
    assert.equal(count,sample.bag.length,'unexpected dice in payment');
    assert.ok(Number.isInteger(rank)&&rank>0);
    emitTiming.pay+=tick()-t;
  }
  function confirm(journal,trace,result){
    const mark=tick();
    assert.equal(a.access().revision,initialA.revision);
    assert.equal(b.access().revision,initialB.revision);
    const mapped=new WeakMap(),entries=new WeakMap();
    let binding=0;
    function sign(snapshot){
      if(mapped.has(snapshot))return mapped.get(snapshot);
      const state=snapshot.state;
      const epoch=starts[sub][4].reduce((n,x,j)=>n+x-state.slots[j],0);
      assert.ok(epoch>=0&&epoch<=payments.length);
      // No rest, changes of prepared spells, free-cast uses or
      // non-slot mutations of the native casting epoch in this branch.
      const stamp=(nonce,rev)=>sealState([nonce,epoch,rev,snapshot.inventoryRevision,state]);
      assert.equal(snapshot.version,stamp(from,initialA.revision),'unclassified epoch');
      const version=stamp(to,initialB.revision);
      const signed={...snapshot,version};
      mapped.set(snapshot,signed);
      return signed;
    }
    function roster(x){
      if(!x?.[id]?.state)return x;
      if(!entries.has(x))entries.set(x,{...x,[id]:sign(x[id])});
      return entries.get(x);
    }
    const out=trace.map(e=>{
        const r={...e};
        for(const name of ['before','after'])if(Object.hasOwn(e,name))r[name]=roster(e[name]);
        if(e.payments?.length)r.payments=e.payments.map(p=>{
           const actual=payments[binding++];
           assert.equal(p.actorId,actual.actorId);
           assert.equal(p.rank,actual.rank);assert.equal(p.family,actual.family);assert.equal(p.spell,actual.spell);
           assert.equal(actual.actorSource,companions[ids.indexOf(p.actorId)].selection);
           return Object.fromEntries(Object.keys(p).map(k=>[k,actual[k]]));
        });
        return r;
    });
    assert.equal(binding,payments.length);
    // A channel payment belongs to one use, not each healed target.
    for(const e of journal){
      if(e.action!=='Preserve Life')continue;
      const j=ids.indexOf(e.actorId);
      const v=companions[j].actor;
      assert.equal(v.channel,e.before);assert.ok(v.channel>0);
      assert.equal(v.p.short,original[j].actor.p.short);
      v.channel--;
      assert.equal(v.channel,e.after);
    }
    for(const [i,m] of companions.entries()){
      assert.deepEqual(m.actor.slots,original[i].actor.slots);
      assert.equal(m.actor.channel,original[i].actor.channel);
    }
    const {payments:discard,casting:unused,starts:ignored,final:state,...world}=result;
    const final=state.map((v,i)=>v.map((x,j)=>j===4?[...companions[i].actor.slots]:x));
    const receipt={...world,starts,final,payments:traceKey({audit:()=>out})};
    receipt.casting=account(peer,starts,final,out,receipt);
    assert.notEqual(receipt.payments,discard,'no distinct payment proof');
    emitTiming.bind+=tick()-mark;
    return receipt;
  }
  return {authorize,confirm};
}
