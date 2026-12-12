import test from 'node:test';
import assert from 'node:assert/strict';
import {createCapabilityCatalog, discoverCapabilities} from '../strength/adventure/capabilities.mjs';
import {createPreparationPlanner, normalizeAccess} from '../strength/adventure/preparation.mjs';

const source = (pointer, path = 'rules/edition-a.json', visibility = 'public') => ({
  path, pointer, sha256: 'a'.repeat(64), sourceId: 'edition-a-rules', visibility
});
const rules = source('/preparation');
const spellRules = source('/resources');
const makeAdapter = (resource, route, effectTags, more = {}) => ({
  id: `${route}:${resource}`, resource, routes: [route], effectTags, sourceRef: spellRules,
  status: 'supported', limits: {}, testRefs: ['tests/adventure-preparation.test.mjs'], ...more
});
const standard = [makeAdapter('Light', 'prepared', ['observe']), makeAdapter('Fly', 'prepared', ['cross-gap']),
  makeAdapter('Ward', 'prepared', ['protect']), makeAdapter('Alarm', 'book-ritual', ['guard']),
  makeAdapter('Unmodeled', 'prepared', ['cross-gap'], {status: 'partial'})];
const makeCatalog = (adapters = standard, extra = {}) => createCapabilityCatalog({
  edition: 'edition-a', sources: [rules, spellRules], adapters, ...extra
});
const grant = (resource, route = 'prepared', extra = {}) => ({
  id: `${route}:${resource}`, resource, route, acquisition: 'acquired', sourceRef: spellRules, ...extra
});
const wizard = (extra = {}) => ({
  cls: 'Wizard', level: 5, known: new Set(['Light', 'Ward']), releasable: new Set(['Light', 'Ward']),
  longBook: ['Fly', 'Alarm', 'Unmodeled'], shortBook: ['Fly'], prepCapacity: 1, fullLongPreparation: true,
  arcanum: new Set(), ...extra
});
const standardGrants = [grant('Light'), grant('Ward'), grant('Fly'), grant('Unmodeled'),
  grant('Alarm', 'book-ritual', {book: 'longBook'})];
const planner = (extra = {}) => createPreparationPlanner({
  catalog: makeCatalog(), actorId: 'mage', profile: wizard(), grants: standardGrants, alwaysPrepared: ['Ward'], ...extra
});
const rest = (extra = {}) => ({id: 'rest-1', actorId: 'mage', kind: 'long-rest', completed: true, ...extra});
const permission = (extra = {}) => ({
  id: 'rule-1', sourceRef: rules, actorId: 'mage', eventId: 'rest-1', windowKind: 'long-rest', cls: 'Wizard', minLevel: 1,
  accessRoute: 'longBook', eligiblePool: ['Fly', 'Unmodeled'], remainingChanges: 1, capacity: 1, mode: 'refill', ...extra
});
const open = (p, rule = permission(), event = rest()) => p.openWindow(event, p.registerWindowGrant(rule));
const goals = {goalTags: ['observe', 'cross-gap']};
const clue = {...goals, revealedFacts: [{tags: ['cross-gap'], sourceEvent: 'scout-report'}]};
const pay = () => [{key: 'one-current-path', version: 1}];

test('identical observations ignore hidden labels, including extra fields on facts', () => {
  function decide(labels) {
    const p = planner();
    return p.choosePreparedLoadout({token: open(p), observation: {...clue, ...labels,
      revealedFacts: clue.revealedFacts.map(fact => ({...fact, ...labels}))}, ...labels});
  }
  assert.deepEqual(decide({scenarioId: 'fork-left', branchId: 4, seed: 1, desiredRank: 1}),
    decide({scenarioId: 'fork-right', branchId: 12, seed: 99, desiredRank: 9}));
});

test('lawful clue affects utility only; a completed window permits but does not require blind prep', () => {
  const p = planner();
  assert.deepEqual(p.choosePreparedLoadout({observation: clue}).loadout.prepared, ['Light', 'Ward']);
  const id = p.registerWindowGrant(permission());
  assert.throws(() => p.openWindow(rest({kind: 'briefing'}), id), /completed rest/);
  assert.throws(() => p.openWindow(rest({completed: false}), id), /completed rest/);
  const token = p.openWindow(rest(), id);
  assert.deepEqual(p.listLegalPreparationAlternatives(token).candidates[0].prepared, ['Light', 'Ward']);
  assert.ok(p.listLegalPreparationAlternatives(token).candidates.some(x => x.chosen.includes('Fly')));
  assert.deepEqual(p.choosePreparedLoadout({token, observation: goals}).loadout.prepared, ['Light', 'Ward']);
  assert.deepEqual(p.choosePreparedLoadout({token, observation: goals, priorWeights: {'cross-gap': 1}}).loadout.chosen, ['Fly']);
  const choice = p.choosePreparedLoadout({token, observation: clue});
  assert.deepEqual(choice.loadout.chosen, ['Fly']);
  assert.deepEqual(choice.loadout.dropped, ['Light']);
  assert.deepEqual(choice.rationale.coveredTags, ['cross-gap']);
  assert.ok(choice.unsupportedPotentiallyRelevant.some(gap => gap.resource === 'Unmodeled' && gap.reason === 'partial'));
  assert.deepEqual(p.access.prepared, ['Light', 'Ward']);
  const applied = p.commitPrep(token, choice.loadout);
  assert.deepEqual(applied.prepared, ['Ward', 'Fly']);
  assert.deepEqual(applied.alwaysPrepared, ['Ward']);
  assert.deepEqual(applied.ordinaryPrepared, ['Fly']);
  assert.equal(applied.prepCapacity, 1);
  assert.throws(() => applied.prepared.push('Another'), TypeError);
});

test('capacity, actor, source, token identity and event reuse are enforced without partial writes', () => {
  const p = planner();
  assert.throws(() => p.openWindow(rest(), 'not-registered'), /unknown window source grant/);
  assert.throws(() => p.registerWindowGrant(permission({sourceRef: {...rules, pointer: '/unknown'}})), /unknown or mismatched source/);
  assert.throws(() => p.registerWindowGrant(permission({actorId: 'other'})), /wrong actor/);
  const id = p.registerWindowGrant(permission({id: 'too-small', capacity: 0}));
  assert.throws(() => p.openWindow(rest(), id), /capacity/);
  const valid = p.registerWindowGrant(permission());
  assert.throws(() => p.openWindow(rest({actorId: 'other'}), valid), /wrong actor/);
  const token = p.openWindow(rest(), valid);
  const request = {ordinaryPrepared: ['Fly'], formulaPrepared: []};
  assert.throws(() => p.commitPrep({...token}, request), /invalid, foreign/);
  assert.throws(() => planner().commitPrep(token, request), /invalid, foreign/);
  assert.throws(() => p.commitPrep(token, {...request, ordinaryPrepared: ['Light', 'Fly']}), /capacity/);
  assert.throws(() => p.commitPrep(token, {...request, ordinaryPrepared: ['Ward']}), /ineligible/);
  assert.deepEqual(p.access.prepared, ['Light', 'Ward']);
  p.commitPrep(token, request);
  assert.throws(() => p.commitPrep(token, request), /reused preparation token/);
  assert.throws(() => p.openWindow(rest(), valid), /already issued/);
});

test('Wizard short rest needs its own grant, completed event, and exact short-book membership', () => {
  const p = planner();
  const event = rest({kind: 'short-rest'});
  const short = permission({windowKind: 'short-rest', accessRoute: 'shortBook', mode: 'replace', minLevel: 5});
  assert.throws(() => open(p, {...short, id: 'not-in-book'}, event), /authorized book/);
  assert.throws(() => p.registerWindowGrant({...short, id: 'wrong-level', minLevel: 6}), /class or level/);
  const token = open(p, {...short, eligiblePool: ['Fly']}, event);
  assert.deepEqual(p.choosePreparedLoadout({token, observation: clue}).loadout.ordinaryPrepared, ['Fly']);
  assert.throws(() => p.commitPrep(token, {ordinaryPrepared: [], formulaPrepared: []}), /one-for-one/);
  p.closeWindow(token);
  assert.throws(() => p.listLegalPreparationAlternatives(token), /closed/);
});

test('acquired book ritual is quotable without preparation; quotes follow live actor ledger', () => {
  const catalog = makeCatalog(), p = planner({catalog});
  assert.throws(() => planner({catalog, grants: [grant('Not In Book', 'book-ritual', {book: 'longBook'})]}), /verified book/);
  let slots = 0, version = 3;
  const quotePayments = request => {
    assert.deepEqual(Object.keys(request), ['actorId', 'cls', 'level', 'prepared', 'arcanum', 'grant']);
    assert.equal(request.actorId, 'mage');
    const g = request.grant;
    assert.ok(!['Fly', 'Unmodeled'].includes(g.resource));
    return g.route === 'book-ritual' ? [{key: 'book-ritual', version}]
      : slots > 0 ? [{key: 'slot', version, rank: 1}] : [];
  };
  const scan = () => discoverCapabilities({catalog, access: p.access, quotePayments, hiddenScene: {secret: true}});
  const before = scan();
  assert.deepEqual(before.legalCandidates.map(row => row.grant.resource), ['Alarm']);
  assert.ok(!p.access.prepared.includes('Alarm'));
  assert.deepEqual(before.noPaymentNow.map(row => row.grant.resource), ['Light', 'Ward']);
  assert.deepEqual(before.acquiredUnprepared.map(row => row.grant.resource), ['Fly', 'Unmodeled']);
  assert.ok(before.unsupportedPartial.some(row => row.reason === 'partial'));
  slots = 1; version++;
  assert.equal(scan().legalCandidates.find(row => row.grant.resource === 'Light').quotes[0].version, 4);
  assert.equal(before.legalCandidates[0].quotes[0].version, 3);
});

test('list eligibility is not acquisition; explicit class-list preparation is an independent route', () => {
  const catalog = makeCatalog();
  const p = planner({catalog, profile: wizard({cls: 'Cleric', longBook: ['Fly', 'Unmodeled']}), grants: [
    grant('Light'), grant('Ward'), grant('Fly', 'prepared', {acquisition: 'class-list'}),
    grant('Unmodeled', 'prepared', {acquisition: 'eligible'})
  ]});
  const scan = () => discoverCapabilities({catalog, access: p.access, quotePayments: pay});
  assert.deepEqual(scan().availableUnacquired.map(row => row.grant.resource), ['Fly', 'Unmodeled']);
  assert.ok(!scan().legalCandidates.some(row => row.grant.resource === 'Fly'));
  const rule = permission({cls: 'Cleric', accessRoute: 'class-list'});
  assert.throws(() => open(p, {...rule, id: 'mere-list'}), /required preparation grant/);
  const token = open(p, {...rule, eligiblePool: ['Fly']});
  p.commitPrep(token, p.choosePreparedLoadout({token, observation: clue}).loadout);
  assert.deepEqual(p.access.classListPrepared, ['Fly']);
  assert.ok(scan().legalCandidates.some(row => row.grant.resource === 'Fly'));
  assert.deepEqual(scan().availableUnacquired.map(row => row.grant.resource), ['Unmodeled']);
});

test('registering a reviewed adapter exposes an existing grant without a scene name list', () => {
  const input = {actorId: 'mage', profile: wizard(), alwaysPrepared: ['Ward'], grants: [grant('Hinged Passage', 'direct')]};
  const missing = makeCatalog([]);
  const before = discoverCapabilities({catalog: missing, access: normalizeAccess({...input, catalog: missing}), quotePayments: pay});
  assert.ok(before.unsupportedPartial.some(row => row.grant?.resource === 'Hinged Passage' && row.reason === 'missing-adapter'));
  assert.ok(before.unsupportedPartial.some(row => row.resource === 'Light' && row.reason === 'unverified-legacy-access'));
  const added = makeCatalog([makeAdapter('Hinged Passage', 'direct', ['open-barrier'])]);
  const after = discoverCapabilities({catalog: added, access: normalizeAccess({...input, catalog: added}), quotePayments: pay});
  assert.deepEqual(after.legalCandidates.map(row => row.grant.resource), ['Hinged Passage']);
  const withoutGrant = discoverCapabilities({catalog: added, access: normalizeAccess({...input, grants: [], catalog: added}), quotePayments: pay});
  assert.deepEqual(withoutGrant.legalCandidates, []);
});

test('catalog manifest pins sources and prevents private paths from entering public editions', () => {
  const secret = source('/secret', 'rules/private/variants.json', 'private');
  const custom = makeAdapter('Variant', 'direct', ['protect'], {sourceRef: secret});
  assert.throws(() => makeCatalog([custom], {sources: [rules, spellRules, secret]}), /private\/homebrew source/);
  assert.throws(() => makeCatalog([custom], {sources: [rules, spellRules, {...secret, visibility: 'public'}]}), /declared private/);
  assert.throws(() => makeCatalog([custom]), /unknown or mismatched source/);
  assert.throws(() => makeCatalog([makeAdapter('Altered', 'direct', [], {sourceRef: {...spellRules, sha256: 'b'.repeat(64)}})]), /mismatched source/);
  assert.throws(() => makeCatalog([], {sources: [source('/x', 'rules/../public.json')]}), /canonical/);
  const combined = makeCatalog([...standard, custom], {visibility: 'private', sources: [rules, spellRules, secret]});
  assert.equal(combined.find('Variant', 'direct').sourceRef.path, secret.path);
  assert.ok(combined.find('Fly', 'prepared'));
});

test('licensed public homebrew mirror and private homebrews workspace remain distinct', () => {
  const published = source('/spell/0', '5etools-homebrew/spell/publisher.json', 'public');
  const catalog = makeCatalog([], {sources: [published]});
  assert.equal(catalog.verifySource(published).path, published.path);
  assert.throws(() => makeCatalog([], {sources: [source('/spell/0', 'homebrews/author/source.json', 'public')]}), /declared private/);
});

test('formula replacements preserve same-rank allocations, ordinary order and fixed choices', () => {
  const profile = wizard({known: new Set(['Light', 'Old Six', 'Ward', 'Old Seven']),
    arcanum: new Set(['Old Six', 'Old Seven']), formulaBook: {chosen: {'Old Six': 6, 'Old Seven': 7}, shelf: {'New Six': 6}}});
  const catalog = makeCatalog([...standard, makeAdapter('New Six', 'formula', ['cross-gap'])]);
  const p = planner({profile, catalog, grants: [...standardGrants, grant('New Six', 'formula')]});
  const token = open(p, permission({accessRoute: 'formulaBook', mode: 'replace', sameRank: true, capacity: 2, eligiblePool: ['New Six']}));
  assert.throws(() => p.commitPrep(token, {ordinaryPrepared: ['Light'], formulaPrepared: ['Old Six', 'New Six']}), /same-rank/);
  const choice = p.choosePreparedLoadout({token, observation: clue});
  assert.deepEqual(choice.loadout.dropped, ['Old Six']);
  assert.deepEqual(p.commitPrep(token, choice.loadout).prepared, ['Light', 'Ward', 'Old Seven', 'New Six']);
  assert.deepEqual(p.access.formulaBook.chosen, {'Old Seven': 7, 'New Six': 6});
  assert.deepEqual(p.access.arcanum, ['Old Seven', 'New Six']);
  assert.deepEqual(p.access.ordinaryPrepared, ['Light']);
});

test('bounded search reports the examined frontier without claiming completeness', () => {
  const p = planner(), token = open(p);
  const narrow = p.choosePreparedLoadout({token, observation: clue, budget: 1});
  assert.equal(narrow.frontierSize, 1);
  assert.equal(narrow.visited, 1);
  assert.equal(narrow.budget, 1);
  assert.equal(narrow.exhausted, true);
  assert.equal(narrow.complete, false);
  assert.deepEqual(narrow.loadout.chosen, []);
  const full = p.listLegalPreparationAlternatives(token, {budget: 4});
  assert.equal(full.frontierSize, 4);
  assert.equal(full.visited, 4);
  assert.equal(full.exhausted, false);
  assert.equal(full.complete, true);
});

test('coverage rewards distinct effects rather than duplicate tags; horizon does not change legality', () => {
  const catalog = makeCatalog([makeAdapter('First', 'prepared', ['observe']), makeAdapter('Second', 'prepared', ['observe']),
    makeAdapter('Fast', 'prepared', ['observe']), makeAdapter('Slow', 'prepared', ['cross-gap'], {limits: {minTime: 60}})]);
  const p = planner({catalog, alwaysPrepared: [], profile: wizard({known: ['First', 'Second'], releasable: ['First', 'Second'],
    prepCapacity: 2, longBook: ['Fast', 'Slow']}), grants: ['First', 'Second', 'Fast', 'Slow'].map(name => grant(name))});
  const token = open(p, permission({capacity: 2, eligiblePool: ['Fast', 'Slow'], mode: 'replace'}));
  assert.ok(p.listLegalPreparationAlternatives(token).candidates.some(x => x.chosen.includes('Slow')));
  assert.deepEqual(p.choosePreparedLoadout({token, observation: {...goals, timeHorizon: 59}}).loadout.chosen, []);
  const choice = p.choosePreparedLoadout({token, observation: {...goals, timeHorizon: 60}});
  assert.deepEqual(choice.loadout.chosen, ['Slow']);
  assert.deepEqual(choice.rationale.coveredTags, ['cross-gap', 'observe']);
});

test('numeric inputs are validated for profiles, rules, search, limits and quotes', () => {
  assert.throws(() => planner({profile: wizard({level: 5.5})}), /profile level/);
  assert.throws(() => planner({profile: wizard({prepCapacity: Infinity})}), /prepCapacity/);
  assert.throws(() => makeCatalog([makeAdapter('Slow', 'prepared', [], {limits: {minTime: -1}})]), /minTime/);
  const catalog = makeCatalog(), p = planner({catalog});
  assert.throws(() => p.registerWindowGrant(permission({remainingChanges: -1})), /remainingChanges/);
  assert.throws(() => p.listLegalPreparationAlternatives(null, {budget: 0}), /search budget/);
  assert.throws(() => p.choosePreparedLoadout({observation: {timeHorizon: -1}}), /timeHorizon/);
  assert.throws(() => p.choosePreparedLoadout({priorWeights: {observe: NaN}}), /prior weight/);
  assert.throws(() => discoverCapabilities({catalog, access: p.access,
    quotePayments: () => [{key: 'path', version: 1, rank: -1}]}), /quote rank/);
});
