"""Read-only provenance of residual published `known` names, not casting authority."""
from __future__ import annotations

from contextlib import nullcontext
import json
from pathlib import Path
import sys

from strength.resources import Catalog
from strength.resources.schema import pack

from . import mapped_access, source_review
from .access_evidence import ROOT, pathref, sha
from .sheet_lineage import COLUMNS, Gap, columns
from .source_access import project, stamp
from .source_inheritance import Record
from .supplemental_grants import _feature_rows, _slots

EDITION = 'adventure-known-proof-v1'
FIXED = {
    'Druid': [('Druidic', 1, 'Speak with Animals', None)],
    'Paladin': [("Paladin's Smite", 2, 'Divine Smite', 'long-rest'),
                ('Faithful Steed', 5, 'Find Steed', 'long-rest')],
    'Ranger': [('Favored Enemy', 1, "Hunter's Mark", 'level-table/long-rest')],
    'Warlock': [('Contact Patron', 9, 'Contact Other Plane', 'own-patron/long-rest')],
}
SPELL_FIELDS = ('cls', 'level', 'mode', 'known', 'releasable', 'free', 'ritual', 'mastery',
                'arcanum', 'longBook', 'shortBook', 'flex', 'prepCapacity')
PUB_FIELDS = ('cantrip', 'innateKnown', 'conditionalSlot', 'source', 'form', 'patron')


def _submitted(identity, level, index):
    """Observe the same packet and raw returns; do not rerun the selector."""
    if sys.gettrace() is not None:
        raise RuntimeError('known provenance requires an untraced calling thread')
    build = source_review.build.__code__
    captured, raw, projections, active = [], {}, {}, {}
    producer_dir = ROOT / 'docs/work-notes/published-coverage'

    def trace(frame, event, result):
        code = frame.f_code
        if event != 'call':
            return None
        frame.f_trace_lines = False
        if code is build:
            def finished(frame, event, result):
                if event == 'return' and result is not None:
                    captured.append((result, frame.f_locals['packet']))
            return finished
        if code is project.__code__:
            def projected(frame, event, result):
                if event == 'return' and result is not None:
                    env = frame.f_locals
                    key = env['family'], env['alternative']
                    if key in projections:
                        raise ValueError('duplicate projected alternative')
                    projections[key] = result, env.get('records', {})
            return projected
        if code.co_name == 'sheet_data' and frame.f_back in active:
            sheets = active[frame.f_back]
            def typed(frame, event, result):
                if event == 'return':
                    try:
                        sheets.append(columns(result))
                    except Gap:
                        sheets.append(None)
            return typed
        if code.co_name == 'raw_profile' and Path(code.co_filename).parent == producer_dir:
            sheets = active[frame] = []
            def returned(frame, event, result):
                if event == 'return':
                    active.pop(frame)
                    if isinstance(result, dict):
                        body = pack(result)
                        key = sha(body.encode())
                        sheet = sheets[0] if sheets and all(s == sheets[0] for s in sheets) else None
                        value = body, sheet
                        raw[key] = value if raw.get(key, value) == value else None
            return returned
        return None

    sys.settrace(trace)
    try:
        report = source_review.build(identity, level, index=index)
    finally:
        sys.settrace(None)
    if len(captured) != 1 or captured[0][0] is not report:
        raise ValueError('no actual submitted source packet')
    return report, captured[0][1], raw, projections


def _pairs(report, packet, identity, level):
    scope = identity, level, 0, 0, 'same', False
    fields = 'identity', 'level', 'window', 'stock', 'variant', 'paid'
    if (report['input_sha256'] != stamp(packet) or report['input_edition'] != packet['input_edition'] or
            any(stamp([obj[k] for k in fields]) != stamp(scope) for obj in (report, packet))):
        raise ValueError('source packet or request mismatch')
    for i, (group, submitted) in enumerate(zip(report['profiles'], packet['profiles'], strict=True)):
        if stamp(group['weight']) != stamp(submitted['weight']):
            raise ValueError('family weight mismatch')
        family_hash = stamp(submitted)
        for j, (a, p) in enumerate(zip(group['alternatives'], submitted['alternatives'], strict=True)):
            if (stamp([a['family'], a['alternative'], a['profile_sha256']]) != stamp([i, j, stamp(p)]) or
                    type(p['level']) is not int or p['level'] != level):
                raise ValueError('alternative mismatch')
            yield i, j, family_hash, a, p


def _sheet(a, p, raw):
    """Recover unaffected columns, not the missing book positions themselves."""
    trace = a['review']['lineage']
    packed = sha(pack(p).encode())
    empty = None, [], [], []
    if not trace or trace['packedSha256'] != packed or trace['profileSha256'] != stamp(p):
        return empty
    paths = trace['paths']
    if not paths or any(path.get('packedSha256') != packed for path in paths):
        return empty
    steps = [path['steps'][0] for path in paths]
    hashes = sorted({step['after'] for step in steps})
    producers = [steps[0]['producer'], paths[0].get('sheetProducer')]
    if trace['status'] == 'bound' and a.get('sheetWitness'):
        shared = trace['shared']
        if stamp(shared) == a['sheetWitness']['sha256']:
            return shared, [], hashes, producers
    if (p['cls'] != 'Wizard' or trace['status'] != 'gap' or
            trace['reason'] != 'raw_profile: Wizard choices or acquisitions absent from actual book positions'):
        return empty
    sheets, diagnostics = [], []
    for path, step in zip(paths, steps):
        d = path.get('bookDiagnostic', {})
        key = step['after']
        hit = raw.get(key)
        if (not hit or step['stage'] != 'raw' or d.get('classification') != 'producer-gap' or
                d.get('rawSha256') != key or d.get('identity') != path['history']['identity'] or
                d.get('level') != p['level']):
            return empty
        body, sheet = hit
        row = json.loads(body)
        if (sheet is None or sha(body.encode()) != key or sha(pack(sheet).encode()) != d.get('sheetSha256') or
                any(pack(row.get(k)) != pack(p.get(k)) for k in SPELL_FIELDS) or
                set(sheet['chosen']) - set(sheet['book']) != set(d['missing']) or
                any(p['publication'].get(k) != row['publication'].get(k) for k in PUB_FIELDS)):
            return empty
        sheets.append(sheet)
        diagnostics.append(d)
    return (sheets[0], diagnostics, hashes, producers) if all(s == sheets[0] for s in sheets) else empty


def _text(rule):
    return ' '.join(s for s in rule.get('entries', ()) if isinstance(s, str))


class _Proof:
    def __init__(self, catalog):
        self.public = source_review.SelectionSources(catalog)
        self.refs = {}

    def checked(self, ref):
        if ref:
            obj, actual = self.public.at(ref['path'], ref['pointer'])
            if actual == ref:
                return obj
        return None

    def ids(self, *refs):
        ids = []
        for ref in refs:
            if ref is None:
                continue
            key = ref['sourceId']
            index, original = self.refs.setdefault(key, (len(self.refs), ref))
            if ref != original:
                raise ValueError('inconsistent printable reference')
            if index not in ids:
                ids.append(index)
        return ids

    def option(self, a, p, raw, records):
        from dpr.resource_matrix.model import spell_data
        import recon_cards

        sheet, diagnostics, hashes, producers = _sheet(a, p, raw)
        known = set(p.get('known', ()))
        planner = a.get('planner') or {}
        existing = {g['resource'] for g in planner.get('grants', ()) if g['acquisition'] == 'acquired'}
        existing.update(planner.get('profile', {}).get('known', ()))
        targets = known - existing
        supplemental = {g['resource'] for g in a['review']['confirmed']}
        cls, level, class_ref = p['cls'], p['level'], a.get('classRef')
        base = self.checked(class_ref)
        subject_ref = a.get('subjectRef') or {}
        mapping=a.get('mapping')
        if mapping:
            # The adopted rule is a Markdown section. The selected domain
            # and the original UA are independent, printed JSON records.
            ref=pathref(ROOT/mapped_access.RULE,mapped_access.HEADING)
            domain=self.checked(mapping['domainRef'])
            original=self.checked(mapping['originalUARef'])
            if (ref!=subject_ref or ref!=mapping['ruleRef'] or
                    mapping['ruleBodySha256']!=mapped_access.RULE_BODY_SHA256 or
                    not domain or domain.get('className')!='Cleric' or
                    not original or original.get('source')!='UAWizardRevisited'):
                raise ValueError('Theurgy rule, domain or historical identity mismatch')
            subject=None
        else:
            subject = self.checked(subject_ref)
        published = p.get('publication') or subject_ref.get('pointer', '').startswith('/subclass/')
        accepted, unresolved = {}, {}
        rooted = (not mapping and published and base and base.get('name') == cls and base.get('source') == 'XPHB'
                  and '_copy' not in base and class_ref['pointer'].startswith('/class/'))
        features, rank, rank_ref = {}, None, None
        if rooted:
            rec = Record(base, class_ref)
            features = {(r['name'], r['level']): (r, ref) for r, ref in _feature_rows(self.public, rec)
                        if r['source'] == 'XPHB' and r.get('classSource') == 'XPHB'}
            if cls == 'Wizard':
                rank, rank_ref = _slots(self.public, rec, level)
        for name in sorted(targets):
            evidence, consumed = [], set()
            actual_spell = records.get(name)
            printed = a.get('prints', {}).get(name, {}).get('sourceRef')
            body = self.checked(printed)
            if not printed and actual_spell and subject and actual_spell['source'] == subject['source']:
                # Exact custom spell in the same verified public volume, even without an index.
                hit = self.public.locate(actual_spell, 'spell', subject_ref['path'], exact=True)
                if hit and hit[1]['sha256'] == subject_ref['sha256']:
                    body, printed = hit
            bound = body is not None and body == actual_spell and body.get('name') == name
            if bound and rooted:
                for feature, unlock, spell, use in FIXED.get(cls, ()):
                    if name != spell or level < unlock or body['source'] != 'XPHB':
                        continue
                    rule, ref = features.get((feature, unlock), ({}, None))
                    text = _text(rule)
                    if f'always have the {{@spell {spell}|XPHB}} spell prepared.' in text:
                        row = dict(basis='class-always-prepared', refs=self.ids(printed, class_ref, ref))
                        if use and 'without expending a spell slot' in text and 'Long Rest' in text:
                            row['printedSlotlessRoute'] = use
                        evidence.append(row)
                if sheet is not None or (cls == 'Warlock' and name in p.get('arcanum', ())):
                    member, _ = self.public.list_member(body, cls, 'XPHB', spell_data().get(name))
                    if member and self.checked(member) is not None:
                        count = base.get('cantripProgression', ())
                        if (sheet is not None and body['level'] == 0 and name in sheet['cantrips'] and
                                len(count) >= level and type(count[level - 1]) is int and
                                0 < len(sheet['cantrips']) <= count[level - 1]):
                            _, count_ref = self.public.at(class_ref['path'], class_ref['pointer'] +
                                                         f'/cantripProgression/{level - 1}')
                            evidence.append(dict(basis='selected-class-cantrip',
                                                 refs=self.ids(printed, member, class_ref, count_ref)))
                        if (sheet is not None and cls == 'Wizard' and rank and 1 <= body['level'] <= rank and
                                name in sheet['book'] and name in sheet['chosen'] and name in p['releasable']):
                            rule, ref = features.get(('Spellcasting', 1), ({}, None))
                            if 'choose four spells from your spellbook' in pack(rule):
                                evidence.append(dict(basis='selected-from-typed-spellbook',
                                                     refs=self.ids(printed, member, class_ref, rank_ref, ref)))
                                consumed.add('releasable')
                        spell_rank = body['level']
                        unlock = 2 * spell_rank - 1
                        if (cls == 'Warlock' and 6 <= spell_rank <= 9 and level >= unlock and
                                name in p.get('arcanum', ()) and recon_cards.ARCANA.get(unlock) == name):
                            rule, ref = features.get(('Mystic Arcanum', 11), ({}, None))
                            ranked, rank_rule = features.get(('Mystic Arcanum', unlock), ({}, None))
                            if ('Choose one level 6 Warlock spell' in _text(rule) and
                                    f'level {spell_rank} Warlock spell' in _text(ranked).replace('Warlock Spell', 'Warlock spell') and
                                    'once without expending a spell slot' in _text(rule) and 'Long Rest' in _text(rule)):
                                evidence.append(dict(basis='selected-mystic-arcanum', printedSlotlessRoute='long-rest',
                                                     refs=self.ids(printed, member, class_ref, ref, rank_rule)))
                                consumed.add('arcanum')
            if evidence:
                accepted[name] = evidence
            lanes = {k for k in ('free', 'ritual', 'mastery', 'arcanum', 'releasable') if name in p.get(k, ())}
            if name == p.get('stored'):
                lanes.add('stored')
            if name in p.get('publication', {}).get('chassis', {}).get('petSpells', ()):
                lanes.add('petSpells')
            if sheet:
                lanes.update(k for k in ('always', 'free', 'onceSlot') if name in sheet[k])
            if any(name in d['missing'] for d in diagnostics):
                lanes.add('chosen-missing-from-typed-spellbook')
            if lanes - consumed or (not evidence and name not in supplemental):
                unresolved[name] = dict(reason='other-possible-route' if evidence or name in supplemental else
                                        'unproved-provenance' if bound else 'unbound-spell-print',
                                        positions=sorted(lanes - consumed), refs=self.ids(printed) if bound else [])
        provenance = dict(rawSha256=hashes)
        if mapping:
            provenance['mappedAuthority']=self.ids(mapping['ruleRef'],mapping['domainRef'],
                                                   mapping['initiateRef'],mapping['originalUARef'])
        if sheet is not None:
            provenance['positionsSha256'] = stamp({k: sheet[k] for k in COLUMNS})
            provenance['refs'] = self.ids(*producers, *(d['sourceRef'] for d in diagnostics),
                                          *(d['classRef'] for d in diagnostics))
        return dict(**provenance, accepted=accepted, unresolved=unresolved,
                    excludedSupplemental=sorted(targets & supplemental))


def review(identity, level, *, index=None) -> dict:
    """Audit the default submitted source build. No payment or execution output."""
    if type(identity) is not str or not identity or type(level) is not int or not 1 <= level <= 20:
        raise ValueError('expected a public identity and integer class level 1–20')
    report, packet, raw, projections = _submitted(identity, level, index)
    with (Catalog(index) if index else nullcontext()) as catalog:
        proof = _Proof(catalog)
        options = []
        for i, j, family_hash, a, p in _pairs(report, packet, identity, level):
            projected, records = projections[i, j]
            if projected is not a:
                raise ValueError('projection not from the submitted alternative')
            options.append(dict(family=i, alternative=j, family_sha256=family_hash,
                                profile_sha256=a['profile_sha256'], **proof.option(a, p, raw, records)))
        return dict(edition=EDITION, identity=identity, level=level, input_edition=packet['input_edition'],
                    input_sha256=report['input_sha256'], audit_sha256=pathref(__file__, 'review')['sha256'],
                    options=options, refs=[ref for _, ref in proof.refs.values()],
                    otherRoutesUnreviewed=True, paymentAuthority=False, effectCoverage=False,
                    ranking_eligible=False)
