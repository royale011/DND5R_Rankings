import test from 'node:test';
import assert from 'node:assert/strict';
import {AdventureSession} from '../strength/adventure/session.mjs';

// Synthetic only. Version is composite so quotes from two Actors cannot each
// purchase the same balance. No simulator numbers are maintained in the kernel.
function ledger({slots = 2, shared = {balance: 1, revision: 0}, denyRest = false} = {}) {
  const actor = {hp: 5, slots: {1: slots}, p: {hp: 9}, con: null, bonus: true, react: true,
    used: new Set(['known-use']), dead: false, paid: 0};
  let revision = 0;
  const version = () => `${revision}:${shared.revision}`;
  const io = {
    snapshot: () => ({version: version(), state: actor}),
    enumerate: ({claim}) => claim === 'shared' ? (shared.balance ? [{path: 'pool', cost: {pool: 1}}] : []) :
      claim === 'slot' && actor.slots[1] ? [{path: 'rank-1', cost: {rank1: 1}}] : [],
    commit(request, {path, cost, expectedVersion}) {
      if (expectedVersion !== version() || !io.enumerate(request).some(p => p.path === path &&
        JSON.stringify(p.cost) === JSON.stringify(cost))) return false;
      if (path === 'pool') { shared.balance--; shared.revision++; } else actor.slots[1]--;
      actor.paid++;
      revision++;
      return true;
    },
    finishRest({expectedVersion}) {
      if (denyRest || version() !== expectedVersion) return {ok: false, reason: 'fixture refusal'};
      const fromHp = actor.hp;
      actor.hp = actor.p.hp;
      actor.slots[1] = slots;
      revision++;
      return {ok: true, recovery: {fromHp, toHp: actor.hp, sourceRef: 'synthetic:recovery'}};
    }
  };
  return {actor, io, touch: () => revision++, shared};
}
const zone = id => ({id, sourceRef: `synthetic:zone:${id}`});
const edge = (from, to) => ({id: `${from}-${to}`, from, to, sourceRef: 'synthetic:path'});
const good = (...effects) => ({ok: true, effects});
const custody = (entityId, at, fromHolder, toHolder) => ({kind: 'custody', entityId, at, fromHolder, toHolder});
const move = (from, to, ids, loads = ids, capacity = loads.length, mode = 'movement') => ({kind: 'transfer',
  mode, edgeId: `${from}-${to}`, from, to, ids, capacity, loads: loads.map(id => ({id, units: 1}))});
const delivery = (id, entityId, zone, recipient) => ({id, kind: 'delivery', entityId, zone,
  ...(recipient ? {recipient} : {}), sourceRef: 'synthetic:delivery'});
const goal = (id, kind, ...predicates) => ({id, kind, predicates, sourceRef: 'synthetic:objective'});
const item = (id, zone, kind = 'item') => ({id, zone, kind});
const declare = (op, extra = {}) => ({adapterId: 'reviewed', op, ...extra});
function fixture({a = ledger(), b = ledger(), resolves = {}, publicMenu = [], ...overrides} = {}) {
  const adapter = {id: 'reviewed', sourceRef: 'synthetic:rules', testRefs: ['synthetic:contracts'], edition: 'fixture-1',
    propose: v => v.briefing.menu,
    precheck: (_v, d) => ({channel: d.rest ? 'exclusive' : d.opportunityId ? 'reaction' : d.channel ?? 'main',
      duration: d.duration ?? 1, occupancy: d.occupancy ?? Math.max(1, d.duration ?? 1),
      payment: d.timing ? {timing: d.timing, claim: d.claim ?? 'slot'} : null, rest: d.rest ?? null}),
    begin: () => good(),
    resolve: ctx => resolves[ctx.attempt.op]?.(ctx) ?? good(),
    world: ({attempt}) => ({ok: true, interruptActors: attempt.interruptActors, reason: 'explicit disturbance'})};
  const s = new AdventureSession({sourceSnapshot: 'synthetic:scenario-revision', adapters: [adapter],
    actors: [{id: 'a', identity: 'A', zone: 'museum', io: a.io}, {id: 'b', identity: 'B', zone: 'exit', io: b.io}],
    briefing: {menu: publicMenu}, zones: ['museum', 'exit', 'far'].map(zone),
    edges: [edge('museum', 'exit'), edge('exit', 'museum')],
    knowledgeView: id => id === 'a' ? [{text: 'remembered clue', sourceRef: 'synthetic:witness'}] : [],
    geometry: {sense: () => []}, ...overrides});
  function start(id, op, extra) {
    const [quote] = s.quotes(id, declare(op, extra));
    assert.ok(quote, 'fixture expected a legal quote');
    return s.start(quote);
  }
  return {s, a, b, start};
}

 test('taking an egg and leaving is not a recipient handoff', () => {
  const {s, start} = fixture({entities: [item('egg', 'museum')], predicates: [delivery('egg-to-b', 'egg', 'exit', 'b')],
    objectives: [goal('gift', 'all', 'egg-to-b'), goal('joint', 'any', 'egg-to-b')], resolves: {
      take: () => good(custody('egg', 'museum', null, 'a')),
      leave: () => good(move('museum', 'exit', ['a'], ['a', 'egg'])),
      give: () => good(custody('egg', 'exit', 'a', 'b'))}});
  start('a', 'take'); s.nextEvent();
  assert.equal(s.position('egg').holder, 'a');
  start('a', 'leave'); s.nextEvent();
  assert.equal(s.position('a').at, 'exit');
  assert.equal(s.position('egg').at, 'exit');
  assert.equal(s.position('egg').holder, 'a');
  assert.equal(s.outcome()[0].value, false);
  assert.deepEqual(s.audit().at(-1).delivered, []);
  start('a', 'give'); s.nextEvent();
  assert.equal(s.position('egg').holder, 'b');
  assert.deepEqual(s.outcome().map(o => o.value), [true, true]);
  assert.deepEqual(s.audit().flatMap(e => e.delivered), ['egg']);
});

 test('a repeated passenger trip is not a second distinct delivery', () => {
  const {s, start} = fixture({entities: ['p1', 'p2'].map(id => item(id, 'museum', 'passenger')),
    predicates: [delivery('d1', 'p1', 'exit'), delivery('d2', 'p2', 'exit')],
    objectives: [goal('evac', 'fraction', 'd1', 'd2')], resolves: {
      over: () => good(move('museum', 'exit', ['p1', 'p2'], ['p1', 'p2'], 1, 'teleport')),
      there: () => good(move('museum', 'exit', ['p1'], ['p1'], 1, 'teleport')),
      back: () => good(move('exit', 'museum', ['p1'], ['p1'], 1, 'teleport'))}});
  start('a', 'over'); s.nextEvent();
  assert.match(s.audit().at(-1).reason, /capacity/);
  assert.equal(s.position('p1').at, 'museum');
  for (const op of ['there', 'back', 'there']) { start('a', op); s.nextEvent(); }
  const [outcome] = s.outcome();
  // The invalid capacity handler is a model defect, not a failed character
  // attempt worth zero. Delivery counts stay inspectable, but no score escapes.
  assert.equal(outcome.value, null);
  assert.equal(outcome.fraction, 0.5);
  assert.equal(outcome.scorable, false);
  assert.match(s.assessment().executionFaults[0].reason,/capacity/);
  assert.equal(outcome.unit, 'fraction');
  assert.deepEqual(outcome.delivered, ['p1']);
  assert.equal(s.position('p2').at, 'museum');
  assert.deepEqual(s.audit().flatMap(e => e.delivered), ['p1']);
  assert.equal(s.now, 4); // Including the failed attempt and the actual return trip.
});

 test('parallel actors resolve together; one action channel cannot overlap itself', () => {
  const {s, start} = fixture();
  const first = start('a', 'work', {duration: 8, occupancy: 10});
  const second = start('b', 'work', {duration: 8});
  assert.throws(() => start('a', 'work'), /occupied/);
  assert.equal(s.nextEvent(), 8);
  assert.throws(() => start('a', 'work'), /occupied/);
  assert.deepEqual(s.audit().filter(e => e.type === 'completion').map(e => [e.actionId, e.at, e.elapsed]),
    [[first, 8, 8], [second, 8, 8]]);
  s.advanceTo(10);
  assert.equal(start('a', 'work'), 'a3');
});

test('main and bonus channels coexist; an exclusive activity blocks both', () => {
  const {s, start} = fixture();
  const main = start('a', 'main', {channel:'main', duration:6});
  const bonus = start('a', 'bonus', {channel:'bonus', duration:6});
  assert.throws(() => start('a', 'again', {channel:'bonus'}), /occupied/);
  assert.throws(() => start('a', 'rest', {rest:'short', duration:3600}), /occupied/);
  s.advanceTo(6);
  assert.deepEqual(s.audit().filter(e => e.type === 'completion').map(e => e.actionId), [main, bonus]);
  start('a', 'rest', {rest:'short', duration:3600});
  assert.throws(() => start('a', 'bonus', {channel:'bonus'}), /occupied/);
});

test('authority revision is absent from observations but still rejects stale quotes', () => {
  const {s,a}=fixture();
  const before=s.view('a');
  const [quote]=s.quotes('a',declare('work',{timing:'start'}));
  a.touch();
  assert.deepEqual(s.view('a'),before);
  assert.equal('version' in before.observation.own,false);
  assert.throws(() => s.start(quote),/stale/);
});

test('a genuinely instantaneous operation adds no invented second to the clock', () => {
  const {s,start}=fixture();
  start('a','free',{channel:'free',duration:0,occupancy:0});
  assert.equal(s.nextEvent(),0);
  start('a','main',{duration:0,occupancy:6});
  assert.equal(s.nextEvent(),0);
  assert.throws(() => start('a','main',{duration:0,occupancy:6}),/occupied/);
});

 test('dead, stale, and unsupported declarations cannot start or pay', () => {
  const {s, a, b} = fixture();
  const [deadQuote] = s.quotes('a', declare('work', {timing: 'start'}));
  a.actor.dead = true;
  assert.throws(() => s.start(deadQuote), /dead/);
  const [stale] = s.quotes('b', declare('work', {timing: 'start'}));
  b.touch();
  assert.throws(() => s.start(stale), /stale/);
  assert.throws(() => s.quotes('b', {adapterId: 'unknown'}), /unsupported adapter/);
  assert.equal(s.totals().events, 0);
  assert.equal(a.actor.slots[1], 2);
  assert.equal(b.actor.slots[1], 2);
});

 test('hidden suitability fails on the authority side at the declared cost timing', () => {
  const declaration = {op: 'extract', target: 'egg', timing: 'completion', duration: 3};
  const {s, a, start} = fixture({publicMenu: [declaration], entities: [item('egg', 'museum')],
    predicates: [delivery('gift', 'egg', 'exit', 'b')], objectives: [goal('gift', 'all', 'gift')], resolves: {
      extract: () => ({ok: false, reason: 'hidden immunity', information: [{sourceRef: 'synthetic:check'}]})}});
  const before = s.view('a').observation.facts;
  assert.deepEqual(s.view('a').attempts, [declare('extract', declaration)]);
  const action = start('a', 'extract', declaration);
  assert.equal(a.actor.slots[1], 2);
  s.advanceTo(3);
  assert.equal(a.actor.slots[1], 1);
  assert.equal(a.actor.paid, 1);
  const paid = s.audit().find(e => e.type === 'payment');
  assert.deepEqual([paid.actionId, paid.at, paid.phase, paid.accepted], [action, 3, 'completion', true]);
  assert.equal(paid.before.a.state.slots[1], 2);
  assert.equal(paid.after.a.state.slots[1], 1);
  assert.equal(s.audit().at(-1).type, 'failure');
  assert.equal(s.audit().at(-1).reason, 'hidden immunity');
  assert.deepEqual(s.audit().at(-1).information, [{sourceRef: 'synthetic:check'}]);
  assert.deepEqual(s.view('a').observation.facts, before);
  assert.equal(s.position('egg').holder, null);
  assert.equal(s.outcome()[0].value, false);
  start('a', 'extract', {...declaration, timing: 'success'});
  s.nextEvent();
  assert.equal(a.actor.paid, 1);
  assert.equal(s.totals().byType.payment, 1);
});

 test('refused/interrupted rest has no token; recovery opens a bridgeable window', () => {
  const {s, a, b, start} = fixture({b: ledger({denyRest: true}), worldEvents: [
    {at: 4, adapterId: 'reviewed', sourceRef: 'synthetic:noise', interruptActors: ['a']}]});
  const facts = s.view('a').observation.facts;
  const denied = start('b', 'rest', {rest: 'long', duration: 3});
  const interrupted = start('a', 'rest', {rest: 'long', duration: 8});
  assert.equal(s.nextEvent(), 3);
  assert.equal(s.preparationToken(denied), null);
  assert.equal(b.actor.hp, 5);
  assert.equal(s.audit().at(-1).reason, 'fixture refusal');
  assert.equal(s.nextEvent(), 4);
  assert.equal(s.preparationToken(interrupted), null);
  assert.equal(a.actor.hp, 5);
  assert.equal(s.audit().at(-1).type, 'interruption');
  assert.equal(s.audit().at(-1).triggerRef, 'synthetic:noise');
  const completed = start('a', 'rest', {rest: 'long', duration: 8});
  s.advanceTo(12);
  assert.equal(a.actor.hp, 9);
  assert.deepEqual(s.preparationToken(completed), {id: completed, actorId: 'a', kind: 'long-rest', completed: true});
  assert.equal(s.preparationToken(interrupted), null);
  assert.deepEqual(s.view('a').observation.facts, facts);
  const recovered = s.audit().filter(e => e.type === 'rest-recovery' && e.recovery !== null);
  assert.deepEqual(recovered.map(e => [e.actionId, e.before.a.state.hp, e.after.a.state.hp]), [[completed, 5, 9]]);
});

 test('two delayed quotes cannot double-spend an expensive shared resource', () => {
  const pool = {balance: 1, revision: 0};
  const {s, a, b} = fixture({a: ledger({shared: pool}), b: ledger({shared: pool})});
  const d = declare('work', {timing: 'completion', claim: 'shared', duration: 2});
  const [qa] = s.quotes('a', d);
  const [qb] = s.quotes('b', d);
  assert.equal(qa.path, qb.path);
  assert.equal(qa.version, qb.version);
  s.start(qa); s.start(qb);
  assert.equal(pool.balance, 1);
  s.nextEvent();
  assert.equal(pool.balance, 0);
  assert.deepEqual([a.actor.paid, b.actor.paid], [1, 0]);
  assert.deepEqual(s.audit().filter(e => e.type === 'payment').map(e => [e.actorId, e.accepted]), [['a', true], ['b', false]]);
  assert.equal(s.totals().byType.completion, 1);
  assert.equal(s.totals().byType.failure, 1);
});

 test('hidden maps have identical initial observations and menus', () => {
  const menu = [{op: 'probe', target: 'rumored-container'}];
  const left = fixture({publicMenu: menu, entities: [item('secret-egg', 'far')], resolves: {probe: () => good()}}).s;
  const right = fixture({publicMenu: menu, entities: [item('secret-passenger', 'museum', 'passenger')],
    resolves: {probe: () => ({ok: false, reason: 'wrong information'})}}).s;
  const v = left.view('a');
  assert.deepEqual(v, right.view('a'));
  assert.deepEqual(v.observation.visible, []);
  assert.equal(v.kind, 'proposal');
  assert.deepEqual(v.observation.own.state.used, ['known-use']);
  assert.throws(() => { v.observation.own.state.slots[1] = 200; }, TypeError);
  assert.throws(() => { v.attempts.push(declare('other')); }, TypeError);
  assert.deepEqual(left.audit(), []);
});

 test('deadline cancels a due action before payment or arrival; trace is display only', () => {
  function run(readTrace) {
    const {s, a, start} = fixture({deadline: {at: 4, sourceRef: 'synthetic:cutoff'}, resolves: {
      go: () => good(move('museum', 'exit', ['a']))}});
    const id = start('a', 'go', {duration: 4, timing: 'completion'});
    if (readTrace) assert.equal(s.trace(1).length, 1);
    s.advanceTo(20);
    assert.equal(s.now, 20);
    assert.equal(a.actor.slots[1], 2);
    assert.equal(s.position('a').at, 'museum');
    assert.equal(s.totals().byType.completion, undefined);
    assert.equal(s.audit().at(-1).actionId, id);
    assert.deepEqual([s.audit().at(-1).at, s.audit().at(-1).reason], [4, 'deadline']);
    assert.equal(s.trace(0).length, 0);
    assert.equal(s.totals().events, s.audit().length);
    assert.throws(() => s.advanceTo(19), /monotonic/);
    return {audit: s.audit(), totals: s.totals(), outcome: s.outcome()};
  }
  assert.deepEqual(run(true), run(false));
});

 test('a declared reaction consumes its explicit opportunity and start payment once', () => {
  const {s, a, start} = fixture({opportunities: [{id: 'signal', actorId: 'a', at: 0, until: 9,
    sourceRef: 'synthetic:signal'}]});
  const reaction = {opportunityId: 'signal', timing: 'start'};
  start('a', 'react', reaction);
  assert.equal(a.actor.paid, 1);
  assert.equal(a.actor.slots[1], 1);
  assert.equal(s.audit().find(e => e.type === 'start').opportunity.id, 'signal');
  s.nextEvent();
  assert.throws(() => start('a', 'react', reaction), /opportunity/);
  assert.equal(a.actor.paid, 1);
  assert.equal(s.totals().byType.payment, 1);
});
