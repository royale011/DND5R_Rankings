"""Check the one Hand of Dread residual transition; no runtime cast grants."""
from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import json

from strength.resources.schema import pack
from .access_evidence import ROOT, sha
from .source_inventory import pointer

IDENTITY = 'Pugilist/Hand of Dread/Pugilist2024'
SOURCE = 'Pugilist2024'
BRANCH = 'Black Magic'
MODES = ('徒手守位', '拳套进攻')
COLUMNS = ('chosen', 'always', 'free', 'expanded', 'book', 'cantrips', 'onceSlot')
CANTRIPS = ('Eldritch Blast', 'Minor Illusion')
HEX = 'Hex'

BOOK = '5etools-homebrew/class/Benjamin Huffman; The Pugilist - 2024.json'
SPELLS = '5etools-src/data/spells/spells-xphb.json'
LISTS = '5etools-src/data/spells/sources.json'
NOTES = 'docs/work-notes/published-coverage/'
RAW = NOTES + 'prepare.py'
SHEET = NOTES + 'characters.py'
FIX = NOTES + 'parity_residual_choices.py'
PINS = {
    BOOK: 'fb542982799f7551670cb85ad64cfc56fa793e71b212ce0bc6ff862f5edfb98f',
    SPELLS: '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7',
    LISTS: 'c05fb0cf188a5e2cb7c09b1677ba66c926fb1819867e2623754a923ccfdb6aee',
    RAW: '223c295658971ea3d1b7e382c8eaabcbd36649a1a5a9a68c9574b99d44229cbb',
    SHEET: '3e8cb5e3aee86541525637c1bebc58e91ce76b477f4dbc04982f992e4ddcfba6',
    FIX: '43c2de2e183a9d6216c0da99568de6e6b7e8c8967d616dd5f1731b82c7338246',
}
SPELL_POS = {'Disguise Self': (100, 1), 'Eldritch Blast': (117, 0), HEX: (185, 1),
             'Minor Illusion': (237, 0), 'Misty Step': (241, 2)}
LIST_POS = {'Eldritch Blast': 0, 'Minor Illusion': 2, HEX: 0}
DEAL = {'徒手守位': ('Disguise Self', 'Mask of Many Faces', 2, 'mastery'),
        '拳套进攻': ('Misty Step', 'Otherworldly Walk', 3, 'free')}


def _need(ok, reason):
    if not ok:
        raise ValueError('Hand of Dread lineage: ' + reason)


def _ref(path, loc):
    return dict(path=path, pointer=loc, sourceId=f'{path}#{loc}', sha256=PINS[path], visibility='public')


def _verified(path):
    file = ROOT / path
    try:
        _need(file.resolve() == file, 'pinned path is redirected: ' + path)
        data = file.read_bytes()
    except OSError as exc:
        raise ValueError(f'Hand of Dread lineage: unreadable pinned file {path}') from exc
    _need(sha(data) == PINS[path], 'pinned file changed: ' + path)
    return data


@lru_cache(maxsize=3)
def _parse(data):
    # Only private reads of the tree; receipt consumers never see this cache.
    return json.loads(data)


def _evidence(mode, level):
    for path in (RAW, SHEET, FIX):
        _verified(path)
    book, spells, lists = (_parse(_verified(path)) for path in (BOOK, SPELLS, LISTS))
    meta = pointer(book, '/_meta/sources/0')
    base = pointer(book, '/class/0')
    subj = pointer(book, '/subclass/1')
    _need((meta['json'], meta['version']) == (SOURCE, '1.0.0') and
          (base['name'], base['source']) == ('Pugilist', SOURCE) and
          (subj['name'], subj['source'], subj['className'], subj['classSource']) ==
          ('Hand of Dread', SOURCE, 'Pugilist', SOURCE), 'wrong subclass printing')
    owner = 'Hand of Dread|Pugilist|Pugilist2024|Hand of Dread|Pugilist2024|3'
    black_uid = 'Black Magic|Pugilist|Pugilist2024|Hand of Dread|Pugilist2024|3'
    deal_uid = 'Deal with the Devil|Pugilist|Pugilist2024|Hand of Dread|Pugilist2024|6'
    _need(subj['subclassFeatures'][:2] == [owner, deal_uid] and
          pointer(book, '/subclassFeature/8/entries/2/subclassFeature') == black_uid,
          'wrong owning feature links')
    owner_list = '/subclass/1/subclassSpells/0'
    _need(pointer(book, owner_list) == {'className': 'Warlock', 'classSource': 'XPHB'},
          'wrong Black Magic spell list')
    feature_refs = {}
    for pos, name, unlock in ((6, BRANCH, 3), (9, 'Deal with the Devil', 6)):
        loc = f'/subclassFeature/{pos}'
        feature = pointer(book, loc)
        _need((feature['name'], feature['level'], feature['source'], feature['subclassShortName'],
               feature['subclassSource'], feature['className'], feature['classSource']) ==
              (name, unlock, SOURCE, 'Hand of Dread', SOURCE, 'Pugilist', SOURCE), 'wrong feature printing')
        if level >= unlock:
            feature_refs[name] = _ref(BOOK, loc)
    active = [*CANTRIPS, HEX]
    deal_ref = None
    if level >= 6:
        name, option, ix, _ = DEAL[mode]
        loc = f'/subclassFeature/9/entries/{ix}'
        printed = pointer(book, loc)
        _need(printed['name'] == option and f'{{@spell {name}|XPHB}}' in printed['entries'][0],
              'wrong Deal with the Devil option')
        deal_ref = _ref(BOOK, loc)
        active.append(name)
    spell_refs, list_refs = {}, {}
    for name in active:
        pos, rank = SPELL_POS[name]
        loc = f'/spell/{pos}'
        spell = pointer(spells, loc)
        _need((spell['name'], spell['source'], spell['level']) == (name, 'XPHB', rank), 'wrong spell printing')
        spell_refs[name] = _ref(SPELLS, loc)
        if name in LIST_POS:
            loc = f'/XPHB/{name}/class/{LIST_POS[name]}'
            _need(pointer(lists, loc) == {'name': 'Warlock', 'source': 'XPHB'}, 'wrong spell-list membership')
            list_refs[name] = _ref(LISTS, loc)
    return dict(subjectRef=_ref(BOOK, '/subclass/1'), classRef=_ref(BOOK, '/class/0'),
                printRef=_ref(BOOK, '/_meta/sources/0'), ownerListRef=_ref(BOOK, owner_list),
                featureRefs=feature_refs, dealOptionRef=deal_ref, spellRefs=spell_refs, spellListRefs=list_refs,
                sheetProducer=_ref(SHEET, 'PublishedCard.sheet_data'), fixtureProducer=_ref(FIX, 'fix_raw'))


def _binding(history, before, sheet):
    level, mode = history.get('level'), history.get('mode')
    _need(history.get('identity') == IDENTITY and type(level) is int and 3 <= level <= 20 and
          mode in MODES, 'unexpected identity, level or mode')
    _need(history.get('branch') == BRANCH and type(history.get('branchIndex')) is int and
          history['branchIndex'] == 0 and history.get('shelf') == 'same' and
          history.get('related') is False and type(history.get('invest')) is bool,
          'unexpected publication branch or shelf')
    pub = before.get('publication')
    _need(isinstance(pub, dict) and
          (before.get('cls'), before.get('level'), before.get('mode')) == ('Pugilist', level, mode) and
          type(before['level']) is int and
          (pub.get('source'), pub.get('form'), pub.get('loadout'), pub.get('patron')) ==
          (SOURCE, 'Hand of Dread', mode, ''), 'raw publication disagrees with history')
    _need(set(sheet) == set(COLUMNS) | {'branch', 'mode', 'related', 'invest', 'producer'} and
          all(sheet[k] == [] for k in COLUMNS) and
          sheet['branch'] == history['branch'] and sheet['mode'] == mode and
          sheet['related'] is history['related'] and sheet['invest'] is history['invest'] and
          sheet['producer'] == _ref(RAW, 'raw_profile'), 'not the observed empty seven-column sheet')
    _need(all(before.get(k) == [] for k in ('known', 'free', 'mastery', 'releasable', 'shortBook',
                                          'longBook', 'flex', 'slots', 'arcanum', 'ritual')) and
          type(before.get('prepCapacity')) is int and before['prepCapacity'] == 0 and
          all(pub.get(k) == [] for k in ('innateKnown', 'cantrip', 'conditionalSlot')) and
          not {'residual', 'residualDread'}.intersection(pub), 'unexpected parent occupation or prior residual')
    return level, mode


def _wire(value):
    # before passed through pack/JSON; actual fix_raw can still contain tuples
    # and numeric dict keys (e.g. level-indexed scales). Keep order and types
    # as distinguished on the wire, not Python's bool == int equality.
    return pack(json.loads(pack(value)))


def reconcile(history, before, after, sheet):
    """Certify only the observed raw->fix edit. Inputs stay untouched.

    The parent authenticates the actual call, argument identity and snapshots.
    Feature-specific costs and choices are evidence in the receipt, not a
    ready-to-cast planner payload or a proof of a rest or action.
    """
    _need(all(isinstance(x, dict) for x in (history, before, after, sheet)), 'missing typed event inputs')
    level, mode = _binding(history, before, sheet)
    expected = deepcopy(before)
    expected['known'] = sorted((*CANTRIPS, HEX))
    expected['free'] = [HEX]
    expected['publication'].update(residual=True, residualDread=True)
    deal = None
    unrepresented = []
    if level >= 6:
        name, option, _, field = DEAL[mode]
        expected['known'] = sorted((*expected['known'], name))
        expected[field] = sorted((*expected[field], name))
        # Different from Black Magic: one choice per long-rest window, not
        # another Warlock-list pick, slot, book entry or always preparation.
        deal = dict(option=option, spell=name, producerField=field, optionsSelected=1,
                    choiceChange='finish-long-rest',
                    castWithoutSpellSlot=dict(uses=1, recovery=['short-rest', 'long-rest'])
                    if field == 'free' else dict(limit='no-use-limit-stated'))
        unrepresented.append(dict(spell=name, reason='no feature-specific rest or mastery position in seven-column sheet'))
    try:
        match = (_wire(expected) == _wire(after) and
                 all(type(after.get(k)) is list for k in ('known', 'free', 'mastery')))
    except (ValueError, TypeError) as exc:
        raise ValueError('Hand of Dread lineage: unwireable residual') from exc
    _need(match, 'fix_raw differs from the exact reviewed magic-and-marker edit')
    evidence = _evidence(mode, level)
    accepted = deepcopy(sheet)
    accepted.update(cantrips=list(CANTRIPS), always=[HEX], free=[HEX])
    return accepted, dict(
        schema=1, identity=IDENTITY, level=level, mode=mode, branch=BRANCH,
        scope='typed sheet and exact producer residual only; not cast authorization',
        beforeWireSha256=sha(pack(before).encode()), afterSha256=sha(pack(after).encode()),
        fixtureDelta=dict(known=expected['known'], free=expected['free'], mastery=expected['mastery'],
                          publication=dict(residual=True, residualDread=True)),
        blackMagic=dict(learnedCantrips=list(CANTRIPS), alwaysPrepared=HEX, spellcastingAbility='con',
                        castWithoutSpellSlot=dict(uses=1, recovery=['long-rest']),
                        mayUseExistingSpellSlots=True, choiceChange='one-same-level-on-level-gain'),
        dealWithTheDevil=deal, unauthenticatedSheetPositions=unrepresented, **evidence)
