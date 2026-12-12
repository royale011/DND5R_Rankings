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
