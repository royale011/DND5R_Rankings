import test from 'node:test';
import assert from 'node:assert/strict';
import { createInformationResolver, createInformationState, bindMemoryEffects, describeAction, SPELLS } from '../strength/adventure/information.mjs';
import {RestAuthority} from '../strength/adventure/rest.mjs';

// Synthetic world/Actor-ledger fixtures. They supply adjudication inputs and
// stub transactions, not spell outcomes, probability thresholds, or modifiers.
function fixture(overrides = {}, state) {
  let clock = 0;
  const effects = new Map(), calls = [];
  const key = (owner, spell) => JSON.stringify([owner, spell]);
  const adapters = {
    now: () => clock,
    components: req => ({ ok: true, inventoryRevision: 1, requirements: req.requirements }),
    quote: req => ({ ok: true, token: { revision: 1, actor: req.actor } }),
    pay: ({ request }) => ({ ok: true, costs: request.method === 'investigate' ? [{ item: 'fixture permit', quantity: 1 }] : [] }),
    time: (req, charge) => {
      if (!charge('fixture reservation')) return { status: 'denied' };
      clock += req.timing.minimumSeconds ?? 0;
      return { status: 'completed', ...(req.method === 'longRest' ? { completedLongRest: true } : {}) };
    },
    effect: ({ op, actor, key: spell, effect }) => {
      const k = key(effect?.owner ?? actor, spell);
      if (op === 'get') return { effect: effects.get(k) ?? null };
      if (op === 'end') effects.delete(k);
      else effects.set(k, effect);
      return { ok: true };
    },
    ...overrides
  };
  const traced = Object.fromEntries(Object.entries(adapters).map(([name, fn]) => [name, (...xs) => {
    if (name !== 'now') calls.push({ name, request: xs[0] });
    return fn(...xs);
  }]));
  function session(methods, publicLists = {}) {
    return createInformationResolver({ state, adapters: traced, opportunities: methods.map(method => ({ id: method, method, label: method,
      ...(publicLists[method] ? { targets: publicLists[method] } : {}) })) });
  }
  return { adapters, calls, session, advance: seconds => { clock += seconds; } };
}
const action = (s, actor, opportunity, args = {}) => s.resolve({ actor, opportunity, args });
const cast = (s, actor, name, args = {}) => action(s, actor, name, { route: 'slot', ...args });
const identity = subject => ({ sense: 'sight', subject, predicate: 'identity', value: true });
const access = { ok: true, scope: 'fixture local view', senses: ['sight'] };

function doorWorld(hasPassage, { skillOK = true, payOK = true } = {}) {
  let speech = 'delayed';
  const f = fixture({
    geometry: ({ op }) => op === 'speech' && speech === 'separated' ? { ok: false } : { ...access, scope: op },
    perceive: ({ scope }) => ({ observations: scope === 'observe' ? ['door-a', 'door-b', 'prep', 'scout'].map(identity) : [
      { sense: 'sight', subject: 'door-a', predicate: 'seamPresent', value: hasPassage },
      { sense: 'hearing', subject: 'private fixture', predicate: 'identity', value: true }
    ] }),
    skill: () => ({ ok: skillOK, source: 'fixture:investigation procedure' }),
    communication: () => ({ ok: speech === 'delivered' }),
    pay: ({ request }) => request.method === 'investigate' ? (payOK ? { ok: true, costs: [{ item: 'fixture permit', quantity: 1 }] } : { ok: false }) : { ok: true, costs: [] }
  });
  const s = f.session(['observe', 'investigate', 'report'], { investigate: ['door-a', 'door-b', 'private fixture'] });
  action(s, 'scout', 'observe');
  return { ...f, s, speech: value => { speech = value; } };
}

test('identical public awareness produces identical menus in different private fixture worlds', () => {
  const a = doorWorld(true).s.projectDecision('scout');
  const b = doorWorld(false).s.projectDecision('scout');
  assert.deepEqual(a, b);
  assert.deepEqual(a.opportunities, b.opportunities);
  assert.deepEqual(a.opportunities.find(x => x.method === 'investigate').targets, ['door-a', 'door-b']);
  assert.ok(Object.isFrozen(a.opportunities[1].targets));
  assert.ok(!JSON.stringify(a).includes('private fixture'));
});

test('same executed inputs reproduce complete knowledge and event records', () => {
  function replay() {
    const w = doorWorld(true);
    const event = action(w.s, 'scout', 'investigate', {target:'door-a'});
    return {event, knowledge:w.s.projectDecision('scout')};
  }
  assert.deepEqual(replay(), replay());
});

test('paid investigation observes only permitted senses; transfer needs actual delivery and a session receipt', () => {
  const w = doorWorld(true), s = w.s;
  const e = action(s, 'scout', 'investigate', { target: 'door-a' });
  assert.equal(e.status, 'resolved');
  assert.deepEqual(e.trace.costs, [{ item: 'fixture permit', quantity: 1 }]);
  assert.deepEqual(e.trace.skillSources, ['fixture:investigation procedure']);
  const fact = s.projectDecision('scout').facts.find(x => x.predicate === 'seamPresent');
  assert.equal(fact.value, true);
  assert.equal(fact.sourceEvent,undefined);
  assert.equal(s.ledger.factsFor('scout').find(f=>f.id===fact.id).sourceEvent,e.id);
  assert.deepEqual(fact.observedBy, ['scout']);
  assert.ok(!s.ledger.factsFor('scout').some(x => x.subject === 'private fixture'));
  for (const state of ['separated', 'delayed']) {
    w.speech(state);
    const failed = action(s, 'scout', 'report', { to: 'prep', factIds: [fact.id] });
    assert.equal(failed.status, 'failed');
    assert.equal(s.receive(failed).status, 'rejected');
    assert.deepEqual(s.projectDecision('prep').facts, []);
  }
  w.speech('delivered');
  w.advance(30);
  const receipt = action(s, 'scout', 'report', { to: 'prep', factIds: [fact.id] });
  assert.equal(receipt.status, 'resolved');
  assert.equal(s.receive({ ...receipt }).status, 'rejected');
  assert.equal(doorWorld(true).s.receive(receipt).status, 'rejected');
  assert.deepEqual(s.projectDecision('prep').facts, []);
  const [heard] = s.receive(receipt).facts;
  assert.equal(heard.at, 30);
  assert.equal(heard.provenance.priorEvent, e.id);
  assert.equal(heard.provenance.from, 'scout');
  assert.deepEqual(heard.provenance.recipients, ['prep']);
  assert.equal(s.receive(receipt).status, 'rejected');
  assert.equal(s.projectDecision('prep').facts[0].value, true);
});

test('paid skill failure and rejected payment emit nothing; an observed negative remains a fact', () => {
  for (const options of [{ skillOK: false }, { payOK: false }]) {
    const w = doorWorld(true, options);
    const e = action(w.s, 'scout', 'investigate', { target: 'door-a' });
    assert.equal(e.status, options.payOK === false ? 'denied' : 'failed');
    assert.equal(e.trace.costs.length, options.payOK === false ? 0 : 1);
    assert.ok(!w.s.ledger.factsFor('scout').some(x => x.predicate === 'seamPresent'));
    if (options.payOK === false) assert.ok(!w.calls.some(x => x.name === 'skill'));
  }
  const { s } = doorWorld(false);
  action(s, 'scout', 'investigate', { target: 'door-a' });
  assert.equal(s.ledger.factsFor('scout').find(x => x.predicate === 'seamPresent').value, false);
});

test('Scrying applies both save adjustments, blocks canonical retries, then permits casting at expiry', () => {
  let succeeds = true;
  const w = fixture({
    geometry: ({ op }) => op === 'scryProfile' ? { ok: true, samePlane: true, key: 'canonical NPC', acquaintance: 'secondhand', connection: 'bodyPart' } : { ...access, distanceFt: 10 },
    perceive: ({ sensor }) => ({ observations: sensor ? [{ sense: 'hearing', subject: 'watch', predicate: 'bellAudible', value: true }] : ['contact', 'alias'].map(identity) }),
    save: () => ({ success: succeeds })
  });
  const s = w.session(['observe', 'Scrying', 'scrySense']);
  action(s, 'caster', 'observe');
  const e = cast(s, 'caster', 'Scrying', { mode: 'creature', target: 'contact' });
  assert.equal(e.status, 'no-answer');
  assert.equal(e.at, 600);
  assert.equal(e.trace.sourceId, SPELLS.Scrying.id);
  assert.equal(e.trace.payment, 'paid');
  const firstSave = w.calls.find(x => x.name === 'save').request;
  assert.equal(firstSave.modifier, -5);
  assert.equal(firstSave.ability, 'wisdom');
  assert.equal(firstSave.concealCause, true);
  w.advance(86399);
  const n = w.calls.filter(x => x.name === 'pay').length;
  assert.equal(cast(s, 'caster', 'Scrying', { mode: 'creature', target: 'alias' }).status, 'invalid');
  assert.equal(w.calls.filter(x => x.name === 'pay').length, n);
  assert.ok(s.projectDecision('caster').opportunities.some(x => x.method === 'Scrying'));
  w.advance(1);
  succeeds = false;
  assert.equal(cast(s, 'caster', 'Scrying', { mode: 'creature', target: 'alias' }).status, 'resolved');
  assert.ok(s.ledger.factsFor('caster').some(x => x.predicate === 'bellAudible'));
  w.advance(600);
  assert.equal(action(s, 'caster', 'scrySense').status, 'invalid');
});

test('a corpse supplies lifetime information only; hostile answers are reports; the lock crosses casters/aliases', () => {
  let hostile = false;
  const claim = (predicate, knownAt, aboutUntil) => ({ subject: 'fixture room', predicate, value: true, knownInLife: true, knownAt, aboutUntil });
  const w = fixture({ geometry: () => access, perceive: () => ({ observations: ['corpse', 'alias', 'other corpse'].map(identity) }),
    corpse: ({ op, target }) => op === 'inspect' ? { ok: true, key: target === 'other corpse' ? 'other' : 'body', distanceFt: 10, hasMouth: true, undeadAtDeath: false, diedAt: -5 } :
      { communicates: true, hostile, claims: [claim('oldLayout', -10, -10), claim('afterDeath', -10, -4), claim('laterKnowledge', 0, -10), claim('future', -10, 100)] }
  });
  const s = w.session(['observe', 'Speak with Dead', 'deadQuestion']);
  for (const actor of ['caster', 'other']) action(s, actor, 'observe');
  assert.equal(cast(s, 'caster', 'Speak with Dead', { target: 'corpse' }).status, 'resolved');
  assert.equal(action(s, 'caster', 'deadQuestion', { question: 'What do you know about the room?' }).status, 'resolved');
  assert.deepEqual(s.ledger.factsFor('caster').filter(x => x.predicate !== 'identity').map(x => x.predicate), ['oldLayout']);
  assert.equal(cast(s, 'other', 'Speak with Dead', { target: 'alias' }).status, 'no-answer');
  hostile = true;
  assert.equal(cast(s, 'other', 'Speak with Dead', { target: 'other corpse' }).status, 'resolved');
  action(s, 'other', 'deadQuestion', { question: 'What do you know about the room?' });
  assert.deepEqual(s.ledger.factsFor('other').filter(x => x.predicate !== 'identity').map(x => x.predicate), ['reportedClaim']);
});

test('repeated divinations roll the cumulative d100 thresholds; only a completed long rest resets them', () => {
  let rest = false, w,authority,revision=0;
  const state=createInformationState({verifyLongRest:e=>authority.consume(e,'information')===e});
  const rolls = [25, 51, 75, 100, 25];
  w = fixture({
    time: (req, charge) => {
      if (req.method === 'longRest' && !rest) return { status: 'denied' };
      if (!charge('fixture reservation')) return { status: 'denied' };
      if(req.method==='longRest')authority.begin('caster','long');
      w.advance(req.method === 'longRest' ? 28800 : req.timing.minimumSeconds);
      const recoveryEvent=req.method==='longRest'?authority.apply(authority.finish('caster').recovery).event:null;
      return { status: 'completed', ...(recoveryEvent?{recoveryEvent}:{}) };
    },
    dice: () => ({ roll: rolls.shift() }),
    oracle: ({ op }) => op === 'validate' ? { ok: true } : { answer: 'The watch changes at dusk.' }
  },state);
  authority=new RestAuthority({clock:w.adapters.now,health:()=>({hp:1,dead:false}),revision:()=>revision,
    actors:[{id:'caster',lastLongRestFinished:-57600}],recover:()=>({ok:true,evidence:{revision:++revision}})});
  const s = w.session(['Divination', 'longRest']);
  const ask = () => cast(s, 'caster', 'Divination', { question: 'When does the watch change?', about: 'the watch change', when: w.adapters.now() + 60 });
  assert.equal(ask().status, 'resolved');
  assert.equal(ask().status, 'no-answer');
  assert.equal(action(s, 'caster', 'longRest').status, 'denied');
  assert.equal(ask().status, 'resolved');
  assert.equal(ask().status, 'no-answer');
  assert.equal(ask().status, 'no-answer');
  assert.equal(s.ledger.factsFor('caster').length, 2);
  w.advance(28800);
  rest = true;
  assert.equal(action(s, 'caster', 'longRest').status, 'resolved');
  assert.equal(ask().status, 'resolved');
  assert.equal(ask().status, 'no-answer');
  assert.deepEqual(w.calls.filter(x => x.name === 'dice').map(x => [x.request.sides, x.request.chancePercent]), [[100, 25], [100, 50], [100, 75], [100, 100], [100, 25]]);
});

test('shared handlers preserve knowledge without exposing another actor private event sequence',()=>{
  function world(extra){
    const state=createInformationState(),w=fixture({geometry:()=>access,
      perceive:({observer})=>({observations:observer==='other'?[{sense:'sight',subject:'private',predicate:'answer',value:42}]:
        [identity('prep'),{sense:'sight',subject:'gate',predicate:'open',value:true}]}),communication:()=>({ok:true})},state);
    const first=w.session(['observe','report']);
    if(extra)action(first,'other','observe');
    const observed=action(first,'scout','observe'),view=first.projectDecision('scout');
    const second=w.session(['observe','report']);
    assert.deepEqual(second.projectDecision('scout'),view);
    assert.deepEqual(second.projectDecision('prep').facts,[]);
    const gate=view.facts.find(f=>f.predicate==='open');
    const report=action(second,'scout','report',{to:'prep',factIds:[gate.id]});
    assert.equal(report.status,'resolved');assert.equal(first.receive(report).status,'received');
    assert.equal(second.projectDecision('prep').facts[0].value,true);
    assert.equal(first.receive(report).status,'rejected');
    return {observed,view};
  }
  assert.deepEqual(world(false),world(true));
});

test('genuine recovery resets only divination repeats, across resolver instances',()=>{
  let authority,revision=0;
  const state=createInformationState({verifyLongRest:e=>authority.consume(e,'information')===e});
  const w=fixture({
    geometry:({op})=>op==='scryProfile'?{ok:true,samePlane:true,key:'canonical-person',acquaintance:'firsthand',connection:'none'}:access,
    perceive:()=>({observations:[identity('person'),identity('corpse')]}),save:()=>({success:true}),
    corpse:()=>({ok:true,key:'canonical-corpse',distanceFt:5,hasMouth:true,undeadAtDeath:false,diedAt:-1}),
    oracle:({op})=>op==='validate'?{ok:true}:{answer:'The watch changes at dusk.'},dice:()=>({roll:100})
  },state);
  authority=new RestAuthority({clock:w.adapters.now,health:()=>({hp:1,dead:false}),revision:()=>revision,
    actors:[{id:'caster',lastLongRestFinished:-57600}],recover:()=>({ok:true,evidence:{revision:++revision}})});
  const fresh=()=>w.session(['observe','Scrying','Speak with Dead','Divination','longRest']);
  const ask=s=>cast(s,'caster','Divination',{question:'When does the watch change?',about:'the watch',when:w.adapters.now()+60});
  let s=fresh();action(s,'caster','observe');ask(s);
  s=fresh();ask(s);assert.equal(w.calls.filter(c=>c.name==='dice').at(-1).request.chancePercent,25);
  assert.equal(cast(s,'caster','Scrying',{target:'person',mode:'creature'}).status,'no-answer');
  assert.equal(cast(s,'caster','Speak with Dead',{target:'corpse'}).status,'resolved');
  const counterfeit=action(s,'caster','longRest');
  assert.equal(counterfeit.status,'unsupported'); // bare completedLongRest:true cannot reset
  authority.begin('caster','long');w.advance(28800);
  const event=authority.apply(authority.finish('caster').recovery).event;
  assert.equal(s.acceptRecovery({...event}).status,'rejected');
  s=fresh();assert.equal(s.acceptRecovery(event).status,'accepted');
  const rolls=w.calls.filter(c=>c.name==='dice').length;ask(s);
  assert.equal(w.calls.filter(c=>c.name==='dice').length,rolls);
  assert.equal(s.acceptRecovery(event).status,'rejected');
  assert.equal(cast(fresh(),'caster','Scrying',{target:'person',mode:'creature'}).status,'invalid');
  assert.equal(cast(fresh(),'caster','Speak with Dead',{target:'corpse'}).status,'no-answer');
  authority.begin('caster','short');w.advance(3600);
  const short=authority.apply(authority.finish('caster').recovery).event;
  assert.equal(s.acceptRecovery(short).status,'rejected');ask(s);
  assert.equal(w.calls.filter(c=>c.name==='dice').at(-1).request.chancePercent,25);
});

test('Commune distinguishes a correct negative, unclear, and cast-level no answer', () => {
  const answers = ['no', 'unclear'];
  const w = fixture({ dice: () => ({ roll: 25 }), oracle: ({ op }) => op === 'validate' ? { ok: true } : { answer: answers.shift() } });
  const s = w.session(['Commune', 'communeQuestion']);
  assert.equal(cast(s, 'caster', 'Commune').status, 'resolved');
  action(s, 'caster', 'communeQuestion', { question: 'Is the fixture bell broken?' });
  action(s, 'caster', 'communeQuestion', { question: 'Is the fixture keeper awake?' });
  assert.deepEqual(s.ledger.factsFor('caster').map(x => [x.predicate, x.value]), [['divineAnswer', false], ['answerStatus', 'unclear']]);
  assert.equal(cast(s, 'caster', 'Commune').status, 'no-answer');
  assert.equal(s.ledger.factsFor('caster').length, 2);
});

test('ritual and costly component requirements flow through a single authoritative transaction', () => {
  let hasTokens = false, incense = 1;
  const w = fixture({
    components: ({ requirements }) => ({ ok: requirements.materials.every(m => m.focusOrPouchAllowed ||
      (m.item === 'marked divinatory tokens' && hasTokens) || (m.item === 'incense' && incense > 0)) }),
    pay: ({ request }) => {
      const consumed = request.components.materials.filter(m => m.consumed);
      if (consumed.length && incense < 1) return { ok: false };
      for (const m of consumed) incense -= m.quantity;
      return { ok: true, costs: consumed.map(m => ({ item: m.item, quantity: m.quantity })) };
    },
    dice: () => ({ roll: 100 }),
    oracle: ({ method, op }) => op === 'validate' ? { ok: true } : { answer: method === 'Augury' ? 'Indifference' : 'At dusk.' }
  });
  const s = w.session(['Augury', 'Divination']);
  const augur = () => cast(s, 'caster', 'Augury', { route: 'ritual', course: 'wait outside the fixture', when: 900 });
  assert.equal(augur().status, 'denied'); // a generic focus alone is insufficient
  hasTokens = true;
  const e = augur();
  assert.equal(e.status, 'resolved');
  assert.equal(e.trace.timing.extraSeconds, 600);
  assert.equal(e.at, 660);
  assert.deepEqual(e.trace.costs, []);
  const d = cast(s, 'caster', 'Divination', { route: 'ritual', question: 'When?', about: 'fixture watch', when: 1500 });
  assert.equal(d.status, 'resolved');
  assert.equal(d.trace.timing.base.unit, 'action');
  assert.equal(d.trace.timing.extraSeconds, 600);
  assert.deepEqual(d.trace.costs, [{ item: 'incense', quantity: 1 }]);
  assert.equal(incense, 0);
  assert.equal(w.calls.filter(x => x.name === 'pay').length, 2);
  const lore = describeAction('Legend Lore');
  assert.deepEqual(lore.components.materials.map(m => [m.quantity, m.minCp, m.consumed, m.focusOrPouchAllowed]), [[1, 25000, true, false], [4, 5000, false, false]]);
  assert.equal(describeAction('Clairvoyance', { sense: 'hearing' }).components.materials[0].item, 'jeweled horn');
});

test('missing and explicitly unsupported semantics are not a failed roll or an answer', () => {
  const w = fixture();
  const s = w.session(['Arcane Eye']);
  const cmd = { actor: 'caster', opportunity: 'Arcane Eye', args: { route: 'slot' } };
  assert.match(s.validate(cmd).gap, /geometry/);
  assert.equal(s.resolve(cmd).status, 'unsupported');
  assert.equal(w.calls.length, 0);
  const v = fixture({ geometry: () => ({ unsupported: 'vertical traversal' }), perceive: () => ({ observations: [] }) });
  const t = v.session(['Arcane Eye']);
  assert.match(t.resolve(cmd).gap, /vertical traversal/);
  assert.deepEqual(t.ledger.factsFor('caster'), []);
});

test('two prepared information actions share the scheduler clock without serializing their durations', () => {
  const w=fixture({geometry:({actor})=>({...access,scope:actor}),
    skill:()=>({ok:true,source:'synthetic:investigation'}),
    perceive:({observer})=>({observations:[{sense:'sight',subject:observer,predicate:'foundClue',value:true}]})});
  const s=w.session(['investigate']);
  const a=s.prepare({actor:'a',opportunity:'investigate',args:{}});
  const b=s.prepare({actor:'b',opportunity:'investigate',args:{}});
  assert.equal(a.status,'pending');assert.equal(b.status,'pending');
  assert.ok(!w.calls.some(c=>['time','pay','skill','perceive'].includes(c.name)));
  assert.deepEqual(s.ledger.factsFor('a'),[]);
  assert.equal(s.charge(a.handle,{reservation:'a'}),true);
  assert.equal(s.charge(b.handle,{reservation:'b'}),true);
  assert.throws(()=>s.charge(a.handle,{reservation:'a-again'}),/at most once/);
  w.advance(5);const eb=s.finish(b.handle,{status:'completed'});
  w.advance(5);const ea=s.finish(a.handle,{status:'completed'});
  assert.equal(eb.at,5);assert.equal(ea.at,10);
  assert.equal(s.ledger.factsFor('b')[0].at,5);
  assert.equal(s.ledger.factsFor('a')[0].at,10);
  assert.equal(w.calls.filter(c=>c.name==='pay').length,2);
  assert.ok(!w.calls.some(c=>c.name==='time'));
  assert.throws(()=>s.finish(a.handle,{status:'completed'}),/finished information handle/);
  assert.throws(()=>s.finish({}, {status:'completed'}),/information handle/);
});

test('an interrupted externally scheduled action keeps its paid cost and yields no information', () => {
  const w=fixture({geometry:()=>access,skill:()=>({ok:true,source:'synthetic:investigation'}),
    perceive:()=>({observations:[identity('hidden clue')]})});
  const s=w.session(['investigate']);
  const p=s.prepare({actor:'scout',opportunity:'investigate',args:{}});
  assert.equal(s.charge(p.handle,{reservation:'paid search'}),true);
  w.advance(3);const e=s.finish(p.handle,{status:'interrupted'});
  assert.equal(e.status,'interrupted');assert.equal(e.trace.payment,'paid');
  assert.equal(e.trace.costs.length,1);assert.deepEqual(s.ledger.factsFor('scout'),[]);
  assert.ok(!w.calls.some(c=>c.name==='skill'||c.name==='perceive'));
});


test('authenticated memory loss changes usable knowledge across resolvers, not other recipients or the preserved source journal',()=>{
  const state=createInformationState(),issued=new WeakSet();
  const f=fixture({geometry:()=>access,perceive:({at})=>({observations:at===0?[identity('recipient')]:[
    {sense:'sight',subject:'gate',predicate:'attack',value:'gargoyles'}]}),communication:()=>({ok:true})},state);
  const s=f.session(['observe','report']),memory=bindMemoryEffects({state,clock:f.adapters.now,verify:e=>issued.delete(e)});
  action(s,'witness','observe');f.advance(3);action(s,'witness','observe');
  const before=s.projectDecision('witness').facts,seen=before.find(f=>f.subject==='gate');
  const delivered=action(s,'witness','report',{to:'recipient',factIds:[seen.id]});assert.equal(s.receive(delivered).status,'received');
  f.advance(5);
  const loss=Object.freeze({id:'fog-ended',actor:'witness',curse:'gwishin-memory',sourceRef:'fixture:source-adjudicated-fog',kind:'forget',at:8,from:2,through:8});
  assert.equal(memory.accept(loss).status,'rejected');issued.add(loss);
  assert.equal(memory.accept({...loss}).status,'rejected');assert.equal(memory.accept(loss).status,'accepted');
  assert.equal(memory.accept(loss).status,'rejected');
  assert.deepEqual(s.projectDecision('witness').facts,before.filter(f=>f.at<2));
  assert.ok(s.projectDecision('recipient').facts.some(f=>f.subject==='gate'),'another actor was not selected');
  assert.equal(action(s,'witness','report',{to:'recipient',factIds:[seen.id]}).status,'invalid');
  const next=f.session(['observe','report']);assert.deepEqual(next.projectDecision('witness'),s.projectDecision('witness'));
  f.advance(1);
  const restore=Object.freeze({id:'actual-paid-restoration',actor:'witness',curse:loss.curse,sourceRef:'fixture:source-adjudicated-restoration',kind:'restore',at:9});
  issued.add(restore);assert.equal(memory.accept(restore).status,'accepted');
  assert.deepEqual(next.projectDecision('witness').facts,before,'restoration reopens the same observations, not invented facts');
  assert.equal(action(next,'witness','report',{to:'recipient',factIds:[seen.id]}).status,'resolved');
  assert.throws(()=>bindMemoryEffects({state,clock:f.adapters.now,verify:()=>true}),/one authenticated/);
});

test('overlapping memory effects, fresh learning and interrupted reports preserve their own causal times',()=>{
  const state=createInformationState(),issued=new WeakSet();
  const f=fixture({geometry:()=>access,perceive:()=>({observations:[identity('recipient'),
    {sense:'sight',subject:'gate',predicate:'attack',value:'gargoyles'}]}),communication:()=>({ok:true})},state);
  const s=f.session(['observe','report']),memory=bindMemoryEffects({state,clock:f.adapters.now,verify:e=>issued.delete(e)});
  action(s,'witness','observe');
  const fact=s.projectDecision('witness').facts.find(f=>f.subject==='gate');
  const pending=s.prepare({actor:'witness',opportunity:'report',args:{to:'recipient',factIds:[fact.id]}});
  assert.equal(pending.status,'pending');s.charge(pending.handle,'authorized-fixture-report');
  f.advance(1);
  const effect=(id,curse,kind='forget')=>{const e=Object.freeze({id,curse,kind,actor:'witness',sourceRef:'fixture:verified-effect',at:f.adapters.now(),from:0,through:1});issued.add(e);return e;};
  assert.equal(memory.accept(effect('a','first')).status,'accepted');assert.equal(memory.accept(effect('b','second')).status,'accepted');
  assert.equal(s.finish(pending.handle,{status:'completed'}).status,'failed','forgotten before speech completed');
  action(s,'witness','observe');
  assert.ok(s.projectDecision('witness').facts.every(f=>f.at===1),'new learning after loss in the same second is retained');
  assert.ok(s.projectDecision('witness').facts.length);
  assert.equal(memory.accept(effect('restore-a','first','restore')).status,'accepted');
  assert.ok(s.projectDecision('witness').facts.every(f=>f.at===1),'another active effect still hides old memory');
  f.advance(1);action(s,'witness','observe');
  const learned=s.projectDecision('witness').facts;assert.ok(learned.length);assert.ok(learned.every(f=>f.at>=1));
  assert.equal(memory.accept(effect('restore-b','second','restore')).status,'accepted');
  assert.ok(s.projectDecision('witness').facts.some(f=>f.id===fact.id));
  assert.ok(s.projectDecision('witness').facts.some(f=>f.at===2),'new observations are retained too');
});

test('late speech and telepathy receipts are execution gaps, not fresh learning after memory loss',()=>{
  for(const method of ['report','familiarReport'])for(const sameSecond of [false,true]){
    const state=createInformationState(),issued=new WeakSet();
    const f=fixture({geometry:()=>access,communication:()=>({ok:true}),
      familiar:()=>({ok:true,owner:'recipient',body:'sender',distanceFt:5}),
      perceive:()=>({observations:[identity('recipient'),{sense:'sight',subject:'fog',predicate:'seen',value:true}]})},state);
    const s=f.session(['observe',method]),memory=bindMemoryEffects({state,clock:f.adapters.now,verify:e=>issued.delete(e)});
    action(s,'sender','observe');f.advance(1);
    const fact=s.projectDecision('sender').facts.find(f=>f.subject==='fog');
    const report=()=>action(s,'sender',method,{to:'recipient',factIds:[fact.id]});
    const receipt=report();assert.equal(receipt.status,'resolved');
    if(!sameSecond)f.advance(1);
    const loss=Object.freeze({id:'fog-ended',actor:'recipient',curse:'gwishin-memory',sourceRef:'fixture:verified-fog',
      kind:'forget',at:f.adapters.now(),from:0,through:f.adapters.now()});
    issued.add(loss);assert.equal(memory.accept(loss).status,'accepted');
    const reopened=f.session(['observe',method]);
    const late=reopened.receive(receipt);
    assert.equal(late.status,'unsupported');assert.match(late.gap,/causal boundary/);
    assert.deepEqual(late.facts,[]);assert.deepEqual(reopened.projectDecision('recipient').facts,[]);
    assert.equal(reopened.receive(receipt).status,'rejected');
    // This is a genuinely repeated communication, after the loss, including
    // the same timestamp. Its new receipt must remain usable and recoverable.
    const fresh=report();assert.equal(reopened.receive(fresh).status,'received');
    const learned=reopened.projectDecision('recipient').facts;
    assert.equal(learned.length,1);assert.equal(learned[0].provenance.heardAt,f.adapters.now());
  }
});

test('receipt consumption must be immediate, while another recipient memory change cannot invalidate it',()=>{
  const state=createInformationState(),issued=new WeakSet();
  const f=fixture({geometry:()=>access,communication:()=>({ok:true}),
    perceive:()=>({observations:[identity('recipient'),{sense:'sight',subject:'fog',predicate:'seen',value:true}]})},state);
  const s=f.session(['observe','report']),memory=bindMemoryEffects({state,clock:f.adapters.now,verify:e=>issued.delete(e)});
  action(s,'sender','observe');
  const fact=s.projectDecision('sender').facts.find(f=>f.subject==='fog');
  const report=()=>action(s,'sender','report',{to:'recipient',factIds:[fact.id]});
  const delayed=report();f.advance(1);
  assert.equal(s.receive(delayed).status,'unsupported');
  const fresh=report(),other=Object.freeze({id:'other-loss',actor:'other',curse:'gwishin-memory',sourceRef:'fixture:verified-fog',
    kind:'forget',at:1,from:0,through:1});
  issued.add(other);assert.equal(memory.accept(other).status,'accepted');
  assert.equal(s.receive(fresh).status,'received');
  assert.equal(s.projectDecision('recipient').facts.length,1);
});
