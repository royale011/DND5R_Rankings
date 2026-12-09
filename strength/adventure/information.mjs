import {effectiveCast} from './casting.mjs';
const PATH = '5etools-src/data/spells/spells-xphb.json';
const DAY = 86400;
const text = x => typeof x === 'string' && x.trim().length > 0;
const number = Number.isFinite;
const bool = x => typeof x === 'boolean';
const obj = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const own = (x, k) => Object.hasOwn(x, k);
const oneOf = (...xs) => x => xs.includes(x);

// All boundary data are plain JSON values. Never hand a view an adapter, quote,
// effect record, resolution trace, or reference into authoritative state.
function copy(x) {
  if (x === null || typeof x === 'string' || bool(x) || number(x)) return x;
  if (Array.isArray(x)) return Object.freeze(x.map(copy));
  if (obj(x) && [null, Object.prototype].includes(Object.getPrototypeOf(x))) {
    return Object.freeze(Object.fromEntries(Object.entries(x).map(([k, v]) => [k, copy(v)])));
  }
  throw new TypeError('Information boundary requires plain JSON data');
}

class Gap extends Error {}
function field(row, key, test, where) {
  if (!obj(row) || !own(row, key) || !test(row[key])) throw new Gap(`${where}.${key}`);
  return row[key];
}
const material = (item, minCp = 0, consumed = false, quantity = 1) => ({ item, minCp, consumed, quantity, focusOrPouchAllowed: minCp === 0 && !consumed });
const spell = (pointer, page, level, unit, number, materials, options = {}) => ({
  id: `XPHB:${PATH}#/spell/${pointer}`, path: PATH, pointer: `/spell/${pointer}`, page, level,
  baseTime: { unit, number }, components: { verbal: true, somatic: true, materials },
  ritual: false, durationSeconds: 0, concentration: false, ...options
});
export const SPELLS = copy({
  'Arcane Eye': spell(12, 242, 4, 'action', 1, [material('bat fur')], { durationSeconds: 3600, concentration: true }),
  Augury: spell(19, 244, 2, 'minute', 1, [material('marked divinatory tokens', 2500)], { ritual: true }),
  Clairvoyance: spell(51, 250, 3, 'minute', 10, [], { durationSeconds: 600, concentration: true,
    senseMaterials: { sight: [material('glass eye', 10000)], hearing: [material('jeweled horn', 10000)] } }),
  Commune: spell(57, 251, 5, 'minute', 1, [material('incense')], { ritual: true, durationSeconds: 60 }),
  'Detect Thoughts': spell(98, 262, 2, 'action', 1, [material('copper piece')], { durationSeconds: 60, concentration: true }),
  Divination: spell(105, 264, 4, 'action', 1, [material('incense', 2500, true)], { ritual: true }),
  'Find Familiar': spell(135, 272, 1, 'hour', 1, [material('burning incense', 1000, true)], { ritual: true }),
  'Legend Lore': spell(204, 290, 5, 'minute', 10, [material('incense', 25000, true), material('ivory strip', 5000, false, 4)]),
  'Locate Object': spell(214, 293, 2, 'action', 1, [material('forked twig')], { durationSeconds: 600, concentration: true }),
  Scrying: spell(296, 313, 5, 'minute', 10, [material('scrying focus', 100000)], { durationSeconds: 600, concentration: true }),
  'Speak with Animals': spell(317, 318, 1, 'action', 1, [], { ritual: true, durationSeconds: 600 }),
  'Speak with Dead': spell(318, 318, 3, 'action', 1, [material('burning incense')], { durationSeconds: 600 })
});

// Each callback is synchronous. An unavailable semantic is {unsupported: 'gap'},
// not a negative observation. Descriptors name the actual adapter operations.
export const INTERFACES = copy({
  now: 'Authoritative monotonic session seconds.',
  components: 'Check actual V/S ability, item identity, per-item value/count, substitutions and legal exemptions for this route. Return {ok, ...componentAuthority}; do not consume.',
  quote: 'Use the existing Actor.can ledger, including known/acquired/prepared permission and actual casting route. Return {ok, token, castingGrant?}; nonordinary routes need source-qualified authority grants. Quote against nominal requirements first; final effective component checks follow before reservation. Revalidate those and all action costs on payment; no expenditure while quoting.',
  pay: 'Use the existing Actor.pay ledger with quote token, original request and reservation. Atomically revalidate and spend once. Return {ok, costs} on success (costs is a JSON array of actual expenditures). Must not spend on rejection.',
  time: 'time(request, charge): reserve actual action/turn/time or travel; call charge once at its legal expenditure point. Return {status: completed|denied|interrupted}. Own interruption, casting concentration, turn economy and rest legality. A longRest command needs the genuine recoveryEvent accepted by the shared state\'s verifyLongRest authority, not a completed boolean. Release uncommitted reservations. No deferred charge calls.',
  geometry: 'By op: return {ok, scope} for actual route/access/placement/observation; extra measurements are checked by the resolver. scope is an opaque bounded perception context, not facts. Apply world targeting rules, travel, occlusion, lighting, cover, lead, path, speech/hearing location, and actual sensor position as requested. A hypothetical route is not a traversed route.',
  perceive: 'Given only the authorized scope, observer and senses, return {observations:[{sense, subject,predicate,value,validUntil?,confidence?}]}. Certify every observation is perceptible by that body or sensor; identity facts must use actor-known, non-secret references. No omniscient inference.',
  skill: 'Source-reviewed skill adjudication, including whether a check is needed, dice/DC if applicable, and permitted outcome. Return {ok, source} (actual rule citation). A successful Influence attempt cannot override contact or knowledge limits.',
  contact: 'assess: {present, communicates, knows, willingness:willing|influence|refuses, creatureType, scope}. reply: {claims:[fact payloads]} bounded to that source, topic, knowledge and actual reply. For a Beast, account for cognition and its nearby locations/monsters and perceptions within the past day; do not assume cooperation or universal knowledge.',
  communication: 'executeSpeech: {ok}, verifying actually executed audible, intelligible, willing speech from sender to recipient in the speaking/hearing location. A scheduled, interrupted or merely possible report is not delivered.',
  save: 'make the requested save against authoritative caster/route DC; return {success}. Scrying uses the supplied modifier and conceals the cause from the target.',
  check: 'make the requested check against the authoritative DC with the requested ability/skill; return {success}.',
  dice: 'Roll the requested fair die; return {roll}.',
  effect: 'start/update/end: {ok}; get/probeFor: {effect:record|null}. Maintain authoritative concentration, lifecycle, turn expiry, and sensor properties. probeFor selects a current noticed probe for its victim without making the caster a public target. Do not return an ended/inactive effect.',
  turn: 'Return {current, next} opaque turn keys for the named actor. For Detect Thoughts next means that actor’s next turn, not the next creature’s turn.',
  thoughts: 'sense: {candidates:[{target,distanceFt,blocked,hasLanguage,telepathic}]}; readAccess: {ok,target,distanceFt,visible,hasLanguage,telepathic}; surface: {answer:string|null}; deep: {reasoning,emotions,looming}; notice: {ok} after notifying the actual target. Use current mental contents, not world truths. An anonymous sensed handle is not a detected creature identity.',
  oracle: 'validate: {ok} for the declared course/question and applicable timeframe. answer: {answer} scoped to that declaration. Augury uses the four omens; Divination a truthful reply; Commune yes/no, unclear, or a short lawful phrase. Apply source limits on changing circumstances, divine knowledge and misleading answers.',
  legend: 'Return {famous,lore} where lore is a brief accurate summary or null. Scope detail to significance, fame and the supplied actor knowledge; null is not evidence of nonexistence.',
  corpse: 'inspect: {ok,key,distanceFt,hasMouth,undeadAtDeath,diedAt}, with canonical corpse key; reply: {communicates,hostile,claims:[{...fact payload,knownInLife,knownAt,aboutUntil}]}. Certify lifetime knowledge and topic/time scope, including temporal references in any wording; never provide new, postmortem or future knowledge.',
  familiar: 'summon: {ok} after verifying eligible form, spirit type, one familiar only and new-form recast behavior. link: {ok,owner,body,distanceFt} for the actual living, present familiar and owner. order/dismiss/restore: {ok} after executing the legal command or lifecycle change. Own form statistics, independent turns, disappearance, carried items and commands.'
});

const follow = (source, timing, ...requires) => ({ source, timing, requires });
const ACTIONS = {
  observe: follow('world:observation', 'observe', 'geometry', 'perceive'),
  investigate: follow('world:investigation', 'investigate', 'geometry', 'skill', 'perceive'),
  scout: follow('world:scouting', 'travel', 'geometry', 'perceive'),
  interview: follow('world:interview', 'dialogue', 'geometry', 'contact'),
  report: follow('world:speech', 'dialogue', 'geometry', 'communication'),
  longRest: follow('XPHB:Long Rest', 'longRest'),
  eyeMove: follow('Arcane Eye', 'bonusAction', 'effect', 'geometry', 'perceive'),
  eyeSense: follow('Arcane Eye', 'observe', 'effect', 'geometry', 'perceive'),
  clairSwitch: follow('Clairvoyance', 'bonusAction', 'effect', 'geometry', 'perceive'),
  clairSense: follow('Clairvoyance', 'observe', 'effect', 'geometry', 'perceive'),
  scrySense: follow('Scrying', 'observe', 'effect', 'geometry', 'perceive'),
  communeQuestion: follow('Commune', 'dialogue', 'effect', 'oracle'),
  thoughtSense: follow('Detect Thoughts', 'magicAction', 'effect', 'turn', 'thoughts'),
  thoughtRead: follow('Detect Thoughts', 'magicAction', 'effect', 'turn', 'thoughts'),
  thoughtProbe: follow('Detect Thoughts', 'magicAction', 'effect', 'turn', 'thoughts', 'save'),
  thoughtResist: follow('Detect Thoughts', 'action', 'effect', 'check'),
  locateSense: follow('Locate Object', 'observe', 'effect', 'geometry'),
  animalInterview: follow('Speak with Animals', 'dialogue', 'effect', 'geometry', 'contact'),
  deadQuestion: follow('Speak with Dead', 'dialogue', 'effect', 'corpse'),
  familiarOrder: follow('Find Familiar', 'communicate', 'familiar', 'geometry'),
  familiarScout: follow('Find Familiar', 'travel', 'familiar', 'geometry', 'perceive'),
  familiarReport: follow('Find Familiar', 'communicate', 'familiar', 'geometry'),
  familiarView: follow('Find Familiar', 'bonusAction', 'familiar', 'effect', 'geometry', 'perceive'),
  familiarSense: follow('Find Familiar', 'observe', 'familiar', 'effect', 'geometry', 'perceive'),
  familiarDismiss: follow('Find Familiar', 'magicAction', 'familiar'),
  familiarRestore: follow('Find Familiar', 'magicAction', 'familiar', 'geometry')
};
const CAST = {
  'Arcane Eye': ['geometry', 'effect', 'perceive'], Augury: ['oracle', 'dice'],
  Clairvoyance: ['geometry', 'effect', 'perceive'], Commune: ['oracle', 'dice', 'effect'],
  'Detect Thoughts': ['effect', 'turn', 'thoughts'], Divination: ['oracle', 'dice'],
  'Find Familiar': ['geometry', 'familiar'], 'Legend Lore': ['legend'],
  'Locate Object': ['geometry', 'effect'], Scrying: ['geometry', 'effect', 'perceive'],
  'Speak with Animals': ['effect'], 'Speak with Dead': ['corpse', 'effect']
};

export function describeAction(method, args = {}) {
  const rules = own(SPELLS, method) ? SPELLS[method] : null;
  const action = own(ACTIONS, method) ? ACTIONS[method] : null;
  if (!rules && !action) return null;
  const extraSeconds = rules?.ritual && args.route === 'ritual' ? 600 : 0;
  const base = rules?.baseTime;
  const baseSeconds = base?.unit === 'minute' ? base.number * 60 : base?.unit === 'hour' ? base.number * 3600 : 0;
  const sourceId = rules?.id ?? (own(SPELLS, action.source) ? SPELLS[action.source].id : action.source);
  const requires = ['now', 'quote', 'pay', 'time', ...(rules ? ['components', ...CAST[method]] : action.requires)];
  if (method === 'Scrying' && args.mode !== 'location') requires.push('save');
  const conditional = ['interview', 'animalInterview'].includes(method) ? ['skill'] : [];
  return copy({ method, sourceId, rules, requires, conditional,
    interfaces: Object.fromEntries([...requires, ...conditional].map(k => [k, INTERFACES[k]])),
    timing: rules ? { kind: 'spell', base, extraSeconds, minimumSeconds: baseSeconds + extraSeconds,
      requiresCastingConcentration: baseSeconds > 0 || extraSeconds > 0 } : { kind: action.timing },
    components: rules ? { ...rules.components, materials: rules.senseMaterials?.[args.sense] ?? rules.components.materials } : null
  });
}

export class InformationOpportunity {
  constructor({ id, label, method, targets }) {
    if (!text(id) || !text(label) || !describeAction(method) ||
        (targets !== undefined && !(Array.isArray(targets) && targets.every(text)))) throw new TypeError('Invalid public opportunity');
    Object.assign(this, copy({ id, label, method, ...(targets === undefined ? {} : { targets }) }));
    Object.freeze(this);
  }
}

const stores = new WeakMap(), memoryMasks = new WeakMap();
export class KnowledgeLedger {
  constructor() { stores.set(this, new Map()); memoryMasks.set(this,new Map()); Object.freeze(this); }
  factsFor(actor) {
    const masks=memoryMasks.get(this).get(actor)??[];
    return copy((stores.get(this).get(actor)??[]).filter(f=>!masks.some(m=>m.ids.has(f.id))));
  }
}
function record(ledger, actor, claims, event, provenance) {
  if (!claims.length) return [];
  const offset = (stores.get(ledger).get(actor) ?? []).length;
  const rows = claims.map((claim, index) => copy({ ...claim, id: `knowledge-${encodeURIComponent(actor)}-${offset + index + 1}`, sourceEvent: event.id,
    observedBy: [actor], at: event.at, provenance: { sourceId: event.trace.sourceId, recipients: [actor], ...provenance } }));
  const store = stores.get(ledger);
  store.set(actor, [...(store.get(actor) ?? []), ...rows]);
  return copy(rows);
}
function fact(row, where) {
  const subject = field(row, 'subject', text, where);
  const predicate = field(row, 'predicate', text, where);
  const value = field(row, 'value', () => true, where);
  const validUntil = own(row, 'validUntil') ? field(row, 'validUntil', number, where) : null;
  const confidence = own(row, 'confidence') ? field(row, 'confidence', x => number(x) && x >= 0 && x <= 1, where) : null;
  return copy({ subject, predicate, value, ...(validUntil === null ? {} : { validUntil }), ...(confidence === null ? {} : { confidence }) });
}
const fresh = (f, at) => f.at <= at && (f.validUntil === undefined || at < f.validUntil);
const thoughtBarrier = copy({ stoneDirtWoodFeet: 1, metalInches: 1, thinLeadSheet: true });
const ownMind = (hasLanguage, telepathic) => hasLanguage || telepathic;
const listedForms = ['Bat', 'Cat', 'Frog', 'Hawk', 'Lizard', 'Octopus', 'Owl', 'Rat', 'Raven', 'Spider', 'Weasel'];
const targetActions = new Set(['interview', 'animalInterview', 'report', 'familiarReport', 'thoughtRead', 'Legend Lore', 'Scrying', 'Speak with Dead']);

// One opaque state per actual world/lifetime; all trusted source handlers in
// that world reuse it. A new independent trial explicitly starts a fresh state.
const informationStates = new WeakMap();
export function createInformationState({verifyLongRest=null}={}) {
  if(verifyLongRest!==null&&typeof verifyLongRest!=='function')throw new TypeError('missing recovery verifier');
  const state=Object.freeze({});
  informationStates.set(state,{ledger:new KnowledgeLedger(),repeat:new Map(),scryLock:new Map(),deadLock:new Map(),
    events:new Map(),handles:new Map(),castsAt:new Map(),restEvents:new WeakSet(),transfers:new WeakMap(),memoryVersions:new Map(),
    lastTime:-Infinity,verifyLongRest});
  return state;
}
// One private source-effect authority per shared knowledge state. This is not
// a player declaration or a spell resolver: the caller must authenticate the
// actual world/paid-effect receipt and its selected victims and memory window.
// Retain original observations for lawful restoration, without exposing them
// through ledger reads, action menus or a newly constructed resolver.
export function bindMemoryEffects({state,clock,verify}) {
  const shared=informationStates.get(state);
  if(!shared || shared.memoryAuthority || typeof clock!=='function' || typeof verify!=='function')
    throw new TypeError('one authenticated memory authority per shared world required');
  shared.memoryAuthority=true;
  const accepted=new WeakSet(), eventIds=new Set(), masks=memoryMasks.get(shared.ledger);
  const rejected=()=>copy({status:'rejected'});
  return Object.freeze({accept(event){
    const at=clock(), nat=v=>Number.isSafeInteger(v)&&v>=0;
    if(!obj(event)||!nat(at)||at<shared.lastTime||event.at!==at||!text(event.id)||eventIds.has(event.id)||
      accepted.has(event)||!text(event.actor)||!text(event.curse)||!text(event.sourceRef)||
      !['forget','restore'].includes(event.kind))return rejected();
    if(event.kind==='forget'&&!(nat(event.from)&&nat(event.through)&&event.from<=event.through&&event.through<=at))return rejected();
    try { if(verify(event)!==true)return rejected(); } catch { return rejected(); }
    const prior=masks.get(event.actor)??[];
    masks.set(event.actor,event.kind==='forget'?
      [...prior,{curse:event.curse,ids:new Set((stores.get(shared.ledger).get(event.actor)??[])
        .filter(f=>f.at>=event.from&&f.at<=event.through).map(f=>f.id))}]:prior.filter(m=>m.curse!==event.curse));
    shared.memoryVersions.set(event.actor,(shared.memoryVersions.get(event.actor)??0)+1);
    shared.lastTime=at;accepted.add(event);eventIds.add(event.id);
    return copy({status:'accepted',actor:event.actor,eventId:event.id,kind:event.kind,at});
  }});
}

function serial(map,actor){const n=(map.get(actor)??0)+1;map.set(actor,n);return n;}
function decisionFact(f) {
  // Source receipts stay in the audit ledger. Technical event identifiers may
  // depend on another actor's private activity and are not character knowledge.
  const {sourceEvent,provenance,...visible}=f;
  const {priorEvent,...reported}=provenance;
  return {...visible,provenance:reported};
}

// The session object is trusted. Hand a player only projectDecision(actor),
// with actor bound by the host; never hand out resolve, ledger, or receipts.
export function createInformationResolver({ adapters, opportunities = [], state = createInformationState() }) {
  const shared=informationStates.get(state);
  if(!shared)throw new TypeError('foreign information state');
  const {ledger,repeat,scryLock,deadLock,transfers}=shared;
  const menu = opportunities.map(o => new InformationOpportunity(o));
  const byId = new Map(menu.map(o => [o.id, o]));
  if (byId.size !== menu.length) throw new TypeError('Duplicate public opportunity ID');
  const pendingActions = new WeakMap();
  let busy = false;
  function now() {
    if (typeof adapters.now !== 'function') throw new Gap('callback:now');
    const value = adapters.now();
    if (!number(value) || value < shared.lastTime) throw new Gap('now: monotonic shared-world seconds');
    shared.lastTime = value;
    return value;
  }
  function call(name, request) {
    if (typeof adapters[name] !== 'function') throw new Gap(`callback:${name}`);
    const out = adapters[name](copy(request));
    if (obj(out) && text(out.unsupported)) throw new Gap(`${name}:${out.unsupported}`);
    if (!obj(out)) throw new Gap(`${name}:result`);
    return copy(out);
  }
  function known(actor, at) { return ledger.factsFor(actor).filter(f => fresh(f, at)); }
  function projectDecision(actor) {
    const facts = known(actor, now()).map(decisionFact);
    const ids = new Set(facts.filter(f => f.predicate === 'identity' && f.value === true).map(f => f.subject));
    const thoughtIds = new Set(facts.filter(f => f.predicate === 'thoughtPresence' && f.value === true).map(f => f.subject));
    return copy({ facts, opportunities: menu.map(o => ({ id: o.id, label: o.label, method: o.method,
      ...(o.targets === undefined ? {} : { targets: o.targets.filter(id => ids.has(id) || (o.method === 'thoughtRead' && thoughtIds.has(id))) }) })) });
  }

  function declaration(command, at) {
    if (!obj(command) || !text(command.actor) || !text(command.opportunity) || !obj(command.args ?? {})) return { invalid: 'declaration' };
    const { actor, opportunity } = command, args = copy(command.args ?? {}), o = byId.get(opportunity);
    if (!o) return { invalid: 'public opportunity' };
    const { method } = o, d = describeAction(method, args), rules = d.rules;
    const target = ['report', 'familiarReport'].includes(method) ? args.to : args.target;
    const needsTarget = targetActions.has(method) || (method === 'Locate Object' && args.mode === 'specific') ||
      (method === 'Detect Thoughts' && args.mode === 'read') || method === 'Clairvoyance';
    const ids = known(actor, at);
    const thoughtRead = method === 'thoughtRead' || (method === 'Detect Thoughts' && args.mode === 'read');
    if ((needsTarget || target !== undefined || o.targets !== undefined) && (!text(target) ||
      !ids.some(f => f.subject === target && f.value === true && (f.predicate === 'identity' || (thoughtRead && f.predicate === 'thoughtPresence'))) ||
      (o.targets !== undefined && !o.targets.includes(target)))) return { invalid: 'target is not a known public choice' };
    if (rules && (!text(args.route) || (args.route === 'ritual' && !rules.ritual))) return { invalid: 'casting route' };
    if (method === 'Clairvoyance' && !oneOf('sight', 'hearing')(args.sense)) return { invalid: 'choose initial sense' };
    if (method === 'Detect Thoughts' && !oneOf('sense', 'read')(args.mode)) return { invalid: 'choose initial thought effect' };
    if (method === 'Scrying' && !oneOf('creature', 'location')(args.mode)) return { invalid: 'choose scrying target mode' };
    if (method === 'Locate Object' && !(args.mode === 'specific' || (args.mode === 'kind' && text(args.kind) && target === undefined))) return { invalid: 'choose object or particular kind' };
    if (method === 'Find Familiar' && !(text(args.form) && oneOf('Celestial', 'Fey', 'Fiend')(args.spirit))) return { invalid: 'form and spirit type' };
    if (['Augury', 'Divination'].includes(method) && !(number(args.when) && text(method === 'Augury' ? args.course : args.question) && (method === 'Augury' || text(args.about)))) return { invalid: 'specific declaration and time required' };
    if (['communeQuestion', 'deadQuestion', 'interview', 'animalInterview'].includes(method) && !text(args.question)) return { invalid: 'question required' };
    if (['report', 'familiarReport'].includes(method) && !(actor !== target && Array.isArray(args.factIds) && args.factIds.length && args.factIds.every(text))) return { invalid: 'recipient and fact IDs required' };
    return { actor, args, target: target ?? null, opportunity, method, d };
  }

  function validate(command) {
    try {
      const c = declaration(command, now());
      if (c.invalid) return copy({ status: 'invalid', reason: c.invalid });
      const missing = c.d.requires.filter(name => typeof adapters[name] !== 'function');
      return copy(missing.length ? { status: 'unsupported', gap: missing.map(x => `callback:${x}`).join(', ') } : { status: 'valid', descriptor: c.d });
    } catch (e) { if (e instanceof Gap) return copy({ status: 'unsupported', gap: e.message }); throw e; }
  }

  function receive(event) {
    // WeakMap identity is the session capability. A copied, foreign, failed,
    // or replayed receipt cannot convey anything. Speech/telepathy was actually
    // delivered at event.at; consuming its receipt later is not new learning.
    // A same-second memory event also closes that causal delivery boundary.
    if (busy) throw new Error('Reentrant information resolution');
    const delivery = transfers.get(event);
    if (!delivery) return copy({ status: 'rejected', facts: [] });
    const at = now();
    transfers.delete(event);
    if(at!==event.at || delivery.memoryVersion!==(shared.memoryVersions.get(delivery.to)??0))
      return copy({status:'unsupported',gap:'communication: delivery receipt was not accepted at its causal boundary',facts:[]});
    const rows = delivery.facts.filter(f => fresh(f, at)).flatMap(f => record(ledger, delivery.to, [fact(f, 'transfer')],
      { ...event, at }, { via: delivery.via, from: event.actor, priorEvent: f.sourceEvent, heardAt: event.at }));
    return copy({ status: 'received', facts: rows });
  }

  function acceptRest(event,requiredActor=null) {
    const at=now();
    if(!obj(event)||event.kind!=='long-rest'||event.completed!==true||!text(event.actorId)||
      !text(event.id)||event.at!==at||event.recoveryEvidence===undefined||
      (requiredActor!==null&&event.actorId!==requiredActor)||!shared.verifyLongRest)
      return copy({status:'rejected',reason:'actual completed recovery authority required'});
    if(shared.restEvents.has(event))return copy({status:'rejected',reason:'recovery already observed'});
    if((shared.castsAt.get(event.actorId)??-Infinity)>=event.at)
      return copy({status:'rejected',reason:'recovery notification followed a later cast'});
    try { if(shared.verifyLongRest(event)!==true)return copy({status:'rejected',reason:'foreign recovery'}); }
    catch { return copy({status:'rejected',reason:'foreign or consumed recovery'}); }
    shared.restEvents.add(event);repeat.delete(event.actorId);
    // Scrying's 24-hour block and a corpse's 10-day block survive long rests.
    return copy({status:'accepted',actor:event.actorId,eventId:event.id,at});
  }
  function acceptRecovery(event) {
    if(busy)throw new Error('reentrant recovery notification');
    return acceptRest(event);
  }

  // Authority-only transaction API. Preparing quotes but neither advances time
  // nor spends. The common scheduler owns the opaque handle until it finishes.
  function prepare(command) {
    if (busy) throw new Error('Reentrant information resolution');
    busy = true;
    try {
      const iterator = execute(command), next = iterator.next();
      if (next.done) return Object.freeze({status:'finished', event:next.value});
      const handle = Object.freeze({});
      pendingActions.set(handle, {iterator, charge:next.value.charge});
      return Object.freeze({status:'pending',handle,request:copy(next.value.request)});
    } finally { busy = false; }
  }

  function charge(handle, reservation) {
    if (busy) throw new Error('Reentrant information resolution');
    const pending = pendingActions.get(handle);
    if (!pending) throw new Error('Unknown, foreign or finished information handle');
    busy = true;
    try { return pending.charge(reservation); } finally { busy = false; }
  }

  function finishAction(handle, execution) {
    if (busy) throw new Error('Reentrant information resolution');
    const pending = pendingActions.get(handle);
    if (!pending) throw new Error('Unknown, foreign or finished information handle');
    pendingActions.delete(handle);
    busy = true;
    try {
      const result = pending.iterator.next(execution);
      if (!result.done) throw new Error('Information action unexpectedly requested another reservation');
      return result.value;
    } finally { busy = false; }
  }

  function resolve(command) {
    const begun = prepare(command);
    if (begun.status === 'finished') return begun.event;
    if (typeof adapters.time !== 'function') return finishAction(begun.handle,{unsupported:'callback:time'});
    let execution;
    try { execution = adapters.time(begun.request, reservation => charge(begun.handle,reservation)); }
    catch (error) {
      finishAction(begun.handle,{status:'interrupted'});
      throw error;
    }
    return finishAction(begun.handle,execution);
  }

  function* execute(command) {
    let at = null, c, costs = [], delivery = null, claims = [], skillSources = [], payment = 'none', timer = 'none', effective=null;
    const who=typeof command?.actor==='string'?command.actor:null;
    const id = `information-${JSON.stringify([who,serial(shared.events,who)])}`;
    function finish(status, detail = {}) {
      const e = copy({ id, actor: c?.actor ?? null, method: c?.method ?? null, at, status, ...detail,
        trace: { sourceId: c?.d?.sourceId ?? null, skillSources, timing: effective?.timing??c?.d?.timing??null,
          castingSourceRefs:effective?.castingSourceRefs??[],payment, time: timer, costs } });
      if (status === 'resolved') {
        record(ledger, c.actor, claims, e, { via: 'observation' });
        if (delivery) transfers.set(e, delivery);
      }
      return e;
    }
    try {
      at = now();
      c = declaration(command, at);
      if (c.invalid) return finish('invalid', { reason: c.invalid });
      const { actor, args, target, method, d } = c, rules = d.rules;
      for (const k of d.requires) if (k !== 'time' && typeof adapters[k] !== 'function') throw new Gap(`callback:${k}`);
      const ctx = { actor, args, target, method, opportunity: c.opportunity, sourceId: d.sourceId };
      const world = (name, op, more = {}) => call(name, { ...ctx, at, op, ...more });
      const ok = (row, where) => field(row, 'ok', bool, where);
      const geom = (op, more) => world('geometry', op, more);
      const distance = (row, where) => field(row, 'distanceFt', x => number(x) && x >= 0, where);
      const scope = (row, where) => field(row, 'scope', x => x !== null && x !== undefined, where);
      const skill = (op, permittedScope) => {
        const r = world('skill', op, { scope: permittedScope });
        skillSources.push(field(r, 'source', text, 'skill'));
        return ok(r, 'skill');
      };
      const effOp = (op, key, more = {}) => world('effect', op, { key, ...more });
      const get = (key, probe = false) => {
        const r = field(effOp(probe ? 'probeFor' : 'get', key), 'effect', x => x === null || obj(x), 'effect');
        if (!r) return null;
        const holder = field(r, 'owner', text, 'effect.record');
        if ((!probe && holder !== actor) || r.key !== key) throw new Gap('effect:wrong owner/key');
        if (field(r, 'startedAt', number, 'effect.record') > at ||
          (field(r, 'expiresAt', x => x === null || number(x), 'effect.record') !== null && at >= r.expiresAt)) return null;
        field(r, 'data', obj, 'effect.record');
        return r;
      };
      const start = (key, data, extra = {}) => {
        const spec = SPELLS[key];
        const effect = { owner: actor, key, startedAt: at, expiresAt: spec ? at + spec.durationSeconds : null,
          concentration: spec?.concentration ?? false, castEvent: id, data, ...extra };
        return ok(effOp('start', key, { effect }), 'effect.start') ? effect : null;
      };
      const update = (effect, data) => ok(effOp('update', effect.key, { effect: { ...effect, data } }), 'effect.update');
      const end = effect => ok(effOp('end', effect.key, { effect }), 'effect.end');
      const add = (subject, predicate, value, options = {}) => claims.push(fact({ subject, predicate, value, ...options }, method));
      function observe(permittedScope, senses, sensor = null) {
        const r = call('perceive', { at, sourceId: d.sourceId, observer: actor, scope: permittedScope, senses, sensor });
        for (const f of field(r, 'observations', Array.isArray, 'perceive')) {
          if (senses.includes(field(f, 'sense', text, 'perceive.observation'))) claims.push(fact(f, 'perceive.observation'));
        }
        return 'resolved';
      }
      const followKey = {
        eyeMove: 'Arcane Eye', eyeSense: 'Arcane Eye', clairSwitch: 'Clairvoyance', clairSense: 'Clairvoyance', scrySense: 'Scrying',
        communeQuestion: 'Commune', thoughtSense: 'Detect Thoughts', thoughtRead: 'Detect Thoughts', thoughtProbe: 'Detect Thoughts',
        thoughtResist: 'Detect Thoughts', locateSense: 'Locate Object', animalInterview: 'Speak with Animals', deadQuestion: 'Speak with Dead',
        familiarSense: 'Familiar Senses'
      }[method];
      let active = followKey ? get(followKey, method === 'thoughtResist') : null;
      if (followKey && !active) return finish('invalid', { reason: 'no active effect' });
      function turn() { return world('turn', 'actorTurns'); }
      function legalThoughtTurn(e) {
        if (!['thoughtSense', 'thoughtRead', 'thoughtProbe'].includes(method)) return true;
        const current = field(turn(), 'current', text, 'turn');
        return method === 'thoughtProbe' ? Boolean(e.data.read && e.data.read.next === current && !e.data.probing) : current !== e.data.initialTurn;
      }
      if (active && !legalThoughtTurn(active)) return finish('invalid', { reason: 'thought activation turn' });
      if (method === 'communeQuestion' && active.data.questions >= 3 || method === 'deadQuestion' && active.data.questions >= 5) return finish('invalid', { reason: 'question limit' });
      function scryProfile() { return geom('scryProfile', { mode: args.mode }); }
      if (method === 'Scrying' && args.mode === 'creature') {
        const p = scryProfile();
        if (ok(p, 'geometry.scryProfile') && at < (scryLock.get(actor)?.get(field(p, 'key', text, 'geometry.scryProfile')) ?? -Infinity)) {
          return finish('invalid', { reason: '24-hour scrying retry block' });
        }
      }
      if (['report', 'familiarReport'].includes(method) && !args.factIds.every(f => known(actor, at).some(k => k.id === f))) return finish('invalid', { reason: 'facts not held by sender' });
      if (['interview', 'animalInterview'].includes(method)) {
        // If an Influence attempt becomes necessary, its rule resolver must be
        // available before we reserve time, even if willingness later changes.
        if (typeof adapters.skill !== 'function') throw new Gap('callback:skill (interview Influence)');
      }

      const proposed = { ...ctx, at, timing: d.timing, rules, components: d.components,
        effectRef: active?.castEvent ?? null };
      const q = call('quote', proposed);
      if (!ok(q, 'quote')) return finish('denied', { reason: 'quote' });
      if(rules){
        try{effective=effectiveCast(d,args.route,q.castingGrant??null);}
        catch(error){throw new Gap('casting:'+error.message);}
      }else effective={timing:d.timing,components:d.components,castingSourceRefs:[]};
      const componentResult = rules ? world('components', 'validate', {requirements:effective.components,
        timing:effective.timing,castingSourceRefs:effective.castingSourceRefs}) : null;
      if (rules && !ok(componentResult, 'components')) return finish('denied', { reason: 'components' });
      const request={...proposed,...effective,componentResult};
      const token = field(q, 'token', x => x !== null && x !== undefined, 'quote');
      const began = at;
      let charged = false, open = true, execution;
      try {
        const payOnce = reservation => {
          if (!open || charged) throw new Error('Charge must execute at most once during the reservation');
          charged = true;
          const p = call('pay', { request, token, reservation, at: now() });
          if (!ok(p, 'pay')) { payment = 'rejected'; return false; }
          payment = 'paid';
          costs = field(p, 'costs', Array.isArray, 'pay');
          return true;
        };
        execution = yield {request,charge:payOnce};
      } finally { open = false; at = now(); }
      if (obj(execution) && text(execution.unsupported)) throw new Gap(`time:${execution.unsupported}`);
      timer = field(execution, 'status', oneOf('completed', 'denied', 'interrupted'), 'time');
      if (payment === 'rejected') return finish('denied', { reason: 'payment rejected' });
      if (timer !== 'completed') return finish(timer);
      if (payment !== 'paid') throw new Gap('time:completion without accepted payment');
      if (at - began < (effective.timing.minimumSeconds ?? 0)) throw new Gap('time:completed before cast duration');
      if(rules)shared.castsAt.set(actor,at);
      if (followKey) {
        const latest = get(followKey, method === 'thoughtResist');
        if (!latest || latest.castEvent !== active.castEvent || !legalThoughtTurn(latest)) return finish('failed');
        active = latest;
      }

      function repeatAnswer() {
        let counts = repeat.get(actor);
        if (!counts) repeat.set(actor, counts = new Map());
        const prior = counts.get(method) ?? 0;
        counts.set(method, prior + 1);
        if (!prior) return true;
        const chance = Math.min(100, 25 * prior);
        const r = world('dice', 'noAnswer', { sides: 100, chancePercent: chance });
        return field(r, 'roll', x => Number.isInteger(x) && x >= 1 && x <= 100, 'dice') > chance;
      }
      function sensorView(e) {
        const data = e.data;
        const g = geom('sensorView', { effect: e, senses: data.senses });
        if (!ok(g, 'geometry.sensorView')) return 'no-answer';
        if (e.key === 'Scrying' && data.follows !== null && distance(g, 'geometry.sensorView') > 10) throw new Gap('geometry:following scry sensor outside 10 feet');
        return observe(scope(g, 'geometry.sensorView'), data.senses,
          { key: e.key, ...(e.key === 'Arcane Eye' ? { allDirections: true, darkvisionFt: 30 } : {}) });
      }
      function locate(e) {
        const g = geom('locateSample', { selection: e.data.selection, rangeFt: 1000, directPath: true, anyLeadBlocks: true });
        if (!ok(g, 'geometry.locateSample') || distance(g, 'geometry.locateSample') > 1000 || field(g, 'lead', bool, 'geometry.locateSample')) return 'no-answer';
        const subject = e.data.selection.target ?? e.data.selection.kind;
        add(subject, 'directionAtSample', field(g, 'direction', text, 'geometry.locateSample'));
        if (field(g, 'moving', bool, 'geometry.locateSample')) add(subject, 'motionDirectionAtSample', field(g, 'motionDirection', text, 'geometry.locateSample'));
        return 'resolved';
      }
      function thoughts(e, mode) {
        const where = 'thoughts';
        const data = { ...e.data, read: null, probing: false };
        if (mode === 'sense') {
          const r = world(where, 'sense', { rangeFt: 30, barriers: thoughtBarrier });
          data.sensed = [];
          for (const row of field(r, 'candidates', Array.isArray, where)) {
            if (distance(row, where) > 30 || field(row, 'blocked', bool, where) || !ownMind(field(row, 'hasLanguage', bool, where), field(row, 'telepathic', bool, where))) continue;
            const handle = `sensed-${encodeURIComponent(actor)}-${serial(shared.handles,actor)}`;
            data.sensed.push({ handle, target: field(row, 'target', text, where) });
            add(handle, 'thoughtPresence', true, { validUntil: e.expiresAt });
          }
          if (!data.sensed.length) add('nearby', 'eligibleThoughtsDetected', false);
        } else {
          const sensed = e.data.sensed.find(row => row.handle === target);
          const r = world(where, 'readAccess', { selected: sensed?.target ?? target, rangeFt: 30 });
          if (!ok(r, where) || distance(r, where) > 30 || (!field(r, 'visible', bool, where) && !sensed) ||
              !ownMind(field(r, 'hasLanguage', bool, where), field(r, 'telepathic', bool, where))) {
            return update(e, data) ? 'no-answer' : 'failed';
          }
          const actual = field(r, 'target', text, where);
          if (sensed && actual !== sensed.target) throw new Gap('thoughts: sensed target changed');
          const answer = field(world(where, 'surface', { selected: actual }), 'answer', x => x === null || text(x), where);
          if (answer === null) return update(e, data) ? 'no-answer' : 'failed';
          data.read = { target: actual, publicRef: target, next: field(turn(), 'next', text, 'turn') };
          add(target, 'surfaceThought', answer);
        }
        return update(e, data) ? 'resolved' : 'failed';
      }
      function link(role) {
        const r = world('familiar', 'link', { role });
        if (!ok(r, 'familiar.link')) return null;
        const owner = field(r, 'owner', text, 'familiar.link'), body = field(r, 'body', text, 'familiar.link');
        if (actor !== (role === 'owner' ? owner : body)) return null;
        return { owner, body, distanceFt: distance(r, 'familiar.link') };
      }
      function familiarView(e, l) {
        if (e.data.body !== l.body) return 'failed';
        const g = geom('familiarView', { link: l, effect: e });
        return ok(g, 'geometry.familiarView') ? observe(scope(g, 'geometry.familiarView'), ['sight', 'hearing'], { key: 'Find Familiar', body: l.body, useBodySenses: true }) : 'no-answer';
      }
      function perform() {
        switch (method) {
          case 'longRest':
            if (acceptRest(execution.recoveryEvent,actor).status!=='accepted') throw new Gap('time:verified applied long-rest receipt');
            return 'resolved';
          case 'observe': case 'investigate': case 'scout': case 'familiarScout': {
            const l = method === 'familiarScout' ? link('body') : null;
            if (method === 'familiarScout' && !l) return 'failed';
            const g = geom(method, { body: l?.body ?? actor, link: l });
            if (!ok(g, `geometry.${method}`)) return 'failed';
            const s = scope(g, `geometry.${method}`);
            if (method === 'investigate' && !skill('investigate', s)) return 'failed';
            const senses = field(g, 'senses', x => Array.isArray(x) && x.every(text), `geometry.${method}`);
            return observe(s, senses);
          }
          case 'interview': case 'animalInterview': {
            const g = geom('interview');
            if (!ok(g, 'geometry.interview')) return 'failed';
            const contactScope = scope(g, 'geometry.interview');
            const r = world('contact', 'assess', { contactScope, animalSpeech: active });
            if (!field(r, 'present', bool, 'contact') || !field(r, 'communicates', bool, 'contact') ||
                (active && field(r, 'creatureType', text, 'contact') !== 'Beast') || !field(r, 'knows', bool, 'contact')) return 'no-answer';
            const will = field(r, 'willingness', oneOf('willing', 'influence', 'refuses'), 'contact');
            const s = scope(r, 'contact');
            if (will === 'refuses' || (will === 'influence' && !skill('influence', s))) return 'no-answer';
            const reply = world('contact', 'reply', { scope: s, animalSpeech: active });
            for (const row of field(reply, 'claims', Array.isArray, 'contact.reply')) add(target, 'reportedClaim', fact(row, 'contact.claim'));
            return claims.length ? 'resolved' : 'no-answer';
          }
          case 'report': case 'familiarReport': {
            const telepathy = method === 'familiarReport';
            const l = telepathy ? link('body') : null;
            if (telepathy && (!l || l.owner !== target || l.distanceFt > 100)) return 'failed';
            const rows = known(actor, at).filter(f => args.factIds.includes(f.id));
            if (rows.length !== new Set(args.factIds).size) return 'failed';
            const memoryVersion=shared.memoryVersions.get(target)??0;
            const g = geom(telepathy ? 'familiarReport' : 'speech', { link: l, recipient: target });
            if (!ok(g, 'geometry.report')) return 'failed';
            if (!telepathy && !ok(world('communication', 'executeSpeech', { scope: scope(g, 'geometry.speech'), recipient: target, facts: rows }), 'communication')) return 'failed';
            // familiarReport geometry must attest actual telepathic delivery,
            // not just range. The sender's familiar link alone is insufficient.
            delivery = { to: target, facts: rows, via: telepathy ? 'familiarTelepathy' : 'speech', memoryVersion };
            return 'resolved';
          }
          case 'Arcane Eye': case 'Clairvoyance': {
            const eye = method === 'Arcane Eye';
            const max = eye ? 30 : 5280;
            const g = geom(eye ? 'eyePlace' : 'clairPlace', { rangeFt: max });
            if (!ok(g, 'geometry.sensorPlace') || distance(g, 'geometry.sensorPlace') > max) return 'failed';
            if (!eye && !oneOf('familiar', 'obvious')(field(g, 'locationBasis', text, 'geometry.clairPlace'))) return 'failed';
            const e = start(method, { position: scope(g, 'geometry.sensorPlace'), senses: [eye ? 'sight' : args.sense], invisible: true,
              invulnerable: true, intangible: !eye, stationary: !eye, ...(eye ? { allDirections: true, darkvisionFt: 30 } : { seenAppearance: 'fist-sized luminous orb' }) });
            return e ? sensorView(e) : 'failed';
          }
          case 'eyeMove': {
            const g = geom('eyeMove', { effect: active, maxDistanceFt: 30, minimumOpeningInches: 1 });
            if (!ok(g, 'geometry.eyeMove') || distance(g, 'geometry.eyeMove') > 30 || field(g, 'blocked', bool, 'geometry.eyeMove')) return 'failed';
            const data = { ...active.data, position: scope(g, 'geometry.eyeMove') };
            return update(active, data) ? sensorView({ ...active, data }) : 'failed';
          }
          case 'clairSwitch': {
            const data = { ...active.data, senses: [active.data.senses[0] === 'sight' ? 'hearing' : 'sight'] };
            return update(active, data) ? sensorView({ ...active, data }) : 'failed';
          }
          case 'eyeSense': case 'clairSense': case 'scrySense': return sensorView(active);
          case 'Scrying': {
            const p = scryProfile();
            if (!ok(p, 'geometry.scryProfile')) return 'no-answer';
            let follows = null;
            if (args.mode === 'creature') {
              const key = field(p, 'key', text, 'geometry.scryProfile');
              if (!field(p, 'samePlane', bool, 'geometry.scryProfile')) return 'no-answer';
              if (at < (scryLock.get(actor)?.get(key) ?? -Infinity)) return 'failed';
              const knowledge = { secondhand: 5, firsthand: 0, extensive: -5 };
              const connection = { none: 0, likeness: -2, possession: -4, bodyPart: -10 };
              const k = field(p, 'acquaintance', x => own(knowledge, x), 'geometry.scryProfile');
              const m = field(p, 'connection', x => own(connection, x), 'geometry.scryProfile');
              const save = world('save', 'scrying', { caster: actor, castEvent: id, selected: key, ability: 'wisdom', modifier: knowledge[k] + connection[m], concealCause: true });
              if (field(save, 'success', bool, 'save')) {
                if (!scryLock.has(actor)) scryLock.set(actor, new Map());
                scryLock.get(actor).set(key, at + DAY);
                return 'no-answer';
              }
              follows = key;
            } else if (!field(p, 'seenLocation', bool, 'geometry.scryProfile')) return 'no-answer';
            const g = geom('scryPlace', { profile: p, follows, maxOffsetFt: follows === null ? 0 : 10 });
            if (!ok(g, 'geometry.scryPlace') || distance(g, 'geometry.scryPlace') > (follows === null ? 0 : 10)) return 'no-answer';
            const e = start(method, { position: scope(g, 'geometry.scryPlace'), follows, senses: ['sight', 'hearing'], invisible: true,
              intangible: true, stationary: follows === null, seenAppearance: 'fist-sized luminous orb' });
            return e ? sensorView(e) : 'failed';
          }
          case 'Augury': case 'Divination': {
            const augury = method === 'Augury';
            const allowed = repeatAnswer();
            const max = augury ? 1800 : 7 * DAY;
            if (args.when < at || args.when > at + max || !ok(world('oracle', 'validate', { horizonSeconds: max }), 'oracle.validate')) return 'no-answer';
            if (!allowed) return 'no-answer';
            const r = world('oracle', 'answer', { ignoreChangingCircumstances: true });
            const answer = field(r, 'answer', augury ? oneOf('Weal', 'Woe', 'Weal and woe', 'Indifference') : text, 'oracle.answer');
            add(augury ? args.course : args.question, augury ? 'omen' : 'divineReply', answer);
            return 'resolved';
          }
          case 'Commune': return !repeatAnswer() ? 'no-answer' : start(method, { questions: 0 }) ? 'resolved' : 'failed';
          case 'communeQuestion': {
            if (active.data.questions >= 3 || !ok(world('oracle', 'validate', { yesNo: true }), 'oracle.validate')) return 'no-answer';
            if (!update(active, { ...active.data, questions: active.data.questions + 1 })) return 'failed';
            const answer = field(world('oracle', 'answer', { yesNo: true }), 'answer', text, 'oracle.answer');
            if (answer === 'unclear') { add(args.question, 'answerStatus', 'unclear'); return 'resolved'; }
            if (answer === 'yes' || answer === 'no') add(args.question, 'divineAnswer', answer === 'yes');
            else add(args.question, 'divineReply', answer);
            return 'resolved';
          }
          case 'Legend Lore': {
            const r = world('legend', 'lore', { known: known(actor, at) });
            if (!field(r, 'famous', bool, 'legend')) return 'no-answer'; // audible trombone; no lore
            const lore = field(r, 'lore', x => x === null || text(x), 'legend');
            if (lore === null) return 'no-answer';
            add(target, 'significantLore', lore);
            return 'resolved';
          }
          case 'Locate Object': {
            const selection = { mode: args.mode, target, kind: args.kind ?? null };
            const g = geom('locateEligibility', { selection, specificSeenWithinFt: 30 });
            if (!ok(g, 'geometry.locateEligibility')) return 'no-answer';
            if (args.mode === 'specific' && field(g, 'closestPriorSightFt', x => number(x) && x >= 0, 'geometry.locateEligibility') > 30) return 'no-answer';
            const e = start(method, { selection });
            return e ? locate(e) : 'failed';
          }
          case 'locateSense': return locate(active);
          case 'Speak with Animals': return start(method, { creatureType: 'Beast' }) ? 'resolved' : 'failed';
          case 'Speak with Dead': {
            const r = world('corpse', 'inspect', { rangeFt: 10 });
            if (!ok(r, 'corpse.inspect') || distance(r, 'corpse.inspect') > 10) return 'failed';
            const key = field(r, 'key', text, 'corpse.inspect'), prior = deadLock.get(key);
            deadLock.set(key, at); // This completed spell targeted this corpse, even if it fails.
            if (!field(r, 'hasMouth', bool, 'corpse.inspect') || field(r, 'undeadAtDeath', bool, 'corpse.inspect') ||
                (prior !== undefined && at - prior < 10 * DAY)) return 'no-answer';
            const diedAt = field(r, 'diedAt', x => number(x) && x <= at, 'corpse.inspect');
            return start(method, { key, target, diedAt, questions: 0 }) ? 'resolved' : 'failed';
          }
          case 'deadQuestion': {
            const data = active.data;
            if (data.questions >= 5 || !update(active, { ...data, questions: data.questions + 1 })) return 'failed';
            const r = world('corpse', 'reply', { corpse: data, lifetimeOnly: true });
            if (!field(r, 'communicates', bool, 'corpse.reply')) return 'no-answer';
            const hostile = field(r, 'hostile', bool, 'corpse.reply');
            for (const row of field(r, 'claims', Array.isArray, 'corpse.reply')) {
              if (!field(row, 'knownInLife', bool, 'corpse.claim') || field(row, 'knownAt', number, 'corpse.claim') > data.diedAt ||
                  field(row, 'aboutUntil', number, 'corpse.claim') > data.diedAt) continue;
              const f = fact(row, 'corpse.claim');
              if (hostile) add(data.target, 'reportedClaim', f);
              else claims.push(f);
            }
            return claims.length ? 'resolved' : 'no-answer';
          }
          case 'Detect Thoughts': {
            const e = start(method, { initialTurn: field(turn(), 'current', text, 'turn'), sensed: [], read: null, probing: false });
            return e ? thoughts(e, args.mode) : 'failed';
          }
          case 'thoughtSense': case 'thoughtRead': return thoughts(active, method === 'thoughtSense' ? 'sense' : 'read');
          case 'thoughtProbe': {
            const read = active.data.read;
            const s = world('save', 'deepProbe', { caster: actor, castEvent: active.castEvent, selected: read.target, ability: 'wisdom', modifier: 0 });
            if (!ok(world('thoughts', 'notice', { selected: read.target, effect: active }), 'thoughts.notice')) throw new Gap('thoughts:probe notification not applied');
            if (field(s, 'success', bool, 'save')) return end(active) ? 'no-answer' : 'failed';
            if (!update(active, { ...active.data, probing: true })) return 'failed';
            const r = world('thoughts', 'deep', { selected: read.target });
            for (const k of ['reasoning', 'emotions', 'looming']) add(read.publicRef, `thought:${k}`, field(r, k, text, 'thoughts.deep'));
            return 'resolved';
          }
          case 'thoughtResist': {
            if (!active.data.probing || active.data.read?.target !== actor) return 'failed';
            const r = world('check', 'resistProbe', { caster: active.owner, castEvent: active.castEvent, ability: 'intelligence', skill: 'Arcana' });
            if (!field(r, 'success', bool, 'check')) return 'failed';
            return end(active) ? 'resolved' : 'failed';
          }
          case 'Find Familiar': {
            const g = geom('familiarPlace', { rangeFt: 10, unoccupied: true });
            if (!ok(g, 'geometry.familiarPlace') || distance(g, 'geometry.familiarPlace') > 10) return 'failed';
            const r = world('familiar', 'summon', { position: scope(g, 'geometry.familiarPlace'), listedForms, otherForm: { type: 'Beast', cr: 0, swarm: false }, oneOnly: true });
            return ok(r, 'familiar.summon') ? 'resolved' : 'failed';
          }
          case 'familiarOrder': {
            const l = link('owner');
            if (!l || l.distanceFt > 100 || !ok(geom('familiarOrder', { link: l }), 'geometry.familiarOrder')) return 'failed';
            return ok(world('familiar', 'order', { link: l }), 'familiar.order') ? 'resolved' : 'failed';
          }
          case 'familiarView': case 'familiarSense': {
            const l = link('owner');
            if (!l || (method === 'familiarView' && l.distanceFt > 100)) return 'failed';
            const e = active ?? start('Familiar Senses', { body: l.body }, { untilStartOfOwnersNextTurn: true });
            return e ? familiarView(e, l) : 'failed';
          }
          case 'familiarDismiss': return ok(world('familiar', 'dismiss'), 'familiar.dismiss') ? 'resolved' : 'failed';
          case 'familiarRestore': {
            const g = geom('familiarRestore', { rangeFt: 30, unoccupied: true });
            if (!ok(g, 'geometry.familiarRestore') || distance(g, 'geometry.familiarRestore') > 30) return 'failed';
            return ok(world('familiar', 'restore', { position: scope(g, 'geometry.familiarRestore') }), 'familiar.restore') ? 'resolved' : 'failed';
          }
          default: throw new Gap(`action:${method}`);
        }
      }
      return finish(perform());
    } catch (e) {
      if (e instanceof Gap) return finish('unsupported', { gap: e.message });
      throw e;
    }
  }
  return Object.freeze({ ledger, projectDecision, validate, prepare, charge, finish:finishAction, resolve, receive, acceptRecovery });
}
