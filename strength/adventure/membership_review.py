"""Optional print-level evidence for source_access.project; not a shelf selector."""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from pathlib import Path

from . import card_evidence
from .access_evidence import DATA, ROOT, escape
from .source_inventory import SourceReader, pointer

_PINS = json.loads(Path(__file__).with_name('membership_pins.json').read_bytes())
_LISTS = f'{DATA}/spells/sources.json'
_BOOK = f'{DATA}/book/book-xphb.json'
_REPLACES = '/bookData/0/data/0/entries/6/entries/3'
_CONVENTION = '/bookData/0/data/7/entries/3/entries/3'
_CORE = frozenset('Bard Cleric Druid Paladin Ranger Sorcerer Warlock Wizard'.split())
_MISS = (None, None)


def _encoded(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def _same(a, b):
    # Equality alone also considers True == 1.
    return a == b and _encoded(a) == _encoded(b)


def _result(status, reason, *refs):
    return dict(classification=status, reason=reason, sources=list(refs))


def _rows(classes, cls):
    """Only literal spell-local ordinary and variant rows; never subclass lists."""
    for field in ('fromClassList', 'fromClassListVariant'):
        for i, row in enumerate(classes.get(field, ())):
            if isinstance(row, dict) and row.get('name') == cls:
                yield field, i, row


def _defines(row, field, src, cls, cs):
    expected = {'name': cls, 'source': cs}
    if field == 'fromClassListVariant' or 'definedInSource' in row:
        expected['definedInSource'] = src
    return row == expected


class ReviewedSources(card_evidence.AccessSources):
    """Use in place of AccessSources only at the optional projection boundary.

    `rec` is the selected print *after* the producer's shelf/rank/branch checks.
    `model_entry` is spell_data().get(name), normally None for shelf-only spells.
    Neither argument's name/owner union is independent publication evidence.
    """
    def __init__(self, catalog=None):
        super().__init__(catalog)
        # Never use a caller-mutable object returned by public.at()/spell() as
        # its own independent witness. Do not expose objects from this reader.
        self._snapshot = SourceReader(ROOT)

    def _ref(self, path, loc):
        stamp, doc = self._snapshot.read_file(path)
        obj = pointer(doc, loc)
        return dict(path=path, pointer=loc, sha256=stamp, sourceId=f'{path}#{loc}',
                    visibility='public', object_sha256=hashlib.sha256(_encoded(obj)).hexdigest())

    @lru_cache(maxsize=128)
    def _prints(self, path):
        _, doc = self._snapshot.read_file(path)
        out = {}
        for i, obj in enumerate(doc.get('spell', ())):
            key = obj.get('source'), obj.get('name')
            out[key] = None if key in out else f'/spell/{i}'
        return out

    def _located(self, path, rec):
        loc = self._prints(path).get((rec['source'], rec['name']))
        if loc and _same(pointer(self._snapshot.read_file(path)[1], loc), rec):
            return self._ref(path, loc)
        return None

    def spell(self, obj):
        # Do not add a second search to project.printed (also used for grants
        # OTHER than class-list membership). A stale level-only join would
        # otherwise discard the selected body before list_member sees it.
        hit = super().spell(obj)
        return hit if hit and _same(hit[0], obj) else None

    def _pinned(self, path):
        return self._snapshot.read_file(path)[0] == _PINS['official'].get(path)

    @lru_cache(maxsize=8)
    def _publication(self, src):
        policy = _PINS['policy']
        stamp, doc = self._snapshot.read_file(policy)
        if stamp != _PINS['policySha256']:
            return None
        hits = [(i, r) for i, r in enumerate(doc['editions']) if
                (r['source'], r['licensed_book']) == (src, src) and r.get('publication_evidence')]
        if len(hits) != 1 or len(hits[0][1]['source_files']) != 1:
            return None
        i, r = hits[0]
        path, = r['source_files']
        return path, self._ref(policy, f'/editions/{i}')

    def _collection(self, rec, cls, cs, model):
        src = rec['source']
        publication = self._publication(src)
        if not publication:
            return _MISS, _result('unknown', 'edition-permission-unverified')
        path, permit = publication
        try:
            stamp, doc = self._snapshot.read_file(path)
        except FileNotFoundError:
            return _MISS, _result('unknown', 'collection-unavailable', permit)
        if stamp != _PINS['collections'][src]:
            return _MISS, _result('unknown', 'collection-fingerprint-mismatch', permit)
        meta = [i for i, m in enumerate(doc.get('_meta', {}).get('sources', [])) if m.get('json') == src]
        printing = self._located(path, rec)
        if len(meta) != 1 or not printing:
            return _MISS, _result('unknown', 'selected-print-unverified', permit)
        refs = [printing, permit, self._ref(path, f'/_meta/sources/{meta[0]}')]
        if self.catalog is not None:
            hit = self.spell(rec)
            if not hit or hit[1]['sourceId'] != printing['sourceId'] or hit[1]['sha256'] != stamp:
                return _MISS, _result('unknown', 'selected-locator-mismatch', *refs)
        if model is not None and (not _same(model[0], rec) or cls not in model[1]):
            return _MISS, _result('unknown', 'model-conflict', *refs)
        if rec.get('_copy') or rec.get('reprintedAs') or rec.get('isReprinted'):
            return _MISS, _result('unknown', 'copy-or-successor-needs-review', *refs)
        # Same name in a revised core printing is a conflict, not evidence of
        # either replacement or identity. Do not copy the core print's owners.
        for other in ('XPHB', 'EFA'):
            if (other, rec['name']) in self._prints(f'{DATA}/spells/spells-{other.lower()}.json'):
                return _MISS, _result('unknown', 'competing-revised-print', *refs)
        if cls in _CORE and cs in ('XPHB', 'PHB') or cls == 'Artificer' and cs in ('EFA', 'TCE'):
            owner = self.class_entry(cls, cs)
            owner_ref = owner[1] if owner else None
        elif cs == src:
            ids = [i for i, r in enumerate(doc.get('class', ())) if
                   (r.get('name'), r.get('source')) == (cls, cs) and not r.get('_copy')]
            owner_ref = self._ref(path, f'/class/{ids[0]}') if len(ids) == 1 else None
        else:
            owner_ref = None
        if not owner_ref:
            return _MISS, _result('unknown', 'owner-print-unverified', *refs)
        candidates = []
        # Read the verified snapshot, not metadata supplied by the caller.
        raw = pointer(doc, printing['pointer'])
        classes = raw.get('classes', {})
        other_rows = []
        for field, i, row in _rows(classes, cls):
            ref = self._ref(path, f'{printing["pointer"]}/classes/{field}/{i}')
            if _defines(row, field, src, cls, cs):
                candidates.append((field, ref))
            else:
                other_rows.append(ref)
        if len(candidates) != 1:
            reason = ('ambiguous-list-rows' if candidates else
                      'other-edition-or-definition' if other_rows else 'no-reviewed-list-row')
            return _MISS, _result('unknown', reason, *refs, owner_ref, *other_rows)
        field, ref = candidates[0]
        detail = dict(rule='selected-public-print-list', owner=cls, ownerSource=cs,
                      printingRef=printing, editionPermissionRef=permit, publisherRef=refs[2], ownerRef=owner_ref)
        if field == 'fromClassListVariant':
            detail.update(rule='selected-public-print-extension', definedInSource=src)
        for r in (*refs, owner_ref, ref):
            self.remember(r.copy())
        return (ref, detail), _result('supplementary', detail['rule'], *refs, owner_ref, ref)

    def _official_error(self, rec, cls, cs):
        src = rec['source']
        _, index = self._snapshot.read_file(f'{DATA}/spells/index.json')
        if src not in index:
            return _result('unknown', 'no-reviewed-publication')
        path = f'{DATA}/spells/{index[src]}'
        printing = self._located(path, rec)
        if not printing:
            return _result('unknown', 'selected-print-unverified')
        refs = [printing]
        if cs == 'XPHB' and cls in _CORE and self._pinned(path) and self._pinned(_BOOK):
            for i, uid in enumerate(rec.get('reprintedAs', ())):
                if isinstance(uid, str) and uid.endswith('|XPHB'):
                    target = f'{DATA}/spells/spells-xphb.json'
                    new = self._prints(target).get(('XPHB', uid[:-5]))
                    if src != 'XPHB' and new and self._pinned(target):
                        return _result('replaced', 'explicit-xphb-successor', *refs,
                                       self._ref(path, printing['pointer']+f'/reprintedAs/{i}'),
                                       self._ref(target, new), self._ref(_BOOK, _REPLACES))
        if self._pinned(_LISTS):
            _, lists = self._snapshot.read_file(_LISTS)
            entry = lists.get(src, {}).get(rec['name'], {})
            root = f'/{escape(src)}/{escape(rec["name"])}'
            for field in ('class', 'classVariant'):
                for i, r in enumerate(entry.get(field, ())):
                    if r.get('name') == cls:
                        refs.append(self._ref(_LISTS, f'{root}/{field}/{i}'))
            # Only the ordinary list of this XPHB print, not all sources of
            # access for the character. Do not negate unexamined variants.
            if (src == cs == 'XPHB' and cls in _CORE and self._pinned(path) and self._pinned(_BOOK)
                    and len(refs) == 1 and any(r.get('source') == cs for r in entry.get('class', ()))):
                return _result('ineligible', 'not-on-this-printed-base-list', *refs,
                               self._ref(_LISTS, root), self._ref(_BOOK, _CONVENTION))
        return _result('unknown', 'no-applicable-membership-proof', *refs)

    def _check(self, rec, cls, class_source, model_entry, *, diagnose):
        if not isinstance(rec, dict) or not all(isinstance(rec.get(k), str) and rec[k] for k in ('name', 'source')):
            return _MISS, _result('unknown', 'invalid-selected-print')
        if type(rec.get('level')) is not int or not isinstance(cls, str) or not isinstance(class_source, str):
            return _MISS, _result('unknown', 'invalid-list-request')
        try:
            pair = super().list_member(rec, cls, class_source, model_entry)
            if pair[0] is not None:
                # Drops already binds the full raw object. Other inherited
                # joins expect project.printed to have supplied a real print.
                if rec['source'] != card_evidence.source_extensions.DROPS:
                    hit = self.spell(rec)
                    if not hit or not self._located(hit[1]['path'], rec):
                        return _MISS, _result('unknown', 'selected-print-unverified')
                    if pair[1]['rule'] != 'exact' and not _same(model_entry[0], rec):
                        return _MISS, _result('unknown', 'model-conflict', hit[1])
                return pair, _result('inherited', pair[1]['rule'], pair[0])
            if rec['source'] in _PINS['collections']:
                return self._collection(rec, cls, class_source, model_entry)
            return _MISS, self._official_error(rec, cls, class_source) if diagnose else None
        except (OSError, LookupError, ValueError, TypeError):
            return _MISS, _result('unknown', 'unverifiable-source-input')

    def list_member(self, rec, cls, class_source, model_entry):
        return self._check(rec, cls, class_source, model_entry, diagnose=False)[0]

    def explain(self, rec, cls, class_source, model_entry):
        """JSON-safe diagnosis, never a qualifier or a character grant."""
        return self._check(rec, cls, class_source, model_entry, diagnose=True)[1]
