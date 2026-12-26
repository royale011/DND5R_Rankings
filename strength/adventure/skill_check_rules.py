"""Reviewed skill-check correction for derived copies of the standard Day module.

Pass generated actions.mjs bytes to transform(), write the returned bytes only
in the staging sibling, and record the returned provenance before hashing it.
This helper has no runtime write API. It does not qualify new class features.
"""
from __future__ import annotations

import json
from pathlib import Path

from .live_pilot import ROOT, encode, sha

EDITION = 'adventure-native-skill-check-rules-v1'
FIGHTER = '5etools-src/data/class/class-fighter.json'
FEATURES = {
    'Second Wind': (1, '9328bf5879047dba4b93747c225c9b1bd1270c0ac63882c147babbf3d91b6d6c'),
    'Tactical Mind': (2, '7e0cae056eb338bc1f9689fa6fafe7afd06e94657ecbf37dc866ca2b4be6395c'),
}
BODIES = {
    'skillValue': (b'  skillValue(', b'  best(', 'eca9c85338683e0b5427b070cee80ad98bda5425a41e6367bf73a7b567e99821'),
    'check': (b'  check(', b'  scout(', '6777616ee858984916bde7c75884a9f6d101362b3f294586178a7dff37728a2f'),
}


def _rules() -> dict:
    data = (ROOT / FIGHTER).read_bytes()
    doc = json.loads(data)
    [base] = [r for r in doc['class'] if (r['name'], r['source']) == ('Fighter', 'XPHB')]
    document_hash = sha(data)
    features = {}
    for name, (level, expected) in FEATURES.items():
        [(i, row)] = [(i, r) for i, r in enumerate(doc['classFeature'])
                      if (r['name'], r['className'], r['classSource'], r['source'], r['level'])
                      == (name, 'Fighter', 'XPHB', 'XPHB', level)]
        uid = f'{name}|Fighter|XPHB|{level}'
        if uid not in base['classFeatures'] or sha(encode(row['entries'])) != expected:
            raise ValueError(f'unreviewed XPHB Fighter feature: {uid}')
        pointer = f'/classFeature/{i}'
        features[name] = dict(level=level, uid=uid, entriesSha256=expected, sourceRef=dict(
            path=FIGHTER, pointer=pointer, name=name, sha256=document_hash,
            sourceId=f'XPHB:{FIGHTER}#{pointer}', visibility='public'))
    return features


def _body(source: bytes, name: str) -> bytes:
    start, end, expected = BODIES[name]
    if source.count(start) != 1 or source.count(end) != 1 or source.index(end) < source.index(start):
        raise ValueError(f'unreviewed Day.{name} boundaries')
    body = source[source.index(start):source.index(end)]
    if sha(body.replace(b'\r\n', b'\n')) != expected:
        raise ValueError(f'unreviewed generated Day.{name} body')
    return body


def _once(source: bytes, old: bytes, new: bytes) -> bytes:
    if source.count(old) != 1:
        raise ValueError(f'unreviewed skill-check seam: {old!r}')
    return source.replace(old, new, 1)


def transform(source: bytes) -> tuple[bytes, dict]:
    """Return (patched module bytes, JSON-ready rule evidence); fail on drift.

    Only the two reviewed methods are pinned, so a derived constructor (such
    as party_battle_edition.adopt) can compose without changing the check seam.
    Pass standard-source XPHB profiles; no inference for named multiclasses,
    subclass/publication records, or any other chassis that can carry wind.
    """
    features = _rules()
    value, check = (_body(source, name) for name in BODIES)
    # Keep the exact Tactical Combatant branch and its selection heuristic.
    # Elsewhere do not make wind an acquisition grant, just exclude the one
    # verified case where the counter exists before Tactical Mind is gained.
    fixed_value = _once(value, b'if(a.wind)chance+=.16;',
                        b"if(a.wind&&(allowsNativeWindCheck(p)||paidChoice(p)==='Tactical Combatant'))chance+=.16;")
    fixed_check = _once(check, b'else if(total<dc&&a.wind){', b'else if(total<dc&&a.wind&&allowsNativeWindCheck(p)){')
    patched = _once(_once(source, value, fixed_value), check, fixed_check)
    decl = b'export class Day {'
    guard = b'const allowsNativeWindCheck='
    if guard in source:
        raise ValueError('unexpected existing native wind check gate')
    level = str(features['Second Wind']['level']).encode('ascii')
    newline = b'\r\n' if b'\r\n' in value else b'\n'
    patched = _once(patched, decl, newline.join((
        b'// XPHB Fighter: Second Wind at 1 is not Tactical Mind at 2 (skillCheckRules evidence).',
        guard + b"p=>!(p.cls==='Fighter'&&p.level===" + level + b"&&p.short===''&&!p.publication&&!p.named);",
        decl,
    )))
    return patched, dict(
        edition=EDITION, producerSha256=sha(Path(__file__).read_bytes()),
        originalActionsSha256=sha(source), derivedActionsSha256=sha(patched),
        originalBodiesSha256={name: pin[2] for name, pin in BODIES.items()}, bodyHashNewlines='LF',
        features=features, scope='Standard source base XPHB Fighter level 1, unpaid wind fallback and its skillValue bonus',
        unchanged=['Tactical Combatant branch and its selection bonus', 'automatic level-2+ attempt policy',
                   'cost only if the d10 alone rescues the check at this stage', 'Second Wind capacity and rest recovery',
                   'non-Fighter, subclass, publication and named profile behavior (not adjudicated here)'],
    )
