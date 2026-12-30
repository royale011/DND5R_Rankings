"""Audit the original typed-book gap for three specific public Wizard prints.

Call from an already-bound raw_profile witness, before fix/annotate/normalize.
This is a diagnostic, not a second build or authority to prepare or pay.
"""
from __future__ import annotations

import re
from pathlib import Path

from strength.resources.schema import pack
from .access_evidence import DATA, ROOT, PublicSources, pathref, sha
from .sheet_lineage import COLUMNS, Gap, columns, require

INVENTION = 'Wizard/School of Invention (UA)/UAThreeSubclasses'
MISSILES = 'Wizard/Magic Missile Mage/ValdaPlayerPack2'
BIOMANCY = 'Wizard/School of Biomancy/HelianasGuidetoMonsterHunting'
PRINTS = {
    INVENTION: (
        '5etools-unearthed-arcana/subclass/Unearthed Arcana - Three Subclasses.json',
        '/subclass/2', '5afe282bc2dd558f03102f8ace75141077f31ca26683dcd70ef215226b9bc07f',
    ),
    MISSILES: (
        "5etools-homebrew/collection/Mage Hand Press; Valda's Spire of Secrets - Player Pack 2.json",
        '/subclass/5', 'e59325a5022650322ae5a27d978cec8ff6a9bff79abc68f39ada7a921db765a9',
    ),
    BIOMANCY: (
        "5etools-homebrew/collection/Loot Tavern; Heliana's Guide To Monster Hunting.json",
        '/subclass/8', 'f26d1196df1d180b033186b6a00f2355b0a97686fad09baa82cce43469cdd5a1',
    ),
}
WIZARD = DATA + '/class/class-wizard.json'
XPHB = DATA + '/spells/spells-xphb.json'
SCC = DATA + '/spells/spells-scc.json'
FEATS = DATA + '/feats.json'
LISTS = DATA + '/spells/sources.json'
HASHES = {
    **{path: digest for path, _, digest in PRINTS.values()},
    WIZARD: 'a9a751eee25b43742ddf73d459ddea1839214fde676c69c4455ccd1bf9955e70',
    XPHB: '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
    SCC: '76cfd4b23cb6c21b74c2e24aaff55113f343b699aafaf8a11656e83978b52ed8',
    FEATS: '7463fcbe9d5f3d01428b6c3433186c6b5c405d0187d976de2c081f9edcd5fbc2',
    LISTS: 'c05fb0cf188a5e2cb7c09b1677ba66c926fb1819867e2623754a923ccfdb6aee',
}
SPELLS = {
    'Counterspell': (XPHB, '/spell/79', 'XPHB', 3),
    'Haste': (XPHB, '/spell/178', 'XPHB', 3),
    'Magic Missile': (XPHB, '/spell/220', 'XPHB', 1),
    'Sending': (XPHB, '/spell/300', 'XPHB', 3),
    'Shatter': (XPHB, '/spell/303', 'XPHB', 2),
    'Suggestion': (XPHB, '/spell/331', 'XPHB', 2),
    'Web': (XPHB, '/spell/380', 'XPHB', 2),
    'Kinetic Jaunt': (SCC, '/spell/1', 'SCC', 2),
    'Flawed Reconstruction': (PRINTS[MISSILES][0], '/spell/7', 'ValdaPlayerPack2', 1),
}
MISSING = {
    INVENTION: frozenset(('Counterspell', 'Haste', 'Kinetic Jaunt', 'Sending', 'Suggestion', 'Web')),
    MISSILES: frozenset(('Shatter', 'Flawed Reconstruction')),
    BIOMANCY: frozenset(('Kinetic Jaunt',)),
}
FEATURES = {
    INVENTION: (13, 14, 15, 16, 17, 18, 19),
    MISSILES: (35, 36, 37, 38, 39),
    BIOMANCY: (88, 89, 90, 91, 92, 93),
}
_PUBLIC = PublicSources()  # shared reader of the isolated, read-only public source tree
_SPELL_TAG = re.compile(r'\{@spell ([^}|]+)(?:\|[^}]*)?\}')


def _at(path, pointer):
    obj, ref = _PUBLIC.at(path, pointer)
    require(ref['sha256'] == HASHES[path], 'unreviewed file hash: ' + path)
    # Never return a reference to a cached mutable receipt.
    return obj, dict(ref)


def _ref(path, pointer):
    return _at(path, pointer)[1]


def _producer(module, entry):
    return pathref(module.__file__, entry)


def _names(row, key):
    value = row[key]
    require(isinstance(value, list) and all(isinstance(x, str) and x for x in value)
            and len(value) == len(set(value)), 'invalid raw spell position: ' + key)
    return set(value)


def _typed(sheet, raw, missing):
    require(isinstance(sheet, dict) and set(sheet) == set(COLUMNS) and
            sheet == columns([sheet[k] for k in COLUMNS]), 'expected original seven canonical columns')
    require(isinstance(missing, (set, frozenset)) and missing and
            missing == set(sheet['chosen']) - set(sheet['book']), 'missing is not the exact typed book difference')
    require(not {'hitDieCount', 'hitDieFaces', 'taskPermissions', 'barbsPayment', 'barbsSource'}.intersection(raw)
            and 'residual' not in raw['publication'], 'expected raw_profile before downstream transformations')
    chosen = set(sheet['chosen'])
    fixed = set().union(*(sheet[k] for k in ('always', 'free', 'cantrips', 'onceSlot')))
    pub = raw['publication']
    require(pub['cantrip'] == sheet['cantrips'] and pub['conditionalSlot'] == sheet['onceSlot']
            and pub['innateKnown'] == sorted(chosen | fixed) and chosen | fixed <= _names(raw, 'known')
            and set(sheet['free']) <= _names(raw, 'free') and _names(raw, 'releasable') == chosen - fixed
            and type(raw['prepCapacity']) is int and raw['prepCapacity'] == len(chosen)
            and set(sheet['book']) <= _names(raw, 'longBook') and missing.isdisjoint(fixed),
            'raw occupations or book representation do not match the original positions')


def _spell(name, identity, prepare, level):
    from books import paired_shelves
    from casting_book import slots, top

    path, pointer, src, rank = SPELLS[name]
    spell, ref = _at(path, pointer)
    # The API does not receive a related-shelf witness. Accept a spell comparison
    # only when every offered shelf selects this same public JSON object.
    subject = prepare.catalogue()[0][identity]
    scopes = paired_shelves(subject)
    require((spell['name'], spell['source'], spell['level']) == (name, src, rank) and
            rank <= top(slots(identity, level)) and
            all(prepare.db(identity, related).get(name) == spell for related in scopes),
            'cannot bind selected spell print or rank: ' + name)
    if src == 'ValdaPlayerPack2':
        loc = pointer + '/classes/fromClassList'
        owners, _ = _at(path, loc)
    else:
        path, loc = LISTS, f'/{src}/{name}/class'
        owners, _ = _at(path, loc)
    membership = [_ref(path, f'{loc}/{i}') for i, owner in enumerate(owners)
                  if owner == {'name': 'Wizard', 'source': owner.get('source')}
                  and owner['source'] in ('PHB', 'XPHB')]
    require(membership, 'no reviewed class-list entry: ' + name)
    return dict(resource=name, print=src, rank=rank, spellRef=ref, listRefs=membership,
                listMembershipIsAcquisition=False)


def _invention(path, rows, level, sheet, raw, missing):
    feature, source_ref = _at(path, '/subclassFeature/15')
    # Match every generated fallback row independently to a d10 cell. The
    # fallback reads the roll as a class level and ignores the Cantrip table.
    tagged = []
    for i, table in enumerate(feature['entries'][4:], 4):
        for j, (face, text) in enumerate(table['rows']):
            match = _SPELL_TAG.fullmatch(text)
            if not match:
                require(face == '10', 'unexpected Reckless Casting table cell')
                continue
            tagged.append((max(3, int(face)), 'always', match[1].casefold(), i, j))
    require(len(tagged) == len(rows) == 45 and
            [r[:3] for r in tagged] == [(lv, kind, n.casefold()) for lv, kind, n in rows],
            'Reckless Casting fallback does not match the reviewed roll cells')
    active = [(n, i, j) for (lv, _, n), (_, _, _, i, j) in zip(rows, tagged) if lv <= level]
    require(set(sheet['always']) == {n for n, _, _ in active} and
            not set(sheet['always']).intersection(sheet['chosen']) and not sheet['expanded'],
            'unexpected typed Reckless Casting positions')
    cast = [r for r in raw['publication']['rules'] if r['name'] == 'Reckless Casting' and r['kind'] == 'cast']
    require(len(cast) == 1 and cast[0]['requiresBlindDraw'] is True and
            cast[0]['resource'] == 'chosenRankSlotOrCantrip', 'no matching conditional Reckless Casting producer')
    # These are provenance of the anomaly, not permanent grants.
    return [dict(feature=feature['name'], sourceRef=source_ref, printedLevel=2,
                 printedRoute='action; random table outcome, cantrip or use a spell slot',
                 producerRoute='roll face misread as class level; always',
                 activeTableCells=[dict(resource=n, sourceRef=_ref(path, f'/subclassFeature/15/entries/{i}/rows/{j}'))
                                   for n, i, j in active],
                 missingNamedByFeature=sorted(missing & {n for _, _, n in rows}),
                 acquisition=False, alwaysPrepared=False),
            dict(feature='Prodigious Inspiration', sourceRef=_ref(path, '/subclassFeature/18'),
                 printedLevel=10, unlocked=level >= 10, printedRoute='replace preparation from existing book', acquisition=False),
            dict(feature='Controlled Chaos', sourceRef=_ref(path, '/subclassFeature/19'),
                 printedLevel=14, unlocked=level >= 14, printedRoute='higher Reckless Casting table', acquisition=False)]


def _missiles(path, rows, level, sheet, raw, prepare):
    root, _ = _at(path, '/subclassFeature/35')
    feature, source_ref = _at(path, '/subclassFeature/36')
    name = 'Magic Missile'
    require(root['entries'][2]['subclassFeature'] == 'Magic Missile Savant|Wizard|XPHB|Missile Mage|ValdaPlayerPack2|3'
            and feature['entries'][0].startswith('Add the {@spell Magic Missile|XPHB} spell to your spellbook for free.')
            and feature['entries'][2]['name'] == 'Free Casting' and rows == ((3, 'always', name),)
            and sheet['always'] == [name] and not sheet['expanded'] and name not in sheet['chosen'],
            'no matching linked Magic Missile Savant route/typed grant')
    cast = [r for r in raw['publication']['rules'] if r['name'] == feature['name'] and r['kind'] == 'cast']
    require(len(cast) == 1 and cast[0]['choices'] == [name] and cast[0]['resource'] == 'int' and
            cast[0]['recover'] == 'oneOnShortAllOnLong', 'no matching Magic Missile free-cast producer')
    spell = _spell(name, MISSILES, prepare, level)
    grants = [dict(**spell, feature=feature['name'], sourceRef=source_ref, printedLevel=3,
                   typedGrantRef=_ref(path, '/subclass/5/additionalSpells/0/known/3/0'),
                   freeEntryRef=_ref(path, '/subclassFeature/36/entries/0'),
                   freeCastRef=_ref(path, '/subclassFeature/36/entries/2'),
                   printedRoute='free named book entry; separate limited slotless casting',
                   producerRoute='known encoded as always; separate cast rule',
                   inTypedBook=name in sheet['book'], coversMissing=False, alwaysPrepared=False)]
    if raw.get('evocation') is True and level >= 4:
        feat, ref = _at(FEATS, '/feat/112')
        require((feat['name'], feat['source']) == ('Evocation Adept', 'AU') and
                'Shatter' in _SPELL_TAG.findall(feat['entries'][3]['rows'][1][1]), 'unreviewed Evocation Adept printing')
        grants.append(dict(feature=feat['name'], resource='Shatter', sourceRef=ref,
                           rowRef=_ref(FEATS, '/feat/112/entries/3/rows/1/1'),
                           printedRoute='always prepared if independently qualified and selected',
                           producerRoute='evocation flag; not the typed chosen position',
                           selectionProven=False, acquisition=False, coversMissing=False))
    return grants


def _biomancy(path, rows, level, sheet):
    feature, source_ref = _at(path, '/subclassFeature/88')
    expected = []
    cell = {}
    for i, (rank, text) in enumerate(feature['entries'][1]['rows']):
        for name in _SPELL_TAG.findall(text):
            expected.append((max(3, 2 * int(rank[0]) - 1), 'list', name.casefold()))
            cell[name.casefold()] = i
    require(expected == [(lv, kind, n.casefold()) for lv, kind, n in rows] and
            set(sheet['expanded']) == {n for lv, _, n in rows if lv <= level} and not sheet['always'],
            'no matching Biomancy Savant expanded rows')
    return [dict(feature=feature['name'], sourceRef=source_ref, printedLevel=2,
                 typedGrantRef=_ref(path, '/subclass/8/additionalSpells/0/expanded'),
                 printedRoute='reclassify listed spells; half gold and time when copying a biomancy spell',
                 producerRoute='expanded list only', acquisition=False,
                 activeTableCells=[dict(resource=n, sourceRef=_ref(path, f'/subclassFeature/88/entries/1/rows/{cell[n.casefold()]}'))
                                   for lv, _, n in rows if lv <= level]),
            dict(feature='Self Improvement', sourceRef=_ref(path, '/subclassFeature/91'),
                 printedLevel=6, unlocked=level >= 6, printedRoute='chosen improvement, not ordinary book acquisition'),
            dict(feature='Endocrine Overload', sourceRef=_ref(path, '/subclassFeature/93'),
                 printedLevel=14, unlocked=level >= 14, printedRoute='Swift benefits from Haste; not learning it')]


def verify(identity, level, sheet, raw, missing, modules):
    """Verify only an independently explained original missing-book position.

    No observed deficit in these three prints qualifies. Return a checked
    producer-gap ledger (or an incomplete-evidence reason) without editing any
    parent or treating the receipt as acquisition, payment, or clearance.
    """
    result = dict(verified=False, reason='identity outside the three reviewed Wizard prints',
                  identity=identity if isinstance(identity, str) else None,
                  level=level if type(level) is int else None, grants=[], spells=[], paymentAuthority=False)
    if not isinstance(identity, str) or identity not in PRINTS:
        return result
    try:
        import casting_book
        import character_spells
        import recon_cards

        path, loc, _ = PRINTS[identity]
        obj, ref = _at(path, loc)
        ss, characters, prepare = modules[:3]
        subject = ss[identity]
        require(type(level) is int and 3 <= level <= subject.limit and
                isinstance(raw, dict) and type(raw.get('level')) is int and raw['level'] == level,
                'not the reviewed publication level')
        cls, name, src = identity.split('/')
        pub = raw['publication']
        require(prepare.catalogue()[0][identity] is subject and subject.obj == obj and
                Path(subject.path).resolve() == ROOT/path and not (subject.base or subject.mapped) and
                (obj['className'], obj['name'], obj['source']) == (cls, name, src) ==
                (raw['cls'], pub['form'], pub['source']) and pub['patron'] == subject.branch == '' and
                pub['loadout'] == raw['mode'] == '' and casting_book.branches(subject) == ('',),
                'publication identity, branch or public printing mismatch')
        _typed(sheet, raw, missing)
        require(missing <= MISSING[identity], 'unreviewed missing-spell position for this print')
        features = [_at(path, f'/subclassFeature/{i}') for i in FEATURES[identity]]
        require(sorted((f['level'], f['name']) for f, _ in features) ==
                sorted((lv, f['name']) for lv, f in subject.features) and
                all(any(f == body for _, body in subject.features) for f, _ in features),
                'producer feature chain does not match the reviewed printing')
        class_source = obj['classSource']
        spellcasting, class_ref = _at(WIZARD, '/classFeature/16' if class_source == 'XPHB' else '/classFeature/1')
        actual_class, actual_class_ref = _at(WIZARD, '/class/1')
        require(spellcasting['source'] == class_source and spellcasting['name'] == 'Spellcasting' and
                casting_book.base_subject(cls).obj == actual_class, 'Wizard base print mismatch')
        result.update(sourceRef=ref, classRef=class_ref, producerBaseRef=actual_class_ref,
                      featureRefs=[r for _, r in features], missing=sorted(missing),
                      sheetSha256=sha(pack(sheet).encode()), rawSha256=sha(pack(raw).encode()),
                      producerRefs=[_producer(prepare, 'raw_profile'), _producer(prepare, 'spellmetadata'),
                                    _producer(characters, 'PublishedCard.sheet_data'),
                                    _producer(character_spells, 'loadout'), _producer(casting_book, 'grant_rows'),
                                    _producer(recon_cards, 'wizard_book')])
        rows = casting_book.grant_rows(identity, '')
        if identity == INVENTION:
            grants = _invention(path, rows, level, sheet, raw, missing)
            reason = 'Reckless Casting table outcomes are not always-prepared grants or book entries'
        elif identity == MISSILES:
            grants = _missiles(path, rows, level, sheet, raw, prepare)
            reason = 'Magic Missile Savant only adds Magic Missile; no book entry for the chosen spell'
        else:
            grants = _biomancy(path, rows, level, sheet)
            reason = 'Biomancy Savant reclassifies and discounts copying; no book entry for Kinetic Jaunt'
        spells = []
        for n in sorted(missing):
            rec = _spell(n, identity, prepare, level)
            rec.update(typedPositions=[k for k in COLUMNS if n in sheet[k]],
                       rawPositions=[k for k in ('known', 'releasable', 'longBook', 'shortBook', 'flex',
                                                 'ritual', 'free', 'mastery', 'arcanum') if n in _names(raw, k)],
                       disposition='no witnessed book acquisition for this ordinary preparation')
            if n == 'Flawed Reconstruction' and 'longBook' in rec['rawPositions']:
                rec['projectionConflict'] = 'raw longBook is a union with flex, not the typed book column'
            spells.append(rec)
        result.update(grants=grants, spells=spells, classification='producer-gap',
                      reason=reason + '; ordinary preparation absent from original typed book')
    except (Gap, AttributeError, ImportError, LookupError, OSError, TypeError, ValueError) as exc:
        result.update(reason=f'incomplete book evidence: {exc}', classification='unresolved')
    return result
