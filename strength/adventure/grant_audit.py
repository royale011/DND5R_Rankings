"""Read-only audit of shared spell-grant inference for admitted public prints."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from functools import cache
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys
from types import FunctionType
import zlib

from .source_inventory import pointer

ROOT = Path(__file__).resolve().parents[2]
PRODUCERS = ROOT / 'docs/work-notes/published-coverage'
STORE = ROOT / 'data/strength'
HISTORY=Path(__file__).with_name('grant_revisions.json')
HISTORY_SHA='f3819dede81477f3672ce5a67438beef1f8f88efdb182feb692848a49476ab75'
PSION='base:Psion/XUA2025PsionUpdate'
PSION_SHA='5c6b709382ce7cc8938bcea2f525178f4a7777610c2760ef1ac151dcd43881cf'
TAG = re.compile(r'\{@spell ([^}]+)}')
DICE = re.compile(r'\bd\d+\b|\{@dice |\broll\b', re.I)
BOOK = re.compile(r'\b(?:add|adds|added)\b[^.!?]*\b(?:to|in) your spellbook\b', re.I)
PREP = re.compile(r'\balways\b[^.!?]*\bprepared\b', re.I)
SLOTLESS = re.compile(r'\bwithout (?:expending |using )?a spell slot\b', re.I)
SELECTORS = ('name', 'source', 'className', 'classSource', 'subclassSource', 'subclassShortName', 'level')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def public_path(path):
    path = Path(path)
    rel = path.relative_to(ROOT) if path.is_absolute() else path
    if (len(rel.parts) < 2 or '..' in rel.parts or rel.parts[0] not in
            ('5etools-src', '5etools-unearthed-arcana', '5etools-homebrew', 'DND2014_legacy')
            or (ROOT / rel).resolve() != ROOT / rel):
        raise ValueError('unverified public source path')
    return ROOT / rel


def roster():
    current = json.loads((STORE / 'current.json').read_bytes())
    release = current['release']
    if not re.fullmatch(r'v[\w.-]+', release):
        raise ValueError('invalid public edition')
    manifest = (STORE / 'releases' / release / 'release.json').read_bytes()
    if digest(manifest) != current['manifest_sha256']:
        raise ValueError('public edition manifest mismatch')
    entry = json.loads(manifest)['files']['public-scope.csv']
    chunks = []
    for stamp in entry['objects']:
        if not re.fullmatch('[0-9a-f]{64}', stamp):
            raise ValueError('invalid public scope object hash')
        raw = zlib.decompress((STORE / 'objects' / stamp[:2] / (stamp + '.zlib')).read_bytes())
        if digest(raw) != stamp:
            raise ValueError('public scope object mismatch')
        chunks.append(raw)
    raw = b''.join(chunks)
    if len(raw) != entry['bytes'] or digest(raw) != entry['sha256']:
        raise ValueError('public scope mismatch')
    rows = [r for r in csv.DictReader(raw.decode('utf-8-sig').splitlines()) if r['status'] == 'included']
    result = {r['identity']: r for r in rows}
    if not result or len(result) != len(rows):
        raise ValueError('empty or duplicate public scope')
    return result, dict(release=release, manifestSha256=digest(manifest), scopeSha256=digest(raw))


def bind(function, **overrides):
    """Call original code with local source bindings, without replacing module globals."""
    fn = getattr(function, '__wrapped__', function)
    return FunctionType(fn.__code__, {**fn.__globals__, **overrides}, fn.__name__, fn.__defaults__)


def segment(key):
    return '/' + str(key).replace('~', '~0').replace('/', '~1')


def nodes(value, path=''):
    yield path, value
    if isinstance(value, (dict, list)):
        entries = value.items() if isinstance(value, dict) else enumerate(value)
        for key, child in entries:
            yield from nodes(child, path + segment(key))


def literal_positions(value, path=''):
    """Provenance replay of listed(), without resolving or granting anything."""
    if isinstance(value, str):
        if '=' not in value:
            yield path, value
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from literal_positions(child, path + segment(i))
    elif isinstance(value, dict):
        if 'choose' in value:
            choice = value['choose']
            if isinstance(choice, dict) and choice.get('from'):
                count = int(choice.get('count', value.get('count', 1)))
                yield from literal_positions(choice['from'][:count], path + '/choose/from')
        else:
            for key, child in value.items():
                if key not in ('name', 'ability', 'resourceName'):
                    yield from literal_positions(child, path + segment(key))


def prose(feature):
    return [(p, v) for p, v in nodes(feature.get('entries', []))
            if isinstance(v, str) and '/rows/' not in p]


class Audit:
    def compare_print(self, key, selected, registered):
        """Reconstruct the exact old hash. Only the unedited live rules are scanned."""
        data=[selected.obj,selected.features]
        live=self.lib.sha(data)
        if live==registered:
            return dict(basis='exact',live=live,registered=registered)
        if key==PSION:
            stamp,doc=self.document(selected.path)
            if stamp!=PSION_SHA or len(selected.features)!=24:
                return None
            # The register contained every sibling in the classFeature array.
            # Two are not reached from this version's actual class progression.
            sibling=doc['classFeature']
            old=sorted([(r['level'],r) for r in sibling],key=lambda t:(t[0],t[1]['name']))
            excluded=[i for i,r in enumerate(sibling) if (r['level'],r) not in selected.features]
            if (self.lib.sha([selected.obj,old])!=registered or excluded!=[5,6] or
                [sibling[i]['name'] for i in excluded]!=['Attack Mode','Defense Mode'] or
                any((v['level'],v) not in old for _,v in selected.features)):
                return None
            return dict(basis='registry-included-unlinked-siblings',live=live,registered=registered,
                        inactive=[self.ref(selected.path,f'/classFeature/{i}') for i in excluded])
        history=HISTORY.read_bytes()
        if digest(history)!=HISTORY_SHA:
            raise ValueError('changed revision evidence')
        earlier=json.loads(history)
        record=earlier['changes'].get(key)
        if not record or record['live']!=live or record['registered']!=registered:
            return None
        shadow=json.loads(self.lib.stable(data))
        edits=defaultdict(int)
        for address,prior in record['invert']:
            node=shadow
            for step in address[:-1]:
                node=node[step]
            field=address[-1]
            if field=='page' and type(node[field]) is int:
                if prior is None:
                    del node[field]
                elif type(prior) is int:
                    node[field]=prior
                else:
                    raise ValueError('unreviewed page change')
                edits['page']+=1
            elif (prior=='Feat' and type(node[field]) is str and
                  node[field].count(' Feat or another')==0 and node[field].count(' feat or another')==1):
                node[field]=node[field].replace(' feat or another',' Feat or another')
                edits['capitalization']+=1
            else:
                raise ValueError('unreviewed revision')
        if self.lib.sha(shadow)!=registered:
            return None
        return dict(basis='page-or-capitalization',live=live,registered=registered,
                    earlier=earlier['earlier'],current=earlier['source'],edits=dict(edits))

    def __init__(self):
        self.scope, self.edition = roster()
        original_path = sys.path[:]
        try:
            sys.path.insert(0, str(PRODUCERS))
            self.lib, self.cb, self.books = (importlib.import_module(n) for n in ('library', 'casting_book', 'books'))
        finally:
            sys.path[:] = original_path
        for module in (self.lib, self.cb, self.books):
            if Path(module.__file__).resolve().parent != PRODUCERS:
                raise ValueError('unexpected spell producer module')
        self.documents = {}
        self.pool = defaultdict(list)
        self.bookfiles = defaultdict(list)
        self.by_version = defaultdict(list)
        self.issues = defaultdict(list)
        self.results = []
        labels_path = ROOT / 'strength/damage/rebuild-labels.json'
        labels = labels_path.read_bytes()
        if digest(labels) != json.loads(labels_path.with_name('rebuild-seed.json').read_bytes())['labels_sha256']:
            raise ValueError('public print labels mismatch')
        labels = json.loads(labels)
        seed = [self.lib.Row('[x]', v[0], v[2], v[1]) for k, v in labels.items() if k in self.scope]
        locators = {public_path(r['original_locator']) for r in self.scope.values()}
        # Official class records and the UA registry can supply linked features
        # and copy parents, but cannot add identities to the admitted scope.
        official = set((self.lib.DATA / 'class').glob('class-*.json'))
        index = self.document(self.lib.UA / '_generated/index-sources.json')[1]
        ua = {self.lib.UA / p for p in index.values()
              if p.split('/')[0] in ('class', 'subclass', 'collection') and (self.lib.UA / p).is_file()}
        meta = {}
        partner_books = {self.lib.ALIAS.get(r.source, r.source) for r in seed} | self.lib.MORE
        paths = [*sorted(official), *sorted(ua - official), *sorted(locators - ua - official)]
        for path in (p for p in paths if p.suffix == '.json'):
            _, doc = self.document(path)
            for row in doc.get('_meta', {}).get('sources', []):
                meta[row['json']] = row
                self.bookfiles[row['json']].append(path)
            for section in ('class', 'subclass', 'classFeature', 'subclassFeature'):
                for i, obj in enumerate(doc.get(section, [])):
                    src = obj.get('source')
                    if not src or (path.is_relative_to(self.lib.PARTNER) and
                                   (src in self.lib.EXCLUDED or not (src in partner_books or meta.get(src, {}).get('partnered')))):
                        continue
                    self.pool[section].append((path, obj))
                    self.by_version[section, obj['name'], src].append((path, f'/{section}/{i}', obj))
        registry = lambda: (seed, self.pool, self.bookfiles, meta, {})
        self.subjects, _, _ = bind(self.lib.catalogue, registry=registry)()
        catalogue = lambda: (self.subjects, (), ())
        self.archive = cache(bind(self.books.archive, registry=registry, load=lambda p: self.document(p)[1]))
        source_spell = cache(bind(self.cb.source_spell, archive=self.archive))
        book_names = cache(bind(self.cb.book_names, archive=self.archive))
        self.lookup = bind(self.cb.lookup, source_spell=source_spell)
        self.branches = bind(self.cb.branches, catalogue=catalogue)
        self.grants = bind(self.cb.grant_rows, catalogue=catalogue, branches=self.branches,
                           uid=bind(self.cb.uid, source_spell=source_spell, book_names=book_names),
                           lookup=self.observe_lookup)

    def document(self, path):
        path = public_path(path)
        if path not in self.documents:
            raw = path.read_bytes()
            self.documents[path] = (digest(raw), json.loads(raw))
        return self.documents[path]

    def ref(self, path, loc):
        stamp, doc = self.document(path)
        return dict(path=path.relative_to(ROOT).as_posix(), pointer=loc, sha256=stamp,
                    objectSha256=self.lib.sha(pointer(doc, loc)))

    def original(self, section, value, path=None):
        hits = [(p, loc, o) for p, loc, o in self.by_version[section, value['name'], value['source']]
                if (path is None or p == path) and all(o[k] == value.get(k) for k in SELECTORS if k in o)]
        exact = [(p, loc) for p, loc, o in hits if o == value]
        if len(exact) == 1:
            return exact[0]
        if not exact and len(hits) == 1:
            return hits[0][:2]
        return None

    def field_ref(self, location, field, expected, subpath=''):
        # Follow only unmodified inherited fields, never invent a JSON pointer
        # into a compiled object or choose an ambiguous parent.
        seen = set()
        while location and location not in seen:
            seen.add(location)
            file, loc = location
            raw = pointer(self.document(file)[1], loc)
            if field in raw:
                if self.lib.stable(raw[field]) == self.lib.stable(expected):
                    return self.ref(file, loc + segment(field) + subpath)
                break
            parent = raw.get('_copy', {})
            if {field, '*', '_'} & parent.get('_mod', {}).keys():
                break
            section = loc.split('/')[1]
            hits = [(p, pt) for p, pt, row in self.by_version[section, parent.get('name'), parent.get('source')]
                    if (p, pt) != location and all(row.get(k) == v for k, v in parent.items() if not k.startswith('_'))]
            location = hits[0] if len(hits) == 1 else None
        return None

    def observe_lookup(self, name, books):
        spell = self.lookup(name, books)
        # Observe the arguments of the actual add() call. Refuse to claim a
        # source match if that producer boundary or the returned schedule moves.
        add = sys._getframe(1)
        frame = add.f_back
        if add.f_code.co_name != 'add' or frame.f_code.co_name != 'grant_rows':
            raise ValueError('unrecognized grant producer call')
        a, f = dict(add.f_locals), dict(frame.f_locals)
        if 'o' in f:
            origin = ('patron', f['f'], f['o'])
        elif 'row' in f:
            origin = ('table', f['row'])
        else:
            origin = ('explicit', f['group'], f['kind'], f['when'], f['thing'])
        self.events.append((origin, (a['lv'], a['typ'], name), a['value'], spell))
        return spell

    def emit(self, classification, ref, *, status='observed', **data):
        if ref is None:
            self.issues[self.key].append('original field coordinate unavailable: ' + classification)
            return
        self.results.append(dict(identity=self.key, branch=self.branch, classification=classification,
                                 status=status, subjectRef=self.subject_ref, sourceRef=ref, **data))

    @staticmethod
    def route_info(row, spell):
        gate, kind, name = row
        return dict(gate=gate, kind=kind, spell=name, resolvedPrint=spell['source'], rank=spell['level'])

    def effect(self, row):
        gate, kind, name = row
        s = self.subject
        if s.mapped and kind in ('always', 'list'):
            return {'kind': 'mapped_book_schedule', 'producerGate': gate, 'paymentVerified': False}
        # loadout gates the fixed/free columns by level and db membership, not
        # spell rank. Reproduce only that membership condition, not a playthrough.
        matches = []
        for related in self.books.paired_shelves(s):
            books = self.books.scope(s, related)
            if 'KibblesWarlordPlayerPack' in books:
                return {'kind': 'sheet_membership_not_checked', 'paymentVerified': False}
            resolved = self.cb.spell_data().get(name, (None, ()))[0]
            for src in [*sorted(books - {s.book}), s.book]:
                item = self.archive()[0].get(src, {}).get(('spell', name, '', ''))
                if item:
                    resolved = item[0]
            if resolved:
                matches.append(dict(shelf='related' if related else 'same', print=resolved['source'], rank=resolved['level']))
        return dict(kind={'always': 'fixed_excluded_from_ordinary_preparations', 'free': 'free_column',
                          'list': 'expanded_candidates', 'onceSlot': 'conditional_slot_column'}[kind],
                    levels=[gate, s.limit] if gate <= s.limit and matches else None,
                    matchingSheetPrints=matches, paymentVerified=False)

    def feature(self, s, f):
        section = 'classFeature' if s.base else 'subclassFeature'
        loc = self.original(section, f)
        return f, loc, self.ref(*loc) if loc else None

    def linked_prose(self, features, uid):
        """Use tagged mentions only as locators; return specific rule clauses."""
        effects = defaultdict(list)
        for f, loc, feature_ref in features:
            text = prose(f)
            if not any(self.cb.normalize(n) == self.cb.normalize(uid)
                       for _, t in text for n in TAG.findall(t)):
                continue
            for path, t in text:
                if not any(self.cb.normalize(n) == self.cb.normalize(uid) for n in TAG.findall(t)):
                    continue
                for kind, pattern in (('bookEntry', BOOK), ('slotlessCast', SLOTLESS), ('preparedText', PREP),
                                      ('chooseText', re.compile(r'\bchoose\b', re.I))):
                    if pattern.search(t) and (ref := self.field_ref(loc, 'entries', f['entries'], path)):
                        effects[kind].append(dict(featureRef=feature_ref, clauseRef=ref, level=f['level']))
        return dict(effects)

    def explicit(self, record, loc, features):
        raw = record.obj.get('additionalSpells') or []
        groups = [raw] if isinstance(raw, dict) else raw
        ix = self.branches(self.subject).index(self.branch)
        if not groups:
            return
        group = groups[ix]
        prefix = '' if isinstance(raw, dict) else segment(ix)
        for kind in ('prepared', 'known', 'expanded', 'innate'):
            gates = group.get(kind)
            if not isinstance(gates, dict):
                continue
            for when, thing in gates.items():
                events = [e for e in self.events if e[0][0] == 'explicit' and e[0][1] is group
                          and e[0][2:4] == (kind, when)]
                gate_path = prefix + segment(kind) + segment(when)
                if not re.fullmatch(r's?\d+|_', when):
                    self.emit('unread_gate_encoding', self.field_ref(loc, 'additionalSpells', raw, gate_path),
                              status='review', encodedKind=kind, encodedGate=when)
                    continue
                positions = list(literal_positions(thing))
                if [uid for _, uid in positions] != [e[2] for e in events]:
                    raise ValueError('cannot bind explicit producer emissions to exact spell leaves')
                for (subpath, uid), (_, row, _, spell) in zip(positions, events):
                    ref = self.field_ref(loc, 'additionalSpells', raw, gate_path + subpath)
                    proof = self.linked_prose(features, uid) if kind == 'known' else {}
                    parts = subpath.split('/')[1:]
                    choice = 'choose' in parts
                    nested = any(not p.isdecimal() for p in parts)
                    requested = uid.split('#')[0].split('|')[1:2]
                    version = requested[0] if requested and requested[0] else None
                    if not spell:
                        self.emit('explicit_spell_not_emitted', ref, status='omitted', uid=uid,
                                  encodedKind=kind, encodedGate=when, requestedPrint=version, producer=None,
                                  adventureDay={'kind': 'missing_shared_route_not_proof_of_no_access'})
                        continue
                    label = ('choice_flattened' if choice else 'conditional_encoding_flattened' if nested else
                             'book_known_as_always' if kind == 'known' and proof.get('bookEntry') and
                             not proof.get('preparedText') else {'prepared': 'explicit_prepared',
                             'known': 'known_labeled_always', 'expanded': 'explicit_list_only',
                             'innate': 'explicit_innate'}[kind])
                    status = ('mismatch' if label in ('choice_flattened', 'book_known_as_always') else
                              'review' if label in ('known_labeled_always', 'conditional_encoding_flattened') else 'observed')
                    self.emit(label, ref, status=status, uid=uid, encodedKind=kind, encodedGate=when,
                              numericGateChanged=when.isdecimal() and int(when) != row[0], requestedPrint=version,
                              versionMismatch=bool(version and version.casefold() != spell['source'].casefold()),
                              producer=self.route_info(row, spell), printedClauses=proof, adventureDay=self.effect(row))
                for subpath, node in nodes(thing):
                    if not isinstance(node, dict) or not ('choose' in node or 'all' in node):
                        continue
                    if any(path.startswith(subpath + '/choose/') for path, _ in positions):
                        continue
                    self.emit('selector_not_scheduled', self.field_ref(loc, 'additionalSpells', raw, gate_path + subpath),
                              status='review', encodedKind=kind, encodedGate=when,
                              selector='choose' if 'choose' in node else 'all',
                              adventureDay={'kind': 'needs_selection_or_list_witness_not_a_fixed_grant'})

    def feature_rows(self, owner, features, output):
        table_events = defaultdict(dict)
        for origin, row, uid, spell in self.events:
            if origin[0] == 'table' and spell:
                table_events[id(origin[1])][uid] = (row, spell)
        seen = set()
        for f, loc, feature_ref in features:
            entries = f.get('entries', [])
            text = prose(f)
            for path, t in text:
                if owner.cls != 'Wizard' or owner.base or not BOOK.search(t):
                    continue
                tags = TAG.findall(t)
                if not tags and not re.search(r'\b(?:choose|whenever you gain access)\b', t, re.I):
                    continue
                self.emit('book_addition_not_a_preparation', self.field_ref(loc, 'entries', entries, path),
                          featureRef=feature_ref, feature=f['name'], featureLevel=f['level'], uids=tags,
                          adventureDay={'kind': 'requires_book_acquisition_witness_and_separate_preparation',
                                        'sharedRoutes': [list(r) for r in output if any(
                                            self.cb.normalize(r[2]) == self.cb.normalize(n) for n in tags)]})
            for subpath, table in nodes(entries):
                if not isinstance(table, dict) or table.get('type') != 'table':
                    continue
                labels = table.get('colLabels', [])
                if not any('spell' in str(x).lower() for x in labels):
                    continue
                axis = str(labels[0]) if labels else ''
                random = bool(DICE.search(axis))
                level_key = bool(re.search(r'\blevel\b', axis, re.I)) and not random
                clause = next((self.field_ref(loc, 'entries', entries, p) for p, t in text if PREP.search(t)), None)
                for i, source_row in enumerate(table.get('rows', [])):
                    if not isinstance(source_row, list) or len(source_row) < 2:
                        continue
                    for j, cell in enumerate(source_row[1:], 1):
                        # Several tables give every branch the common column
                        # and one matching specialization, not every column.
                        # Cross-check the literal branch label against the
                        # actual selection before testing for a missing grant.
                        if self.key in ('Paladin/Oath of the Ebon Blade/WoW',
                                        'Ranger/Demon Hunter/WoW'):
                            branches=self.branches(self.subject)
                            if (self.branch not in branches or
                                    labels[1:]!=['Spells (All)',*[f'Spells ({b})' for b in branches]] or
                                    len(source_row)!=len(labels)):
                                raise ValueError('unexpected specialization columns')
                            if j>1 and labels[j]!=f'Spells ({self.branch})':
                                continue
                        for uid in TAG.findall(str(cell)):
                            ref = self.field_ref(loc, 'entries', entries, f'{subpath}/rows/{i}/{j}')
                            gate = re.match(r'\d+', str(source_row[0])) if level_key else None
                            common = dict(featureRef=feature_ref, feature=f['name'], featureLevel=f['level'],
                                          axis=axis, axisValue=source_row[0], printedGate=int(gate[0]) if gate else None,
                                          preparedClauseRef=clause, uid=uid)
                            hit = table_events[id(source_row)].get(uid)
                            if hit:
                                seen.add((id(source_row), uid))
                                row, spell = hit
                                label = ('random_table_as_grant' if random else
                                         'level_table_fallback_prepared' if clause and gate and row[:2] == (int(gate[0]), 'always') else
                                         'level_table_fallback_review' if level_key else 'nonlevel_table_as_grant')
                                self.emit(label, ref, status='mismatch' if random else
                                          'observed' if label.endswith('_prepared') else 'review',
                                          **common, producer=self.route_info(row, spell), adventureDay=self.effect(row))
                            elif gate and clause and not any(g == max(int(gate[0]),1 if self.subject.base else 3) and k == 'always' and
                                                            self.cb.normalize(n) == self.cb.normalize(uid) for g, k, n in output):
                                self.emit('prepared_table_row_not_emitted', ref, status='omitted', **common, producer=None,
                                          adventureDay={'kind': 'missing_shared_prepared_route',
                                                        'levels': [int(gate[0]), self.subject.limit]})
        if any((r, uid) not in seen for r, tags in table_events.items() for uid in tags):
            self.issues[self.key].append('emitted fallback table tag lacks a bound cell')

    def scan(self):
        checked = []
        revisions={}
        for self.key, admitted in sorted(self.scope.items()):
            s = self.subjects.get(self.key)
            proof=(self.compare_print(self.key,s,admitted['original_hash']) if s is not None and
                   s.path.relative_to(ROOT).as_posix()==admitted['original_locator'] else None)
            if not proof:
                self.issues[self.key].append('selected print or feature hash does not match admitted scope')
                continue
            if proof['basis']!='exact':
                revisions[self.key]=proof
            self.subject = s
            record = self.subjects[s.mapped] if s.mapped else s
            loc = self.original('class' if record.base else 'subclass', record.obj, record.path)
            if loc is None:
                self.issues[self.key].append('no unique original JSON print')
                continue
            self.subject_ref = self.ref(*loc)
            features = [self.feature(record, f) for _, f in s.features]
            for self.branch in dict.fromkeys(self.branches(s)):
                self.events = []
                output = self.grants(self.key, self.branch)
                if tuple(dict.fromkeys(row for _, row, _, spell in self.events if spell)) != output:
                    raise ValueError('cannot reconcile original grant producer rows')
                self.explicit(record, loc, features)
                for origin, row, uid, spell in self.events:
                    if origin[0] != 'patron' or not spell:
                        continue
                    _, f, block = origin
                    _, feature_loc, feature_ref = self.feature(record, f)
                    pt = next((p for p, node in nodes(f['entries']) if node is block), None)
                    self.emit('conditional_patron_route', None if pt is None else
                              self.field_ref(feature_loc, 'entries', f['entries'], pt), featureRef=feature_ref,
                              feature=f['name'], featureLevel=f['level'], uid=uid,
                              producer=self.route_info(row, spell), adventureDay=self.effect(row))
                self.feature_rows(record, features, output)
            checked.append(self.key)
        return dict(schema='grant-audit/1', **self.edition,
                    producer=dict(path=Path(self.cb.__file__).relative_to(ROOT).as_posix(), function='grant_rows',
                                  sha256=digest(Path(self.cb.__file__).read_bytes())),
                    eligibilityChanged=False, scoresComputed=False, admittedCount=len(self.scope),
                    scannedIdentities=checked, coverageComplete=not self.issues,revisionEvidence=revisions,
                    gaps={k: sorted(set(v)) for k, v in sorted(self.issues.items())}, rows=self.results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path, metavar='OUTSIDE_FILE')
    args = parser.parse_args(argv)
    parent = args.out.parent.resolve()
    out = parent / args.out.name
    if out.suffix != '.json' or out.is_relative_to(ROOT) or not parent.is_dir():
        parser.error('--out must be a new .json file in an existing directory outside the repository')
    if out.exists() or out.is_symlink():
        parser.error('--out already exists')
    report = Audit().scan()
    with out.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f"{len(report['scannedIdentities'])}/{report['admittedCount']} identities, "
          f"{len(report['rows'])} rows, {len(report['gaps'])} identities with evidence gaps")


if __name__ == '__main__':
    main()
