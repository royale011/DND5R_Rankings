/* Legal preparation for a single actor and fixed build. No scene or runtime dependencies. */
import {array, capabilityRoute, integer, record, requireCatalog, requireThat, stringList, text} from './capabilities.mjs';

const empty = Object.freeze([]);
const frozen = list => Object.freeze(list);
const distinct = items => frozen([...new Set(items)]);

function rankMap(input, label, min) {
  return Object.freeze(Object.fromEntries(Object.entries(record(input, label)).map(([name, rank]) =>
    [text(name, `${label} spell`), integer(rank, `${label} rank`, min)])));
}

/**
 * Normalize the supplied legacy profile once. `known` seeds preparation, not a
 * casting grant. `releasable` identifies occupied ordinary slots. Other legacy
 * preparations are retained as fixed; explicitly alwaysPrepared names are free
 * even if legacy marked them releasable. Formula selections occupy their own
 * lane; a legacy arcanum without a formula book is fixed. No alternate build or
 * form is read. fullLongPreparation is descriptive, never authorization.
 *
 * grants are actor-specific, verified by the integration for this active build:
 * {id,resource,sourceRef,route,acquisition,book?}. Acquisition is eligible (only
 * a prospective option), acquired, or class-list (prepared route only; becomes
 * accessible through actual class-list preparation). An acquired book-ritual
 * additionally needs `book: 'longBook'|'shortBook'` and membership in that book.
 * Book/legacy name lists alone do not authorize any casting route. The returned
 * state uses only deeply immutable records and arrays and carries no ledger.
 */
export function normalizeAccess({catalog, actorId, profile, grants = [], alwaysPrepared = []}) {
  requireCatalog(catalog);
  const p = record(profile, 'legacy profile');
  text(actorId, 'actorId');
  const cls = text(p.cls, 'profile class'), level = integer(p.level, 'profile level', 1);
  const known = stringList(p.known ?? [], 'profile known');
  const releasable = new Set(stringList(p.releasable ?? [], 'profile releasable'));
  const longBook = stringList(p.longBook ?? [], 'profile longBook');
  const shortBook = stringList(p.shortBook ?? [], 'profile shortBook');
  const prepCapacity = integer(p.prepCapacity ?? 0, 'prepCapacity');
  const fullLongPreparation = p.fullLongPreparation ?? false;
  requireThat([true, false, 0, 1].includes(fullLongPreparation), 'invalid fullLongPreparation');
  const legacyArcanum = stringList(p.arcanum ?? [], 'profile arcanum');
  let formulaBook = null, formulaPrepared = empty;
  if (p.formulaBook != null) {
    const book = record(p.formulaBook, 'formulaBook');
    const chosen = rankMap(book.chosen, 'formulaBook.chosen', 1);
    const shelf = rankMap(book.shelf, 'formulaBook.shelf', 1);
    for (const [name, rank] of Object.entries(chosen)) {
      requireThat(!Object.hasOwn(shelf, name) || shelf[name] === rank, 'formula ranks disagree');
    }
    formulaBook = Object.freeze({chosen, shelf, ranks: Object.freeze({...shelf, ...chosen})});
    formulaPrepared = frozen(Object.keys(chosen));
  }
  const arcanum = formulaBook ? formulaPrepared : legacyArcanum;
  const always = stringList(alwaysPrepared, 'alwaysPrepared');
  const alwaysSet = new Set(always), arcanumSet = new Set(arcanum);
  requireThat(!always.some(name => arcanumSet.has(name) || Object.hasOwn(formulaBook?.ranks ?? {}, name)),
    'always-prepared spell overlaps formula or arcanum lane');
  const ordinaryPrepared = frozen(known.filter(name => releasable.has(name) && !alwaysSet.has(name) && !arcanumSet.has(name)));
  requireThat(ordinaryPrepared.length <= prepCapacity, 'ordinary preparation exceeds capacity');
  const fixedPrepared = frozen(known.filter(name => !releasable.has(name) && !alwaysSet.has(name) && !arcanumSet.has(name)));
  requireThat(![...ordinaryPrepared, ...fixedPrepared].some(name => Object.hasOwn(formulaBook?.ranks ?? {}, name)),
    'legacy profile mixes ordinary and formula preparations');
  const ids = new Set();
  const actorGrants = frozen(array(grants, 'actor grants').map(input => {
    const {id, resource, sourceRef, route, acquisition, book} = record(input, 'actor grant');
    text(id, 'actor grant id');
    text(resource, 'grant resource');
    requireThat(!ids.has(id), 'duplicate actor grant id');
    ids.add(id);
    capabilityRoute(route);
    requireThat(['acquired', 'eligible', 'class-list'].includes(acquisition), 'invalid acquisition');
    requireThat(acquisition !== 'class-list' || route === 'prepared', 'class-list grant requires prepared route');
    if (route === 'book-ritual') {
      requireThat(book === 'longBook' || book === 'shortBook', 'book ritual grant requires a book');
      requireThat(acquisition !== 'acquired' || (book === 'longBook' ? longBook : shortBook).includes(resource),
        'acquired book ritual must belong to the verified book');
    } else requireThat(book === undefined, 'book field is only for a book-ritual grant');
    return Object.freeze({id, resource, route, acquisition, book: book ?? null, sourceRef: catalog.verifySource(sourceRef)});
  }));
  const classList = new Set(actorGrants.filter(g => g.acquisition === 'class-list').map(g => g.resource));
  return Object.freeze({edition: catalog.edition, actorId, cls, level, revision: 0, prepCapacity,
    fullLongPreparation: Boolean(fullLongPreparation), longBook, shortBook, formulaBook, arcanum,
    prepared: distinct([...known, ...always, ...formulaPrepared]), ordinaryPrepared, fixedPrepared,
    alwaysPrepared: always, formulaPrepared, grants: actorGrants, preparationVacancies: 0, preparationVacancySource: null,
    classListPrepared: frozen([...ordinaryPrepared, ...fixedPrepared, ...always].filter(name => classList.has(name)))});
}

function* combinations(items, size) {
  const indices = Array.from({length: size}, (_, i) => i);
  for (;;) {
    yield indices.map(i => items[i]);
    let i = size - 1;
    while (i >= 0 && indices[i] === items.length - size + i) i--;
    if (i < 0) return;
    indices[i]++;
    for (let j = i + 1; j < size; j++) indices[j] = indices[j - 1] + 1;
  }
}

function sameRanks(ranks, dropped, chosen) {
  if (dropped.length !== chosen.length) return false;
  const counts = new Map();
  for (const name of dropped) counts.set(ranks[name], (counts.get(ranks[name]) ?? 0) + 1);
  for (const name of chosen) {
    const left = counts.get(ranks[name]);
    if (!left) return false;
    counts.set(ranks[name], left - 1);
  }
  return true;
}

const lane = (state, token) => token?.accessRoute === 'formulaBook' ? state.formulaPrepared : state.ordinaryPrepared;
const replace = (list, dropped, chosen) => frozen([...list.filter(name => !dropped.has(name)), ...chosen]);

function loadout(state, token, dropped, chosen) {
  const removed = new Set(dropped), formula = token?.accessRoute === 'formulaBook';
  const formulaPrepared = formula ? replace(state.formulaPrepared, removed, chosen) : state.formulaPrepared;
  return Object.freeze({prepared: replace(state.prepared, removed, chosen),
    ordinaryPrepared: formula ? state.ordinaryPrepared : replace(state.ordinaryPrepared, removed, chosen),
    formulaPrepared, arcanum: state.formulaBook ? formulaPrepared : state.arcanum,
    classListPrepared: replace(state.classListPrepared, removed, token?.accessRoute === 'class-list' ? chosen : []),
    dropped: frozen(dropped), chosen: frozen(chosen), changes: Math.max(dropped.length, chosen.length)});
}

function* pairs(current, additions, token) {
  const addMax = Math.min(additions.length, token.capacity, token.remainingChanges);
  const dropMax = Math.min(current.length, token.remainingChanges);
  const balanced = token.mode === 'replace' || token.sameRank !== null;
  function* at(add, drop) {
    for (const chosen of combinations(additions, add)) {
      for (const dropped of combinations(current, drop)) yield {dropped, chosen};
    }
  }
  // Small changes first. Visit each cardinality pair once; skip impossible sizes
  // arithmetically instead of consuming the combination budget on them.
  for (let k = 1; k <= (balanced ? Math.min(addMax, dropMax) : Math.max(addMax, dropMax)); k++) {
    if (k <= addMax && k <= dropMax) yield* at(k, k);
    if (balanced) continue;
    if (k <= addMax) {
      for (let drop = Math.max(0, current.length + k - token.capacity); drop <= Math.min(k - 1, dropMax); drop++) {
        yield* at(k, drop);
      }
    }
    if (k <= dropMax) {
      for (let add = 0; add <= Math.min(k - 1, addMax, token.capacity - (current.length - k)); add++) yield* at(add, k);
    }
  }
}

function observationWeights(observation, priorWeights) {
  const obs = record(observation, 'observation');
  const weights = new Map();
  for (const [tag, weight] of Object.entries(record(priorWeights, 'priorWeights'))) {
    text(tag, 'prior effect tag');
    requireThat(typeof weight === 'number' && Number.isFinite(weight) && weight >= 0, 'prior weight must be finite and nonnegative');
    weights.set(tag, weight);
  }
  const tagGroup = (entries, label) => new Set(array(entries, label).flatMap(entry =>
    stringList(record(entry, label).tags, `${label} tags`)));
  for (const group of [stringList(obs.goalTags ?? [], 'goalTags'), tagGroup(obs.revealedFacts ?? [], 'revealedFacts'),
    tagGroup(obs.visibleThreats ?? [], 'visibleThreats')]) {
    for (const tag of group) weights.set(tag, (weights.get(tag) ?? 0) + 1);
  }
  return {weights, timeHorizon: obs.timeHorizon === undefined ? null : integer(obs.timeHorizon, 'timeHorizon')};
}

/**
 * Actor-scoped preparation authority. The integration alone calls
 * registerWindowGrant/openWindow from verified current rules and the actual
 * completed-rest stream. Never populate them from a decision request. Grants
 * are event-bound: {id,sourceRef,actorId,eventId,windowKind,accessRoute,cls,
 * minLevel,maxLevel?,remainingChanges,eligiblePool,capacity,mode,sameRank?}.
 * Modes: replace = one-for-one, refill = additions/removals within capacity;
 * max(additions, removals) is the change count. An ordinary sameRank record
 * maps names to ranks and requires balanced ranks. Formula windows require
 * replace and sameRank:true, using the actor's formula ranks. Short rest uses
 * shortBook only; no default Wizard level, frequency or changes are inferred.
 * The integration verifies feature frequency, source applicability, event
 * completion and expiry, and closes unused tokens at the end of the window.
 * One live token at a time, one issue per event/slot lane; for a rest that
 * permits two lanes, open them sequentially. Retain the authority for the
 * actor's session. Tokens are opaque by identity, not transferable JSON.
 */
export function createPreparationPlanner({catalog, actorId, profile, grants = [], alwaysPrepared = [], bookAcquisition = null, wizardHighAuthority = null}) {
  let state = normalizeAccess({catalog, actorId, profile, grants, alwaysPrepared});
  const windowGrants = new Map(), issued = new Map();
  let active = null;
  // Prospective grants remain ineligible until an authority-owned book receipt.
  const grantIndex = new Map();
  for (const grant of state.grants) {
    const key = JSON.stringify([grant.route, grant.resource]);
    if (!grantIndex.has(key)) grantIndex.set(key, new Set());
    grantIndex.get(key).add(grant.acquisition);
  }
  const accessFor = (route, name) => grantIndex.get(JSON.stringify([route, name]));

  function acquireBook(proof) {
    const entry=bookAcquisition?.inspect(proof);
    requireThat(state.cls==='Wizard' && active===null && entry?.actorId===actorId &&
      typeof entry.resource==='string' && !state.longBook.includes(entry.resource), 'no fresh authenticated book acquisition');
    const ids=new Set(entry.grantIds),found=state.grants.filter(g=>ids.has(g.id));
    requireThat(ids.size===entry.grantIds.length && found.length===ids.size &&
      found.filter(g=>g.route==='prepared').length===1 && found.every(g=>g.resource===entry.resource &&
      g.acquisition==='eligible' && (g.route==='prepared'||g.route==='book-ritual'&&g.book==='longBook')),
      'book acquisition does not match prospective source grants');
    const updated=frozen(state.grants.map(g=>ids.has(g.id)?Object.freeze({...g,acquisition:'acquired'}):g));
    const next=Object.freeze({...state,grants:updated,revision:state.revision+1,
      longBook:distinct([...state.longBook,entry.resource]),
      shortBook:state.level>=5?distinct([...state.shortBook,entry.resource]):state.shortBook});
    bookAcquisition.consume(proof); // one-use identity; validation above made no changes
    state=next;
    for(const g of found)grantIndex.get(JSON.stringify([g.route,g.resource])).add('acquired');
    return state; // no ordinary preparation, slot, HP or rest mutation
  }

  function replaceWizardMastery(proof) {
    const entry=wizardHighAuthority?.inspect(proof);
    requireThat(state.cls==='Wizard' && state.level>=18 && active===null && entry?.actorId===actorId,
      'no authenticated current Wizard Mastery change');
    const oldIds=new Set(entry.oldGrantIds),newIds=new Set(entry.newGrantIds);
    const old=state.grants.filter(g=>oldIds.has(g.id)),next=state.grants.filter(g=>newIds.has(g.id));
    const sameSource=ref=>ref.path===entry.sourceRef.path&&ref.pointer===entry.sourceRef.pointer&&ref.sha256===entry.sourceRef.sha256;
    const pair=(rows,name,acquisition)=>rows.length===2&&new Set(rows.map(g=>g.route)).size===2&&
      rows.every(g=>g.resource===name&&['prepared','direct'].includes(g.route)&&g.acquisition===acquisition&&sameSource(g.sourceRef));
    requireThat(oldIds.size===2&&newIds.size===2&&entry.oldResource!==entry.newResource&&
      pair(old,entry.oldResource,'acquired')&&pair(next,entry.newResource,'eligible')&&
      state.alwaysPrepared.includes(entry.oldResource)&&state.longBook.includes(entry.newResource),
      'Mastery source positions or acquired book do not match');
    const countRef=catalog.verifySource(entry.countRuleRef);
    const always=distinct([...state.alwaysPrepared.filter(n=>n!==entry.oldResource||entry.keepOldAlways),entry.newResource]);
    const ordinary=frozen(state.ordinaryPrepared.filter(n=>n!==entry.newResource));
    const released=state.ordinaryPrepared.length-ordinary.length;
    const updated=frozen(state.grants.map(g=>oldIds.has(g.id)?Object.freeze({...g,acquisition:'eligible'}):
      newIds.has(g.id)?Object.freeze({...g,acquisition:'acquired'}):g));
    const result=Object.freeze({...state,revision:state.revision+1,grants:updated,alwaysPrepared:always,ordinaryPrepared:ordinary,
      prepared:distinct([...ordinary,...state.fixedPrepared,...always,...state.formulaPrepared]),
      preparationVacancies:state.preparationVacancies+released,
      preparationVacancySource:released?countRef:state.preparationVacancySource});
    wizardHighAuthority.consume(proof);
    state=result;
    // Replace the complete live index: an old acquired high-feature grant must
    // not remain a phantom permission after its source position was replaced.
    grantIndex.clear();
    for(const g of state.grants){const key=JSON.stringify([g.route,g.resource]);if(!grantIndex.has(key))grantIndex.set(key,new Set());grantIndex.get(key).add(g.acquisition);}
    return state;
  }

  function registerWindowGrant(input) {
    const {id, sourceRef, actorId: owner, eventId, windowKind, accessRoute, cls, minLevel, maxLevel,
      remainingChanges, eligiblePool, capacity, mode, sameRank} = record(input, 'window grant');
    text(id, 'window grant id');
    text(eventId, 'window event id');
    requireThat(!windowGrants.has(id), 'duplicate window grant');
    requireThat(owner === actorId, 'window grant has wrong actor');
    const minimum = integer(minLevel, 'minLevel', 1);
    const maximum = maxLevel === undefined ? Number.MAX_SAFE_INTEGER : integer(maxLevel, 'maxLevel', minimum);
    requireThat(cls === state.cls && state.level >= minimum && state.level <= maximum, 'window grant does not apply to class or level');
    requireThat((windowKind === 'short-rest' && accessRoute === 'shortBook') ||
      (windowKind === 'long-rest' && ['longBook', 'formulaBook', 'class-list'].includes(accessRoute)),
    'invalid preparation window kind or access route');
    requireThat(mode === 'replace' || mode === 'refill', 'invalid preparation change mode');
    const formula = accessRoute === 'formulaBook';
    requireThat(!formula || (state.formulaBook && mode === 'replace' && sameRank === true), 'formula window needs a book and same-rank replacement');
    const ranks = formula ? state.formulaBook.ranks : sameRank == null ? null : rankMap(sameRank, 'sameRank', 0);
    const rule = Object.freeze({id, sourceRef: catalog.verifySource(sourceRef), actorId: owner, eventId, windowKind, accessRoute,
      remainingChanges: integer(remainingChanges, 'remainingChanges'), eligiblePool: stringList(eligiblePool, 'eligiblePool'),
      capacity: integer(capacity, 'window capacity'), mode, sameRank: ranks});
    windowGrants.set(id, rule);
    return id;
  }

  function openWindow(event, grantId) {
    const {id, actorId: owner, kind, completed} = record(event, 'completed rest event');
    text(id, 'event id');
    requireThat(owner === actorId, 'rest event has wrong actor');
    const rule = windowGrants.get(text(grantId, 'window grant id'));
    requireThat(rule, 'unknown window source grant');
    requireThat(completed === true && rule.eventId === id && rule.windowKind === kind, 'no matching completed rest window');
    requireThat(active === null, 'close or commit the live preparation token first');
    const formula = rule.accessRoute === 'formulaBook', slotLane = formula ? 'formula' : 'ordinary';
    const prior = issued.get(id);
    requireThat(!prior || (prior.kind === kind && !prior.lanes.has(slotLane)), 'rest event lane already issued or kind changed');
    const current = lane(state, rule);
    requireThat(rule.capacity >= current.length && rule.capacity <= (formula ? current.length : state.prepCapacity),
      'window capacity is inconsistent with current preparation');
    const locked = new Set([...state.alwaysPrepared, ...state.fixedPrepared, ...state.arcanum]);
    const book = formula ? null : rule.accessRoute === 'class-list' ? null : new Set(state[rule.accessRoute]);
    for (const name of rule.eligiblePool) {
      if (formula) {
        requireThat(Object.hasOwn(state.formulaBook.shelf, name) || current.includes(name), 'formula is not on the shelf');
        requireThat(accessFor('formula', name)?.has('acquired'), 'formula lacks an acquired grant');
      } else {
        // A verified pool does not turn another build, fixed choice, or formula into an ordinary option.
        requireThat(!locked.has(name) && !Object.hasOwn(state.formulaBook?.ranks ?? {}, name), 'pool contains a locked or formula preparation');
        requireThat(book === null || book.has(name), 'spell is not in the authorized book');
        requireThat(accessFor('prepared', name)?.has(rule.accessRoute === 'class-list' ? 'class-list' : 'acquired'),
          'spell lacks the required preparation grant');
      }
    }
    if (rule.sameRank) {
      requireThat([...current, ...rule.eligiblePool].every(name => Object.hasOwn(rule.sameRank, name)), 'same-rank window is missing spell ranks');
    }
    if (!prior) issued.set(id, {kind, lanes: new Set()});
    issued.get(id).lanes.add(slotLane);
    active = Object.freeze({...rule, accessRevision: state.revision});
    return active;
  }

  function live(token) {
    requireThat(token != null && token === active, 'invalid, foreign, closed or reused preparation token');
    return token;
  }

  function closeWindow(token) {
    live(token);
    active = null;
  }

  /** Budget counts the baseline and tested edit pairs, even rank-rejected ones.
   * frontierSize is the number of legal loadouts retained, not a strategy count.
   * exhausted means the budget left edit pairs unvisited. complete is only for
   * this token's preparation edit space, never for action strategies. */
  function listLegalPreparationAlternatives(token = null, {budget = 256} = {}) {
    integer(budget, 'preparation search budget', 1);
    const candidates = [loadout(state, null, [], [])];
    let visited = 1, exhausted = false;
    if (token !== null) {
      live(token);
      const current = lane(state, token);
      const present = new Set(current);
      const additions = token.eligiblePool.filter(name => !present.has(name));
      for (const {dropped, chosen} of pairs(current, additions, token)) {
        if (visited === budget) { exhausted = true; break; }
        visited++;
        if (!token.sameRank || sameRanks(token.sameRank, dropped, chosen)) candidates.push(loadout(state, token, dropped, chosen));
      }
    }
    return Object.freeze({candidates: frozen(candidates), frontierSize: candidates.length, budget, visited, exhausted, complete: !exhausted});
  }

  /** observation: {goalTags, revealedFacts:[{tags}], visibleThreats:[{tags}],
   * timeHorizon?: whole seconds}. Only these fields are read, not names, IDs,
   * paths, or other fact or scene fields. priorWeights maps effect tags to finite
   * nonnegative utility. Each channel adds one per distinct tag. Score weighted
   * coverage once per tag, then preserve more of baseline, then prefer fewer
   * edits and deterministic enumeration order. Min-time estimates affect value,
   * not legality. No quotes are cached or used as execution or eligibility. */
  function choosePreparedLoadout({token = null, observation = {}, priorWeights = {}, budget = 256} = {}) {
    const {weights, timeHorizon} = observationWeights(observation, priorWeights);
    const {candidates, ...search} = listLegalPreparationAlternatives(token, {budget});
    const inspected = new Map(), unsupported = [];
    function inspect(route, resource) {
      const key = JSON.stringify([route, resource]);
      if (inspected.has(key)) return inspected.get(key);
      const adapter = catalog.find(resource, route), permissions = accessFor(route, resource);
      const matchingTags = frozen((adapter?.effectTags ?? []).filter(tag => (weights.get(tag) ?? 0) > 0).sort());
      const reason = !permissions || (!permissions.has('acquired') && !permissions.has('class-list')) ? 'missing-access-grant'
        : !adapter ? 'missing-adapter' : adapter.status === 'supported' ? null : adapter.status;
      if (reason) unsupported.push(Object.freeze({resource, route, reason, adapter, matchingTags}));
      const entry = {permissions, tags: reason || (timeHorizon !== null && (adapter.limits.minTime ?? 0) > timeHorizon) ? empty : matchingTags};
      inspected.set(key, entry);
      return entry;
    }
    // Include gaps even outside the visited frontier. Unknown tags are a gap,
    // not evidence that a resource is irrelevant. Discovery audits other routes.
    for (const name of [...state.ordinaryPrepared, ...state.fixedPrepared, ...state.alwaysPrepared]) inspect('prepared', name);
    for (const name of state.arcanum) inspect('formula', name);
    if (token) for (const name of token.eligiblePool) inspect(token.accessRoute === 'formulaBook' ? 'formula' : 'prepared', name);
    let best, rationale;
    for (const candidate of candidates) {
      const covered = new Set(), classList = new Set(candidate.classListPrepared);
      for (const name of [...candidate.ordinaryPrepared, ...state.fixedPrepared, ...state.alwaysPrepared]) {
        const entry = inspect('prepared', name);
        if (entry.permissions?.has('acquired') || classList.has(name)) for (const tag of entry.tags) covered.add(tag);
      }
      for (const name of candidate.arcanum) for (const tag of inspect('formula', name).tags) covered.add(tag);
      const coveredTags = [...covered].sort();
      const utility = coveredTags.reduce((sum, tag) => sum + weights.get(tag), 0);
      requireThat(Number.isFinite(utility), 'preparation utility overflow');
      const retainedBaseline = state.prepared.length - candidate.dropped.length;
      if (!best || utility > rationale.utility || (utility === rationale.utility &&
        (retainedBaseline > rationale.retainedBaseline || (retainedBaseline === rationale.retainedBaseline && candidate.changes < best.changes)))) {
        best = candidate;
        rationale = Object.freeze({utility, coveredTags: frozen(coveredTags), retainedBaseline,
          explanation: token === null ? 'no legal preparation window; retained baseline' :
            'weighted distinct effect coverage, then baseline retention, then fewer changes'});
      }
    }
    return Object.freeze({...search, loadout: best, rationale, unsupportedPotentiallyRelevant: frozen(unsupported)});
  }

  /** Commit complete ordinaryPrepared/formulaPrepared arrays, not a search index
   * or a trusted score. Revalidate against the live token, preserve old relative
   * order, append new names in pool order, and consume even an unchanged token.
   * A failed validation leaves both state and token unchanged. */
  function commitPrep(token, input) {
    live(token);
    const chosenLoadout = record(input, 'complete loadout');
    const ordinary = stringList(chosenLoadout.ordinaryPrepared, 'loadout ordinaryPrepared');
    const formulas = stringList(chosenLoadout.formulaPrepared, 'loadout formulaPrepared');
    const formula = token.accessRoute === 'formulaBook';
    const untouched = formula ? ordinary : formulas, expected = formula ? state.ordinaryPrepared : state.formulaPrepared;
    requireThat(untouched.length === expected.length && untouched.every((name, index) => name === expected[index]), 'loadout changes a lane outside this window');
    const next = formula ? formulas : ordinary;
    requireThat(next.length <= token.capacity, 'loadout exceeds preparation capacity');
    const current = lane(state, token), present = new Set(current), desired = new Set(next);
    const dropped = current.filter(name => !desired.has(name));
    const chosen = token.eligiblePool.filter(name => desired.has(name) && !present.has(name));
    requireThat(current.length - dropped.length + chosen.length === next.length, 'loadout contains an ineligible preparation');
    requireThat(Math.max(chosen.length, dropped.length) <= token.remainingChanges, 'loadout exceeds remaining preparation changes');
    requireThat(token.mode !== 'replace' || chosen.length === dropped.length, 'window requires one-for-one changes');
    requireThat(!token.sameRank || sameRanks(token.sameRank, dropped, chosen), 'loadout violates same-rank rules');
    if (chosen.length || dropped.length) {
      const result = loadout(state, token, dropped, chosen);
      const formulaBook = formula ? Object.freeze({...state.formulaBook, chosen: Object.freeze(Object.fromEntries(
        result.formulaPrepared.map(name => [name, token.sameRank[name]])))}) : state.formulaBook;
      state = Object.freeze({...state, revision: integer(state.revision + 1, 'preparation revision'), formulaBook,
        prepared: result.prepared, ordinaryPrepared: result.ordinaryPrepared, formulaPrepared: result.formulaPrepared,
        classListPrepared: result.classListPrepared, arcanum: result.arcanum,
        preparationVacancies:formula?state.preparationVacancies:Math.max(0,state.preparationVacancies-(next.length-current.length))});
    }
    active = null;
    return state;
  }

  return Object.freeze({get access() { return state; }, registerWindowGrant, openWindow, closeWindow,
    listLegalPreparationAlternatives, choosePreparedLoadout, commitPrep, acquireBook, replaceWizardMastery});
}
