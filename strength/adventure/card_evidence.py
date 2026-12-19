"""Evidence at the two ends of the cold base-Card pipeline.

A reconnaissance sheet is an input to Card, not the output of inputs.profile.
In particular the latter edits both a preparation and a book acquisition. Do
not identify a sheet by looking for a superset of the cold resource names.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from functools import lru_cache
import json
import re

from . import source_extensions
from .access_evidence import DATA, PublicSources, SheetWitnesses, pathref


def signature(row):
    return json.dumps(row, sort_keys=True, separators=(',', ':'))


def book_fields(row):
    # These are typed positions on the base Wizard. known, free, mastery,
    # flex, gear and ritual are deliberately not acquisition ledgers.
    return {field: sorted(set(row.get(field, ()))) for field in
            ('releasable', 'shortBook', 'longBook')}


class CardWitnesses(SheetWitnesses):
    def __init__(self, identity, modules):
        super().__init__(identity)
        from strength.resources import cold_cards
        import recon_cards
        self.inputs = modules[2].inputs
        self.profile_code = self.inputs.profile.__code__
        self.access_code = self.inputs.Card.base_access.__code__
        self.options_code = cold_cards.options.__code__
        self.pack_code = cold_cards.pack.__code__
        self.recon = recon_cards
        self.access_ref = pathref(self.access_code.co_filename, 'Card.base_access')
        self.profile_ref = pathref(self.profile_code.co_filename, 'profile')
        self.book_ref = pathref(recon_cards.__file__, 'wizard_book')
        self.extra_ref = pathref(recon_cards.__file__, 'wizard_extra')
        self.modes = defaultdict(set)
        self.payable = defaultdict(list)
        self.raw = {}  # strong references until the aggregation finishes
        self.final = defaultdict(list)

    def observe(self, frame, event, result):
        code = frame.f_code
        if event == 'call' and code is self.pack_code:
            # options calls pack(rr) immediately after normalize(annotate(raw)).
            # Bind *that* raw option, even if the normalizer allocated a copy.
            parent = frame.f_back
            if parent is not None and parent.f_code is self.options_code:
                env = parent.f_locals
                if 'rr' in env and 'raw' in env:
                    raw = env['raw']
                    if raw.get('cls') == self.identity and not raw.get('publication'):
                        link = self.raw.get(id(raw))
                        w = link[1] if link and link[0] is raw else None
                        self.final[signature(env['rr'])].append(w)
            return
        if event != 'return':
            return
        if code is self.access_code:
            if result == '塑能专家':
                parent = frame.f_back
                # Subject.base_access may delegate to Card.base_access. Follow
                # that exact invocation, not a second hypothetical base build.
                while parent is not None and parent.f_code is not self.profile_code:
                    parent=parent.f_back
                if parent is not None:
                    args = frame.f_locals
                    c = parent.f_locals['c']
                    if args['self'] is c and c.cls == self.identity and not args['ritual']:
                        self.modes[parent].add(args['name'])
            return
        if code is self.profile_code:
            modes = self.modes.pop(frame, set())
            c = frame.f_locals['c']
            if c.cls != self.identity or not isinstance(result, dict):
                return
            selected = set(result['releasable'])
            before = set(c.known).intersection(frame.f_globals['SPELL_NAMES'])
            w = dict(sheet=c.sheet, variant=c.variant, featAt=c.feat_at,
                     featMode='塑能专家', featNames=sorted(modes), accessProducer=self.access_ref,
                     profileProducer=self.profile_ref, capacity=result['prepCapacity'],
                     positionsBefore=sorted(before), fields=book_fields(result))
            if c.cls == 'Wizard':
                # Compare the typed Card positions with the actual *return*.
                # The guard in profile can skip a published replacement. Its
                # mere presence in PUBLISHED_REPLACEMENTS isn't an acquisition.
                swaps = [(old, new) for old, new in frame.f_globals['PUBLISHED_REPLACEMENTS'].get(c.cls, ())
                         if c.sheet == '侦察卡' and old in before-selected and new in selected-before]
                journal = set(self.recon.wizard_book(c.lv, c.sheet))
                for old, new in swaps:
                    journal.discard(old)
                    journal.add(new)
                mastery, signature_spells = self.recon.wizard_extra(c.lv, c.sheet)
                w.update(bookProducer=self.book_ref, extraProducer=self.extra_ref,
                         replacements=[dict(removed=a, acquired=b) for a,b in swaps],
                         growthBook=sorted(journal), mastery=sorted(mastery), signature=sorted(signature_spells))
            self.raw[id(result)] = result, w
            parent = frame.f_back
            while parent is not None and parent.f_code is not self.options_code:
                if parent.f_code.co_name == 'payable' and parent.f_code.co_filename == self.options_code.co_filename:
                    self.payable[parent].append(w)
                    break
                parent = parent.f_back
            return
        if code.co_name == 'payable' and code.co_filename == self.options_code.co_filename:
            # A paid wrapper may add fields to a copy. Never take the last
            # nested profile if the wrapper actually evaluated several builds.
            ws = self.payable.pop(frame, ())
            if isinstance(result, dict) and len(ws) == 1 and id(result) not in self.raw:
                self.raw[id(result)] = result, ws[0]
            return
        super().observe(frame, event, result)

    def card(self, profile):
        hits = self.final.get(signature(profile), ())
        if not hits or any(w is None for w in hits):
            return None
        if all(w == hits[0] for w in hits):
            return hits[0]
        # At later levels different legal ASI histories can normalize to the
        # same current profile. Keep their common evidence, not an invented
        # unique history or an empty book. Any other discrepancy still fails.
        def common(w):
            return {k:v for k,v in w.items() if k not in ('variant','featAt')}
        variants={re.sub(r'塑能\d+','塑能已选',w['variant']) for w in hits}
        if len(variants)!=1 or not all(common(w)==common(hits[0]) for w in hits):
            return None
        levels=sorted({w['featAt'] for w in hits})
        if not all(type(lv) is int and lv>=4 for lv in levels):
            return None
        return {**hits[0],'featAt':None,'featAtAlternatives':levels,'variant':None,
                'variantAlternatives':sorted({w['variant'] for w in hits})}


def owned_base_book(row, card):
    fields = book_fields(row)
    owned = set().union(*fields.values())
    # The cold long/short menus can omit a spell precisely because another
    # feature serves it first. Restore those latent acquisitions only from the
    # bound growth journal, never from the class list or another career.
    if card and card['fields'] == fields:
        owned.update(card['growthBook'])
    return owned


class AccessSources(PublicSources):
    def source_extension(self,rec,cls,class_source):
        path=f'{DATA}/spells/sources.json'
        _,doc=self.reader.read_file(path)
        for i,row in enumerate(doc.get(rec['source'],{}).get(rec['name'],{}).get('classVariant',())):
            if (row.get('name'),row.get('source'),row.get('definedInSource'))==(cls,class_source,rec['source']):
                from .access_evidence import escape
                return self.at(path,f'/{escape(rec["source"])}/{escape(rec["name"])}/classVariant/{i}')[1]
        return None

    @lru_cache(maxsize=None)
    def always_prepared_rule(self):
        path=f'{DATA}/book/book-xphb.json'
        _,doc=self.reader.read_file(path);hits=[]
        def walk(value,pointer=''):
            if isinstance(value,dict):
                if value.get('name')=='Always-Prepared Spells':hits.append(pointer)
                for key,child in value.items():walk(child,pointer+'/'+str(key).replace('~','~0').replace('/','~1'))
            elif isinstance(value,list):
                for i,child in enumerate(value):walk(child,pointer+'/'+str(i))
        walk(doc)
        if len(hits)!=1:raise ValueError('review always-prepared rule source')
        return self.at(path,hits[0])[1]

    @lru_cache(maxsize=None)
    def publication(self, src):
        for file, section in [('books.json', 'book'), ('adventures.json', 'adventure')]:
            path = f'{DATA}/{file}'
            from .access_evidence import ROOT
            if not (ROOT/path).is_file():
                continue
            _, doc = self.reader.read_file(path)
            rows = [(i, r) for i,r in enumerate(doc.get(section, ())) if r.get('id') == src]
            if len(rows) == 1:
                i, row = rows[0]
                try:
                    day = date.fromisoformat(row['published'])
                except (KeyError, TypeError, ValueError):
                    continue
                return day, self.at(path, f'/{section}/{i}')[1]
        return None

    def list_member(self, rec, cls, class_source, model_entry):
        src, name = rec['source'], rec['name']
        if src == source_extensions.DROPS:
            # Only this reviewed public collection has a spell-local join.
            # A failed join must not fall back to owner names or older lists.
            return source_extensions.membership(self, rec, cls, class_source, model_entry)
        direct = self.membership(src, name, cls, class_source)
        if direct:
            return direct, dict(rule='exact', owner=cls, ownerSource=class_source)
        selected = bool(model_entry and cls in model_entry[1] and
                        all(model_entry[0].get(k)==rec.get(k) for k in ('name','source','level')))
        extension=self.source_extension(rec,cls,class_source)
        if extension and selected:
            return extension,dict(rule='selected-source-extension',owner=cls,ownerSource=class_source,
                                  definedInSource=rec['source'])
        # cards.native uses spell_data's owner names for the selected row.
        # That admits legacy supplements, but a union of names cannot tell us
        # *which printing* has that membership. Require both pieces of proof.
        if class_source != 'XPHB' or not model_entry or rec.get('reprintedAs') or rec.get('isReprinted'):
            return None, None
        chosen, owners = model_entry
        if cls not in owners or (chosen.get('name'), chosen.get('source'), chosen.get('level')) != (name, src, rec['level']):
            return None, None
        if self.rows(f'{DATA}/spells/spells-xphb.json', 'spell').get((name, 'XPHB')):
            return None, None
        legacy = self.membership(src, name, cls, 'PHB') or self.source_extension(rec,cls,'PHB')
        if not legacy:
            return None, None
        old, revised = self.publication(src), self.publication('XPHB')
        if not old or not revised or old[0] >= revised[0]:
            return None, None
        return legacy, dict(rule='selected-unreplaced-legacy-print', owner=cls, ownerSource='PHB',
                            legacyPublication=old[1], revisedPublication=revised[1])

    def class_feature(self, base, name, lv):
        path = f"{DATA}/class/class-{base['name'].lower()}.json"
        keys = {v if isinstance(v,str) else v.get('classFeature') for v in base.get('classFeatures', ())}
        hits = []
        for r, loc in self.rows(path,'classFeature').get((name, base['source']), ()):
            if r.get('className') != base['name'] or r.get('classSource') != base['source'] or not 1 <= r['level'] <= lv:
                continue
            uid = '|'.join((name, base['name'], base['source'], str(r['level'])))
            if uid in keys or uid+'|'+base['source'] in keys:
                hits.append(loc)
        return self.at(path, hits[0])[1] if len(hits) == 1 else None
