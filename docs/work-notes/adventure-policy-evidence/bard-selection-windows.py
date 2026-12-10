"""Recalculate XPHB ordinary Bard selection windows, not carrying probabilities."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys


def calculate(root: Path) -> dict:
    path = '5etools-src/data/class/class-bard.json'
    raw = (root / path).read_bytes()
    data = json.loads(raw)
    expected = {'Bard': '7d0b2de1b92f928da71afe3e37dd2d73d74833456e22a6d61cdad872e93e5279',
                'Spellcasting': '788e373c6b443ddb4dceb04a7b9ec3068e5058a3f07fbef8fea738d9162f9955',
                'Magical Secrets': '6f4c24731652d3ceed8c87ded2731d0439ef5b389da427d366e75bfc32acbff5'}
    refs = []
    objects = {}
    for section, name in [('class', 'Bard'), ('classFeature', 'Spellcasting'), ('classFeature', 'Magical Secrets')]:
        index, row = next((i, row) for i, row in enumerate(data[section]) if row['name'] == name and row['source'] == 'XPHB')
        encoded = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
        if hashlib.sha256(encoded).hexdigest() != expected[name]:
            raise ValueError('Unreviewed Bard rule source: ' + name)
        refs.append({'name': name, 'path': path, 'pointer': f'/{section}/{index}',
                     'objectSha256': hashlib.sha256(encoded).hexdigest(),
                     'documentSha256': hashlib.sha256(raw).hexdigest()})
        objects[name] = row
    cls = objects['Bard']
    slots = cls['preparedSpellsProgression']
    table = next(g for g in cls['classTableGroups'] if 'rows' in g)
    column = next(i for i, label in enumerate(table['colLabels']) if 'Prepared Spells' in label)
    assert slots == [row[column] for row in table['rows']]
    secrets = objects['Magical Secrets']
    assert secrets['level'] == 10
    assert 'whenever you replace a spell prepared for this class' in ' '.join(secrets['entries']).lower()
    text = json.dumps(objects['Spellcasting'])
    assert 'Whenever you gain a Bard level, you can replace one spell on your list' in text
    rows = []
    maximum = 0
    for level in range(10, 21):
        new = slots[level - 1] - slots[level - 2]
        maximum += new + 1
        rows.append({'bardLevel': level, 'ordinaryPrepared': slots[level - 1], 'newSelections': new,
                     'optionalReplacements': 1, 'maximumDistinctOffListViaOrdinarySecrets': maximum})
    return {'rules': 'XPHB', 'sources': refs, 'rows': rows,
            'formula': 'sum(prepared[level]-prepared[level-1]+1 for level in 10..current)',
            'meaning': 'Theoretical maximum using every new position and each optional replacement on a distinct off-list spell. Ordinary level 1+ only; not a typical build, probability, success rate or score.',
            'excludes': ['cantrips', 'subclass grants', 'feats', 'species grants', 'multiclass grants'],
            'allows': 'New positions may select lower-level spells; replacement is optional and may retain native Bard choices.'}


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[3]
    print(json.dumps(calculate(root), ensure_ascii=False, indent=2))
