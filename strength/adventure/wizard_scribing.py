"""Prospective XPHB Wizard scroll-copy routes; never acquisition by itself.

The caller must bind an actual personal book, scroll and gold inventory. These
source-qualified options do not change the initial growth or preparation.
"""
from .live_pilot import ROOT, encode, sha
from . import party_edition as party
import json
from pathlib import Path

EDITION = 'wizard-scroll-copy-v2'
PINS = {
    'spellcasting': ('class/class-wizard.json', '/classFeature/16', '438b1c397abb54fa138b55084c2917563fcd2aa8068775b72015dd92e1e0b5d7'),
    'ritual': ('class/class-wizard.json', '/classFeature/15', '1ad8ef442842f8c15b5bc3a43ba28e1926703bd5957caec9c7f82a9c0dc5a63f'),
    'memorize': ('class/class-wizard.json', '/classFeature/20', '756a46191499c809b9a903328ec7c7226a2a31a1f86fb594c25df84da6491ba0'),
    'masteryFocus': ('class/class-wizard.json', '/classFeature/27', '4ee3480812f31c0b384ad98659646be7692d5ececd01e276d9d7b109fed74aaf'),
    'signatureFocus': ('class/class-wizard.json', '/classFeature/29', 'dce32ac5b4867dd34767ada9592f55b812d47ecbc6572306e52f316ccca834d7'),
    'check': ('variantrules.json', '/variantrule/0', 'c3700d651673f668a72541710b7c549cf33957329396f96d7873888a28a96f7e'),
    'exhaustion': ('conditionsdiseases.json', '/condition/7', '8f0c39fe8ea53634c2f6d39f47b55b05a81f1b5f0c0cb6f95dc7adc02d42a3ae'),
}
SCROLLS = [
    'f423f7059fc2b815975a5af7f61a664a807619a1e131e0f1977692fce7abfe76',
    '95ceaf57a1f7a97c222c8028a996609e30a8c8070d495fce80667b809d86ae56',
    '931ddae7ef75898b3807c4da41b165c9972cf1a321dbe3ccaaf00083051aa3ee',
    '3b51e360ceb7aaf919ed626bd4e0155be7569c939e47ff54bcdc4e26f35818ec',
    'f2bafb16756e470daa5e558110bd193b7c96f8dd027efa34ea3ddab090388c5d',
    '7a6c61145c0cd668db2ae1d60fd76105af3d9178125662ec636cbddb124df90b',
    '93eee17ea509a223ba70734a9619ae9ceae2900cf80d4f9e276bbc705c673571',
    '54f05a65a82248457383b7cb7ca4c9ba302fb0f3b854bf051d917a25eeca0af1',
    '1c03bc2682a174ef4c3373af997030380311005ec3b2db46fab2292c55563c3e',
]


def _read(path, pointer, expected):
    path = '5etools-src/data/' + path
    row = json.loads((ROOT/path).read_bytes())
    for part in pointer.split('/')[1:]:
        row = row[int(part)] if isinstance(row, list) else row[part]
    party.require(sha(encode(row)) == expected, 'review changed Wizard scribing source: '+pointer)
    return row, party.source_ref(path, pointer, row)


def qualify(sel, spells, world):
    if sel['identity'] != 'Wizard' or sel.get('subclass'):
        return []
    a = sel['access']
    party.require(party.read_ref(a['classRef'])['source'] == 'XPHB', 'only base XPHB Wizard scroll copying')
    rules = {key:dict(zip(('row','ref'), _read(*pin))) for key,pin in PINS.items()}
    scrolls = {}
    for level, digest in enumerate(SCROLLS, 1):
        row, ref = _read('items.json', f'/item/{2193+level}', digest)
        party.require(row['spellScrollLevel']==level and row['source']=='XDMG', 'changed ordinary Spell Scroll')
        scrolls[level] = dict(uid=row['name']+'|XDMG', ref=ref, dc=10+level, hours=2*level, gold=50*level)
    base = party.read_ref(a['classRef'])
    table = next(t for t in base['classTableGroups'] if t.get('title')=='Spell Slots per Spell Level')
    slots = table['rowsSpellProgression'][sel['level']-1]
    party.require(slots == list(sel['profile']['slots']), 'current class slot table mismatch')
    maximum = max(i+1 for i,n in enumerate(slots) if n)
    book = set(a['representedSpellbook'])
    grants, options = [], []
    for entry in spells:
        n, level = entry['ref']['name'], entry['level']
        if not 1 <= level <= maximum:
            continue
        definition = world['spells'].get(n)
        if not definition or definition.get('permissionBooks') or definition['source']!='XPHB':
            continue
        if party.membership_rule(a,n,entry,rules['spellcasting']['ref'],None) != rules['spellcasting']['ref']:
            continue
        ids = []
        if n not in book:
            for route,basis,rule in [('prepared','spellbook','spellcasting')]+(
                    [('book-ritual','wizard-ritual','ritual')] if entry.get('meta',{}).get('ritual') else []):
                gid=json.dumps(['wizard-scroll',route,n+'|XPHB'],separators=(',',':'))
                grants.append(dict(id=gid,resource=n,route=route,acquisition='eligible',
                    sourceRef=rules[rule]['ref'],**({'book':'longBook'} if route=='book-ritual' else {})))
                sel['rules'][gid]=dict(basis=basis,families=['ritual'] if route=='book-ritual' else ['slot','ritual'],
                    ruleRef=rules[rule]['ref'],printRef=entry['ref'])
                ids.append(gid)
        options.append(dict(uid=n+'|XPHB',resource=n,level=level,ritual=bool(entry.get('meta',{}).get('ritual')),
            grantIds=ids,printRef=entry['ref'],membership=a['membershipEvidence'][n]))
    sel['wizardScribing']=dict(edition=EDITION,producerSha256=sha(Path(__file__).read_bytes()),rules=rules,scrolls=scrolls,grants=grants,options=options,
        initialBook=sorted(book),maximum=maximum,level=sel['level'],sourceId=sel['sourceId'],printingScope='XPHB',
        bounds='Source options only. Actual scroll, own book, gold, uninterrupted dedicated work and check still required. Current Arcana profile and native Exhaustion are bound; no scene-condition provider for Poisoned or other transient check modifiers is connected. No foreign-book Identify ruling, market acquisition, spell effect, rest overlap or interrupted-cost ruling.')
    return [r['ref'] for r in rules.values()]+[r['ref'] for r in scrolls.values()]
