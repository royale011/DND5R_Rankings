"""Read-only receipts for feat origins on original official XPHB Subject profiles."""
from collections import defaultdict
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
import re
import sys

from strength.resources import Catalog, cold_cards
from strength.resources.schema import pack

from . import inputs, supplemental_grants as rules
from .access_evidence import sha
from .card_evidence import AccessSources
from .source_access import stamp
from .source_inheritance import BindingGap

DROPS = '5etools-homebrew/collection/D&D Beyond; D&D Beyond Drops.json'
DROPS_SHA = 'c9e023ca8a9b40a0027742988bcc8531b682992632b5fe3de4b5a7adbc298cae'
THIRDS = {'Fighter/Eldritch Knight/XPHB', 'Rogue/Arcane Trickster/XPHB',
          'Monk/Warrior of the Mystic Arts/AU'}
FEY = 'Fey Pact'
FEY_BASIS = 'fey-pact-cantrip'
SOURCE_ERROR = (BindingGap, FileNotFoundError, KeyError, IndexError)


@dataclass
class Return:
    card: object
    raw: dict
    fey_choices: frozenset
    paid_from: object = None


class ColdTrace:
    """Join by live object through payment, annotation and the real packed family key."""
    def __init__(self, modules):
        trial, purchases = modules[2].inputs, modules[3]
        self.profile = trial.profile.__code__
        self.paid = purchases.paired_profile.__code__
        self.paid_access = purchases.Paid.base_access.__code__
        self.normal = modules[5].__code__
        self.raw = {}
        self.fey = defaultdict(set)
        self.candidates = []

    def observe(self, frame, event, value):
        if event != 'return' or value is None:
            return
        code = frame.f_code
        if code is self.profile:
            # Keep the raw dictionary live so ids cannot be reused.
            self.raw[id(value)] = Return(frame.f_locals['c'], value, frozenset(self.fey.pop(frame, ())))
        elif code is self.paid_access and value == '契约戏法':
            parent = frame.f_back
            if parent and parent.f_code is self.profile and not frame.f_locals['ritual']:
                self.fey[parent].add(frame.f_locals['name'])
        elif code is self.paid:
            hit = self.raw.get(id(value))
            if hit and hit.card is frame.f_locals['alt']:
                hit.paid_from = frame.f_locals['c']
        elif code is self.normal:
            parent = frame.f_back
            if parent and parent.f_code is cold_cards.options.__code__:
                local = parent.f_locals
                opts, raw = local['opts'], local['raw']
                if not self.candidates or self.candidates[-1][0] is not opts:
                    self.candidates.append((opts, float(local['w']), []))
                self.candidates[-1][2].append((raw, self.raw.get(id(raw)), pack(value)))

    def produce(self, identity, level, **kwargs):
        if sys.getprofile() is not None:
            raise BindingGap('cannot bind cold returns while another profiler is active')
        sys.setprofile(self.observe)
        try:
            return inputs.produce(identity, level, **kwargs)
        finally:
            sys.setprofile(None)

    def families(self, packet):
        families = {}
        for opts, weight, entries in self.candidates:
            if len(opts) != len(entries) or any(a is not b[0] for a, b in zip(opts, entries)):
                raise BindingGap('incomplete original candidate trace')
            key = tuple(dict.fromkeys(sig for _, _, sig in entries))
            previous, traces = families.setdefault(key, (0.0, defaultdict(list)))
            for _, hit, sig in entries:
                traces[sig].append(hit)
            families[key] = previous + weight, traces
        expected = [(tuple(map(pack, g['alternatives'])), g['weight']) for g in packet['profiles']]
        if expected != [(key, weight) for key, (weight, _) in families.items()]:
            raise BindingGap('cold family order, deduplication or weights did not bind')
        return [[families[key][1][sig] for sig in key] for key, _ in expected]


def _slots(public, record, level, third):
    field = 'subclassTableGroups' if third else 'classTableGroups'
    matches = []
    for i, group in enumerate(record.value.get(field, ())):
        labels = group.get('colLabels', [])
        if 'rowsSpellProgression' in group and len(group['rowsSpellProgression']) >= level:
            table = 'rowsSpellProgression'
            row = group[table][level - 1]
            if (not isinstance(row, list) or not 1 <= len(labels) == len(row) <= 9 or
                    not all(label.startswith(f'{{@filter {rank}|spells|level={rank}|')
                            for rank, label in enumerate(labels, 1))):
                continue
        elif (not third and record.value['name'] == 'Warlock' and labels[-2:] == ['Spell Slots', 'Slot Level']
              and len(group.get('rows', ())) >= level and len(group['rows'][level - 1]) == len(labels)):
            table = 'rows'
            count, rank = group[table][level - 1][-2:]
            if type(rank) is not int or not 1 <= rank <= 5:
                continue
            # Cold Pact Magic has five columns; the book records one rank and count.
            row = [0] * (rank - 1) + [count] + [0] * (5 - rank)
        else:
            continue
        if all(type(n) is int and n >= 0 for n in row):
            matches.append((tuple(row), record.ref_at(public, field, i, table, level - 1)))
    return matches[0] if len(matches) == 1 else ((), None)


def _adept_rows(public):
    feat, ref = public.at(rules.FEATS, '/feat/112')
    book, book_ref = public.at(rules.DATA + '/book/book-au.json', '/bookData/0/data/1/entries/4/entries/4/entries/6')
    if (ref['sha256'] != rules.ADEPT_HASH or (feat['name'], feat['source'], feat['category']) !=
            ('Evocation Adept', 'AU', 'G') or feat['prerequisite'] != [{'level': 4, 'spellcasting2020': True}]
            or book != dict(type='statblock', tag='feat', name='Evocation Adept', source='AU', page=30)):
        raise BindingGap('unverified AU feat printing, prerequisite or book entry')
    rows = []
    for i, (printed_rank, text) in enumerate(feat['entries'][3]['rows']):
        rank = int(printed_rank)
        name, source = re.fullmatch(r'\{@spell ([^|}]+)\|([^}]+)\}', text).groups()
        uid, uid_ref = public.at(rules.FEATS, f'/feat/112/additionalSpells/0/prepared/s{rank}/0')
        if rules._spell_uid(uid) != (name.casefold(), source.casefold()):
            raise BindingGap('typed AU grant disagrees with printed row')
        rows.append((name, source, rank, dict(sourceRef=ref, bookRef=book_ref, uidRef=uid_ref,
                                             rowRef=public.at(rules.FEATS, f'/feat/112/entries/3/rows/{i}')[1])))
    return rows


def _fey_rows(public):
    feat, ref = public.at(DROPS, '/feat/1')
    background, cost = public.at(DROPS, '/background/0')
    publisher, edition = public.at(DROPS, '/_meta/sources/0')
    if (ref['sha256'] != DROPS_SHA or publisher.get('authors') != ['D&D Beyond'] or
            (feat['name'], feat['source'], feat['category']) != (FEY, 'DnDBeyondDrops', 'PPact') or
            (background['name'], background['source']) != ('Pact Seeker', 'DnDBeyondDrops') or
            background['feats'] != [{'anyFromCategory': {'category': ['PPact']}}] or
            not any(rule.get('choose', {}).get('weighted') == {'from': ['con', 'int', 'cha'], 'weights': [2, 1]}
                    for rule in background['ability']) or feat['prerequisite'] != [{'exclusiveFeatCategory': ['PPact']}]):
        raise BindingGap('unverified Fey Pact or Pact Seeker printing')
    result = []
    for i, name in enumerate(('Druidcraft', 'Guidance')):
        obj, uid = public.at(DROPS, f'/feat/1/additionalSpells/0/known/_/{i}')
        if obj != ('druidcraft|xphb#c' if i == 0 else {'choose': 'level=0|school=D;E'}):
            raise BindingGap('Fey Cantrips rules changed')
        result.append((name, 'XPHB', 0, dict(sourceRef=ref, backgroundRef=cost, publisherRef=edition,
                                            uidRef=uid, rowRef=public.at(DROPS, '/feat/1/entries/2')[1])))
    return result


def _paid_history(hit, basis, level, slots, casting, opportunities):
    c = hit.card
    at = c.feat_at if basis == rules.BASIS else 1
    payment = getattr(c, 'paid', '')
    proof = dict(acquiredAt=at, variant=c.variant, branch=c.branch, mode=c.mode, invest=c.invest,
                 otherPaidFeat=payment, raw_profile_sha256=stamp(hit.raw))
    if basis == rules.BASIS:
        if (type(at) is not int or not 4 <= at <= level or re.findall(r'塑能(\d+)', c.variant) != [str(at)] or
                at == 4 and payment not in ('', FEY)):
            raise BindingGap('unproved or occupied general feat opportunity')
        feats = [ref for lv, ref in opportunities if lv == at]
        features = [ref for lv, ref in casting if lv <= at]
        if (len(feats) != 1 or len(features) != 1 or not any(slots[at][0]) or
                any(not slots[lv][1] for lv in range(at, level + 1))):
            raise BindingGap('printed feat opportunity, prerequisite or slot progression unproved')
        proof.update(opportunityRef=feats[0], prerequisiteRef=features[0], acquisitionSlotRowRef=slots[at][1])
    else:
        old = hit.paid_from
        if (old is None or old is c or getattr(old, 'paid', '') or payment != FEY or c.cls != 'Bard' or
                hit.raw.get('paidFeat') != FEY or not {'Guidance', 'Druidcraft'} <= hit.fey_choices or
                any(getattr(c, k) != getattr(old, k) for k in ('key', 'lv', 'stock', 'window', 'variant', 'branch', 'mode', 'invest'))):
            raise BindingGap('no original paid background exchange proving the selected Pact cantrips')
        proof.update(cost='background-exchange', selectedCantrips=sorted(hit.fey_choices))
    return proof


def _audit(public, trial, subject, base, packet, p, histories, producers):
    key, level, window, stock = (packet[k] for k in ('identity', 'level', 'window', 'stock'))
    accepted, unresolved = {}, []
    if (p.get('publication') or p['level'] != level or not histories or any(
            h is None or not isinstance(h.card, trial.Subject) or h.card.key != key or h.card.cls != p['cls'] or
            (h.card.lv, h.card.window, h.card.stock) != (level, trial.WINDOWS[window], trial.PRIMARY[stock]) or
            bool(h.card.feat_at) != p.get('evocation') or
            getattr(h.card, 'paid', '') != p.get('paidFeat', '') for h in histories)):
        return accepted, [dict(basis='cold-receipt', reason='not all original Subject histories bound')]
    has_adept = p['evocation'] is True
    has_fey = p.get('paidFeat') == FEY
    if p.get('paidFeat', '') not in ('', FEY, 'Tactical Combatant'):
        unresolved.append(dict(basis='paid-feat', reason='unreviewed paid feat'))
    for active, basis, browse in ((has_adept, rules.BASIS, _adept_rows), (has_fey, FEY_BASIS, _fey_rows)):
        if not active:
            continue
        try:
            rows = browse(public)
            slots, casting, opportunities = {}, [], []
            if basis == rules.BASIS:
                third = key in THIRDS
                caster = subject if third else base
                if third and (caster.value.get('casterProgression')!='1/3' or
                              caster.value['classSource']!='XPHB' or
                              key=='Monk/Warrior of the Mystic Arts/AU' and
                              caster.raw_ref['sha256']!='cadfc1b35e4fa44a11cc2a0bc054a139e4f1262ba8a7acb3b806783d3db7c8fb'):
                    raise BindingGap('unreviewed third-caster progression')
                slots = {lv: _slots(public, caster, lv, third) for lv in range(3 if third else 1, level + 1)}
                if not slots[level][1] or tuple(p['slots']) != slots[level][0]:
                    raise BindingGap('current slots do not match the printed table')
                casting = [(r['level'], ref) for r, ref in rules._feature_rows(public, caster, subclass=third)
                           if r['source'] == caster.value['source'] and r['name'] in ('Spellcasting', 'Pact Magic')]
                opportunities = [(r['level'], ref) for r, ref in rules._feature_rows(public, base)
                                 if r['source'] == 'XPHB' and r['name'] == 'Ability Score Improvement' and
                                 'of your choice for which you qualify' in str(r['entries'])]
            receipts = [_paid_history(h, basis, level, slots, casting, opportunities) for h in histories]
        except SOURCE_ERROR as exc:
            unresolved.append(dict(basis=basis, reason=str(exc) if isinstance(exc, BindingGap) else 'missing printed rule evidence'))
            continue
        for name, source, rank, refs in rows:
            if name not in p['known']:
                continue
            try:
                spell = trial.SPELL.get(name)
                printing = public.spell(spell) if spell and (spell['name'], spell['source'], spell['level']) == (name, source, rank) else None
                if (not printing or printing[0] != spell or
                        basis == FEY_BASIS and name == 'Guidance' and spell['school'] not in ('D', 'E')):
                    raise BindingGap('original selected spell printing or school unproved')
                if not all(name in h.raw['known'] for h in histories):
                    raise BindingGap('not present before normalization in every history')
                unlocks = {}
                for receipt in receipts:
                    at = receipt['acquiredAt']
                    first = (next((lv for lv in range(at, level + 1) if any(slots[lv][0][rank - 1:])), None)
                             if rank else at)
                    if first is None:
                        raise BindingGap('known spell is not yet unlocked by this feat')
                    item = dict(receipt, firstLevel=first, slotRowRef=slots[first][1] if rank else None)
                    unlocks.setdefault(stamp(item), item)
                firsts = sorted({h['firstLevel'] for h in unlocks.values()})
                accepted[name] = dict(basis=basis, **refs, spellRef=printing[1], subjectRef=subject.raw_ref,
                                      classRef=base.raw_ref, rank=rank, firstLevels=firsts,
                                      firstLevel=firsts[0] if len(firsts) == 1 else None,
                                      currentSlotRowRef=slots[level][1] if rank else None,
                                      histories=list(unlocks.values()), producers=producers)
            except SOURCE_ERROR as exc:
                unresolved.append(dict(basis=basis, resource=name,
                                       reason=str(exc) if isinstance(exc, BindingGap) else 'missing spell printing evidence'))
    return accepted, unresolved


def eligible(identity,modules):
    subject=modules[0].get(identity)
    return bool(subject and not subject.base and not subject.mapped and
                subject.group in ('官方','EGW对照','Plane Shift 出版对照') and
                subject.obj.get('classSource')=='XPHB' and
                modules[2].inputs.SUBJECTS.get(identity)==subject.cls)


def review(identity, level, *, index=None):
    """Review the original same-shelf, uninvested (window 0, stock 0) input."""
    return review_at(identity, level, index=index)


def review_at(identity, level, *, index=None, window=0, stock=0, paid=False):
    """Review another actual window/stock or the independently costed cold input."""
    out = dict(identity=identity, level=level, window=window, stock=stock, paid=paid,
               input_sha256=None, status='unproved', options=[])
    with inputs.full_vocabulary() as modules:
        s = modules[0].get(identity)
        trial = modules[2].inputs
        if not eligible(identity,modules) or type(level) is not int or not 1 <= level <= s.limit:
            return dict(out, reason='not an eligible official XPHB Subject and career level')
        trace = ColdTrace(modules)
        if paid is True and s.cls not in modules[3].SHARES:
            return dict(out, reason='no costed cold alternative for this class')
        import casting_book
        base_subject = casting_book.base_subject(s.cls)
        producer = {role: sha(Path(m.__file__).read_bytes()) for role, m in
                    [('cold', cold_cards), ('profile', trial), ('cost', modules[3]), ('input', inputs),
                     ('subject', sys.modules[trial.Subject.__module__]), ('base', sys.modules[trial.Card.__module__]),
                     ('annotation', sys.modules[modules[4].__module__]), ('normalization', sys.modules[modules[5].__module__])]}
    with (Catalog(index) if index is not None else nullcontext()) as catalog:
        if catalog is not None and not catalog.admitted_identity(identity):
            return dict(out, reason='identity not admitted by the selected index')
        public = AccessSources(catalog)
        try:
            subject, base = public.subject(s), public.subject(base_subject)
            if (base.steps or subject.value!=s.obj or subject.value.get('source') != s.source or
                    subject.value.get('className') != s.cls or subject.value.get('classSource') != 'XPHB' or
                    (base.value.get('name'), base.value.get('source')) != (s.cls, 'XPHB')):
                raise BindingGap('not a verified subclass on this XPHB base')
            # The cost and slot table come from the actual class. A subclass
            # overlay must retain its own source and field-level ancestry.
            out.update(subjectRef=subject.raw_ref,composition=subject.evidence(),baseRef=base.raw_ref)
            packet = trace.produce(identity, level, window=window, stock=stock, paid=paid)
            original = stamp(packet)
            out['input_sha256'] = original
            families = trace.families(packet)
        except SOURCE_ERROR as exc:
            return dict(out, reason=str(exc) if isinstance(exc, BindingGap) else 'missing original source evidence')
        for i, group in enumerate(packet['profiles']):
            for j, p in enumerate(group['alternatives']):
                accepted, unresolved = _audit(public, trial, subject, base, packet, p, families[i][j], producer)
                out['options'].append(dict(family=i, alternative=j, profile_sha256=stamp(p),
                                           accepted=accepted, unresolved=unresolved))
        if stamp(packet) != original:
            raise RuntimeError('receipt changed the original input')
    if all(not option['unresolved'] for option in out['options']):
        out['status'] = 'reviewed'
    return out
