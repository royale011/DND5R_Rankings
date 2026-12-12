"""Exact public 2024 objects and separately identified project save prompts."""
import json
from pathlib import Path

from . import field_rules
from .live_pilot import HERE, ROOT, encode, sha
from .module_loot_review import at


def evidence():
    pin_bytes = (HERE/'fieldorder_sources.json').read_bytes()
    rules, objects, documents = {}, {}, {}
    for key, file, ptr, expected in json.loads(pin_bytes):
        path = '5etools-src/data/' + file
        if path not in documents:
            raw = (ROOT/path).read_bytes()
            documents[path] = (json.loads(raw), sha(raw))
        doc, doc_sha = documents[path]
        obj = at(doc, ptr)
        if obj.get('source', 'XPHB') != 'XPHB' or sha(encode(obj)) != expected:
            raise ValueError('changed 2024 field rule: ' + key)
        rules[key] = dict(name=obj['name'], path=path, pointer=ptr,
                          documentSha256=doc_sha, objectSha256=expected, source='XPHB')
        objects[key] = obj
    bless = objects['bless']
    material = bless['components']['m']
    duration = bless['duration'][0]
    amulet = objects['amulet']
    if amulet['scfType'] != 'holy' or amulet['value'] < material['cost']:
        raise ValueError('fixture cannot pay Bless component')
    if bless['time'] != [{'number': 1, 'unit': 'action'}] or not duration['concentration'] or duration['duration']['type'] != 'minute':
        raise ValueError('review Bless time, channel and concentration')
    settings = field_rules.pinned(field_rules.SETTINGS, field_rules.SETTINGS_SHA)
    project = {field_rules.SETTINGS: field_rules.SETTINGS_SHA, field_rules.PROMPTS: field_rules.PROMPTS_SHA}
    saves = []
    for i, rows in enumerate(settings['threats']):
        row = rows[0]
        if row['attr'] != 'dex' or not isinstance(row['dc'], int) or not row['reason']:
            raise ValueError('review named project save fixture')
        saves.append(dict(name=row['reason'], location=row['saveSite'], ability=row['attr'], dc=row['dc'],
                          projectRef=f'{field_rules.SETTINGS}#/threats/{i}/0',
                          objectSha256=sha(encode(row))))
    return dict(rules=rules, project=project, saves=saves, bless=dict(
        channel='main', duration=6, rank=bless['level'], targets=3,
        range=bless['range']['distance']['amount'], seconds=60*duration['duration']['amount'],
        materialText=material['text'], valueCp=amulet['value']),
        pinsSha256=sha(pin_bytes), producer=sha(Path(__file__).read_bytes()))
