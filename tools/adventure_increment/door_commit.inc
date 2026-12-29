// This observer owns no choice or payment authority. It never calls pay on
// its own. Cross-check the outer return against the native committed step.
const {inDispatch}=await load('native-battle.mjs');
const issued=__RIGHTS__;
const authority=digest(issued);
assert.equal(authority,'__RIGHTS_SHA__');
assert.equal(resolve(base).split('/').at(-1),issued.edition);
const paidSource=new Map();
const healing=new Set(['Cure Wounds','Healing Word']);
const attacks=new Set(['Magic Missile','Ray of Frost','Eldritch Blast','Sacred Flame']);
// Immediate treatment uses patient. The movement plan can keep an
// obsolete patient while onArrival() explicitly rechecks shoulder.
function curePatient(choice){
  if(choice.main==='Cure Wounds')return choice.patient;
  if(choice.main==='wait'&&choice.choiceReason==='approach')return choice.shoulder;
  return null;
}
function trackCasts(h,picks){
  const submitted=[];
  const ledgers=h.party.actors.map((m,i)=>{
    const a=m.actor, actor=ids[i], prior=a.pay, rights=issued.picks[picks[i]];
    assert.equal(m.id,actor);
    let inside=false;
    a.pay=function(...args){
      if(inside||!inDispatch(this))return prior.apply(this,args);
      assert.equal(this,a);
      const [spell,price]=args, [family,rank]=price??[];
      const before=a.slots.slice(),known=a.used.has(spell);
      inside=true;
      let ok;
      try{ok=prior.apply(this,args);}finally{inside=false;}
      assert.equal(typeof ok,'boolean');
      const after=a.slots.slice();
      assert.equal(after.length,before.length);
      assert.ok(after.every((v,j)=>v>=0&&before[j]-v===Number(ok&&family==='slot'&&j+1===rank)),'outer slot payment');
      const consumed=!known&&a.used.has(spell);
      assert.equal(consumed,ok&&family==='free','wrong free payment');
      if(!ok)return false;
      submitted.push({actor,spell,rank,family,ok,consumed,before,after});
      return ok;
    };
    return {m,rights};
  });
  function grant(i,spell,family){
    const {m,rights}=ledgers[i],who=ids[i],rule=rights.rights[spell];
    assert.ok(rule&&rule.route===family&&m.selection===rights.issuer,'unverified casting route');
    if(family==='cantrip'){
      assert.ok(h.referee.gear.kits[i].cantrip.includes(spell)&&rule.base===0);
    }else{
      const grants=m.sourceInventory.filter(g=>g.resource===spell&&g.families?.includes(family));
      assert.equal(grants.length,1,'ambiguous grant');
      const g=grants[0];
      assert.equal(g.grantId,JSON.stringify([who,rights.issuer,rule.grant]));
      assert.equal(g.printRef.sourceId,'XPHB:'+rule.print);
      assert.equal(g.sourceRef.sourceId,rule.ref);
      assert.equal(g.ruleRef.sourceId,rule.rule);
    }
    const k=JSON.stringify([picks[i],who,spell,family]);
    if(!paidSource.has(k))paidSource.set(k,digest([who,rights.issuer,spell,rule]));
    return paidSource.get(k);
  }
  return (query,begin,end,audit,result)=>{
    const groups=new Map(),entries=[],effects=[];
    let cursor=0;
    for(const e of audit){
      if(e.type==='native-step'){
        assert.ok(!groups.has(e.id));
        groups.set(e.id,{row:e,events:[]});
      }else if(e.nativeStep&&e.detail){
        groups.get(e.nativeStep).events.push(e.detail);
      }
    }
    const remaining=begin.map(v=>v[4]);
    let sequence=0;
    for(const {row,events} of groups.values()){
      const k=sequence++;
      for(let i=0;i<4;i++){
        const before=row.before[ids[i]].state.slots;
        assert.deepEqual(before,remaining[i],'unreported prior movement');
      }
      const expected=[];
      const plan=events.find(e=>e.action==='pc-decision');
      for(const e of events){
        const heal=e.action==='hp-restored'&&healing.has(e.spell);
        if(!heal&&!attacks.has(e.action))continue;
        const caster=ids[row.boundary.index];
        const spell=heal?e.spell:e.action;
        assert.ok(row.boundary.kind==='turn'&&plan&&plan.id===caster,'unowned effect');
        const intended=spell==='Healing Word'?plan.choice.bonus?.target:
          spell==='Cure Wounds'?curePatient(plan.choice):plan.choice.target;
        const observed=heal?e.actorId:e.target;
        assert.ok(observed&&observed===intended,'different target');
        if(spell==='Healing Word')assert.equal(plan.choice.bonus?.name,spell);
        if(spell==='Cure Wounds')assert.ok(events.some(z=>z.action===spell&&z.actorId===caster&&z.main===1));
        if(!heal)assert.ok(e.actorId===caster&&e.main===1);
        assert.equal(e.sourceRef,ledgers[row.boundary.index].rights.rights[spell].print);
        effects.push([k,caster,spell,observed]);
        expected.push([caster,spell,observed,heal?null:e.rank]);
      }
      // A free cantrip may follow a paid bonus action in the same step.
      // Record it at its actual point in the balance, never before the spell.
      let paidIndex=0;
      for(const [caster,spell,target,mustRank] of expected){
        const i=ids.indexOf(caster);
        if(mustRank===0){
          const source=grant(i,spell,'cantrip'),before=remaining[i];
          entries.push([k,caster,target,spell,'cantrip',0,source,before,before,false,true]);
          continue;
        }
        const payment=row.payments[paidIndex++];
        assert.ok(payment,'effect without native payment');
        const routed=submitted[cursor++];
        assert.ok(routed&&routed.ok&&routed.actor===caster&&routed.spell===spell,'unconfirmed charge');
        const {family,rank,before,after,consumed}=routed;
        assert.ok(payment.kind==='Actor.pay'&&payment.actorId===caster&&payment.spell===spell&&
          payment.rank===rank&&payment.family===family&&payment.actorSource===ledgers[i].rights.issuer&&
          payment.sourceRef===issued.edition+':runtime/standard/tier-adventure-days/trial/actors.mjs#Actor.pay','different native source');
        if(mustRank!==null)assert.equal(mustRank,rank);
        assert.deepEqual(before,remaining[i],'undisclosed change before payment');
        remaining[i]=after;
        entries.push([k,caster,target,spell,family,rank,grant(i,spell,family),before,after,consumed,true]);
      }
      assert.equal(paidIndex,row.payments.length,'charge without corresponding effect');
      for(let i=0;i<4;i++){
        assert.deepEqual(row.after[ids[i]].state.slots,remaining[i],'after native turn');
      }
    }
    assert.equal(submitted.length,cursor,'unverified terminal payment');
    assert.deepEqual(end.map(v=>v[4]),remaining,'final slot ledger');
    return {authority,entries,effects,proof:digest([query,entries,effects,result.payments,result.journal])};
  };
}
