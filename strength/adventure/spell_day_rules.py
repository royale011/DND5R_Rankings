"""Public sources used by the vault-table relay. No supply inferred from a class list."""
import json
from functools import lru_cache

from .live_pilot import ROOT, encode, sha
from .module_loot_review import at
from . import field_rules, party_edition

DATA = '5etools-src/data/'
VAULT = '/adventureData/0/data/0/entries/8/entries/5/entries/3'
LIBRARY = 'adventure/adventure-fraif-tllol.json'
PINS = {
    'adventure': ('adventures.json', '/adventure/96', '9e373e3a115d2d55b79d010b8317be99287ea9c2398a16c18a905b4191f6e2d6'),
    'entrance': (LIBRARY, VAULT.rsplit('/', 1)[0]+'/2/entries/2', '187157bb650f01143d66fcdd131f0b4e0eb8a1cb8c5a9a72562d70ff164ea379'),
    'vault': (LIBRARY, VAULT, '574ad1cb3ca8b64a8973bc9a52eb48aeb18d9a921e8e3f6eb6a69a10a2fdd3af'),
    'table': (LIBRARY, VAULT+'/entries/3/entries/0', '939c352d3f8023749dd894fb56be8be57cba6f9f7dd420269b8abbe6d7bcbb69'),
    'toolKitA': ('class/class-artificer.json', '/class/1/startingEquipment/defaultData/0/A', 'fb512b688488c42a382bf5bb1aaf3b229ed64b33386e6212ca490cb9df215f5a'),
    'personalBookA': ('class/class-wizard.json', '/class/1/startingEquipment/defaultData/0/A', 'f8dec15fd8be4000096910a24e08381a0410bd480f84f0b087562d72500b28b7'),
    'Concentration': ('conditionsdiseases.json', '/status/2', 'be5b2601e1c4b4464bdf2ffcf825626788e928f80252afdb6fb35e704df02bef'),
    'Detect Magic': ('spells/spells-xphb.json', '/spell/96', '8d2dc342103b5a1ff9feca40a7cd54b09b5e7985cd17330c5b1701330b237415'),
    'Arcane Lock': ('spells/spells-xphb.json', '/spell/14', '80c8281e37b7c5c622e1e2be77e26c06804c50ded9c609d96c9b9ae94c2b2996'),
    'Misty Step': ('spells/spells-xphb.json', '/spell/241', '9c2d9b3f95c6e8276b65313a097731b5a0b4df3bde0f8294d0a838c376a383de'),
    'Study': ('actions.json', '/action/41', 'f69ae7f360444c6f383aa9bc2e8994eb9ffe01c205eb22bd654e9d70b761bb1a'),
    'Search': ('actions.json', '/action/37', '20494c6aa6049a5d679e37adb1e6be4ac49e21d056aa86db9c783208718a441f'),
    'Magic': ('actions.json', '/action/28', '9392ba604cada46396e257a5921d2cbdfed1bde055d014cc9fcc4d4e2f2b6579'),
}
RITUAL_PINS = {
    'Ritual': ('variantrules.json', '/variantrule/184', '6469ab47b01faeee64216c07f8c058c9929e2871daaba1a2f8d6786aef7cde5b'),
    'Ritual Adept': ('class/class-wizard.json', '/classFeature/15', '1ad8ef442842f8c15b5bc3a43ba28e1926703bd5957caec9c7f82a9c0dc5a63f'),
    'Longer Casting Times': ('book/book-xphb.json', '/bookData/0/data/7/entries/3/entries/4/entries/3',
                             'f749336b729819fc2c6bbea2b925d6162c84fc74efdff60ae72b32c1b40b086c'),
}


def evidence(*, ritual=False):
    field = field_rules.evidence()
    rules = dict(field['rules'])

    @lru_cache(None)
    def doc(file):
        raw = (ROOT/DATA/file).read_bytes()
        return json.loads(raw), sha(raw)

    for key, (file, pointer, expected) in (PINS | RITUAL_PINS if ritual else PINS).items():
        d, h = doc(file)
        row = at(d, pointer)
        if sha(encode(row)) != expected:
            raise ValueError('unreviewed relay source: '+key)
        source = (d['adventureData'][0]['source'] if file == LIBRARY else
                  d['class'][1]['source'] if pointer.startswith('/class/') else
                  d['bookData'][0]['id'] if file.startswith('book/') else row.get('source', row.get('id')))
        rules[key] = dict(path=DATA+file, pointer=pointer, documentSha256=h, objectSha256=expected, source=source)
    text = at(doc(LIBRARY)[0], PINS['table'][1])
    if not text.startswith('Two {@item Potion of Healing|XDMG|Potions of Healing} stand on the table.'):
        raise ValueError('expected two specific XDMG potions, not a treasure allowance')
    if at(doc('adventures.json')[0], '/adventure/96')['level'] != {'start': 1, 'end': 3}:
        raise ValueError('changed original adventure levels')
    result = dict(rules=rules, project=field['project'], stock={'uid': 'Potion of Healing|XDMG', 'count': 2,
                  'source': 'table', 'initialCustody': 'on the lit vault table, not yet held'})
    if ritual:
        spell = at(doc(PINS['Detect Magic'][0])[0], PINS['Detect Magic'][1])
        # Raw text objects are pinned above; these seconds are the relay's
        # projection of 1 action + the Ritual glossary's 10 minutes, and its
        # printed effect lifetime. The native quotes are cross-checked in JS.
        [duration] = spell['duration']
        adept = at(doc(RITUAL_PINS['Ritual Adept'][0])[0], RITUAL_PINS['Ritual Adept'][1])
        if (spell['source'] != 'XPHB' or spell['time'] != [{'unit': 'action', 'number': 1}]
                or not spell['meta']['ritual'] or spell['components'] != {'v': True, 's': True}
                or not duration['concentration'] or duration['duration']['type'] != 'minute'
                or adept['classSource'] != 'XPHB' or adept['level'] != 1):
            raise ValueError('unbound Detect Magic / Ritual Adept print')
        result['ritualTiming'] = dict(turnSeconds=6, extraSeconds=600, castSeconds=606,
                                      effectSeconds=duration['duration']['amount']*60)
    return result


def qualify_selection(sel):
    """Check actual (not requested) level, slot pool, ordinary limit and same print.
    The verified printed limit is NOT the number of represented open positions.
    Don't edit a clipped or historically unresolved source selection to fill it.
    """
    a, p = sel['access'], sel['profile']
    cls, level = p['cls'], sel['level']
    ref = a['classRef']
    base = party_edition.read_ref(ref)
    if (p['level'] != level or base['name'] != cls or base['source'] != ('EFA' if cls == 'Artificer' else 'XPHB')):
        raise ValueError('wrong actual class, level or printing')
    if cls == 'Rogue' and 'subclass' not in sel:
        if p['slots']:
            raise ValueError('unexpected base witness casting slots')
        return dict(slots=[], role='witness')
    if cls == 'Rogue':
        ref = a['subjectRef']
        table = party_edition.read_ref(ref)
        groups = 'subclassTableGroups'
    else:
        table, groups = base, 'classTableGroups'
    idx = level - 1
    if cls == 'Warlock':
        g = table[groups][0]
        labels, row = g['colLabels'], g['rows'][idx]
        n, rank = (row[labels.index(col)] for col in ('Spell Slots', 'Slot Level'))
        slots = [n if i == rank else 0 for i in range(1, 6)]
        ptr = f'{groups}/0/rows/{idx}'
    else:
        [(j, g)] = [(j,g) for j,g in enumerate(table[groups]) if g.get('title') == 'Spell Slots per Spell Level']
        slots, ptr = g['rowsSpellProgression'][idx], f'{groups}/{j}/rowsSpellProgression/{idx}'
    count = table['preparedSpellsProgression'][idx]
    if slots != p['slots'] or a['occupancy']['rulePreparationLimit'] != count:
        raise ValueError('actual selection disagrees with printed slots or preparation limit: '+sel['identity'])
    return dict(source=table['source'], path=ref['path'], documentSha256=ref['sha256'], slots=slots,
                slotPointer=ref['pointer']+'/'+ptr, printedCount=count,
                countPointer=f"{ref['pointer']}/preparedSpellsProgression/{idx}", occupancy=a['occupancy'],
                subclassRules=sel.get('subclass', {}).get('casting', {}).get('featureRef'))
