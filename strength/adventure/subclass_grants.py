"""Compile literal grants from the pinned XPHB subclass rules, not build labels."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Subject:
    cls: str
    name: str
    short: str
    row: int
    table: int | None = None
    caption: str | None = None

    @property
    def identity(self):
        return f'{self.cls}/{self.name}/XPHB'

    @property
    def path(self):
        return f'5etools-src/data/class/class-{self.cls.lower()}.json'


# File hashes pin the acquisition marker, feature tree, text and typed grants.
DIGEST = {
    'Cleric': '1d9100e7546ead72d1ee59d888f53b7d2ba228d94641761666a311c83d374851',
    'Warlock': '34d319fdef0b5184150b5c182038fe3ee7be89746efca4579a50e6a58fc93bb4',
    'Wizard': 'a9a751eee25b43742ddf73d459ddea1839214fde676c69c4455ccd1bf9955e70',
    'Sorcerer': '25cee9c9c50750db33fc988287acddc4b54329079cde4302bc97dfda301ae91e',
}
SUBJECTS = {s.identity: s for s in (
    Subject('Cleric', 'Light Domain', 'Light', 39, 218, 'Light Domain Spells'),
    Subject('Cleric', 'Trickery Domain', 'Trickery', 40, 226, 'Trickery Domain Spells'),
    Subject('Cleric', 'War Domain', 'War', 41, 231, 'War Domain Spells'),
    Subject('Warlock', 'Archfey Patron', 'Archfey', 18, 73, 'Archfey Spells'),
    Subject('Warlock', 'Celestial Patron', 'Celestial', 19, 79, 'Celestial Spells'),
    Subject('Warlock', 'Great Old One Patron', 'Great Old One', 21, 92, 'Great Old One Spells'),
    Subject('Wizard', 'Abjurer', 'Abjurer', 26),
    Subject('Wizard', 'Diviner', 'Diviner', 27),
    Subject('Wizard', 'Illusionist', 'Illusionist', 29),
    Subject('Sorcerer', 'Aberrant Sorcery', 'Aberrant', 18, 80, 'Psionic Spells'),
    Subject('Sorcerer', 'Clockwork Sorcery', 'Clockwork', 19, 87, 'Clockwork Spells'),
    Subject('Sorcerer', 'Draconic Sorcery', 'Draconic', 20, 93, 'Draconic Spells'),
)}
SPELL_TAG = r'\{@spell ([^|}]+)\|XPHB\}'


@dataclass(frozen=True)
class Entry:
    level: int
    uid: str
    feature_ref: dict
    text_pointer: str
    uid_pointer: str
    projected_basis: str = 'always'
    blocked: str | None = None

    @property
    def cantrip(self):
        return self.uid.endswith('#c')

    @property
    def key(self):
        return self.uid.split('|', 1)[0]


def check_subject(identity, ref):
    from .party_edition import read_ref, require, source_ref
    spec = SUBJECTS.get(identity)
    require(spec is not None, 'unreviewed registry subject')
    pointer = f'/subclass/{spec.row}'
    require((ref['path'], ref['pointer'], ref['sha256']) ==
            (spec.path, pointer, DIGEST[spec.cls]), 'wrong pinned subclass')
    obj = read_ref(ref)
    canonical = source_ref(spec.path, pointer, obj)
    projected = dict(canonical, sourceId=f'{spec.path}#{pointer}')
    del projected['name']
    require(ref in (canonical, projected) and
            (obj['name'], obj['shortName'], obj['className'], obj['classSource'], obj['source']) ==
            (spec.name, spec.short, spec.cls, 'XPHB', 'XPHB'), 'unreviewed subclass identity or reference')
    return obj


def compile_registry(identity, sub, level):
    """Intersect the acquired feature tree, literal spell tags and typed UIDs.

    An entry describes the source rule, not a cast. A separate join must prove
    the selected position, exact print and a supported transaction.
    """
    from .party_edition import read_ref, require, source_ref
    subject_ref = sub['subjectRef']
    subject = check_subject(identity, subject_ref)
    spec = SUBJECTS[identity]
    require(type(level) is int and 1 <= level <= 20 and sub['acquiredAt'] == 3 and
            sub['active'] is (level >= 3), 'wrong subclass acquisition')
    refs = {f['ref']['pointer']: f for f in sub['features']}
    require(len(refs) == len(sub['features']) and all(3 <= f['level'] <= level for f in refs.values()),
            'duplicate or inactive registry feature')
    if not sub['active']:
        return ()
    additional, = subject['additionalSpells']
    rows, seen = [], set()

    def feature(index, name, at):
        pointer = f'/subclassFeature/{index}'
        f = refs.get(pointer)
        require(f is not None and f['level'] == at, 'missing active pinned feature: '+name)
        ref = f['ref']
        require((ref['path'], ref['sha256']) == (spec.path, DIGEST[spec.cls]), 'foreign granting feature')
        r = read_ref(ref)
        require(ref == source_ref(spec.path, pointer, r) and
                (r['name'], r['subclassShortName'], r['className'], r['level'], r['subclassSource'], r['classSource'], r['source']) ==
                (name, spec.short, spec.cls, at, 'XPHB', 'XPHB', 'XPHB'), 'wrong granting feature')
        return ref, r['entries']

    def add(lane, key, uid, at, ref, pointer, basis='always', blocked=None):
        values = additional.get(lane, {}).get(key, [])
        spell = uid.split('|', 1)[0]
        require(spell not in seen and values.count(uid) == 1, 'duplicate authorization or unmatched literal UID')
        seen.add(spell)
        if at <= level:
            rows.append(Entry(at, uid, ref, ref['pointer']+pointer,
                              subject_ref['pointer']+f'/additionalSpells/0/{lane}/{key}/{values.index(uid)}',
                              basis, blocked))

    if spec.table is not None:
        ref, entries = feature(spec.table, spec.caption, 3)
        table = entries[1]
        require('always have the listed spells prepared' in entries[0] and table['type'] == 'table' and
                table['caption'] == spec.caption and table['colLabels'][0] == spec.cls+' Level',
                'not the reviewed level-indexed preparation table')
        require([row[0] for row in table['rows']] == ['3', '5', '7', '9'], 'unexpected spell table levels')
        matched = set()
        for i, (key, cell) in enumerate(table['rows']):
            for tag in cell.split(', '):
                match = re.fullmatch(SPELL_TAG, tag)
                require(match, 'expected one exact XPHB spell tag')
                base = match[1].casefold()+'|xphb'
                lane, when = 'prepared', key
                values = additional[lane].get(when, ())
                uid = base+'#c' if base+'#c' in values else base
                if uid not in values:
                    # The literal Celestial row is at 3, not the typed known-at-1.
                    require(spec.short == 'Celestial' and key == '3', 'table/typed prepared UID mismatch')
                    lane, when, uid = 'known', '1', base+'#c'
                add(lane, when, uid, int(key), ref, f'/entries/1/rows/{i}/1')
                matched.add((lane, when, uid))
        require(matched == {(lane, key, uid) for lane in ('prepared', 'known')
                            for key, values in additional.get(lane, {}).items() for uid in values},
                'unmatched typed table position')

    sentences = {
        'Great Old One': (10, 95, 'Eldritch Hex', 'innate', 'free-use', None),
        'Abjurer': (10, 130, 'Spell Breaker', 'prepared', 'always', 'Spell Breaker needs an outcome to settle slot expenditure'),
        'Illusionist': (6, 147, 'Phantasmal Creatures', 'prepared', 'always', None),
    }
    if spec.short in sentences and level >= sentences[spec.short][0]:
        at, i, name, lane, basis, blocked = sentences[spec.short]
        ref, entries = feature(i, name, at)
        match = re.search(r'You always have the (.*?) spells? prepared\.', entries[0])
        require(match, 'missing reviewed preparation clause')
        for tag in match[1].split(' and '):
            spell = re.fullmatch(SPELL_TAG, tag)
            require(spell, 'nonliteral prepared spell')
            # Eldritch Hex is typed as innate. Only the literal preparation is bound.
            add(lane, str(at), spell[1].casefold()+'|xphb', at, ref, '/entries/0', basis, blocked)

    if spec.short == 'Illusionist':
        ref, entries = feature(146, 'Improved Illusions', 3)
        match = re.match(r'You also know the '+SPELL_TAG+r' cantrip\.', entries[1])
        require(match, 'missing Improved Illusions cantrip clause')
        add('known', '3', match[1].casefold()+'|xphb#c', 3, ref, '/entries/1', 'selected-cantrip',
            'Improved Illusions needs a witnessed cantrip choice and its casting changes')
    if spec.short == 'Diviner' and level >= 10:
        ref, entries = feature(136, 'The Third Eye', 10)
        entry = entries[1]['entries'][2]['entries'][0]
        match = re.fullmatch(r'You can cast '+SPELL_TAG+r' without expending a spell slot\.', entry)
        require(match, 'missing Third Eye casting clause')
        add('innate', '10', match[1].casefold()+'|xphb', 10, ref, '/entries/1/entries/2/entries/0', 'free-use',
            'The Third Eye needs a live mode choice and rest lifetime')
    return tuple(rows)
