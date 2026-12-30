// Authority-only result queries. The contract is DATA (JSON arrays), not
// executable predicates. Never read declarations, proposals, information,
// arbitrary snapshot paths or callbacks. Adapters certify the domain reading
// (including its mechanism); Session certifies who acted, payment, custody,
// time and which effects committed. A state persists until replaced: a native
// binding must instrument reversals, expirations and changes of issuer too.
const must = (ok, message) => { if (!ok) throw Error(message); };
const str = x => typeof x === 'string' && x.length > 0 && x.length <= 200;
const nat = x => Number.isSafeInteger(x) && x >= 0;
const own = (obj, k) => Object.hasOwn(obj, k) ? obj[k] : undefined;
const key = (s, f) => JSON.stringify([s, f]);
class Unavailable extends Error {}
const unavailable = reason => { throw new Unavailable(reason); };
const recorded = e => e.type === 'completion' || e.type === 'world';
const paid = (e, claim) => e.type === 'completion' && e.payment?.paid === true && e.payment.claim === claim;
const bool = x => { must(x === null || typeof x === 'boolean','expected condition, not fraction'); return x; };
const and = xs => xs.map(bool).includes(false) ? false : xs.includes(null) ? null : true;
const or = xs => xs.map(bool).includes(true) ? true : xs.includes(null) ? null : false;
const mean = xs => xs.includes(null) ? null : xs.reduce((a,b) => a + Number(b), 0) / xs.length;
const combine = {all:and,any:or,mean};

// Summoning is a finite monitor, not 'five mages with positive HP'. Bind the
// officiants to actual NPC IO. The `ritual-own-turn` quote/commit checks and
// spends that actor's real main action in native initiative. The close sample
// is after all initiative entries in that 6s round. Alternative main actions
// and turns actually lost also need readings: unknown turns cannot prove a stop.
function ritualMonitor(op,start,ids,readings,need) {
  let round=0, progress=0, missed=0, finished=false, lost=false;
  const participants=new Set(), seen=new Set();
  return e => {
    if(start===null) return null;
    if(e.at<start) return op==='ritualPending';
    const r=Math.floor((e.at-start)/6), fresh=(s,f)=>{
      const v=readings.get(key(s,f));return v?.event===e.id?v.value:null;
    };
    if(!lost && !finished && r>round && e.type!=='deadline') need('missing ritual round '+round);
    if(recorded(e) && !lost && !finished){
      for(const o of e.effects) if(o.kind==='observed' && o.field==='ritual-action' && ids.has(o.subject)){
        if(r!==round || seen.has(o.subject)) { need('unbound or duplicate NPC turn'); continue; }
        const ownMain=e.type==='completion' && e.actorId===o.subject && e.channel==='main' && e.startedAt>=start+6*r;
        if(o.value==='chant' && ownMain && paid(e,'ritual-own-turn')) participants.add(o.subject);
        else if(!(o.value==='other-action' && ownMain) && o.value!=='lost-turn') { need('unverified NPC action: '+o.subject); continue; }
        seen.add(o.subject);
      }
      if(fresh('summoning','initiative')==='round-ended'){
        if(r!==round || seen.size!==ids.size) need('missing or duplicate initiative entries: '+round);
        if(participants.size>=5){ progress++; missed=0; } else if(++missed>=2) progress=0;
        finished=progress>=10; participants.clear(); seen.clear(); round++;
      }
      if(fresh('summoning','site')==='irrecoverable') lost=true;
    }
    if(e.type==='deadline' && !lost && !finished && round<Math.ceil((e.at-start)/6)) need('missing final ritual round');
    return op==='ritualPending' ? !finished : !finished && (lost || e.type==='deadline');
  };
}

// Streaming monitor per part. The maps below are read indexes of committed
// events; no writes to a scene, actor resources, or clock. Tick every child
// even if its parent is false (e.g. delivery before a next-day inspection).
function monitor(expr, header, samples, budget) {
  const pos = new Map(header.positions.map(p => [p.id,p]));
  const readings = new Map(), zones = new Set(header.zones);
  const gaps = new Set();
  const need = msg => { gaps.add(msg); return null; };
  const landmark = id => own(header.times,id) ?? need('clock: '+id);
  let size = 0;
  function build(node, member = null, depth = 0) {
    must(Array.isArray(node) && node.length >= 1 && node.length <= 33 && depth < 24 && str(node[0]), 'invalid expression or depth');
    if (++size > 16000) unavailable('expression expansion limit');
    const [op,...a] = node;
    const shape = (...types) => must(types.length === a.length && types.every((t,i) => t(a[i])), 'invalid '+op+' operands');
    const child = n => build(n,member,depth+1);
    const list = () => { must(a.length,'empty '+op); return a.map(child); };
    const ref = x => x === '$member' ? (member ?? unavailable('unbound member')) : x;
    const idAt = (x,e) => x === '$actor' ? e.actorId : ref(x);
    const known = x => { if (x !== '$actor' && !pos.has(ref(x))) need('entity: '+ref(x)); };
    const group = g => {
      const ids = own(header.groups,g);
      if (!ids?.length || ids.length > 1024) unavailable('missing or oversized roster: '+g);
      return ids;
    };
    switch (op) {
      case 'all': case 'any': case 'mean': {
        const cs = list(); return e => combine[op](cs.map(c=>c(e)));
      }
      case 'members': {
        shape(str,str,nat,Array.isArray);
        const [mode,g,count,n] = a, ids = group(g);
        must(Object.hasOwn(combine,mode),'unknown roster aggregation');
        if (count && ids.length !== count) unavailable(`expected ${count} distinct ${g}`);
        const cs = ids.map(id=>build(n,id,depth+1));
        return e => combine[mode](cs.map(c=>c(e)));
      }
      case 'state': case 'read': case 'issued': case 'readMember': {
        if(op==='issued')shape(str,str,str,str);else shape(str,str,str);
        const [s,f,v,issuer] = a, subject = ref(s);
        if(issuer && !own(header.actors,issuer)) need('unbound issuer: '+issuer);
        if (subject !== '$actor' && !samples.has(key(subject,f))) need(`no reading: ${subject}.${f}`);
        return e => {
          const id = idAt(s,e); if (id == null) return false;
          const reading = readings.get(key(id,f));
          if(op==='readMember') return reading?.event===e.id && reading.value===ref(v);
          if (op === 'read') return reading?.event === e.id && reading.value === v;
          return reading ? reading.value === v && (op!=='issued'||reading.actor===issuer) : null;
        };
      }
      case 'at': case 'atBefore': case 'arrive': case 'held': case 'heldBefore': case 'receive': case 'gave': {
        shape(str,str); const [s,t] = a; known(s);
        if (['at','atBefore','arrive'].includes(op)) { if (!zones.has(t)) need('zone: '+t); } else known(t);
        return e => {
          const id = idAt(s,e), target = idAt(t,e), p = pos.get(id);
          if (!p || target == null) return false;
          if (op === 'at') return p.at === target;
          if (op === 'atBefore') return (p.event===e.id?p.from:p.at)===target;
          if (op === 'held') return p.holder === target;
          if (op === 'heldBefore') return (p.event===e.id?p.oldHolder:p.holder)===target;
          if (p.event !== e.id) return false;
          if (op === 'arrive') return p.from !== p.at && p.at === target;
          return p.oldHolder !== p.holder && (op === 'gave' ? p.oldHolder : p.holder) === target;
        };
      }
      case 'living': case 'hpAtMost': {
        if (op === 'living') shape(str); else shape(str,nat);
        if (!own(header.actors,ref(a[0]))) need('actor snapshot: '+ref(a[0]));
        return e => {
          const id=idAt(a[0],e), s=own(e.after,id)?.state;
          if(!s) return null;
          // Incapacitated is not dead. A rescue may carry an unconscious ally;
          // neither positive HP nor a missing death field is proof of life.
          if(op==='living') return typeof s.dead==='boolean' ? !s.dead : need('unknown dead state: '+id);
          return (own(e.before,id)?.state.hp ?? Infinity)<=a[1];
        };
      }
      case 'before': case 'from': case 'withinDay': {
        shape(str); const at = landmark(a[0]);
        if(op==='from' && at!==null && header.deadline.at<=at) need('horizon before inspection: '+a[0]);
        return e => at === null ? null : op === 'before' ? e.at < at : e.at >= at && (op !== 'withinDay' || e.at < at+86400);
      }
      case 'actorIs': shape(str); known(a[0]); return e => e.type === 'completion' && e.actorId === ref(a[0]);
      case 'partyAction': shape(); return e => e.type === 'completion' && header.groups.party.includes(e.actorId);
      case 'main': shape(); return e => e.type === 'completion' && e.channel === 'main';
      case 'paid': shape(str); return e => paid(e,a[0]);
      case 'ever': case 'past': case 'twice': {
        shape(Array.isArray); const c = child(a[0]); let n=0, uncertain=false;
        const result = () => n >= (op === 'twice' ? 2 : 1) ? true : uncertain ? null : false;
        return e => { const prev=result(), v=bool(c(e)); if(v===true) n++; if(v===null) uncertain=true; return op==='past'?prev:result(); };
      }
      case 'previousRound': {
        shape(str,Array.isArray); const origin=landmark(a[0]), c=child(a[1]); let first=null;
        return e => { const r=Math.floor((e.at-origin)/6), v=bool(c(e)), answer=first!==null && first<r;
          if(v!==true || r<0) first=null; else first??=r; return origin===null?null:answer && v===true; };
      }
      case 'lastWhen': {
        shape(Array.isArray,Array.isArray); const trigger=child(a[0]), c=child(a[1]); let last=false;
        return e => { const t=bool(trigger(e)), v=bool(c(e)); if(t===true) last=v;return last; };
      }
      case 'since': {
        // Start fresh *after* every actual opening, not after a rumor.
        shape(Array.isArray,Array.isArray); const start=child(a[0]); let c=child(a[1]), active=false;
        return e => { if(bool(start(e))===true){ active=true; c=child(a[1]); return false; } return active ? c(e) : false; };
      }
      case 'ritualPending': case 'ritualStopped': {
        shape(); const start = landmark('temple-entry'), ids = new Set(group('officiants'));
        if ([...ids].some(id=>!header.groups.npc.includes(id))) unavailable('officiants must be actual NPC actors');
        if(!samples.has(key('summoning','site'))) need('no reading: summoning.site');
        return ritualMonitor(op,start,ids,readings,need);
      }
      default: throw Error('unsupported objective operator: '+op);
    }
  }
  const query=build(expr);
  return {gaps, tick(e){
    budget.left-=size+(e.changes?.length??0)+(e.effects?.length??0);
    if(budget.left<0) unavailable('objective work limit');
    for(const p of e.changes??[]) pos.set(p.id,{...p,event:e.id});
    for(const o of e.effects??[]) if(o.kind==='observed') readings.set(key(o.subject,o.field),{value:o.value,event:e.id,actor:e.actorId});
    return query(e);
  }};
}

// Use on the authority with a reviewed contract and ONE Session. `missing` is
// the builder's optional list of known unimplemented source mechanics (scope
// '*' or part id, reason and sourceRef). It can withhold, never award, credit.
// First close the authored result horizon. A synthetic replay is evidence for
// the semantics, NOT evidence that the producing native mechanisms are bound.
export function evaluateObjectives(session, contract, {missing=[]}={}) {
  const {id,sourceRef,parts,progress=[]}=contract;
  must(str(id) && str(sourceRef) && Array.isArray(parts) && parts.length>0 && parts.length<=32,'invalid contract');
  must(Array.isArray(progress) && progress.length<=16 && progress.every(p=>str(p.id)), 'invalid progress list');
  must(new Set(parts.map(p=>p.id)).size===parts.length && parts.every(p=>str(p.id) && Array.isArray(p.weight) && p.weight.length===2 && p.weight.every(n=>nat(n)&&n>0)), 'invalid contract parts');
  must(Math.abs(parts.reduce((n,p)=>n+p.weight[0]/p.weight[1],0)-100)<1e-8,'contract weights must sum to 100 percent');
  must(Array.isArray(missing) && missing.length<=128 && missing.every(m=>str(m.sourceRef)&&str(m.reason)&&(m.part==='*'||[...parts,...progress].some(p=>p.id===m.part))), 'invalid implementation gap');
  const h=session.verificationHeader(), {executionFaults}=session.assessment();
  const audit=session.audit(), end=audit.find(e=>e.type==='deadline');
  const common=executionFaults.length?'execution fault':!h?'unbound verification':!end?'unfinished horizon':audit.length>100000?'audit limit':null;
  const events=common?[]:audit.filter(e=>(recorded(e)||e.type==='deadline') && e.at<=end.at);
  const samples=new Set();
  for(const e of events) for(const o of e.effects??[]) if(o.kind==='observed') samples.add(key(o.subject,o.field));
  const budget={left:24000000};
  function assess({id,weight,test,roster}){
    let value=null,reasons=[],witness=null;
    if(common || events.length<2) reasons.push(common??'no execution trace');
    else try {
      if(roster){
        const {group,kind,exclude}=roster, ids=own(h.groups,group);
        must(str(group) && str(kind) && Array.isArray(exclude) && exclude.length<=32 && exclude.every(str),'invalid roster constraint');
        const matches=new Set(h.positions.filter(p=>p.kind===kind && !exclude.includes(p.id)).map(p=>p.id));
        if(!ids?.every(id=>matches.has(id))) unavailable('wrong or overlapping roster: '+group);
      }
      const m=monitor(test,h,samples,budget);
      for(const e of events){ const v=m.tick(e); if(v!==value){witness=e.id;value=v;} }
      reasons=[...m.gaps]; if(value===null && !reasons.length) reasons.push('condition not observed at required time');
    } catch(err){ if(!(err instanceof Unavailable)) throw err; reasons.push(err.message); }
    for(const gap of missing) if(gap.part==='*'||gap.part===id) reasons.push(gap.sourceRef+': '+gap.reason);
    return {id,...(weight?{weight}:{}),value:reasons.length?null:value,reasons,witness};
  }
  const results=parts.map(assess), scorable=results.every(p=>p.value!==null);
  return {id,sourceRef,scope:'task-outcome-only',ranking_eligible:false,...(contract.level?{level:contract.level}:{}),status:executionFaults.length?'fault':scorable?'verified':'incomplete',scorable,executionFaults,
    parts:results,progress:progress.map(assess),value:scorable?results.reduce((n,p)=>n+Number(p.value)*p.weight[0]/p.weight[1]/100,0):null};
}
