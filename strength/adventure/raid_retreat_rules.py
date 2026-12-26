"""Verify and project the exact published objects used by the child board."""
import json
import re

from .live_pilot import HERE, ROOT, encode, sha


def verify():
    data = (HERE/'raid_retreat_sources.json').read_bytes()
    pins = json.loads(data)
    cache = {}

    def row(pin):
        file, pointer, expected = pin
        path = '5etools-src/data/' + file
        if path not in cache:
            cache[path] = json.loads((ROOT/path).read_bytes())
        value = cache[path]
        for token in pointer.split('/')[1:]:
            value = value[int(token)] if isinstance(value, list) else value[token]
        if sha(encode(value)) != expected:
            raise ValueError(f'unreviewed guarded retreat source: {path}#{pointer}')
        return value, dict(ref=path+'#'+pointer, sha256=expected)

    _, sanctuary = row(pins['sanctuary'])
    rules = {key: row(pin)[1] for key, pin in pins['rules'].items()}
    monsters = {}
    for name, (pin, attack) in pins['monsters'].items():
        m, ref = row(pin)
        ac = m['ac'][0]
        model = dict(**ref, hp=m['hp']['average'], ac=ac if isinstance(ac, int) else ac['ac'],
                     speed=m['speed']['walk'], dex=(m['dex']-10)//2, strength=(m['str']-10)//2)
        if m['name'] != name:
            raise ValueError('monster name mismatch: '+name)
        if attack:
            entry = next(a['entries'][0] for a in m['action'] if a['name'] == attack)
            hit = re.search(r'\{@hit (\d+)}', entry)
            damage = re.search(r'\{@damage (\d+)d(\d+) \+ (\d+)}', entry)
            if not hit or not damage or 'reach 5 ft.' not in entry:
                raise ValueError('unreviewed melee entry: '+name)
            model.update(attack=attack, hit=int(hit[1]), dice=[int(v) for v in damage.groups()],
                         pack='Pack Tactics' in m.get('traitTags', []))
        monsters[name] = model
    return dict(sanctuary=sanctuary, rules=rules, monsters=monsters, pinsSha256=sha(data))
