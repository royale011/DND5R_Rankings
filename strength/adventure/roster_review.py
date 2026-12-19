"""Reconcile formal reviews, cold source census, and exact native-party admission.

Source projections, transaction admission, and observed execution are separate.
This read-only audit never emits scores. See roster_review.md for usage.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import zlib

from . import source_census
from .source_inventory import pointer

ROOT = Path(__file__).resolve().parents[2]
DATA = 'data/strength/'
PUBLICATION = DATA + 'formal-publication.json'
IDENTITIES = 'docs/work-notes/published-coverage/identities.csv'
INDEX_FILES = ('resource-manifest.json', 'resource-index.sqlite3', 'public-scope.csv')
PUBLIC_ROOTS = {'5etools-src', '5etools-cn', '5etools-homebrew', '5etools-unearthed-arcana',
                'DND2014_legacy', 'DND5e_chm', 'Rankings', 'strength', 'docs', 'dpr', 'data'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def is_hash(value):
    return type(value) is str and len(value) == 64 and not (set(value) - set('0123456789abcdef'))


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f'duplicate JSON key: {key!r}')
        result[key] = value
    return result


def bad_constant(value):
    raise ValueError(f'non-JSON number: {value}')


def decode(data):
    return json.loads(data, object_pairs_hook=unique, parse_constant=bad_constant)


def csv_rows(data, key):
    with io.StringIO(data.decode('utf-8-sig'), newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        require(reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)), 'duplicate or empty CSV header')
        out = {}
        for row in reader:
            require(None not in row and None not in row.values(), 'ragged CSV row')
            name = row[key]
            require(name and name not in out, f'duplicate or empty CSV {key}: {name!r}')
            out[name] = row
        return out


def partition(left, right):
    a, b = set(left), set(right)
    return dict(overlap=sorted(a & b), left_only=sorted(a - b), right_only=sorted(b - a))


def publication(data):
    pub = decode(data)
    rows = pub['verified_files']
    require(pub['complete'] is True and not pub['errors'] and not pub['missing_links'], 'publication is not complete')
    require(type(pub['edition']) is str and pub['edition'], 'missing publication edition')
    require(type(rows) is dict and rows and pub['roster'] == pub['individually_verified'] == len(rows),
            'publication count does not match exact verified identities')
    require(set(rows) == set(pub['prose_for_review']), 'formal publication identity tables disagree')
    require(all(key and type(path) is str and path.startswith('Rankings/') for key, path in rows.items()) and
            len(set(rows.values())) == len(rows), 'shared or invalid formal review locator')
    return pub


class Snapshot:
    """Read public locators once; detect input changes before issuing a report."""
    def __init__(self):
        self.files = {}
        self.documents = {}

    @staticmethod
    def signature(path):
        s = path.stat()
        return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns

    def consume(self, path, reader):
        before = self.signature(path)
        require(self.files.get(path, before) == before, f'input changed: {path.name}')
        result = reader()
        require(self.signature(path) == before, f'input changed: {path.name}')
        self.files[path] = before
        return result

    def read(self, path):
        return self.consume(path, path.read_bytes)

    def file_hash(self, path):
        def read():
            with path.open('rb') as stream:
                return hashlib.file_digest(stream, 'sha256').hexdigest()
        return self.consume(path, read)

    def public(self, relative):
        p = Path(relative)
        require(not p.is_absolute() and p.parts and p.parts[0] in PUBLIC_ROOTS and '..' not in p.parts and
                not {'private', 'homebrews', '.git'}.intersection(x.lower() for x in p.parts),
                'not a public source locator')
        path = ROOT / p
        require(path.resolve() == path, 'public source symlink not accepted')
        return path

    def document(self, relative):
        if relative not in self.documents:
            path = self.public(relative)
            data = self.read(path)
            obj = decode(data.decode('utf-8-sig')) if path.suffix == '.json' else None
            self.documents[relative] = digest(data), obj
        return self.documents[relative]

    def ref(self, ref, *, producer=False):
        require(ref['visibility'] == 'public' and type(ref['sourceId']) is str and ref['sourceId'], 'invalid source reference')
        sha, doc = self.document(ref['path'])
        require(sha == ref['sha256'], f'raw source hash mismatch: {ref["path"]}')
        loc = ref['pointer']
        require(type(loc) is str, 'missing source pointer')
        if doc is not None and (not loc or loc.startswith('/')):
            return pointer(doc, loc)
        require(producer or (doc is None and loc), 'unresolved source pointer')
        # A producer coordinate or markdown heading is not a JSON object.
        return None

    def verify(self):
        for path, before in self.files.items():
            require(self.signature(path) == before, f'input changed: {path.name}')


def archived_bytes(snap):
    """Sealed population of the December studies. Its file paths are historical labels."""
    blob = snap.read(snap.public(DATA + 'history/publication-before-build-scope.json.gz'))
    raw = gzip.decompress(blob)
    require(digest(raw) == 'd59f1b10ccddfa309247b1b14146f4903f26f70c1830db7e31c7c761a44e01b0',
            'archived publication fingerprint mismatch')
    return raw


def study_publication():
    return publication(archived_bytes(Snapshot()))


def current_authorities(snap, *, archive=False):
    pub_data = archived_bytes(snap) if archive else snap.read(snap.public(PUBLICATION))
    pub = publication(pub_data)
    current = decode(snap.read(snap.public(DATA + 'current.json')))
    edition = pub['edition']
    require(edition == current['release'] and Path(edition).name == edition, 'publication is not the selected release')
    release_data = snap.read(snap.public(f'{DATA}releases/{edition}/release.json'))
    release = decode(release_data)
    require(digest(release_data) == current['manifest_sha256'] and release['version'] == edition, 'release fingerprint mismatch')
    base = f'{DATA}score-tables/{edition}/'
    tables_data = snap.read(snap.public(base + 'scores-manifest.json'))
    tables = decode(tables_data)
    scope_data = snap.read(snap.public(base + '收录范围.csv'))
    require(tables['edition'] == edition and tables['files']['收录范围.csv'] == digest(scope_data), 'published scope fingerprint mismatch')
    scope = csv_rows(scope_data, 'identity')
    raw_data = snap.read(snap.public(IDENTITIES))
    raw = csv_rows(raw_data, '身份')

    # Formal build rows come from the selected release's independent build
    # witness, not a base class, an internal construction control, or a shelf.
    ready = release['files']['build-score-ready.json']
    require(all(is_hash(obj) for obj in ready['objects']), 'invalid release object address')
    build_data = b''.join(zlib.decompress(snap.read(snap.public(f'{DATA}objects/{obj[:2]}/{obj}.zlib')))
                          for obj in ready['objects'])
    require(len(build_data) == ready['bytes'] and digest(build_data) == ready['sha256'], 'build proof fingerprint mismatch')
    build = decode(build_data)
    require(build['complete'] is True and is_hash(build['matrix_sha256']), 'incomplete build witness')
    manuscripts = defaultdict(dict)
    for row in build['character_sources']:
        identity, variant = row['identity'], row['variant']
        require(identity.startswith('build:') and variant not in manuscripts[identity] and is_hash(row['card_proof']) and
                row['source_path'].startswith('Rankings/构筑/'), 'duplicate or foreign build witness')
        manuscripts[identity][variant] = {k: row[k] for k in ('variant', 'source_path', 'card_proof')}
    require(len(manuscripts) == build['manuscripts'] and not (scope.keys() & manuscripts.keys()), 'build scope mismatch')
    if not archive:
        from .. import build_scope
        active = build_scope.admitted()
        require(set(active) <= {(k,v) for k,vs in manuscripts.items() for v in vs}, 'missing active career')
        manuscripts = {key: {v: record for v,record in variants.items() if (key,v) in active}
                       for key,variants in manuscripts.items() if (key,'default') in active}
    require(all(pub['verified_files'].get(key) == row['source_path']
                for key,variants in manuscripts.items() for row in variants.values()), 'foreign build witness')
    admitted = {k for k, row in scope.items() if row['status'] == 'included'}
    require(set(pub['verified_files']) == admitted | manuscripts.keys(), 'formal and independently published populations disagree')
    roles = Counter(scope[k]['role'] for k in admitted)
    roles['build'] = len(manuscripts)
    require(dict(roles) == pub['roles'], 'formal identity types disagree')
    proof = dict(formal_sha256=digest(pub_data), release_sha256=digest(release_data), tables_sha256=digest(tables_data),
                 published_scope_sha256=digest(scope_data), identity_registry_sha256=digest(raw_data), build_proof_sha256=digest(build_data))
    return pub, scope, raw, manuscripts, build['matrix_sha256'], proof


def level_number(n):
    return type(n) is int and 1 <= n <= 20


def plan_cases(plan):
    require(type(plan['schema']) is int and plan['schema'] == 1 and plan['scope'] == 'source-projection-only' and
            plan['ranking_eligible'] is False, 'not a source census plan')
    require((plan['variant'], plan['window'], plan['stock'], plan['paid']) == ('same', 0, 0, False) and
            type(plan['window']) is type(plan['stock']) is int and plan['paid'] is False, 'unexpected census dimensions')
    subjects = plan['subjects']
    require(type(subjects) is dict and bool(subjects), 'empty or invalid census subjects')
    for identity, meta in subjects.items():
        require(identity and level_number(meta['limit_level']) and type(meta['base']) is bool and
                all(type(meta[k]) is str and meta[k] for k in ('cls', 'group')), f'invalid census subject: {identity!r}')
    seen, levels = {}, set()
    for field in ('cases', 'excluded'):
        records = plan[field]
        require(type(records) is list, f'invalid {field}')
        for row in records:
            identity, level = row['identity'], row['level']
            key = (identity, level)
            require(identity in subjects and level_number(level), f'unplanned subject or level: {key!r}')
            require(key not in seen, f'duplicate census subject/level: {key!r}')
            limit = subjects[identity]['limit_level']
            if field == 'excluded':
                require(set(row) == {'identity', 'level', 'status', 'limit_level'} and level > limit and
                        row['limit_level'] == limit and row['status'] == 'outside-published-career',
                        f'invalid career exclusion: {key!r}')
            else:
                require(set(row) == {'identity', 'level'} and level <= limit, f'invalid source case: {key!r}')
            seen[key] = field
            levels.add(level)
    require(levels, 'no census levels requested')
    missing = sorted({(i, lv) for i in subjects for lv in levels} - seen.keys())
    require(not missing, f'missing subject/level pairs: {missing[:8]!r}')
    return seen


def index_authority(snap, directory, pins):
    from strength.resources.catalog import readonly
    files = {name: directory / name for name in INDEX_FILES}
    require(all(p.resolve() == p for p in files.values()), 'index symlink not accepted')
    hashes = {name: snap.file_hash(p) for name, p in files.items()}
    require(pins is None or pins == hashes, 'selected index does not match census fingerprint')
    manifest = decode(snap.read(files[INDEX_FILES[0]]))
    require(manifest['schema'] == 1 and manifest['files'][INDEX_FILES[1]] == hashes[INDEX_FILES[1]],
            'not a pinned rule index')
    if manifest.get('profile_input_source') != 'rules':
        # A released rule index with a separately applied career overlay has
        # no profile_input_source field. Accept only the exact public release,
        # not an arbitrary folder with a similar-looking overlay.
        current = snap.document(DATA+'current.json')[1]
        release_path=DATA+'releases/'+current['release']+'/release.json'
        checksum,release=snap.document(release_path)
        require(checksum==current['manifest_sha256'] and release['version']==current['release'] and
                current['release']==snap.document(PUBLICATION)[1]['edition'] and
                manifest.get('profile_overlay',{}).get('generator')=='strength.resources.cold_cards' and
                all(release['files'][name]['sha256']==value for name,value in hashes.items()),
                'unverified published resource index')
    scope = csv_rows(snap.read(files[INDEX_FILES[2]]), 'identity')
    def read_db():
        from contextlib import closing
        with closing(readonly(files[INDEX_FILES[1]])) as db:
            career = {r['identity']: dict(r) for r in db.execute('SELECT * FROM career')}
            shelves = defaultdict(list)
            for r in db.execute('SELECT * FROM shelf ORDER BY identity,variant,source,permission'):
                shelves[r['identity']].append({k: r[k] for k in ('variant', 'source', 'permission')})
            excluded = {r['identity']: r['reason'] for r in db.execute('SELECT * FROM rank_exclusion')}
            return career, shelves, excluded
    career, shelves, exclusions = snap.consume(files[INDEX_FILES[1]], read_db)
    for identity, row in scope.items():
        require(row['status'] in ('included', 'historical', 'unverified') and row['evidence'] and row['reason'], 'invalid index scope decision')
        if row['status'] == 'included':
            require(identity in career, f'admitted index subject without career: {identity}')
            r = career[identity]
            require((r['base_source'], r['origin'], r['limit_level']) ==
                    (row['source'], row['group'], int(row['level_limit'])), f'index printing or career mismatch: {identity}')
    return scope, career, shelves, exclusions, hashes


def native_admission(snap, identity, row, raw):
    from . import party_edition as party
    default = party.subclass_casting.subject(identity)
    alternate = party.subclass_casting.subject(identity, registry=True)
    if identity in party.CLASS_SOURCE:
        lane, cls, name, src = 'default-base', identity, identity, party.CLASS_SOURCE[identity]
        section = 'class'
    elif alternate:
        lane = 'default-subclass' if default else 'opt-in-subclass-registry'
        cls, name, short = alternate
        section, src = 'subclass', 'XPHB'
    else:
        return dict(lane=None, status='not-registered', source_ref=None)
    require(row and raw and row['status'] == 'included' and row['source'] == src and
            row['role'] == ('base' if section == 'class' else 'subclass') and
            (raw['本职'], raw['名称'], raw['来源'], raw['分支'], raw['领域来源']) == (cls, name, src, '', ''),
            f'native admission does not match the admitted printing: {identity}')
    path = f'5etools-src/data/class/class-{cls.lower()}.json'
    require(path == row['original_locator'] == raw['源文'], 'native path differs from authority')
    if not snap.public(path).is_file():
        return dict(lane=lane, status='registered-raw-unavailable', source_ref=None)
    h, doc = snap.document(path)
    def matches(obj):
        return (obj['name'], obj['source']) == (name, src) and (section == 'class' or
                (obj.get('className'), obj.get('classSource')) == (cls, src))
    hits = [(i, obj) for i, obj in enumerate(doc[section]) if matches(obj)]
    require(len(hits) == 1 and '_copy' not in hits[0][1] and hits[0][1]['edition'] == 'one', f'ambiguous or changed native print: {identity}')
    i, obj = hits[0]
    base = obj
    if section == 'subclass':
        require(obj['shortName'] == short, f'changed subclass key: {identity}')
        bases = [o for o in doc['class'] if (o['name'], o['source']) == (cls, src)]
        require(len(bases) == 1 and '_copy' not in bases[0] and bases[0]['edition'] == 'one', 'changed subclass base print')
        base = bases[0]
    loc = f'/{section}/{i}'
    ref = dict(path=path, pointer=loc, sha256=h, sourceId=f'{src}:{path}#{loc}', visibility='public', name=obj['name'])
    if lane == 'opt-in-subclass-registry':
        party.subclass_grants.check_subject(identity, ref)
    levels = [int(r['classFeature'].split('|')[3]) for r in base['classFeatures']
              if isinstance(r, dict) and r.get('gainSubclassFeature') is True]
    require(section != 'subclass' or levels, 'missing subclass gate')
    return dict(lane=lane, status='registered-print-checked', source_ref=ref, raw_edition=obj['edition'],
                subclass_acquired_at=min(levels) if section == 'subclass' else None)


def receipts(snap, root, plan, cases, native):
    if 'review' in plan:
        from . import source_review
        require(plan['review']==source_review.EDITION and plan.get('review_producers')==source_review.producer_hashes(),
                'unverified source review inputs')
    projection_file='source_review.py' if 'review' in plan else 'source_access.py'
    expected = {source_census.stamp(c): (c['identity'], c['level']) for c in plan['cases']}
    folder = root / 'cases'
    require(folder.resolve() == folder, 'census cases symlink not accepted')
    entries = list(folder.iterdir()) if folder.is_dir() else []
    paths = {p.stem: p for p in entries}
    require(len(paths) == len(entries) and all(p.suffix == '.json' and p.resolve() == p and p.is_file() for p in entries) and
            paths.keys() <= expected.keys(), 'unexpected, duplicate or foreign census case file')
    evidence, status, gaps, hashes = {}, Counter(), Counter(), {}
    for key, pathname in sorted(paths.items()):
        data = snap.read(pathname)
        row = decode(data)
        k = expected[key]
        require((row['identity'], row['level']) == k and level_number(row['level']) and row['scope'] == plan['scope'] and
                row['ranking_eligible'] is False and row['status'] in ('projected', 'projection-error'), 'foreign census result')
        status[row['status']] += 1
        summary = dict(status=row['status'], receipt_sha256=digest(data))
        evidence[k] = summary
        if row['status'] == 'projection-error':
            summary['error_type'] = row['error']['type']
            continue
        require(row.get('review')==plan.get('review'),'mixed source census editions')
        for field, rel in (('projection_code', projection_file), ('evidence_code', 'access_evidence.py'),
                           ('card_evidence_code', 'card_evidence.py')):
            require(row[field] == snap.document('strength/adventure/' + rel)[0], f'census code differs: {rel}')
        require(is_hash(row['input_sha256']) and is_hash(row['projection_sha256']), 'missing projection fingerprint')
        source_keys = set()
        for field in ('producers', 'sources'):
            for ref in row[field]:
                snap.ref(ref, producer=field == 'producers')
                hashes[ref['path']] = ref['sha256']
                if field == 'sources':
                    source_keys.add((ref['path'], ref['pointer'], ref['sha256'], ref['sourceId']))
        alternatives, seen = [], set()
        for alt in row['alternatives']:
            coords = alt['family'], alt['alternative']
            require(all(type(n) is int and n >= 0 for n in coords) and coords not in seen and
                    is_hash(alt['profile_sha256']), 'duplicate or invalid source alternative')
            seen.add(coords)
            require(alt['status'] in ('projected', 'partial', 'unsupported'), 'invalid alternative status')
            status['alternatives:' + alt['status']] += 1
            ref = alt['subjectRef']
            if ref is not None:
                require((ref['path'], ref['pointer'], ref['sha256'], ref['sourceId']) in source_keys, 'unbound subject pointer')
                expected_ref = native[k[0]]['source_ref']
                if expected_ref is not None:
                    require(all(ref[x] == expected_ref[x] for x in ('path', 'pointer', 'sha256')), 'wrong printing in native subject projection')
            for g in alt['gaps']:
                gaps[g['basis'] + ': ' + g['reason']] += 1
            # Bind the complete original receipt by its digest. Copy only the
            # coordinates and source summary, not every unresolved spell body.
            require(('review' in alt)==('review' in plan),'mixed alternative evidence')
            if 'review' in alt:
                require(alt['review']['paymentAuthority'] is False and alt['review']['effectCoverage'] is False,
                        'unexpected claim of actual execution')
            alternatives.append(dict(family=alt['family'],alternative=alt['alternative'],
                profile_sha256=alt['profile_sha256'],status=alt['status'],subjectRef=ref,
                gapCount=len(alt['gaps']),choiceDigest=source_census.stamp(alt)))
        require(alternatives, 'empty projected case')
        summary.update(input_sha256=row['input_sha256'], projection_sha256=row['projection_sha256'], alternatives=alternatives)
    missing = sorted(set(expected.values()) - evidence.keys())
    report_path = root / 'report.json'
    require(report_path.resolve() == report_path, 'census report symlink not accepted')
    report_sha = None
    if report_path.is_file():
        data = snap.read(report_path)
        report_sha, report = digest(data), decode(data)
        require(report['plan_sha256'] == source_census.stamp(plan) and report['cases'] == len(expected) and
                report['scope'] == plan['scope'] and report['ranking_eligible'] is False and report['source_complete'] is False and
                not report['changed_inputs'], 'census report does not bind consistent source plan')
        workers = {}
        batches = dict(source_census.partitions(plan['cases'], plan.get('process_scope') == 'one-identity'))
        for job in report['execution']:
            key = job['key']
            require(key in batches and key not in workers, 'unexpected or duplicate worker')
            keys = [source_census.stamp(c) for c in batches[key]]
            require(job.get('case_keys', [key]) == keys, 'worker case list mismatch')
            workers[key] = job
        require(list(workers) == list(batches), 'missing or reordered worker receipt')
        errors = [(e['identity'], e['level']) for e in report['producer_errors']]
        failures = set(missing) | {k for k, r in evidence.items() if r['status'] != 'projected'}
        for key, job in workers.items():
            if job['exitcode'] != 0 or job['error'] or job['timed_out']:
                require(all((c['identity'], c['level']) in failures for c in batches[key]), 'failed worker claims a projection')
        require(len(errors) == len(set(errors)) and set(errors) == failures and report['status_counts'] == dict(status) and
                report['gap_counts'] == dict(gaps) and report['source_file_hashes'] == hashes, 'census aggregate differs from receipts')
    return evidence, dict(report_sha256=report_sha, missing=[dict(identity=i, level=n) for i, n in missing],
                          status_counts=dict(status), gap_counts=dict(gaps), source_file_hashes=hashes,
                          state='reported' if report_sha else 'receipts-without-report' if paths else 'plan-only')


def reconcile(census, *, index=None, run_native=False):
    snap = Snapshot()
    pub, scope, raw, builds, matrix, proof = current_authorities(snap)
    census = Path(census).resolve()
    path = census / 'plan.json' if census.is_dir() else census
    require(path.name == 'plan.json' and path.resolve() == path, 'provide a census directory or plan.json')
    data = snap.read(path)
    plan = decode(data)
    proof['plan_file_sha256'] = digest(data)
    proof['plan_sha256'] = source_census.stamp(plan)
    require(plan['source_census_sha256'] == snap.document('strength/adventure/source_census.py')[0], 'census producer has changed')
    pins = plan['resource_index']
    require((pins is None and plan['population'] == 'cold-input-registry') or
            (type(pins) is dict and set(pins) == set(INDEX_FILES) and all(map(is_hash, pins.values())) and
             plan['population'] == 'admitted-cold-input-intersection'), 'invalid census population or index pins')
    cases = plan_cases(plan)
    published = {i for i, row in scope.items() if row['status'] == 'included'}
    if index is not None:
        indexed, careers, shelves, db_excluded, index_hashes = index_authority(snap, Path(index).resolve(), pins)
        admitted = {i for i, row in indexed.items() if row['status'] == 'included'}
        index_status = 'verified-index' if pins else 'verified-index-not-used-by-census'
    else:
        indexed, careers, shelves, db_excluded, index_hashes = {}, {}, {}, {}, None
        admitted, index_status = published, 'published-scope-only'
    formal = pub['verified_files']
    for identity, planned in plan['subjects'].items():
        r = raw.get(identity)
        s = indexed.get(identity) if pins and index is not None else scope.get(identity)
        require(r is not None or s is not None, f'unknown exact cold identity: {identity}')
        if s is not None:
            require((planned['group'], 'base' if planned['base'] else 'subclass', planned['limit_level']) ==
                    (s['group'], s['role'], int(s['level_limit'])), f'census changes scope, role or limit: {identity}')
        if r is not None:
            require(planned['cls'] == r['本职'], f'census changes base class: {identity}')
        if pins and index is not None:
            require(identity in admitted and planned['cls'] == careers[identity]['class_name'], f'census claims a nonadmitted career: {identity}')
    identities = scope.keys() | indexed.keys() | formal.keys() | plan['subjects'].keys() | db_excluded.keys() | careers.keys()
    native = {i: native_admission(snap, i, scope.get(i), raw.get(i)) for i in sorted(identities)}
    evidence, receipt = receipts(snap, path.parent, plan, cases, native) if census.is_dir() else ({}, dict(state='plan-only'))
    party_code = {name: snap.document(f'strength/adventure/{name}.py')[0]
                  for name in ('party_edition', 'subclass_casting', 'subclass_grants')}
    execution = observe_native() if run_native else None
    by_identity = defaultdict(list)
    for (i, n), state in sorted(cases.items()):
        by_identity[i].append(dict(level=n, **(dict(status='outside-published-career') if state == 'excluded' else
                                              evidence.get((i, n), dict(status='not-observed')))))
    rows = {}
    for i in sorted(identities):
        s, r = scope.get(i), raw.get(i)
        if i in formal:
            path = snap.public(formal[i])
            manuscript = dict(path=formal[i], sha256=snap.file_hash(path))
        else:
            manuscript = None
        observed = execution is not None and i in execution['subjects']
        rows[i] = dict(formal=manuscript, role=s['role'] if s else 'build' if i in builds else (indexed.get(i) or {}).get('role'),
                       publication=s, index_scope=indexed.get(i), catalog_career=careers.get(i), index_shelves=shelves.get(i),
                       index_rank_exclusion=db_excluded.get(i),
                       print_registry={k: r[k] for k in ('本职','名称','来源','许可册','范围','截止级','分支','领域来源','源文','原文指纹')} if r else None,
                       build_variants=builds.get(i), cold_admitted=i in admitted, census_subject=plan['subjects'].get(i),
                       census_levels=by_identity.get(i, []), native_admission=native[i],
                       observed_execution='authored-joint-route-only' if observed else 'not-observed',
                       observed_full_run='not-assessed')
    groups = Counter(native[i]['lane'] for i in formal if native[i]['status'] == 'registered-print-checked')
    snap.verify()
    return dict(schema=1, scope='public-roster-reconciliation-only', ranking_eligible=False, edition=pub['edition'],
                build_matrix_sha256=matrix, proof=proof, formal_count=len(formal), cold_admitted_count=len(admitted),
                formal_vs_cold=partition(formal, admitted), published_vs_index=partition(published, admitted) if index else None,
                cold_vs_plan=partition(admitted, plan['subjects']), scope_counts=dict(Counter(r['status'] for r in scope.values())),
                index=dict(status=index_status, plan_pins=pins, verified_hashes=index_hashes),
                source_census=receipt, native_admission_counts=dict(groups), native_code_sha256=party_code,
                native_probe=execution, full_run_scope='no verified complete adventure-day coverage assessed', identities=rows,
                scoring_blockers=['source projections do not prove acquired/paid actions or complete effects',
                                  'native admission does not establish legal selections across levels, branches, or modules',
                                  'missing verified complete same-party day and role/task replays at the published conditions'])


# Fixed authored joint-route diagnostic; do not accept arbitrary receipts,
# programs, scene conditions or caller-supplied success flags.
PROBE = r'''
import {pathToFileURL} from 'node:url';
const {runCombinedRoute} = await import(pathToFileURL(process.argv[1]));
const seed = 821;
const results = ['ordinary', 'absent', 'iron'].map(variant => {
  const {route, decisions, received} = runCombinedRoute({variant, seed});
  const {session, party, goal} = route;
  const events = session.audit();
  return {variant, seed, received, rankEligible: route.rankEligible, time: session.now,
    picks: party.actors.map(m => [m.identity, m.pick ?? null]),
    faults: session.assessment().executionFaults,
    actions: decisions.map(s => [s.at,s.id,s.key]),
    teleport: events.some(e => e.adapterId==='relocation:Teleport' && e.type==='completion' &&
      e.information.some(x => x.outcome==='arrived')),
    receipt: session.position(goal.item).holder===goal.receiver,
    materialFailure: events.some(e => e.adapterId==='obstacle:Passwall' && e.type==='failure' &&
      e.payment.paid && !e.modelError)};
});
console.log(JSON.stringify(results));
'''


def probe_variation(rows, subjects):
    """Require a mechanism witness, not just different labels or hashes."""
    require([r['variant'] for r in rows] == ['ordinary', 'absent', 'iron'], 'required paired authored conditions absent')
    ordinary, absent, iron = rows
    require(all(r['seed'] == ordinary['seed'] == 821 and r['rankEligible'] is False and not r['faults'] and
                [p[0] for p in r['picks']] == subjects for r in rows), 'foreign or faulty route execution')
    require(ordinary['actions'] and ordinary['actions'] == absent['actions'] and
            ordinary['teleport'] is absent['teleport'] is True and ordinary['received'] is ordinary['receipt'] is True and
            absent['received'] is absent['receipt'] is False and iron['received'] is iron['receipt'] is iron['teleport'] is False and
            ordinary['materialFailure'] is absent['materialFailure'] is False and iron['materialFailure'] is True,
            'no independently interpretable receipt/material contrast')


def observe_native():
    from . import combined_edition, party_battle_edition, party_edition
    from .validation import verify_bundle
    with tempfile.TemporaryDirectory(prefix='roster-native-') as scratch:
        result = subprocess.run([sys.executable, '-B', '-m',
                                 'strength.adventure.combined_edition', '--work', scratch],
                                cwd=ROOT, text=True, capture_output=True, timeout=120)
        require(result.returncode == 0, 'native probe could not materialize the public combined edition')
        bundle = Path(result.stdout.strip().splitlines()[-1]).resolve()
        require(bundle.parent == Path(scratch).resolve() and is_hash(bundle.name), 'foreign native probe bundle')
        combined = decode((bundle/'combined.json').read_bytes())
        require(is_hash(combined['native']) and combined['picks'] == list(combined_edition.PICKS) and combined['rankEligible'] is False,
                'changed combined route binding')
        battle = bundle.parent / combined['native']
        packet = decode((battle/'packet.json').read_bytes())
        party = bundle.parent / packet['partyEdition']
        require(is_hash(party.name) and party.parent == bundle.parent, 'foreign party parent address')
        before = [verify_bundle(p, p.name) for p in (bundle, battle, party)]
        parent = decode((party/'packet.json').read_bytes())
        picks = combined_edition.PICKS
        require(packet['edition'] == party_battle_edition.EDITION and parent['edition'] == party_edition.EDITION and
                packet['selections'] == parent['selections'] and set(packet['selections']) == set(picks), 'changed native selections')
        subjects = [packet['selections'][p]['identity'] for p in picks]
        require(subjects == list(party_battle_edition.BASE), 'foreign native identities')
        result = subprocess.run(['node', '--v8-pool-size=1', '--input-type=module', '-e', PROBE, str(bundle/'combined_route.mjs')],
                                cwd=ROOT, text=True, capture_output=True, timeout=120)
        require(result.returncode == 0, 'native combined route did not execute successfully')
        rows = decode(result.stdout)
        probe_variation(rows, subjects)
        require([verify_bundle(p, p.name) for p in (bundle, battle, party)] == before, 'modified native probe parent')
        return dict(scope='authored-joint-route-only', bundle=bundle.name, battle=battle.name, party=party.name,
                    probe_sha256=digest(PROBE.encode()), subjects=subjects, selections=list(picks), contrasts=rows,
                    raw_stdout_sha256=digest(result.stdout.encode()), ranking_eligible=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--census', required=True, type=Path, help='source_census directory or plan.json (plan-only)')
    parser.add_argument('--index', type=Path, help='verify the actual cold index against the census pins and read scope/careers/shelves')
    parser.add_argument('--native-probe', action='store_true', help='execute one authored joint-route diagnostic, not a full day')
    parser.add_argument('--out', required=True, type=Path, help='new JSON file outside the repository and census directory')
    args = parser.parse_args()
    try:
        out, census = args.out.resolve(), args.census.resolve()
        require(not args.out.is_symlink() and not out.exists() and not out.is_relative_to(ROOT) and
                not out.is_relative_to(census if census.is_dir() else census.parent) and
                (args.index is None or not out.is_relative_to(args.index.resolve())), 'output must be new and separate from inputs')
        report = reconcile(census, index=args.index, run_native=args.native_probe)
        body = source_census.encoded(report) + b'\n'
        with out.open('xb') as f:
            f.write(body)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, sqlite3.Error, csv.Error,
            zlib.error, subprocess.SubprocessError) as error:
        parser.exit(2, f'roster_review: {error}\n')
    print(json.dumps({k: report[k] for k in ('edition','formal_count','cold_admitted_count','native_admission_counts','full_run_scope')},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
