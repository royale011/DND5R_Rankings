// Authority-side kernel. Keep the session, quote API and audit off the controller side;
// give a controller only view(actorId), and broker its chosen declaration.
function requireThat(ok, message) { if (!ok) throw new Error(message); }
function callback(object, key) {
  requireThat(typeof object?.[key] === 'function', `unsupported callback: ${key}`);
  return object[key].bind(object);
}
const name = x => typeof x === 'string' && x.length > 0;
const seconds = x => Number.isSafeInteger(x) && x >= 0;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const errorText = e => String(e?.message ?? e);
// An ordinary in-world refusal is different from missing/broken model code.
class ResolutionRefused extends Error {}

// The wire format is plain data. Normalize simulator Sets (notably used) to arrays;
// freezing a Set itself would not prevent a controller from mutating it.
function data(x) {
  if (x === null || typeof x === 'string' || typeof x === 'boolean' || Number.isFinite(x)) return x;
  if (x instanceof Set || Array.isArray(x)) return Object.freeze(Array.from(x, data));
  requireThat(x && [Object.prototype, null].includes(Object.getPrototypeOf(x)), 'expected plain data');
  return Object.freeze(Object.fromEntries(Object.keys(x).sort().map(k => [k, data(x[k])])));
}
function index(rows, label) {
  const out = new Map();
  for (const row of rows) {
    requireThat(name(row.id) && !out.has(row.id), `invalid or duplicate ${label} ID`);
    out.set(row.id, row);
  }
  return out;
}

// Per-actor IO, synchronous:
// snapshot() -> {version: string|safe integer, state: own Actor fields}. Normalize
// incapacitation into state.incapacitated. Version covers relevant own AND shared
// payment state (a composite version is fine). No Actor/Day object in the snapshot.
// enumerate(request, snapshot) -> [{path: string, cost: data}], legal paths only.
// commit(request, {path,cost,expectedVersion,actionId,phase}) -> boolean. Atomically
// compare version and verify/pay through the real ledger; false makes no mutation.
// finishRest({actionId,actorId,kind,now,expectedVersion}) -> {ok:false,reason?} or
// {ok:true,recovery: data}. The latter attests to an actual simulator recovery event,
// even when all resources were already full. No mutation on refusal.
//
// Reviewed adapters carry id/sourceRef/testRefs/edition. propose(observation) lists
// declaration payloads (kernel adds adapterId). precheck(observation, declaration)
// returns {channel,duration,occupancy?,payment:null|{timing,claim},rest?,information?,
// onInterrupt?}. It may reject only for visible/own-state reasons, not secret target
// suitability. onInterrupt:true opts into the required interrupt(ctx) callback.
// begin/resolve/interrupt/world(ctx) are authority-side decision callbacks returning
// {ok,reason?,information?,apply?,payload?,effects?,interruptActors?}. Resolve may
// run real read-only checks and deterministic RNG supplied via the adapter closure.
// apply:true calls apply(ctx, decision) to enact reviewed simulator mutations. It
// must enact the decision, not roll again, repay the quote, or change its outcome.
// A success-timed mechanism must separate deciding success from mutating the Actor.
// Do not reject hidden suitability in begin for a completion-priced mechanism.
// Only resolve/world may emit ledger effects; only world may name interruptActors.
// All callbacks are synchronous, reviewed, and non-reentrant. Read callbacks cannot
// mutate Actor/world state. Mutation callbacks must be atomic on refusal/exception;
// the kernel cannot roll back external mutations or invent refunds.
export class AdventureSession {
  #now = 0;
  #actors;
  #adapters;
  #zones;
  #edges;
  #ledger;
  #predicates;
  #objectives;
  #briefing;
  #manifest;
  #knowledge;
  #geometry;
  #deadline;
  #verification = null;
  #evidenceIdentities = new Map();
  #closed = false;
  #busy = false;
  #opportunities = new Map();
  #usedOpportunities = new Set();
  #occupied = new Map();
  #active = new Map();
  #quotes = new WeakMap();
  #world = [];
  #delivered = new Set();
  #windows = new Map();
  #events = [];
  #counts = new Map();
  #actions = 0;
  #worldIds = 0;
  #faults = [];

  constructor({actors, entities = [], zones, edges = [], predicates = [], objectives = [], evidenceIdentities = [],
    briefing = null, sourceSnapshot, adapters, knowledgeView, geometry, deadline = null,
    verification = null, opportunities = [], worldEvents = []}) {
    this.#briefing = data(briefing);
    this.#knowledge = {knowledgeView};
    this.#geometry = geometry;
    this.#zones = index(data(zones), 'zone');
    this.#edges = index(data(edges), 'edge');
    for (const z of this.#zones.values()) requireThat(name(z.sourceRef), 'zone needs sourceRef');
    for (const e of this.#edges.values()) {
      requireThat(name(e.sourceRef) && this.#zones.has(e.from) && this.#zones.has(e.to), 'invalid authored edge');
    }
    this.#actors = index(actors.map(a => ({id: a.id, identity: data(a.identity), io: a.io})), 'actor');
    this.#ledger = index([...actors.map(a => ({id: a.id, kind: 'actor', zone: a.zone, holder: null})),
      ...entities.map(e => {
        requireThat(['item', 'passenger'].includes(e.kind), 'unsupported entity kind');
        return {id: e.id, kind: e.kind, zone: e.zone ?? null, holder: e.holder ?? null};
      })], 'entity');
    for (const e of this.#ledger.values()) {
      requireThat(e.holder === null ? this.#zones.has(e.zone) : e.zone === null, 'invalid initial position');
      this.#place(this.#ledger, e.id);
    }
    // Authority-only identities from a separate, sole physical inventory.
    // They have no Session position, custody, actor IO or movement capability.
    requireThat(Array.isArray(evidenceIdentities) && evidenceIdentities.length <= 1024 &&
      (!evidenceIdentities.length || verification !== null), 'invalid external evidence identity list');
    for (const identity of evidenceIdentities) {
      requireThat(identity && Object.isFrozen(identity) && name(identity.id) && name(identity.sourceRef) &&
        Object.keys(identity).length === 3 && typeof identity.verify === 'function' &&
        !this.#ledger.has(identity.id) && !this.#evidenceIdentities.has(identity.id) &&
        identity.verify(this, identity, false) === true, 'unbound, copied or duplicate evidence identity');
      this.#evidenceIdentities.set(identity.id, identity);
    }
    // Copy the reviewed method table, without cloning its closures.
    this.#adapters = index(adapters.map(a => Object.freeze({...a, testRefs: data(a.testRefs), observes: data(a.observes ?? [])})), 'adapter');
    const stamps = [...this.#adapters.values()].map(({id, sourceRef, testRefs, edition, observes}) => {
      requireThat(name(sourceRef) && name(edition) && Array.isArray(testRefs) && testRefs.length &&
        testRefs.every(name), 'adapter needs source, edition and test references');
      requireThat(Array.isArray(observes) && observes.every(name), 'invalid observation channels');
      return {id, sourceRef, testRefs, edition, ...(observes.length ? {observes} : {})};
    });
    this.#manifest = data({sourceSnapshot, adapters: stamps});
    this.#deadline = data(deadline);
    requireThat(deadline === null || (seconds(deadline.at) && name(deadline.sourceRef)), 'invalid deadline');
    // Optional authority-only evidence header. Static roster roles and authored clock
    // landmarks, not a second mutable inventory, actor model or ticking clock.
    if (verification !== null) {
      const {groups = {}, times = {}, sourceRef} = data(verification);
      const party = actors.filter(a => a.role !== 'npc').map(a => a.id);
      const npc = actors.filter(a => a.role === 'npc').map(a => a.id);
      requireThat(name(sourceRef) && !Object.hasOwn(groups, 'party') && !Object.hasOwn(groups, 'npc'), 'invalid verification header');
      for (const ids of Object.values(groups)) requireThat(Array.isArray(ids) && ids.length > 0 && ids.length <= 1024 &&
        new Set(ids).size === ids.length && ids.every(id => this.#ledger.has(id) || this.#evidenceIdentities.has(id)), 'invalid verification roster');
      for (const at of Object.values(times)) requireThat(seconds(at), 'invalid verification time');
      this.#verification = data({groups:{...groups, party, npc}, times, sourceRef, zones:[...this.#zones.keys()],
        deadline:this.#deadline, positions:this.#positions(), actors:this.#all(),
        ...(this.#evidenceIdentities.size ? {externalEvidence:[...this.#evidenceIdentities.values()].map(({id,sourceRef})=>({id,sourceRef}))} : {})});
    }
    this.#predicates = index(data(predicates), 'predicate');
    this.#objectives = index(data(objectives), 'objective');
    for (const p of this.#predicates.values()) {
      requireThat(p.kind === 'delivery', `unsupported predicate: ${p.kind}`);
      requireThat(name(p.sourceRef) && this.#ledger.has(p.entityId) &&
        (p.zone != null || p.recipient != null) && (p.zone == null || this.#zones.has(p.zone)) &&
        (p.recipient == null || (p.recipient !== p.entityId &&
          ['actor', 'passenger'].includes(this.#ledger.get(p.recipient)?.kind) &&
          this.#ledger.get(p.entityId).kind !== 'actor')) &&
        (p.before == null || seconds(p.before)), 'invalid delivery predicate');
    }
    for (const o of this.#objectives.values()) {
      requireThat(name(o.sourceRef) && ['all', 'any', 'fraction'].includes(o.kind) &&
        Array.isArray(o.predicates) && o.predicates.length, 'unsupported or empty objective');
      const ids = o.predicates.map(id => this.#predicates.get(id)?.entityId);
      requireThat(ids.every(name) && new Set(ids).size === ids.length, 'unknown predicate or duplicate objective entity');
    }
    for (const o of opportunities) this.declareOpportunity(o);
    for (const w of worldEvents) this.schedule(w);
  }

  get now() { return this.#now; }
  // Authority integrations can compare the actual enrolled IO by identity.
  // No IO object, Actor data or callback execution escapes through this query.
  ownsActorIO(actorId, io) {
    const enrolled = this.#actors.get(actorId);
    return enrolled !== undefined && enrolled.io === io;
  }
  manifest() { return this.#manifest; }
  audit() { return Object.freeze([...this.#events]); }
  verificationHeader() { return this.#verification; }
  trace(limit = 20) {
    requireThat(seconds(limit), 'invalid trace limit');
    return Object.freeze(limit ? this.#events.slice(-limit) : []);
  }
  totals() { return data({events: this.#events.length, byType: Object.fromEntries(this.#counts)}); }
  position(id) { return data({...this.#ledger.get(id), at: this.#place(this.#ledger, id)}); }
  preparationToken(actionId) { return this.#windows.get(actionId) ?? null; }
  assessment() { return data({scorable:this.#faults.length===0,executionFaults:this.#faults}); }
  outcome() {
    return data([...this.#objectives.values()].map(o => {
      const delivered = o.predicates.filter(id => this.#delivered.has(id)).map(id => this.#predicates.get(id).entityId);
      const total = o.predicates.length;
      const fraction = delivered.length / total;
      return {id: o.id, sourceRef: o.sourceRef, delivered, total, fraction,
        scorable:this.#faults.length===0,
        value: this.#faults.length ? null : o.kind === 'fraction' ? fraction : o.kind === 'all' ? fraction === 1 : fraction > 0,
        unit: o.kind === 'fraction' ? 'fraction' : 'boolean'};
    }));
  }

  #write(fn) {
    requireThat(!this.#busy, 'reentrant session mutation');
    this.#busy = true;
    try { return fn(); } finally { this.#busy = false; }
  }
  #actor(id) {
    const a = this.#actors.get(id);
    requireThat(a, 'unknown actor');
    return a;
  }
  #adapter(id) {
    const a = this.#adapters.get(id);
    requireThat(a, `unsupported adapter: ${id}`);
    return a;
  }
  #snapshot(id) {
    const s = data(callback(this.#actor(id).io, 'snapshot')());
    requireThat((name(s?.version) || Number.isSafeInteger(s?.version)) && Number.isFinite(s?.state?.hp),
      'invalid actor snapshot');
    return s;
  }
  #all() { return Object.fromEntries([...this.#actors.keys()].map(id => [id, this.#snapshot(id)])); }
  #able(s) { return s.state.hp > 0 && !s.state.dead && !s.state.incapacitated; }
  #place(ledger, id) {
    let e = ledger.get(id);
    requireThat(e, `unknown entity: ${id}`);
    const seen = new Set();
    while (e.holder !== null) {
      requireThat(!seen.has(e.id), 'custody cycle');
      seen.add(e.id);
      e = ledger.get(e.holder);
      requireThat(['actor', 'passenger'].includes(e?.kind), 'invalid holder');
    }
    return e.zone;
  }
  #positions() { return data([...this.#ledger.keys()].map(id => this.position(id))); }
  #observation(id, own) {
    // sense({actorId,now,positions}) is a trusted projection, not the geometry
    // database. Return only currently visible public entity facts. knowledgeView
    // returns only facts revealed/communicated to this actor as of now.
    // The authority's composite revision may include shared/private mutations.
    // It is a stale-quote guard, not information available to a controller.
    return data({actorId: id, identity: this.#actor(id).identity, now: this.#now, own: {state: own.state},
      briefing: this.#briefing, facts: callback(this.#knowledge, 'knowledgeView')(id, this.#now),
      visible: callback(this.#geometry, 'sense')(Object.freeze({actorId: id, now: this.#now, positions: this.#positions()}))});
  }
  view(actorId) {
    const own = this.#snapshot(actorId);
    const observation = this.#observation(actorId, own);
    const attempts = this.#able(own) ? [...this.#adapters.values()].flatMap(a => {
      const proposals = callback(a, 'propose')(observation);
      requireThat(Array.isArray(proposals), 'propose must return an array');
      return proposals.map(p => ({...p, adapterId: a.id}));
    }) : [];
    return data({kind: 'proposal', observation, attempts});
  }
  #plan(actorId, adapter, attempt, own) {
    const p = data(callback(adapter, 'precheck')(this.#observation(actorId, own), attempt));
    requireThat(p && ['main', 'bonus', 'reaction', 'movement', 'free', 'exclusive'].includes(p.channel) && seconds(p.duration),
      'attempt not declarable or invalid timing');
    const occupancy = p.occupancy ?? p.duration;
    requireThat(seconds(occupancy) && occupancy >= p.duration && seconds(this.#now + occupancy),
      'invalid occupancy');
    requireThat(p.payment === null || (p.payment && ['start', 'completion', 'success'].includes(p.payment.timing) &&
      Object.hasOwn(p.payment, 'claim')), 'explicit payment plan required');
    requireThat(p.rest == null || (['short', 'long'].includes(p.rest) && p.duration > 0 && p.channel === 'exclusive'),
      'unsupported rest plan');
    return data({...p, occupancy, information: this.#information(p.information)});
  }
  #information(info = []) {
    requireThat(Array.isArray(info) && info.every(f => name(f?.sourceRef)), 'information requires source references');
    return info;
  }
  #request(a) {
    return data({actorId: a.actorId, adapterId: a.adapter.id, attempt: a.attempt, claim: a.plan.payment.claim});
  }
  #paths(a, snapshot) {
    const paths = data(callback(this.#actor(a.actorId).io, 'enumerate')(this.#request(a), snapshot));
    requireThat(Array.isArray(paths) && paths.every(p => name(p.path) && Object.hasOwn(p, 'cost')) &&
      new Set(paths.map(p => p.path)).size === paths.length, 'invalid payment enumeration');
    return paths;
  }
  // Quoting is not a reservation. These local identity tickets are not serializable
  // capabilities; an API broker should keep the original ticket on the authority.
  quotes(actorId, declaration) {
    const attempt = data(declaration);
    const adapter = this.#adapter(attempt.adapterId);
    const own = this.#snapshot(actorId);
    requireThat(this.#able(own), 'actor dead or incapacitated');
    const plan = this.#plan(actorId, adapter, attempt, own);
    const a = {actorId, adapter, attempt, plan};
    const paths = plan.payment ? this.#paths(a, own) : [{path: null, cost: null}];
    return Object.freeze(paths.map(({path, cost}) => {
      const ticket = data({kind: 'quote', actorId, attempt, path, cost, version: own.version, at: this.#now,
        duration: plan.duration, occupancy: plan.occupancy, channel: plan.channel, timing: plan.payment?.timing ?? null,
        sourceRef: adapter.sourceRef});
      this.#quotes.set(ticket, {...a, path, cost, version: own.version, start: this.#now});
      return ticket;
    }));
  }
  declareOpportunity(opportunity) {
    return this.#write(() => {
      const o = data(opportunity);
      requireThat(name(o.id) && !this.#opportunities.has(o.id) && this.#actors.has(o.actorId) && name(o.sourceRef) &&
        seconds(o.at) && o.at >= this.#now && seconds(o.until) && o.until > o.at && !this.#closed, 'invalid opportunity');
      this.#opportunities.set(o.id, o);
    });
  }
  #occupiedBy(actorId, channel) {
    const conflict = other => channel === 'exclusive' || other === 'exclusive' || other === channel;
    return [...this.#active.values()].some(a => a.actorId === actorId && conflict(a.plan.channel)) ||
      [...(this.#occupied.get(actorId)?.entries() ?? [])].some(([other, until]) => conflict(other) && until > this.#now);
  }
  #occupy(actorId, channel, until) {
    if (!this.#occupied.has(actorId)) this.#occupied.set(actorId, new Map());
    this.#occupied.get(actorId).set(channel, until);
  }
  start(ticket) {
    return this.#write(() => {
      const q = this.#quotes.get(ticket);
      requireThat(q && q.start === this.#now, 'unknown or stale quote');
      requireThat(!this.#closed && (this.#deadline === null || this.#now < this.#deadline.at), 'deadline reached');
      requireThat(!this.#world.some(w => w.at === this.#now), 'advance due world events before starting');
      const own = this.#snapshot(q.actorId);
      requireThat(this.#able(own), 'actor dead or incapacitated');
      requireThat(own.version === q.version, 'stale quote version');
      requireThat(!this.#occupiedBy(q.actorId, q.plan.channel), 'actor occupied in this action channel');
      const rechecked = this.#plan(q.actorId, q.adapter, q.attempt, own);
      requireThat(same(q.plan, rechecked), 'stale declaration');
      const begin = callback(q.adapter, 'begin');
      callback(q.adapter, 'resolve');
      if (q.plan.onInterrupt) callback(q.adapter, 'interrupt');
      if (q.plan.rest) callback(this.#actor(q.actorId).io, 'finishRest');
      if (q.plan.payment) {
        callback(this.#actor(q.actorId).io, 'commit');
        requireThat(this.#matches(q, own), 'stale or unavailable payment');
      }
      let opportunity = null;
      if (q.plan.channel === 'reaction') {
        opportunity = this.#opportunities.get(q.attempt.opportunityId);
        requireThat(opportunity?.actorId === q.actorId && opportunity.at <= this.#now && this.#now < opportunity.until &&
          !this.#usedOpportunities.has(opportunity.id), 'no live unused reaction opportunity');
      }
      const before = this.#all();
      const a = {...q, id: `a${++this.#actions}`, due: this.#now + q.plan.duration, paid: false, opportunity};
      this.#quotes.delete(ticket);
      this.#active.set(a.id, a);
      this.#occupy(a.actorId, a.plan.channel, this.#now + a.plan.occupancy);
      if (opportunity) this.#usedOpportunities.add(opportunity.id);
      this.#record('start', a, before);
      try {
        if (a.plan.payment?.timing === 'start') this.#charge(a, 'start');
        const ctx = this.#context(a, 'begin');
        const d = this.#decision(begin(ctx));
        this.#accepted(d);
        requireThat(!d.effects.length && !d.interruptActors.length, 'begin cannot issue world effects');
        this.#apply(a, ctx, d);
        this.#record('begin', a, before, {information: [...a.plan.information, ...d.information]});
      } catch (e) { this.#fail(a, before, e); }
      return a.id;
    });
  }
  #matches(a, own) { return this.#paths(a, own).some(p => p.path === a.path && same(p.cost, a.cost)); }
  #charge(a, phase) {
    requireThat(!a.paid && a.plan.payment.timing === phase, 'payment phase mismatch');
    const before = this.#all();
    const own = before[a.actorId];
    let accepted = false;
    let error = null;
    try {
      if(!(this.#able(own) && (phase !== 'start' || own.version === a.version) && this.#matches(a, own)))
        throw new ResolutionRefused('payment no longer legal');
      const reply = callback(this.#actor(a.actorId).io, 'commit')(this.#request(a), data({path: a.path,
        cost: a.cost, expectedVersion: own.version, actionId: a.id, phase}));
      requireThat(reply === true || reply === false, 'invalid ledger commit response');
      accepted = reply;
      a.paid = accepted;
      if(!accepted)throw new ResolutionRefused('ledger rejected payment');
    } catch (e) { error = e; }
    this.#record('payment', a, before, {phase, accepted, expectedVersion: own.version, reason:error?errorText(error):null});
    if(error)throw error;
  }
  #context(a, phase, reason = null) {
    // Optional exact path/range/visibility methods live on geometry and are called
    // here by reviewed handlers if their mechanism requires them, never by a controller.
    return Object.freeze({actionId: a.id, actorId: a.actorId, attempt: a.attempt, plan: a.plan,
      phase, reason, now: this.#now, startedAt: a.start, paid: a.paid, opportunity: a.opportunity ?? null,
      own: a.actorId === null ? null : this.#snapshot(a.actorId), positions: this.#positions(),
      edges: Object.freeze([...this.#edges.values()]), geometry: this.#geometry});
  }
  #decision(raw) {
    const d = data(raw);
    requireThat(typeof d?.ok === 'boolean' && (d.apply === undefined || typeof d.apply === 'boolean') &&
      Array.isArray(d.effects ?? []) && Array.isArray(d.interruptActors ?? []), 'invalid adapter decision');
    return data({...d, effects: d.effects ?? [], information: this.#information(d.information),
      interruptActors: d.interruptActors ?? []});
  }
  #accepted(d) { if(!d.ok)throw new ResolutionRefused(d.reason ?? 'adapter declined'); }
  #apply(a, ctx, d) {
    if (!d.apply) return;
    const before = this.#all();
    let error = null;
    try { callback(a.adapter, 'apply')(ctx, d); } catch (e) { error = e; }
    this.#record('mutation', a, before, {phase: ctx.phase, information: d.information, reason:error?errorText(error):null});
    if(error)throw error;
  }
  #finish(a) {
    this.#active.delete(a.id);
  }
  #fail(a, before, error, information = a.plan.information) {
    this.#finish(a);
    if(!(error instanceof ResolutionRefused))this.#fault(a,error);
    this.#record('failure', a, before, {reason: errorText(error), modelError:!(error instanceof ResolutionRefused), information});
  }
  #fault(a,error){this.#faults.push({at:this.#now,actionId:a.id,adapterId:a.adapter.id,sourceRef:a.adapter.sourceRef,reason:errorText(error)});}
  #complete(a) {
    const before = this.#all();
    if (!this.#able(before[a.actorId])) return this.#cancel(a, 'actor dead or incapacitated', a.adapter.sourceRef);
    let information = a.plan.information;
    try {
      if (a.plan.payment?.timing === 'completion') this.#charge(a, 'completion');
      const ctx = this.#context(a, 'resolve');
      const d = this.#decision(callback(a.adapter, 'resolve')(ctx));
      information = [...information, ...d.information];
      this.#accepted(d);
      requireThat(!d.interruptActors.length, 'only world events can request interruptions');
      requireThat(!a.plan.rest || (!d.apply && !d.effects.length), 'rest recovery must use finishRest only');
      const next = this.#stage(d.effects, a.adapter);
      if (d.apply) callback(a.adapter, 'apply');
      if (a.plan.payment?.timing === 'success') this.#charge(a, 'success');
      this.#apply(a, Object.freeze({...ctx, own: this.#snapshot(a.actorId), paid: a.paid}), d);
      if (a.plan.rest) this.#rest(a);
      const deliveries = this.#install(next);
      this.#finish(a);
      this.#record('completion', a, before, {...deliveries, effects: d.effects, information});
    } catch (e) { this.#fail(a, before, e, information); }
  }
  #rest(a) {
    const before = this.#all();
    const expectedVersion = before[a.actorId].version;
    let recovery = null;
    let completionEvent = null;
    let error = null;
    try {
      const r = data(callback(this.#actor(a.actorId).io, 'finishRest')(data({actionId: a.id,
        actorId: a.actorId, kind: a.plan.rest, now: this.#now, expectedVersion})));
      requireThat(r?.ok === true, r?.reason ?? 'rest recovery refused');
      requireThat(r.recovery != null, 'missing actual recovery event');
      recovery = r.recovery;
      completionEvent = r.completionEvent ?? {id:a.id,actorId:a.actorId,kind:`${a.plan.rest}-rest`,completed:true};
      requireThat(name(completionEvent.id) && completionEvent.actorId===a.actorId &&
        completionEvent.kind===`${a.plan.rest}-rest` && completionEvent.completed===true,
        'recovery event does not match the completed rest');
    } catch (e) { error = errorText(e); }
    this.#record('rest-recovery', a, before, {expectedVersion, recovery, completionEvent, reason: error});
    requireThat(error === null, error);
    this.#windows.set(a.id, data(completionEvent));
  }
  interrupt(actorId, reason, sourceRef) {
    return this.#write(() => {
      requireThat(name(reason) && name(sourceRef), 'interruption needs a reason and source');
      const actions = [...this.#active.values()].filter(a => a.actorId === actorId);
      for (const a of actions) this.#cancel(a, reason, sourceRef);
      return actions.length > 0;
    });
  }
  #cancel(a, reason, triggerRef) {
    const before = this.#all();
    let error = null;
    let information = a.plan.information;
    this.#finish(a);
    this.#occupy(a.actorId, a.plan.channel, this.#now);
    if (a.plan.onInterrupt) {
      try {
        const ctx = this.#context(a, 'interrupt', reason);
        const d = this.#decision(callback(a.adapter, 'interrupt')(ctx));
        information = [...information, ...d.information];
        this.#accepted(d);
        requireThat(!d.effects.length && !d.interruptActors.length, 'interruption cannot issue world effects');
        this.#apply(a, ctx, d);
      } catch (e) { error = errorText(e);if(!(e instanceof ResolutionRefused))this.#fault(a,e); }
    }
    this.#record('interruption', a, before, {reason, triggerRef, error, information});
  }

  schedule(event) {
    return this.#write(() => {
      const w = data(event);
      requireThat(seconds(w.at) && w.at >= this.#now && name(w.sourceRef) && !this.#closed &&
        (this.#deadline === null || w.at < this.#deadline.at), 'invalid world event time or source');
      const adapter = this.#adapter(w.adapterId);
      callback(adapter, 'world');
      const id = `w${++this.#worldIds}`;
      this.#world.push({id, at: w.at, adapter, attempt: w, actorId: null, start: w.at, due: w.at,
        sourceRef: w.sourceRef, paid: false, plan: data({payment: null, information: []})});
      return id;
    });
  }
  #runWorld(w) {
    const before = this.#all();
    let information = [];
    try {
      const ctx = this.#context(w, 'world');
      const d = this.#decision(callback(w.adapter, 'world')(ctx));
      information = d.information;
      this.#accepted(d);
      requireThat(d.interruptActors.every(id => this.#actors.has(id)) &&
        new Set(d.interruptActors).size === d.interruptActors.length, 'invalid world interruption targets');
      const next = this.#stage(d.effects, w.adapter);
      this.#apply(w, ctx, d);
      this.#record('world', w, before, {...this.#install(next), effects: d.effects, information});
      for (const id of d.interruptActors) {
        for (const a of [...this.#active.values()].filter(a => a.actorId === id))
          this.#cancel(a, d.reason ?? 'world interruption', w.sourceRef);
      }
    } catch (e) {
      if(!(e instanceof ResolutionRefused))this.#fault(w,e);
      this.#record('world-failure', w, before, {reason: errorText(e),modelError:!(e instanceof ResolutionRefused), information});
    }
  }
  #soon() {
    let t = !this.#closed ? this.#deadline?.at ?? Infinity : Infinity;
    for (const w of this.#world) t = Math.min(t, w.at);
    for (const a of this.#active.values()) t = Math.min(t, a.due);
    return t;
  }
  nextEvent() {
    const t = this.#soon();
    return t === Infinity ? null : this.advanceTo(t);
  }
  advanceTo(to) {
    return this.#write(() => {
      requireThat(seconds(to) && to >= this.#now, 'time must advance monotonically');
      let t;
      while ((t = this.#soon()) <= to) {
        this.#now = t;
        // Exclusive deadline wins ties, then authored world events in insertion
        // order, then action completions in start order. Drain the whole instant.
        if (!this.#closed && t === this.#deadline?.at) {
          this.#closed = true;
          const state = this.#all();
          this.#emit('deadline', {sourceRef: this.#deadline.sourceRef, actorId: null, target: null,
            elapsed: 0, before: state, after: state, delivered: [], information: [], payment: null});
          for (const a of this.#active.values()) this.#cancel(a, 'deadline', this.#deadline.sourceRef);
        }
        const due = this.#world.filter(w => w.at === t);
        this.#world = this.#world.filter(w => w.at !== t);
        for (const w of due) this.#runWorld(w);
        for (const a of this.#active.values()) if (a.due === t) this.#complete(a);
      }
      this.#now = to;
      return to;
    });
  }

  // A batch is staged before any actor mutation it depends on. Custody changes
  // require co-location. Movement follows a directed authored edge; teleport need
  // not. The reviewed handler attests to duration, reach and capacity units. Loads
  // account for each moved identity, including followers (0 units if the rule says
  // so). No implicit return trip, interchange of passengers, or handoff on arrival.
  #stage(effects, adapter) {
    if (!effects.length) return this.#ledger;
    const next = new Map(this.#ledger);
    const samples = new Set();
    for (const e of effects) {
      if (e.kind === 'observed') {
        // A reviewed mechanism reports its concrete reading, never the outcome
        // of an objective. Messages, declarations and apply payloads aren't readings.
        const pair = JSON.stringify([e.subject,e.field]);
        requireThat(this.#verification && adapter.observes.includes(e.field) && name(e.subject) && name(e.value) &&
          Object.keys(e).length === 4 && !samples.has(pair), 'unbound, duplicate or malformed world observation');
        const identity = this.#evidenceIdentities.get(e.subject);
        requireThat(!identity || identity.verify(this, identity, true) === true, 'external evidence inventory is not bound to this Session');
        samples.add(pair);
      } else if (e.kind === 'custody') {
        const item = next.get(e.entityId);
        requireThat(item && item.kind !== 'actor' && item.holder === e.fromHolder && e.fromHolder !== e.toHolder &&
          this.#place(next, e.entityId) === e.at && (e.toHolder === null || this.#place(next, e.toHolder) === e.at),
        'invalid custody effect');
        next.set(item.id, {...item, holder: e.toHolder, zone: e.toHolder === null ? e.at : null});
        this.#place(next, item.id);
      } else if (e.kind === 'transfer') {
        const edge = this.#edges.get(e.edgeId);
        requireThat(this.#zones.has(e.from) && this.#zones.has(e.to) && e.from !== e.to &&
          (e.mode === 'teleport' || (e.mode === 'movement' && edge?.from === e.from && edge.to === e.to)) &&
          Array.isArray(e.ids) && e.ids.length && seconds(e.capacity) && Array.isArray(e.loads), 'invalid transfer effect');
        const roots = new Set(e.ids);
        requireThat(roots.size === e.ids.length && e.ids.every(id => next.get(id)?.holder === null &&
          next.get(id).zone === e.from), 'invalid or duplicate mover');
        const moving = new Set();
        for (const entity of next.values()) {
          let root = entity;
          while (root.holder !== null) root = next.get(root.holder);
          if (roots.has(root.id)) moving.add(entity.id);
        }
        const loads = index(e.loads, 'transfer load');
        requireThat(loads.size === moving.size && [...moving].every(id => seconds(loads.get(id)?.units)) &&
          e.loads.reduce((sum, l) => sum + l.units, 0) <= e.capacity, 'unaccounted mover or capacity exceeded');
        for (const id of roots) next.set(id, {...next.get(id), zone: e.to});
      } else throw new Error(`unsupported effect: ${e.kind}`);
    }
    return next;
  }
  #satisfies(p, ledger) {
    return (p.recipient == null || ledger.get(p.entityId).holder === p.recipient) &&
      (p.zone == null || this.#place(ledger, p.entityId) === p.zone);
  }
  #install(next) {
    const delivered = new Set();
    const predicates = [];
    const changes = [];
    if (next !== this.#ledger) {
      for (const p of this.#predicates.values()) {
        if (this.#now < (p.before ?? Infinity) && this.#now < (this.#deadline?.at ?? Infinity) &&
          !this.#delivered.has(p.id) && !this.#satisfies(p, this.#ledger) && this.#satisfies(p, next)) {
          this.#delivered.add(p.id);
          predicates.push(p.id);
          delivered.add(p.entityId);
        }
      }
      if (this.#verification) for (const [id, row] of next) {
        const at = this.#place(next, id), from = this.#place(this.#ledger, id), oldHolder = this.#ledger.get(id).holder;
        if (from !== at || oldHolder !== row.holder) changes.push({id, from, at, oldHolder, holder:row.holder});
      }
      this.#ledger = next;
    }
    return {delivered: [...delivered], predicates, ...(this.#verification ? {changes} : {})};
  }
  #emit(type, fields) {
    const event = data({id: `e${this.#events.length + 1}`, type, at: this.#now, ...fields});
    this.#events.push(event);
    this.#counts.set(type, (this.#counts.get(type) ?? 0) + 1);
    return event;
  }
  #record(type, a, before, extra = {}) {
    return this.#emit(type, {actionId: a.id, actorId: a.actorId, declaration: a.attempt, target: a.attempt.target ?? null,
      startedAt: a.start, due: a.due, elapsed: this.#now - a.start, channel: a.plan.channel ?? null,
      occupancy: a.plan.occupancy ?? null, quotedVersion: a.version ?? null, adapterId: a.adapter.id,
      edition: a.adapter.edition, sourceRef: a.sourceRef ?? a.adapter.sourceRef, adapterSourceRef: a.adapter.sourceRef,
      opportunity: a.opportunity ?? null, payment: a.plan.payment ? {path: a.path, cost: a.cost,
        ...(this.#verification ? {claim:a.plan.payment.claim} : {}),
        timing: a.plan.payment.timing, paid: a.paid} : null, before, after: this.#all(),
      delivered: [], information: a.plan.information, ...extra});
  }
}
