"""Source pins added to the Mountain Door return edition (canonical JSON SHA-256)."""
import json

from .live_pilot import ROOT, encode, sha
from .module_loot_review import at

RECORDS = {
    'Cover on squares': ('book/book-xdmg.json', '/bookData/0/data/1/entries/9/entries/5/entries/6',
                         'aaedc2cb174df911caad0ea60fcd55be42274996bd5cd3a21cacb6519a88895b'),
    'Help': ('actions.json', '/action/21', 'de4ece3fff7adf4f0b08a4ee6f16168d3c563c1344c17e76ca622567e82e5c88'),
    'Crawling': ('variantrules.json', '/variantrule/34', '8317561f9d2ee27842c12f0599a6b258472c61a7570a72f5883e538ac639457e'),
    'Cure Wounds': ('spells/spells-xphb.json', '/spell/86', 'd4a7307827bbabaa9a876010c59b0e07647a60c170dce2fadf7ba94ea15752ba'),
    'Incapacitated': ('conditionsdiseases.json', '/condition/13',
                      'df82dcac74cf85647cb27c56180bbe7d5f3e36b4136e88717b4a1473727b1c9f'),
    'Revivify': ('spells/spells-xphb.json', '/spell/291', '53c0cb56b7bc6f063be797a0c659e83c7755faa7821f86f9483d29f49be2df99'),
    'Character Hooks': ('adventure/adventure-tftyp-tfof.json', '/adventureData/0/data/1/entries/4',
                        '32dccb4423d10d596ff8b400e8662b4daf17b054dc809bc0ba1acd7dff4959b8'),
    'Reaction': ('variantrules.json', '/variantrule/180', '093d1b6aa2d5181f498f397e2b456c2a6dd99009c37b0c4c182d29d02121581e'),
    'Saving Throw': ('variantrules.json', '/variantrule/187',
                     '42dad22251e01985d0063e6df3e0d3febbc97df19c304fca5ecad7a57775d900'),
}


def bind(data):
    path = 'strength/adventure/card_contracts.mjs'
    code = (ROOT / path).read_bytes()
    start = code.index(b'const entered=allParty')
    section = code[start:code.index(b"card('2A'", start)]
    expected = '1834523c4d3f4e41a271693240e9407bcc86cf98ebfa885b40cb16670c2f89da'
    if sha(section) != expected:
        raise ValueError('unreviewed Mountain Door objective contract')
    data['contract'] = dict(ref=path+'#entered:card(1E)', sha256=expected)
    for key, (file, pointer, expected) in RECORDS.items():
        path = '5etools-src/data/' + file
        row = at(json.loads((ROOT / path).read_bytes()), pointer)
        if sha(encode(row)) != expected:
            raise ValueError(f'unreviewed Mountain Door return source: {path}#{pointer}')
        ref = path + '#' + pointer
        data['refs'][key] = dict(ref=ref, sha256=expected)
        if key == 'Cure Wounds':
            data['spells'][key] = dict(sourceRef=ref, level=row['level'], components=row['components'], range=5)
    return data
