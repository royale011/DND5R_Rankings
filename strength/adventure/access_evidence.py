"""Read-only evidence used by source_access. Never search the private workspace."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

from .source_inventory import SourceReader, pointer

ROOT = Path(__file__).resolve().parents[2]
DATA = '5etools-src/data'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pathref(path, location):
    path = Path(path).resolve()
    rel = path.relative_to(ROOT).as_posix()
    if {'private', 'homebrews'} & set(rel.lower().split('/')):
        raise ValueError('not a public producer')
    return dict(path=rel, pointer=location, sourceId=f'{rel}#{location}',
                sha256=sha(path.read_bytes()), visibility='public')


def escape(s):
    return s.replace('~', '~0').replace('/', '~1')


class PublicSources:
    """The optional resource DB is a locator, NOT a source of character selections."""
    def __init__(self, catalog=None):
        self.reader = SourceReader(ROOT)
        self.catalog = catalog
        self.refs = {}

    def remember(self, ref):
        self.refs[ref['sourceId']] = ref
        return ref

    def at(self, path, loc):
        stamp, doc = self.reader.read_file(path)
        obj = pointer(doc, loc)
        ref = self.remember(dict(path=path, pointer=loc, sha256=stamp,
                                 sourceId=f'{path}#{loc}', visibility='public'))
        return obj, ref

    @lru_cache(maxsize=None)
    def rows(self, path, section):
        if not (ROOT/path).is_file():
            return {}
        _, doc = self.reader.read_file(path)
        out = defaultdict(list)
        for i, obj in enumerate(doc.get(section, [])):
            out[obj.get('name'), obj.get('source')].append((obj, f'/{section}/{i}'))
        return out

    def locate(self, obj, section, conventional, *, exact=False):
        name, src = obj['name'], obj['source']
        matches = []
        if conventional:
            matches += [(r, conventional, ptr) for r, ptr in
                        self.rows(conventional, section).get((name, src), ())]
        if not matches and self.catalog is not None:
            for r in self.catalog.conn.execute('SELECT * FROM resource WHERE name=? AND source=?', (name, src)):
                r = dict(r)
                if not r['pointer'].startswith('/'+section+'/'):
                    continue
                if {'private', 'homebrews'} & set(Path(r['file']).as_posix().lower().split('/')):
                    continue
                stamp = self.catalog.conn.execute('SELECT sha256 FROM input_file WHERE path=?', (r['file'],)).fetchone()
                if stamp is None:
                    raise ValueError('indexed resource without input file')
                self.reader.evidence(r, stamp[0])  # verify DB object and file, not just its name
                _, doc = self.reader.read_file(r['file'])
                matches.append((pointer(doc, r['pointer']), r['file'], r['pointer']))
        hits = {(p, loc) for r, p, loc in matches if r.get('source') == src and r.get('name') == name
                and (r == obj if exact else r.get('level') == obj.get('level'))}
        if len(hits) != 1:
            return None
        return self.at(*hits.pop())

    @lru_cache(maxsize=None)
    def class_entry(self, cls, source):
        path = f'{DATA}/class/class-{cls.lower()}.json'
        rows = self.rows(path, 'class').get((cls, source), ())
        return self.at(path, rows[0][1]) if len(rows) == 1 else None

    def subject(self, s):
        from library import registry
        from .source_inheritance import BindingGap, resolve
        if s.path.suffix != '.json' or s.mapped:
            raise BindingGap('selected subject is not a single public JSON record')
        section = 'class' if s.base else 'subclass'
        return resolve(self,s.path,section,s.obj,registry()[1][section])

    def spell(self, obj):
        return self.locate(obj, 'spell', f"{DATA}/spells/spells-{obj['source'].lower()}.json")

    @lru_cache(maxsize=None)
    def membership(self, src, name, cls, class_source):
        path = DATA+'/spells/sources.json'
        _, doc = self.reader.read_file(path)
        for i, owner in enumerate(doc.get(src, {}).get(name, {}).get('class', ())):
            if owner.get('name') == cls and owner.get('source') == class_source:
                return self.at(path, f'/{escape(src)}/{escape(name)}/class/{i}')[1]
        return None


class SheetWitnesses:
    """Observe the actual publication card, not a second invocation of build search.

    The old producer has no callback at the typed-sheet -> profile boundary.
    Observe returns in the single CLI producer thread without changing that
    producer, its cache keys, weights, or function bindings. A cache hit or a
    subsequent transformation isn't evidence of a match. Fail closed then.
    """
    def __init__(self, identity):
        self.identity = identity
        self.rows = []

    def observe(self, frame, event, result):
        if event != 'return' or frame.f_code.co_name != 'raw_profile' or not isinstance(result, dict):
            return
        path = Path(frame.f_code.co_filename).resolve()
        if not any(path.is_relative_to(ROOT/p) for p in ('strength', 'docs/work-notes')):
            return
        for c in tuple(frame.f_locals.values()):
            if isinstance(c, type) or getattr(c, 'key', None) != self.identity:
                continue
            sheet = getattr(c, 'sheet_data', None)
            if not isinstance(sheet, (list, tuple)) or len(sheet) != 7 or getattr(c, 'lv', None) != result.get('level'):
                continue
            if not all(isinstance(group, (list, tuple, set, frozenset)) and
                       all(isinstance(n, str) for n in group) for group in sheet):
                continue
            from casting_book import branches
            witness = dict(zip(('chosen', 'always', 'free', 'expanded', 'book', 'cantrips', 'onceSlot'),
                               [sorted(x) for x in sheet]))
            witness.update(branch=branches(c.source)[c.branch], mode=c.mode, related=c.related,
                           invest=c.invest, producer=pathref(path, 'raw_profile'))
            # Snapshot, don't rely on object identity or late mutation of a row.
            self.rows.append((json.dumps(result, sort_keys=True), witness))
            break

    def produce(self, function, *args, **kwargs):
        if sys.getprofile() is not None:
            raise RuntimeError('use an isolated producer process without an active profiler')
        sys.setprofile(self.observe)
        try:
            return function(*args, **kwargs)
        finally:
            sys.setprofile(None)

    def find(self, profile):
        key = json.dumps(profile, sort_keys=True)
        hits = [w for p, w in self.rows if p == key]
        return hits[0] if hits and all(w == hits[0] for w in hits) else None
