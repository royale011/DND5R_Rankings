"""Source-pinned Uncanny Dodge overlay for derived copies of combat.mjs only.

The legacy reaction order still owns the automatic decision and reaction debit.
The native hit seam accepts a visibility callback (or a literal boolean in an
explicit authority probe); lack of an adjudication is an execution gap.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

from .live_pilot import ROOT, encode, sha

EDITION = 'adventure-native-reaction-rules-v2'
ROGUE = '5etools-src/data/class/class-rogue.json'
CONDITIONS = '5etools-src/data/conditionsdiseases.json'
RULES = '5etools-src/data/variantrules.json'
# Canonical SHA-256 of each full reviewed source row, not search snippets.
ROWS = {
    'Rogue': (ROGUE, 'class', '7694ca88a1c2c71c9bbcb3c79b1a96d266765cb4a2229fd07aa2df6a76d5a078'),
    'Uncanny Dodge': (ROGUE, 'classFeature', 'b811b7a53cf5d48d4969331a6d20061eed83f0009e6c09dcd3e30a41e7543bc9'),
    'Reaction': (RULES, 'variantrule', '093d1b6aa2d5181f498f397e2b456c2a6dd99009c37b0c4c182d29d02121581e'),
    'Dead': (RULES, 'variantrule', '3fe028e0e0cabd3e5369a355a782b5626be291a462eaba1f4035769a21320a73'),
    'Incapacitated': (CONDITIONS, 'condition', 'df82dcac74cf85647cb27c56180bbe7d5f3e36b4136e88717b4a1473727b1c9f'),
    'Unconscious': (CONDITIONS, 'condition', 'd5febdfa354deb3154ba093c08e6d7e8d842a1ffec88f7a4a27538764b897741'),
}
BODIES = {
    'natHit': (b'const natHit=', b'function effect(', '8400f6c438b9dc362569c1187eecb52d2343b906a0e154f1de1895097a3d5640'),
    'partySave': (b'function partySave(', b'function cantrip(', '153ced6b707be76c17c010d7fd0d33603cc8f58f3b2c3e912fd32fc16e51ab99'),
    'reaction': (b'function reaction(', b'function hostileTurn(', '2c271eea1128b2cf80a80ce1e0791a39cc4d6f2e08e1dda5f21ee579aca33a47'),
    'hostileTurn': (b'function hostileTurn(', b'function localAura(', 'c6eae3c0c86353bc6ff8a4fdd589c91fba5af660cd01933623e3d37e147204bb'),
}
VISIBILITY_OPTION = 'uncannyDodgeVisibility'


def _rules() -> tuple[int, str, dict]:
    files = {}
    rows, refs = {}, {}
    for name, (path, section, pin) in ROWS.items():
        if path not in files:
            data = (ROOT / path).read_bytes()
            files[path] = json.loads(data), sha(data)
        doc, digest = files[path]
        matches = [(i, r) for i, r in enumerate(doc[section]) if (r['name'], r['source']) == (name, 'XPHB')]
        if len(matches) != 1 or sha(encode(matches[0][1])) != pin:
            raise ValueError(f'unreviewed XPHB source row: {name}')
        i, rows[name] = matches[0]
        pointer = f'/{section}/{i}'
        refs[name] = dict(rowSha256=pin, sourceRef=dict(
            path=path, pointer=pointer, name=name, sha256=digest,
            sourceId=f'XPHB:{path}#{pointer}', visibility='public'))
    feature = rows['Uncanny Dodge']
    level = feature['level']
    uid = f'Uncanny Dodge|Rogue|XPHB|{level}'
    if (feature['className'], feature['classSource']) != ('Rogue', 'XPHB') or uid not in rows['Rogue']['classFeatures']:
        raise ValueError(f'unreviewed XPHB feature link: {uid}')
    return level, uid, refs


def _body(source: bytes, name: str) -> bytes:
    start, end, pin = BODIES[name]
    if source.count(start) != 1 or source.count(end) != 1 or source.index(end) <= source.index(start):
        raise ValueError(f'unreviewed generated combat.{name} boundaries')
    body = source[source.index(start):source.index(end)]
    if sha(body.replace(b'\r\n', b'\n')) != pin:
        raise ValueError(f'unreviewed generated combat.{name} body')
    return body


def _once(source: bytes, old: bytes, new: bytes) -> bytes:
    if source.count(old) != 1:
        raise ValueError(f'unreviewed Uncanny Dodge seam: {old!r}')
    return source.replace(old, new, 1)


def transform(source: bytes) -> tuple[bytes, dict]:
    """Return derived combat module bytes and JSON-ready evidence; fail on drift."""
    level, uid, rules = _rules()
    bodies = {name: _body(source, name) for name in BODIES}
    # Count the declaration and the five reviewed hostileTurn calls.
    if len(re.findall(rb'\breaction\b', source)) != 6:
        raise ValueError('unreviewed generated combat.reaction references')
    react = bodies['reaction']
    newline = b'\r\n' if b'\r\n' in react else b'\n'
    opt = VISIBILITY_OPTION.encode('ascii')
    patched_react = _once(react, b"attack=false,damageType=''){", b"attack=false,damageType='',visibility,hitAttacker){")
    base = b"&&p.cls==='Rogue'&&p.level>=" + str(level).encode('ascii')
    patched_react = _once(patched_react, b'  if(a.react&&physical' + base + b'){amount=Math.floor(amount/2);a.react=false;}', newline.join((
        b'  if(a.react&&attack===true' + base + b'&&a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated){',
        b"    const visible=typeof visibility==='function'?visibility({day,defender:a,attacker:hitAttacker}):visibility;",
        b"    if(typeof visible!=='boolean')throw Error('Uncanny Dodge visibility unknown for '+m.name+' attack-roll hit');",
        b'    if(visible){amount=Math.floor(amount/2);a.react=false;}',
        b'  }',
    )))
    hostile = bodies['hostileTurn']
    patched_hostile = _once(hostile, b"?'psychic':''));", b"?'psychic':''),opt." + opt + b',e);')
    patched = _once(_once(source, react, patched_react), hostile, patched_hostile)
    return patched, dict(
        edition=EDITION, producerSha256=sha(Path(__file__).read_bytes()),
        originalCombatSha256=sha(source), derivedCombatSha256=sha(patched),
        originalBodiesSha256={name: pin[2] for name, pin in BODIES.items()}, bodyHashNewlines='LF',
        rules=rules, feature=dict(name='Uncanny Dodge', level=level, uid=uid),
        scope='Native Rogue branch on hostileTurn attack-roll hits, independent of damage type',
        visibility=dict(nativeSeam=VISIBILITY_OPTION, requiredValue=True, whenUnknown='Execution gap before applying the hit damage',
                        authority='Source-referenced arena.canSeeAttacker for the actual defender and attacker; '
                                  'false is an adjudicated inability, not a missing model. No controller option or default sight.'),
        unchanged=['native automatic reaction choice, shared reaction debit and refresh, and round-down damage',
                   'nonattack routes, other class defenses, spell reaction paths and mitigation order'],
    )
