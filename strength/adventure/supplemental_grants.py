"""Opt-in grant provenance for ordinary publication cards, not casting authority."""
from __future__ import annotations

from collections import defaultdict
from copy import copy, deepcopy
import re

from .access_evidence import DATA, PublicSources, pathref
from .card_evidence import CardWitnesses, signature
from .source_access import stamp
from .source_inheritance import BindingGap

FEATS = DATA + '/feats.json'
ADEPT_HASH = '7463fcbe9d5f3d01428b6c3433186c6b5c405d0187d976de2c081f9edcd5fbc2'
SHEET_FIELDS = ('chosen', 'always', 'free', 'expanded', 'book', 'cantrips', 'onceSlot')
BASIS = 'evocation-adept-always'


class PublicationWitnesses(CardWitnesses):
    """Track the actual normal() -> raw_profile -> pack path, including ties."""

    def __init__(self, identity, modules):
        super().__init__(identity, modules)
        prepare = modules[2]
        self.raw_code = prepare.raw_profile.__code__
        self.normal_code = prepare.normal.__wrapped__.__code__
        self.raw_ref = pathref(self.raw_code.co_filename, 'raw_profile')
        self.pack_ref = pathref(self.options_code.co_filename, 'options:pack')
        self.normal_ref = pathref(self.normal_code.co_filename, 'normal')
        self.normal = {}
        self.publication_raw = {}
        self.publication_final = defaultdict(list)

    def observe(self, frame, event, result):
        code, parent = frame.f_code, frame.f_back
        if (event == 'return' and code is self.normal_code and parent is not None and
                parent.f_code is self.raw_code and isinstance(result, dict)):
            env = frame.f_locals
            if parent.f_locals['c'].key == self.identity:
                key = tuple(env[k] for k in ('cls', 'lv', 'variant', 'window', 'stock'))
                self.normal[key] = (result.get('evocation') is True, stamp(result))
        elif event == 'return' and code is self.raw_code and isinstance(result, dict):
            card = frame.f_locals['c']
            if card.key == self.identity and not card.source.mapped:
                from casting_book import branches
                env = frame.f_locals
                groups = card.sheet_data
                if (tuple(groups[0]) == tuple(env['chosen']) and set(groups[4]) == set(env['book']) and
                        set(env['added']) == set().union(*(groups[i] for i in (1, 2, 5, 6)))):
                    sheet = {k: sorted(v) for k, v in zip(SHEET_FIELDS, groups)}
                    sheet.update(branch=branches(card.source)[card.branch], mode=card.mode,
                                 related=card.related, invest=card.invest, producer=self.raw_ref)
                    key = (card.cls, card.lv, card.variant, card.window, card.stock)
                    inherited, normal_sha = self.normal.get(key, (False, None))
                    feat = dict(acquiredAt=card.feat_at, variant=card.variant,
                                occupiedAt4=bool(result['publication']['feat']), otherFeat=result.get('paidFeat', ''),
                                inheritedEvocation=inherited, normalProfileSha256=normal_sha)
                    self.publication_raw[id(result)] = result, sheet, feat
        elif (event == 'call' and code is self.pack_code and parent is not None and
                parent.f_code is self.options_code and 'rr' in parent.f_locals):
            env = parent.f_locals
            raw, final = env['raw'], env['rr']
            if final.get('publication'):
                link = self.publication_raw.get(id(raw))
                receipt = None
                if link and link[0] is raw:
                    _, sheet, feat = link
                    fields = ('cls', 'short', 'level', 'known', 'releasable', 'slots', 'evocation', 'paidFeat')
                    pub_fields = ('source', 'form', 'patron', 'loadout', 'feat', 'innateKnown', 'cantrip')
                    # A normalization that changes the spell/identity lanes
                    # needs its own adapter rather than a coverage comparison.
                    if all(raw.get(k) == final.get(k) for k in fields) and all(
                            raw['publication'].get(k) == final['publication'].get(k) for k in pub_fields):
                        receipt = (sheet, feat)
                self.publication_final[signature(final)].append(receipt)
        super().observe(frame, event, result)

    def _bound(self, profile):
        hits = self.publication_final.get(signature(profile), ())
        return hits if hits and all(hit is not None for hit in hits) else ()

    def find(self, profile):
        if not profile.get('publication'):
            return super().find(profile)
        hits = self._bound(profile)
        if hits and all(sheet == hits[0][0] for sheet, _ in hits):
            return hits[0][0]
        return None

    def publication_selection(self, profile):
        hits = self._bound(profile)
        if not hits:
            return None
        return dict(histories=[feat for _, feat in hits], rawProducer=self.raw_ref,
                    producer=self.pack_ref, inheritedProducer=self.normal_ref)


def _walk(value):
    yield value
    if isinstance(value, dict) and 'entries' in value:
        yield from _walk(value['entries'])
    elif isinstance(value, list):
        for entry in value:
            yield from _walk(entry)


def _uid(value, subclass):
    section = 'subclassFeature' if subclass else 'classFeature'
    if isinstance(value, dict):
        value = value.get(section)
    if not isinstance(value, str):
        return ()
    bits = value.split('|')
    size = 6 if subclass else 4
    if len(bits) not in (size, size + 1) or not bits[size - 1].isdecimal():
        return ()
    bits[2] = bits[2] or 'PHB'
    if subclass:
        bits[4] = bits[4] or bits[2]
    default = bits[4] if subclass else bits[2]
    if len(bits) == size:
        bits.append(default)
    bits[-1] = bits[-1] or default
    return tuple(v.casefold() for v in bits)


def _feature_rows(public, record, subclass=False):
    """Follow only exact reachable UIDs; do not search same-name siblings."""
    section = 'subclassFeature' if subclass else 'classFeature'
    owner, path = record.value, record.raw_ref['path']
    _, doc = public.reader.read_file(path)
    index = defaultdict(list)
    for i, row in enumerate(doc.get(section, ())):
        cls_src = row.get('classSource') or 'PHB'
        key = [row['name'], row['className'], cls_src]
        if subclass:
            key += [row['subclassShortName'], row.get('subclassSource') or cls_src]
        key += [str(row['level']), row['source']]
        index[tuple(x.casefold() for x in key)].append(i)
    todo = list(owner.get(section + 's', ()))
    seen = set()
    while todo:
        uid = _uid(todo.pop(0), subclass)
        if not uid or uid in seen or len(index[uid]) != 1:
            continue
        seen.add(uid)
        if subclass:
            if (uid[1], uid[3], uid[4]) != tuple(owner[k].casefold()
                                                for k in ('className', 'shortName', 'source')):
                continue
        elif (uid[1], uid[2]) != (owner['name'].casefold(), owner['source'].casefold()):
            continue
        row, ref = public.at(path, f'/{section}/{index[uid][0]}')
        # A copied *feature* needs its own verified lineage. A verified copy
        # of a subject alone is not evidence for a same-name granting feature.
        if '_copy' in row or not row.get('entries'):
            continue
        yield row, ref
        todo.extend(node[section] for node in _walk(row['entries']) if isinstance(node, dict)
                    and node.get('type') == 'ref' + section[0].upper() + section[1:] and section in node)


def _slots(public, base, level):
    """Exact printed slot rows, including Pact Magic. No generic progression."""
    rows = []
    for i, group in enumerate(base.value.get('classTableGroups', ())):
        labels = group.get('colLabels', ())
        if 'rowsSpellProgression' in group:
            field = 'rowsSpellProgression'
            if len(group[field]) < level:
                continue
            data = group[field][level - 1]
            if (not isinstance(data, list) or not 1 <= len(data) <= 9 or len(data) != len(labels) or
                    not all(type(v) is int and v >= 0 for v in data)):
                continue
            rank = max((j for j, n in enumerate(data, 1) if n), default=0)
        elif base.value['name'] == 'Warlock' and {'Spell Slots', 'Slot Level'} <= set(labels):
            field = 'rows'
            if len(group.get(field, ())) < level or len(group[field][level - 1]) != len(labels):
                continue
            data = group[field][level - 1]
            count, slot = (data[labels.index(k)] for k in ('Spell Slots', 'Slot Level'))
            if type(count) is not int or count < 0 or type(slot) is not int or not 1 <= slot <= 5:
                continue
            rank = slot if count else 0
        else:
            continue
        rows.append((rank, base.ref_at(public, 'classTableGroups', i, field, level - 1)))
    return rows[0] if len(rows) == 1 else (None, None)


def _spell_uid(uid):
    if not isinstance(uid, str) or not re.fullmatch(r'[^|#={}]+(?:\|[^|#={}]+)?', uid):
        return None
    spell, _, source = uid.partition('|')
    return spell.casefold(), (source or 'PHB').casefold()


def _table_rows(public, row, ref, owner):
    """Only literal class-level rows explicitly declared always prepared."""
    intro = row['entries'][0] if isinstance(row['entries'][0], str) else ''
    match = re.fullmatch(r'(?:[^.]+ ensures you always have certain spells ready\. )?When you reach a '
                         + re.escape(owner) + r' level specified in the ([^.]+) table, you thereafter always have the listed spells prepared\.', intro)
    if not match:
        return
    tables = [(i, n) for i, n in enumerate(row['entries']) if isinstance(n, dict) and n.get('type') == 'table'
              and n.get('caption', row['name']) == match[1]]
    if len(tables) != 1:
        return
    i, node = tables[0]
    if node.get('colLabels') not in ([owner + ' Level', 'Spells'], [owner + ' Level', 'Prepared Spells']):
        return
    # Asterisks accepted only for the FRHoF table's Divination-school marker.
    divination = node.get('footnotes') == ['*Spell of the Divination school'] and row['source'] == 'FRHoF'
    if node.get('footnotes') and not divination:
        return
    parsed = []
    for j, cells in enumerate(node.get('rows', ())):
        if not isinstance(cells, list) or len(cells) != 2 or not all(isinstance(x, str) for x in cells) or not re.fullmatch(r'[1-9]\d?', cells[0]):
            return
        tags = re.findall(r'\{@spell ([^}]+)\}', cells[1])
        if (not tags or any(not _spell_uid(uid) for uid in tags) or
                re.sub(r'\{@spell [^}]+\}|[\s,' + ('*' if divination else '') + ']', '', cells[1])):
            return
        parsed += [(uid, int(cells[0]), f"{ref['pointer']}/entries/{i}/rows/{j}/1") for uid in tags]
    for uid, first, loc in parsed:
        yield uid, first, public.at(ref['path'], loc)[1]


def _at_ref(public, ref):
    obj, raw = public.at(ref['path'], ref['pointer'])
    if ref != raw:
        raise BindingGap('source pointer/hash differs from current public RAW')
    return obj


def _vestige(public, subject, features, branch):
    """Vestige Spells adopts one XPHB Cleric domain table, not its siblings."""
    positions = {'Life Domain': (38, 213), 'Light Domain': (39, 218),
                 'Trickery Domain': (40, 226), 'War Domain': (41, 231)}
    if branch not in positions:
        return ()
    path = DATA + '/class/class-cleric.json'
    i, j = positions[branch]
    domain, domain_ref = public.at(path, f'/subclass/{i}')
    table, table_ref = public.at(path, f'/subclassFeature/{j}')
    if ((domain['name'], domain['source'], domain['classSource']) != (branch, 'XPHB', 'XPHB') or
            (table['name'], table['subclassShortName'], table['subclassSource']) !=
            (branch + ' Spells', domain['shortName'], 'XPHB')):
        return ()
    for row, ref in features:
        if (row['name'], row['source'], row['level']) != ('Vestige Spells', 'AU', 3):
            continue
        text = row['entries'][0]
        if (f'{{@class Cleric|XPHB|{domain["shortName"]}|{domain["shortName"]}}}' not in text or
                'When you reach a Warlock level equal to a Cleric level listed on the Domain Spells table for the domain you have chosen, you thereafter always have the listed spells prepared.' not in text):
            continue
        groups = [(k, group) for k, group in enumerate(subject.value.get('additionalSpells', ()))
                  if group.get('name') == branch]
        if len(groups) != 1:
            return ()
        k, group = groups[0]
        proven = []
        for uid, first, entry in _table_rows(public, table, table_ref, 'Cleric'):
            matches = [idx for idx, u in enumerate(group.get('prepared', {}).get(str(first), ()))
                       if _spell_uid(uid) == _spell_uid(u)]
            if len(matches) == 1:
                typed = subject.ref_at(public, 'additionalSpells', k, 'prepared', str(first), matches[0])
                proven.append((uid, max(row['level'], first), ref, dict(rowRef=entry, domainRef=domain_ref,
                                 domainFeatureRef=table_ref, uidRef=typed)))
        return proven
    return ()


# Unconditional preparations only. Limited slot-free uses are separate routes.
INTRINSIC = {
    'Bard': {'Words of Creation': ('Power Word Heal', 'Power Word Kill')},
    'Druid': {'Druidic': ('Speak with Animals',)},
    'Paladin': {"Paladin's Smite": ('Divine Smite',), 'Faithful Steed': ('Find Steed',)},
    'Ranger': {'Favored Enemy': ("Hunter's Mark",)},
    'Warlock': {'Contact Patron': ('Contact Other Plane',)},
}


def _adept(public, base, features, level, selection, profile, unresolved):
    if not selection or not selection.get('histories'):
        unresolved(BASIS, 'no feat selection receipt for this exact publication alternative')
        return
    feat, ref = public.at(FEATS, '/feat/112')
    if (ref['sha256'] != ADEPT_HASH or (feat['name'], feat['source']) != ('Evocation Adept', 'AU') or
            feat.get('prerequisite') != [{'level': 4, 'spellcasting2020': True}]):
        unresolved(BASIS, 'unverified AU feat printing or prerequisite')
        return
    book_entry, book_ref = public.at(DATA + '/book/book-au.json', '/bookData/0/data/1/entries/4/entries/4/entries/6')
    if book_entry != {'type': 'statblock', 'tag': 'feat', 'name': 'Evocation Adept', 'source': 'AU', 'page': 30}:
        unresolved(BASIS, 'unverified AU book entry')
        return
    casting = [(r['level'], src) for r, src in features if r['name'] in ('Spellcasting', 'Pact Magic')
               and r['source'] in ('XPHB', 'EFA')]
    slot_rows = {lv: _slots(public, base, lv) for lv in range(1, level + 1)}
    histories = []
    for item in selection['histories']:
        at = item.get('acquiredAt')
        variant = item.get('variant', '')
        receipt_sha = item.get('normalProfileSha256')
        if (type(at) is not int or not 4 <= at <= level or item.get('inheritedEvocation') is not True or
                not isinstance(receipt_sha, str) or not re.fullmatch('[0-9a-f]{64}', receipt_sha) or
                not isinstance(variant, str) or re.findall(r'塑能(\d+)', variant) != [str(at)] or
                (at == 4 and (item.get('occupiedAt4') or item.get('otherFeat') or
                               profile['publication'].get('feat') or profile.get('paidFeat')))):
            unresolved(BASIS, 'an original history did not pay for an eligible feat at that level')
            return
        opportunities = [src for r, src in features if r['level'] == at and r['name'] == 'Ability Score Improvement'
                         and r['source'] in ('XPHB', 'EFA') and 'of your choice for which you qualify' in str(r['entries'])]
        casters = [src for when, src in casting if when <= at]
        if len(opportunities) != 1 or len(casters) != 1 or not slot_rows[at][0]:
            unresolved(BASIS, 'feat opportunity, spellcasting prerequisite or slot progression unverified at acquisition', acquiredAt=at)
            return
        histories.append(dict(acquiredAt=at, opportunityRef=opportunities[0], prerequisiteRef=casters[0],
                              acquisitionSlotRowRef=slot_rows[at][1], normalProfileSha256=receipt_sha, variant=variant))
    histories.sort(key=lambda h: (h['acquiredAt'], h['variant'], h['normalProfileSha256']))
    for rank_key, uids in feat['additionalSpells'][0]['prepared'].items():
        rank = int(rank_key[1:])
        for i, uid in enumerate(uids):
            text_ref = public.at(FEATS, f'/feat/112/entries/3/rows/{rank-1}/1')[1]
            typed_ref = public.at(FEATS, f'/feat/112/additionalSpells/0/prepared/{rank_key}/{i}')[1]
            times = []
            for history in histories:
                first = next((lv for lv in range(history['acquiredAt'], level + 1)
                              if (slot_rows[lv][0] or 0) >= rank), None)
                times.append(dict(history, firstLevel=first, slotRowRef=slot_rows[first][1] if first else None))
            yield uid, ref, rank, dict(histories=times, uidRef=typed_ref, rowRef=text_ref, bookRef=book_ref,
                                       classRef=base.raw_ref, selectionRef=selection['producer'],
                                       rawProducer=selection['rawProducer'], inheritedProducer=selection['inheritedProducer'])


def inspect_grants(public, packet, profile, projection, modules, witnesses):
    """Diagnose checked source routes without modifying the parent snapshots.

    ``profile`` is the original packet alternative, not planner.profile. The
    reader may cache files; source references are collected on a local fork.
    """
    result = dict(confirmed=[], unresolved=[])
    ident, level = packet['identity'], packet['level']
    s = modules[0].get(ident)
    publication = profile.get('publication')
    if not publication or not s or s.mapped or projection.get('mapping') or ident == profile.get('cls'):
        return result
    if isinstance(public, PublicSources):
        public = copy(public)
        public.refs = {}

    def unresolved(basis, reason, resource=None, **proof):
        row = dict(basis=basis, reason=reason, **proof)
        if resource is not None:
            row['resource'] = resource
        if row not in result['unresolved']:
            result['unresolved'].append(row)

    family, alternative = projection.get('family'), projection.get('alternative')
    families = packet['profiles']
    if (type(family) is not int or not 0 <= family < len(families) or type(alternative) is not int or
            not 0 <= alternative < len(families[family]['alternatives']) or
            not (profile.get('level') == level and profile.get('cls') == s.cls and
                 stamp(families[family]['alternatives'][alternative]) == stamp(profile) == projection.get('profile_sha256'))):
        unresolved('binding', 'projection does not bind this original packet alternative')
        return result
    known = set(profile.get('known', ()))
    name_keys = {n.casefold(): n for n in sorted(known)}
    gap_names = {g['resource'] for g in projection.get('gaps', ()) if g.get('basis') == 'known' and g.get('resource') in known}
    planner = projection.get('planner') or {}
    represented = set(planner.get('profile', {}).get('known', ())) | {
        g['resource'] for g in planner.get('grants', ()) if g['acquisition'] == 'acquired'
        and projection.get('grantBasis', {}).get(g['id']) not in ('always', 'free-use', 'once-with-slot-condition')}
    candidates = (known - represented) | gap_names

    def finish():
        confirmed = {r['resource'] for r in result['confirmed']}
        chassis = publication.get('chassis', {})
        for n in sorted(candidates - confirmed):
            if n in chassis.get('petSpells', ()):
                reason = 'companion marker; requires separate companion identity, presence and casting proof'
            elif n in publication.get('conditionalSlot', ()):
                reason = 'conditional slot marker; requires an independent activation and availability proof'
            else:
                reason = 'mixed known or projected label does not establish an independent grant source'
            unresolved('known', reason, n)
        return deepcopy(result)

    try:
        subject = public.subject(s)
        if s.base:
            base = subject
        else:
            from casting_book import base_subject
            base = public.subject(base_subject(s.cls))
        raw_subject = _at_ref(public, subject.raw_ref)
        if (any(raw_subject.get(k) != subject.value.get(k) for k in ('name', 'source', 'className', 'classSource')) or
                publication.get('form') != s.name or publication.get('source') != s.source or
                projection.get('subjectRef') != subject.raw_ref or projection.get('classRef') != base.raw_ref or
                projection.get('subjectComposition') != subject.evidence() or
                (base is not subject and projection.get('classComposition') != base.evidence()) or
                base.value['name'] != s.cls or (not s.base and
                (subject.value.get('className'), subject.value.get('classSource') or 'PHB') != (s.cls, base.value['source']))):
            raise BindingGap('subject, base class or print lineage does not match the selected publication')
        _at_ref(public, base.raw_ref)
    except (BindingGap, FileNotFoundError, KeyError, IndexError, OSError) as exc:
        unresolved('binding', 'unverified publication source/lineage: ' + str(exc))
        return finish()

    sheet = witnesses.find(profile)
    registered = projection.get('sheetWitness')
    if registered is not None and (not sheet or registered != dict(sha256=stamp(sheet), producer=sheet['producer'])):
        unresolved('sheet_data', 'typed witness does not match the original projection proof')
        sheet = None
    related = packet['variant'] == 'related'
    if sheet and (sheet['related'] != related or sheet['mode'] != publication.get('loadout')):
        unresolved('sheet_data', 'typed proof is from another mode or shelf')
        sheet = None
    from casting_book import branches
    from character_spells import db
    options = branches(s)
    branch = sheet['branch'] if sheet else None
    records = db(ident, related)
    if options.count(branch) != 1:
        if not s.base:
            unresolved('subclass-prepared', 'no uniquely witnessed spell branch for this alternative')
        sheet = None

    def confirm(uid, basis, source_ref, first, proof, *, rank=None):
        name, source = _spell_uid(uid)
        n = name_keys.get(name)
        if n is None:
            return
        if first is None or first > level:
            unresolved(basis, 'grant is not active at this level in every bound history', n, sourceRef=source_ref,
                       firstLevel=first, proof=proof)
            return
        printed = records.get(n)
        hit = public.spell(printed) if printed and printed.get('name') == n else None
        if (not hit or hit[0]['source'].casefold() != source or
                (rank is not None and hit[0]['level'] != rank) or
                (projection.get('prints', {}).get(n) is not None and projection['prints'][n] !=
                 dict(rank=hit[0]['level'], source=hit[0]['source'], sourceRef=hit[1]))):
            unresolved(basis, 'selected spell is not the exact granted printing', n, sourceRef=source_ref, proof=proof)
            return
        first_levels = sorted({h['firstLevel'] for h in proof['histories']}) if 'histories' in proof else [first]
        row = dict(resource=n, basis=basis, sourceRef=source_ref, spellRef=hit[1],
                   firstLevel=first_levels[0] if len(first_levels) == 1 else None, firstLevels=first_levels, proof=proof)
        if row not in result['confirmed']:
            result['confirmed'].append(row)

    features = list(_feature_rows(public, base))
    for row, ref in features:
        if row['source'] != 'XPHB' or base.value['source'] != 'XPHB':
            continue
        for name in INTRINSIC.get(s.cls, {}).get(row['name'], ()):
            if re.search(r'always have [^.]*\{@spell ' + re.escape(name) + r'\|XPHB\}[^.]* prepared',
                         ' '.join(x for x in row['entries'] if isinstance(x, str))):
                confirm(name + '|XPHB', 'class-always', ref, row['level'], dict(classRef=base.raw_ref))

    if not s.base and sheet:
        subclass_features = list(_feature_rows(public, subject, subclass=True))
        acquisition = []
        for i, entry in enumerate(base.value.get('classFeatures', ())):
            uid = _uid(entry, False)
            if uid and isinstance(entry, dict) and entry.get('gainSubclassFeature') is True:
                acquisition.append((int(uid[-2]), base.ref_at(public, 'classFeatures', i)))
        if acquisition:
            start, acquisition_ref = min(acquisition, key=lambda item: item[0])
            rows = []
            if ident == 'Warlock/Vestige Patron/AU':
                rows = _vestige(public, subject, subclass_features, branch)
            elif len(options) == 1:
                rows = [(uid, max(row['level'], first), ref, dict(rowRef=entry)) for row, ref in subclass_features
                        for uid, first, entry in _table_rows(public, row, ref, s.cls)]
            for uid, first, ref, extra in rows:
                if name_keys.get(_spell_uid(uid)[0]) not in sheet['always']:
                    continue
                confirm(uid, 'subclass-prepared', ref, max(start, first),
                        dict(extra, acquiredAt=start, acquisitionRef=acquisition_ref, branch=branch,
                             subjectRef=subject.raw_ref, sheetSha256=stamp(sheet), sheetProducer=sheet['producer']))

    if profile.get('evocation') is True:
        select = getattr(witnesses, 'publication_selection', lambda p: None)(profile)
        for uid, ref, rank, proof in _adept(public, base, features, level, select, profile, unresolved):
            times = [h['firstLevel'] for h in proof['histories']]
            confirm(uid, BASIS, ref, max(times) if None not in times else None, proof, rank=rank)
    return finish()
