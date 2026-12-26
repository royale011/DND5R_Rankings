"""Source evidence for XPHB Magical Cunning, separate from spell casting."""
from .live_pilot import ROOT, encode, sha

EDITION = 'adventure-warlock-cunning-v1'
PATH = '5etools-src/data/class/class-warlock.json'
PINS = {
    'cunning': (PATH, '/classFeature/21', '18dd189d6b1cb755593bdd11ad71dba4bbe474d965a4c2934a444d8291524435'),
    'master': (PATH, '/classFeature/36', 'eb8e8d161ec75966b33136956830f431cca1a5b8990a3d42904aab4a047a0c92'),
    'capacity': (PATH, '/class/1/classTableGroups/0', 'd73ae32a26689c275d6fa4eec34492a534d6cd40360e5968b6453a9ae8af4352'),
    'exhaustion': ('5etools-src/data/conditionsdiseases.json', '/condition/7', '8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae'),
}


def qualify(sel):
    from . import party_edition as party
    if sel['profile']['cls'] != 'Warlock':
        return []
    level = sel['level']
    party.require(1 <= level <= 20, 'unbound Magical Cunning class level')
    if level < 2:
        return []
    cls = party.read_ref(sel['access']['classRef'])
    party.require((cls['name'], cls['source']) == ('Warlock', 'XPHB'), 'unbound Magical Cunning class source')
    rows, refs = {}, {}
    for key, (path, pointer, expected) in PINS.items():
        row = party.document(path)[1]
        for token in pointer.split('/')[1:]:
            row = row[int(token)] if isinstance(row, list) else row[token]
        party.require(sha(encode(row)) == expected, 'changed Magical Cunning source: ' + key)
        rows[key] = row
        refs[key] = party.source_ref(path, pointer, dict(source='XPHB', name=row.get('name', 'Warlock Pact Magic capacity')))
    owned = sel['classFeatures']
    for key in ['cunning'] + (['master'] if level == 20 else []):
        party.require(any(party.same(ref, refs[key]) for ref in owned), 'missing actual owned ' + key + ' feature')
    capacity, rank = rows['capacity']['rows'][level - 1][-2:]
    slots = [capacity if n == rank else 0 for n in range(1, 6)]
    party.require(list(sel['profile']['slots']) == slots, 'unbound mixed or changed Pact Magic slot pool')
    sel['warlockCunning'] = dict(edition=EDITION, sourceId=sel['sourceId'], level=level,
        featureRef=refs['cunning'], masterRef=refs['master'] if level == 20 else None,
        capacityRef=refs['capacity'], lifeRef=refs['exhaustion'], pactRank=rank, maximumSlots=capacity,
        recoveryMaximum=capacity if level == 20 else (capacity + 1) // 2, durationSeconds=60,
        sourceObjectSha256={k: h for k, (_, _, h) in PINS.items()},
        scope='One-minute non-spell rite and real Long Rest recovery; explicit initial use history, no spell/target/effect grant')
    return list(refs.values())
