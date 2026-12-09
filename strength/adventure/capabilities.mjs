/* Versioned source manifest, reviewed adapters, and actor-only capability discovery. */

export function requireThat(condition, message) {
  if (!condition) throw new TypeError(message);
}

export function record(value, label) {
  requireThat(value !== null && typeof value === 'object' &&
    [Object.prototype, null].includes(Object.getPrototypeOf(value)), `${label} must be a plain record`);
  return value;
}

export function text(value, label) {
  requireThat(typeof value === 'string' && value.trim() === value && value.length > 0 &&
    !/[\u0000-\u001f\u007f]/u.test(value), `${label} must be a nonempty, trimmed string`);
  return value;
}

export function integer(value, label, min = 0) {
  requireThat(Number.isSafeInteger(value) && value >= min, `${label} must be a safe integer >= ${min}`);
  return value;
}

export function stringList(value, label) {
  requireThat(Array.isArray(value) || value instanceof Set, `${label} must be an array or Set`);
  const list = Array.from(value, item => text(item, `${label} entry`));
  requireThat(new Set(list).size === list.length, `${label} contains duplicates`);
  return Object.freeze(list);
}

export function array(value, label) {
  requireThat(Array.isArray(value), `${label} must be an array`);
  return Array.from(value);
}

// Copy inert data, including nested limits and quotes, instead of freezing caller-owned objects.
function data(value, label, ancestors = new Set()) {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') return value;
  if (typeof value === 'number') {
    requireThat(Number.isFinite(value), `${label} contains a nonfinite number`);
    return value;
  }
  requireThat(value && typeof value === 'object' && !ancestors.has(value), `${label} must contain acyclic JSON data`);
  ancestors.add(value);
  const out = Array.isArray(value)
    ? Array.from(value, entry => data(entry, label, ancestors))
    : Object.fromEntries(Object.entries(record(value, label)).map(([key, entry]) => [key, data(entry, label, ancestors)]));
  ancestors.delete(value);
  return Object.freeze(out);
}

// Public 5etools-homebrew mirrors are not the private homebrews/ workspace.
const privatePath = path => path.split('/').some(part => ['private', 'homebrews'].includes(part.toLowerCase()));
const routes = new Set(['prepared', 'formula', 'book-ritual', 'direct']);
const catalogs = new WeakSet();

export function requireCatalog(catalog) {
  requireThat(catalogs.has(catalog), 'expected a capability catalog');
  return catalog;
}

export function capabilityRoute(route) {
  requireThat(routes.has(route), 'unknown capability route');
  return route;
}

function repoPath(path) {
  text(path, 'source path');
  requireThat(path === path.normalize('NFC') && !/[\\:%?#]/u.test(path) &&
    path.split('/').every(part => part && part !== '.' && part !== '..' && part.trim() === part),
  'expected a canonical repository-relative path');
  return path;
}

function sourceRef(input) {
  const {path, pointer, sha256, sourceId} = record(input, 'source reference');
  requireThat(typeof sha256 === 'string' && /^[a-f0-9]{64}$/u.test(sha256), 'expected lowercase source sha256');
  return Object.freeze({path: repoPath(path), pointer: text(pointer, 'source pointer'), sha256, sourceId: text(sourceId, 'sourceId')});
}

const sourceKey = ref => JSON.stringify([ref.sourceId, ref.path, ref.pointer]);

/**
 * sources: trusted edition manifest entries {path,pointer,sha256,sourceId,visibility}.
 * adapters: {id,resource,routes,sourceRef,effectTags,limits,testRefs,status}.
 * resource is an exact actor resource key (a legacy spell name for spells). One
 * adapter per resource/route, with no implicit override. testRefs are repo paths
 * optionally followed by #test-id. limits is JSON metadata; minTime, if present,
 * is nonnegative whole seconds. Other limit enforcement belongs to the ledger
 * and resolver. Status is supported, partial, or unsupported. Supported means
 * reviewed for this discovery API, not that a scene execution handler exists.
 * This pins supplied evidence; edition materialization must verify actual bytes
 * and curate visibility. This module does not read files or load adapters by path.
 */
export function createCapabilityCatalog({edition, visibility = 'public', sources, adapters}) {
  text(edition, 'edition');
  requireThat(visibility === 'public' || visibility === 'private', 'invalid catalog visibility');
  const manifest = new Map(), files = new Map(), byResource = new Map(), ids = new Set();
  for (const entry of array(sources, 'source manifest')) {
    const ref = sourceRef(entry);
    const scope = entry.visibility;
    requireThat(scope === 'public' || scope === 'private', 'source visibility must be explicit');
    requireThat(!privatePath(ref.path) || scope === 'private', 'private/homebrew path must be declared private');
    requireThat(visibility === 'private' || scope === 'public', 'private/homebrew source in public catalog');
    const prior = files.get(ref.path);
    requireThat(!prior || (prior.scope === scope && prior.sha256 === ref.sha256), 'inconsistent source file provenance');
    files.set(ref.path, {scope, sha256: ref.sha256});
    const key = sourceKey(ref);
    requireThat(!manifest.has(key), 'duplicate manifest source');
    manifest.set(key, ref);
  }
  function verifySource(input) {
    const ref = sourceRef(input), canonical = manifest.get(sourceKey(ref));
    requireThat(canonical && canonical.sha256 === ref.sha256, 'unknown or mismatched source reference');
    return canonical;
  }
  const entries = array(adapters, 'adapters').map(input => {
    const {id, resource, routes: inputRoutes, sourceRef: ref, effectTags, limits, testRefs, status} = record(input, 'adapter');
    text(id, 'adapter id');
    text(resource, 'adapter resource');
    requireThat(!ids.has(id), 'duplicate adapter id');
    ids.add(id);
    requireThat(['supported', 'partial', 'unsupported'].includes(status), 'invalid adapter status');
    const routeList = stringList(inputRoutes, 'adapter routes');
    requireThat(routeList.length > 0, 'adapter needs a route');
    const refs = stringList(testRefs, 'testRefs');
    requireThat(refs.length > 0, 'adapter needs test references');
    for (const testRef of refs) {
      const path = repoPath(testRef.split('#', 1)[0]);
      requireThat(visibility === 'private' || !privatePath(path), 'private/homebrew test path in public catalog');
    }
    const limitData = data(record(limits, 'adapter limits'), 'adapter limits');
    if (Object.hasOwn(limitData, 'minTime')) integer(limitData.minTime, 'limits.minTime');
    const adapter = Object.freeze({id, resource, routes: routeList, sourceRef: verifySource(ref),
      effectTags: stringList(effectTags, 'effectTags'), limits: limitData, testRefs: refs, status});
    if (!byResource.has(resource)) byResource.set(resource, new Map());
    const byRoute = byResource.get(resource);
    for (const route of routeList) {
      capabilityRoute(route);
      requireThat(!byRoute.has(route), 'duplicate resource/route adapter');
      byRoute.set(route, adapter);
    }
    return adapter;
  });
  const catalog = Object.freeze({edition, visibility, adapters: Object.freeze(entries), verifySource,
    find: (resource, route) => byResource.get(resource)?.get(route) ?? null});
  catalogs.add(catalog);
  return catalog;
}

/**
 * Discover from normalizeAccess/ planner.access, not a profile, Day or scene.
 * quotePayments, if supplied, is synchronous. Its sole argument is an actor-own
 * projection plus the actor's particular grant. Close over the authoritative
 * ledger in the integration; return every current path as JSON records with
 * unique key, ledger version (string or nonnegative integer), and optional rank.
 * Empty array means no payment now. A missing quoter is not a negative quote.
 * Quotes are preview data, never execution commands: re-quote and validate at
 * declaration/payment. Legal candidates have a route and payment now, not a
 * checked target, timing, outcome, or scene handler. Coverage gaps may overlap
 * the acquisition/preparation buckets. No effect, rank, or scene filter is used.
 */
export function discoverCapabilities({catalog, access, quotePayments}) {
  requireCatalog(catalog);
  requireThat(access?.edition === catalog.edition && Array.isArray(access.grants), 'expected normalized access for this edition');
  requireThat(quotePayments === undefined || typeof quotePayments === 'function', 'invalid payment quoter');
  const availableUnacquired = [], acquiredUnprepared = [], noPaymentNow = [], unsupportedPartial = [], legalCandidates = [];
  const normal = new Set([...access.ordinaryPrepared, ...access.fixedPrepared, ...access.alwaysPrepared]);
  const arcanum = new Set(access.arcanum), classList = new Set(access.classListPrepared);
  const represented = new Set();
  for (const input of access.grants) {
    const {id, resource, route, acquisition, book} = input;
    const grant = Object.freeze({id, resource, route, acquisition, book, sourceRef: catalog.verifySource(input.sourceRef)});
    represented.add(resource);
    const adapter = catalog.find(resource, route);
    const row = Object.freeze({grant, adapter});
    const gap = !adapter ? 'missing-adapter' : adapter.status !== 'supported' ? adapter.status : null;
    if (gap) unsupportedPartial.push(Object.freeze({...row, reason: gap}));
    if (acquisition === 'eligible' || (acquisition === 'class-list' && !classList.has(resource))) {
      availableUnacquired.push(row);
      continue;
    }
    if ((route === 'prepared' && !normal.has(resource)) || (route === 'formula' && !arcanum.has(resource))) {
      acquiredUnprepared.push(row);
      continue;
    }
    if (gap) continue;
    if (!quotePayments) {
      unsupportedPartial.push(Object.freeze({...row, reason: 'payment-not-quoted'}));
      continue;
    }
    const request = Object.freeze({actorId: access.actorId, cls: access.cls, level: access.level,
      prepared: access.prepared, arcanum: access.arcanum, grant});
    const keys = new Set();
    const quotes = array(quotePayments(request), 'payment quotes').map(inputQuote => {
      const quote = data(record(inputQuote, 'payment quote'), 'payment quote');
      text(quote.key, 'quote key');
      requireThat(!keys.has(quote.key), 'duplicate quote key for grant');
      keys.add(quote.key);
      if (typeof quote.version === 'string') text(quote.version, 'quote version');
      else integer(quote.version, 'quote version');
      if (Object.hasOwn(quote, 'rank')) integer(quote.rank, 'quote rank');
      return quote;
    });
    if (quotes.length) legalCandidates.push(Object.freeze({...row, quotes: Object.freeze(quotes)}));
    else noPaymentNow.push(row);
  }
  for (const resource of new Set([...access.prepared, ...access.arcanum, ...access.longBook,
    ...access.shortBook, ...Object.keys(access.formulaBook?.ranks ?? {})])) {
    if (!represented.has(resource)) unsupportedPartial.push(Object.freeze({resource, reason: 'unverified-legacy-access'}));
  }
  return Object.freeze({availableUnacquired: Object.freeze(availableUnacquired), acquiredUnprepared: Object.freeze(acquiredUnprepared),
    noPaymentNow: Object.freeze(noPaymentNow), unsupportedPartial: Object.freeze(unsupportedPartial),
    legalCandidates: Object.freeze(legalCandidates)});
}
