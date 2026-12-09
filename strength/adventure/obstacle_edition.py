"""Build an addressed obstacle runtime beside a freshly materialized native party.

python -m strength.adventure.obstacle_edition --work /tmp/obstacles
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile

from . import party_edition, source_access, turn_rules
from .live_pilot import encode, sha
from .native_edition import source_rows

HERE = Path(__file__).resolve().parent
# The COMPLETE public rows read for the implementations. A changed print
# requires review, not just a new manifest computed from the changed bytes.
REVIEWED = {
    'Knock': 'acf13049fac445fa84085a53b7d1ba6176d28c1b321430ec8eb10ffb685f8d2a',
    'Passwall': '642832a0034bea98f089283849fad536ba0a2dd5bde715cf971035f829f92a07',
    'Stone Shape': '6cef045bc07d5eb5a495e8a948d25d16a703527671261af2d69cf3eadf93cc03',
}


def rules():
    out = {}
    for r in source_rows('5etools-src/data/spells/spells-xphb.json', 'spell', lambda r: r['name'] in REVIEWED):
        ref = r['ref']
        row = party_edition.read_ref(ref)
        n = row['name']
        if sha(encode(row)) != REVIEWED[n] or n in out:
            raise ValueError('unreviewed or ambiguous print: ' + n)
        out[n] = dict(ref=ref, row=row, rowSha256=REVIEWED[n])
    if out.keys() != REVIEWED.keys():
        raise ValueError('missing reviewed print')
    return out


def default_picks():
    """Find ordinary, replaceable occupations in these two real cohorts.
    The integration test separately selects a level-20 duplication grant."""
    os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
    picks = []
    for cls, lv, spell, basis in [('Wizard', 9, 'Knock', 'spellbook'), ('Cleric', 7, 'Stone Shape', 'class-list')]:
        projection = source_access.build(cls, lv)
        choices = [(i, j) for i, family in enumerate(projection['profiles'])
                   for j, a in enumerate(family['alternatives']) if a['planner'] and
                   a['planner']['profile']['releasable'] and any(g['resource'] == spell and
                   a['grantBasis'][g['id']] == basis for g in a['planner']['grants'])]
        if not choices:
            raise ValueError('missing represented regression selection: ' + cls)
        i, j = choices[0]
        picks.append(f'{cls}:{lv}:0:0:{i}:{j}')
    return picks


def build(work, picks=None):
    prints = rules()
    work = Path(work).resolve()
    picks = default_picks() if picks is None else list(picks)
    native = party_edition.build(work, list(dict.fromkeys(picks)))
    if sha((native/'manifest.json').read_bytes()) != native.name:
        raise ValueError('invalid party address')
    actor_path = json.loads((native/'packet.json').read_bytes())['nativePath']
    refs = turn_rules.evidence(native, actor_path, parent=native.name)
    base_session = (HERE/'session.mjs').read_bytes()
    derived = turn_rules.session(base_session, standalone=True)
    files = {'session.mjs': derived,
             'obstacle_policy.mjs': (HERE/'obstacle_policy.mjs').read_bytes(),
             'obstacles.mjs': turn_rules.obstacle_entry((HERE/'obstacles.mjs').read_bytes()),
             'turn_authority.mjs': (HERE/'turn_authority.mjs').read_bytes(),
             'own-turn-binding.mjs': turn_rules.binding(f'../{native.name}/{actor_path}',
                                                        f"../{native.name}/{refs['healing']['path']}", refs)}
    files['obstacle.json'] = encode(dict(native=native.name, picks=picks, prints=prints, ownTurns=refs,
                                          derivedSession=dict(path='session.mjs', originalSha256=sha(base_session),
                                                              sha256=sha(derived)),
                                          producer=sha(Path(__file__).read_bytes())))
    manifest = encode({n: sha(b) for n, b in files.items()})
    files['manifest.json'] = manifest
    dest = work/sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'edition'
            stage.mkdir()
            for n, b in files.items():
                (stage/n).write_bytes(b)
            stage.rename(dest)
    if set(dest.iterdir()) != {dest/n for n in files} or any((dest/n).read_bytes() != b for n, b in files.items()):
        raise ValueError('damaged obstacle edition')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--pick', action='append')
    args = parser.parse_args()
    print(build(args.work, args.pick))
