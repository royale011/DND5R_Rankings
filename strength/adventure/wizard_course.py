"""Chronological Wizard acquisitions for the three audited published subclasses.

The inherited producer is a control. These selections predate every receipt,
task, window and equipment allocation. Runtime permission is deliberately
separate. No grant is inferred from spell-table typography.
"""
from __future__ import annotations

from pathlib import Path

from . import book_exceptions as prints
from .access_evidence import pathref
from .source_review import SelectionSources
from .validation import digest

EDITION = 'adventure-wizard-course-v1'
BARBS = 'Silvery Barbs'
MISSILE = 'Magic Missile'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify_journal(rows, slots, ranks):
    """Check every ordinary position at the time it was paid, not just the final set."""
    require(isinstance(rows, (list, tuple)) and 1 <= len(rows) <= len(slots), 'invalid career')
    acquired = {}
    for lv, row in enumerate(rows, 1):
        require(len(row) == (6 if lv == 1 else 2), 'missing or extra ordinary acquisition')
        for pos, entry in enumerate(row):
            name = entry['spell']
            require(type(entry['level']) is int and entry['level'] == lv and
                    type(entry['position']) is int and entry['position'] == pos, 'wrong acquisition position')
            require(name in ranks and name not in acquired, 'unknown or duplicate acquisition')
            rank = ranks[name]
            require(type(rank) is int and 1 <= rank <= len(slots[lv-1]) and slots[lv-1][rank-1] > 0,
                    'spell beyond rank at acquisition')
            acquired[name] = lv
    return acquired


class Course:
    """Use only in an isolated inputs.full_vocabulary() context."""
    def __init__(self, identity, related, modules, catalog=None):
        import casting_book as cb
        import character_spells as cs
        import recon_cards as recon
        from dpr.resource_matrix.model import spell_data

        require(identity in prints.PRINTS and type(related) is bool, 'unreviewed identity or shelf')
        self.identity = identity
        self.related = related
        self.modules = modules
        self.sources = SelectionSources(catalog)
        self.subject = modules[0][identity]
        path, loc, digest = prints.PRINTS[identity]
        obj, self.subref = self.sources.at(path, loc)
        require(self.subject.obj == obj and self.subref['sha256'] == digest and
                self.subject.cls == 'Wizard' and not self.subject.mapped and
                related in modules[2].paired_shelves(self.subject), 'unverified print or related shelf')
        self.classrow, self.classref = self.sources.class_entry('Wizard','XPHB')
        require(self.classref['sha256'] == prints.HASHES[prints.WIZARD] and
                self.classrow == cb.base_subject('Wizard').obj, 'changed class or rules')
        self.rules = {}
        for number in (15,16,20,27,29):
            row, ref = self.sources.at(prints.WIZARD, f'/classFeature/{number}')
            self.rules[row['name']] = ref
        self.features = {}
        for n in prints.FEATURES[identity]:
            feature, ref = self.sources.at(path, f'/subclassFeature/{n}')
            self.features[feature['name']] = ref
        self.slots = self.classrow['classTableGroups'][1]['rowsSpellProgression']
        self.recon, self.cs, self.cb = recon, cs, cb
        self.db = cs.db(identity, related)
        self.model = spell_data()
        self.records = {}
        self.producers = [pathref(Path(m.__file__), name) for m,name in (
            (cs,'order'), (cb,'legal_list'), (recon,'wizard_book'), (modules[1],'cards'))]
        self.producers.append(pathref(Path(__file__), 'Course'))
        self.ordinary = cb.legal_list(identity,'',False)
        self.options = cs.spell_shelf(identity,'',related)
        self.titles = cb.scope(self.subject,related)
        self.preferred = {n for group in cs.BOOK_CHOICES.values() for n in group}
        # The Biomancy rows are a theme/prioritisation signal only. They
        # never stand in for membership of the selected printing on this list.
        self.theme = tuple((lv,n) for lv,kind,n in cb.grant_rows(identity)
                           if identity == prints.BIOMANCY and kind == 'list')

    def proof(self, name):
        if name in self.records:
            return self.records[name]
        row = self.db.get(name)
        if not row or row['name'] != name:
            return None
        source, detail = self.sources.list_member(row, 'Wizard', 'XPHB', self.model.get(name))
        if not source:
            return None
        hit = self.sources.spell(row)
        if not hit:
            # Optional publications may require an index to search. The
            # membership verifier checked both the exact object and permit.
            if not detail['rule'].startswith('selected-public-print-'):
                return None
            path = source['path']
            pointer = '/'.join(source['pointer'].split('/')[:3])
            hit = self.sources.at(path, pointer)
        if hit[0] != row:
            return None
        evidence = dict(name=name, source=row['source'], rank=row['level'], spellRef=hit[1],
                        authority=source, rule=detail['rule'])
        self.records[name] = evidence
        return evidence

    def learned(self, name, lv):
        p = self.proof(name)
        require(p and 1 <= p['rank'] <= 9 and self.slots[lv-1][p['rank']-1] > 0,
                f'no admissible Wizard acquisition for {name!r} at {lv}')
        return p

    def custom(self, level, book):
        theme = {n for lv,n in self.theme if lv <= level}
        candidates = {**self.options, **{n:self.db[n] for n in theme}}
        cap = self.cb.top(self.slots[level-1])
        for name in self.cs.order(candidates,cap,book_first=True):
            if name in book:
                continue
            if (name in theme or name not in self.ordinary or
                    name in self.preferred and candidates[name]['source'] in self.titles):
                yield name

    def journal(self, sheet, invest, limit):
        """Lock earlier levels even when a later favourite becomes available."""
        require(type(invest) is bool and sheet in self.recon.SHEETS and
                type(limit) is int and 1 <= limit <= 20, 'invalid course')
        book, rows, selected, rejected = set(), [], [], []
        protected = set().union(*self.recon.wizard_extra(20,sheet))
        for level in range(1,limit+1):
            prior = self.recon.wizard_book(level-1,sheet) if level > 1 else ()
            default = self.recon.wizard_book(level,sheet)
            require(default[:len(prior)] == prior, 'baseline retroactively changed')
            row = []
            for position, name in enumerate(default[len(prior):]):
                choice, reason = name, 'baseline'
                if level == 2 and sheet == '侦察卡' and name == 'Feather Fall':
                    choice, reason = BARBS, 'scout'
                row.append(dict(level=level, position=position, original=name, spell=choice, reason=reason))
            current = book | {p['spell'] for p in row}
            if invest and level >= 3 and len(selected) < 1 + int(level >= 9):
                for name in self.custom(level,current):
                    if not self.proof(name):
                        rejected.append(dict(level=level,spell=name,reason='unverified-printed-list'))
                        continue
                    # Invest only out of this level's two research choices.
                    # Keep the original preparation priorities when possible.
                    desired = list(self.recon.prepared('Wizard',level,sheet))
                    keep = set(desired[:-1]) | protected
                    drop = next((p for p in reversed(row) if p['spell'] not in keep),None)
                    if drop is None:
                        break
                    current.remove(drop['spell'])
                    drop.update(spell=name,reason='publication-investment')
                    current.add(name)
                    selected.append(name)
                    break
            for entry in row:
                grant = self.learned(entry['spell'],level)
                entry['uid'] = entry['spell']+'|'+grant['source']
            rows.append(row)
            book = current
        acquired = verify_journal(rows,self.slots,{n:v['rank'] for n,v in self.records.items()})
        require(set(acquired) == book, 'book differs from its journal')
        return dict(rows=rows, acquired=acquired, investments=selected, rejected=rejected)

    def feat(self, card):
        """Use the actual ASI purchase. Its preparations do not buy book positions."""
        if not card.feat_at:
            return {}
        level = card.feat_at
        require(type(level) is int and level in (4,8,12,16) and level <= card.lv and
                f'塑能{level}' in card.variant and
                (level != 4 or not (card.book_feat or getattr(card,'paid',None))),
                'unproved or double-spent feat position')
        rule, ref = self.sources.at(prints.FEATS, '/feat/112')
        require(ref['sha256']==prints.HASHES[prints.FEATS] and rule['source']=='AU' and
                rule['name']=='Evocation Adept', 'unverified feat')
        slots = self.slots[card.lv-1]
        dedicated = {}
        for token, entries in rule['additionalSpells'][0]['prepared'].items():
            rank = int(token[1:])
            if slots[rank-1]:
                for uid in entries:
                    name, = (n for n,rec in self.db.items()
                             if (n+'|'+rec['source']).casefold()==uid.casefold())
                    spell = self.learned(name,card.lv)
                    require(spell['rank']==rank,'mismatched Evocation Adept printing')
                    dedicated[name]=dict(feat=ref,paidAt=level,unlock=max(level,2*rank-1))
        return dedicated

    def opening(self, card):
        """Rebuild ordinary, always, limited-use, ritual and replacement sources."""
        lv, sheet = card.lv,card.sheet
        require(card.cls=='Wizard' and card.key==self.identity and card.related is self.related
                and card.branch==0 and card.mode=='' and 3<=lv<=20, 'wrong published selection')
        journal=self.journal(sheet,card.invest,lv)
        book=set(journal['acquired'])
        # The printed gift exists even though these two courses already
        # learned the spell at level 1. It cannot refund a prior acquisition.
        extras={}
        if self.identity==prints.MISSILES:
            require(journal['acquired'].get(MISSILE)==1 and
                    self.proof(MISSILE)['source']=='XPHB','missing apprentice spell')
            extras[MISSILE]=dict(level=3, rule=self.features['Magic Missile Savant'],
                                 alreadyAcquired=True, freeUses=max(1,card.stat('int')),
                                 shortRestRecovery=1,longRestRecovery='all',alwaysPrepared=False)
        mastery, signature = self.recon.wizard_extra(lv,sheet)
        require(set(mastery+signature)<=book, 'absent high-level book selection')
        for rank,n in enumerate(mastery,1):
            require(journal['acquired'][n]<=18 and self.db[n]['level']==rank and
                    self.db[n]['time']==[dict(number=1,unit='action')], 'invalid mastery selection')
        for n in signature:
            require(self.db[n]['level']==3,'invalid signature rank')
        feat = self.feat(card)
        always=set(feat).union(mastery,signature)
        wanted=list(self.recon.prepared('Wizard',lv,sheet))
        if sheet=='侦察卡':
            wanted=[BARBS if n=='Feather Fall' else n for n in wanted]
        # Every fallback is selected from the actual permanent book. Rejected
        # investment candidates do not cost a slot or erase a preparation.
        cap=self.classrow['preparedSpellsProgression'][lv-1]
        preferred=journal['investments']+wanted+list(journal['acquired'])
        ordinary=list(dict.fromkeys(n for n in preferred if n in book and n not in always))[:cap]
        require(len(ordinary)==cap, 'not enough real positions to prepare')
        cantrips=sorted(card.sheet_data[5])
        require(len(cantrips)==self.classrow['cantripProgression'][lv-1] and
                all(self.proof(n) and self.proof(n)['rank']==0 for n in cantrips),
                'invalid original cantrip print or count')
        rituals=sorted(n for n in book if self.db[n].get('meta',{}).get('ritual') is True)
        rules=dict(self.rules)
        if lv<20:rules.pop('Signature Spells')
        if lv<18:rules.pop('Spell Mastery')
        if lv<5:rules.pop('Memorize Spell')
        return dict(edition=EDITION,identity=self.identity,level=lv,sheet=sheet,invest=card.invest,
                    related=self.related,variant=card.variant,featAt=card.feat_at,journal=journal,
                    choices=ordinary,always=sorted(always),feat=feat,mastery=list(mastery),
                    signature=list(signature),ritual=rituals,cantrips=cantrips,gifts=extras,
                    book=sorted(book),shortBook=sorted(book) if lv>=5 else [],longBook=sorted(book),
                    ruleRefs=rules,classRef=self.classref,subjectRef=self.subref,
                    spells={n:self.proof(n) for n in sorted(book.union(cantrips,always))},
                    capacity=cap,rankingEligible=False,producerRefs=self.producers)

    def validate(self, card, receipt):
        """Compare to a fresh decision, including proof identities and chronology."""
        require(digest(receipt)==digest(self.opening(card)), 'changed selection or source receipt')
        return True
