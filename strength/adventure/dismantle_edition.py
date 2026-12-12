"""Build a level-20 VEoR child without writing to the addressed Party parent."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import dismantle_rules, party_edition
from .live_pilot import HERE, ROOT, encode, sha, tree, write
from .native_edition import once

PICKS = tuple(f'{cls}:20:0:0:0:0' for cls in ('Wizard', 'Bard', 'Paladin', 'Rogue'))
FILES = ('dismantle.mjs', 'dismantle_combat.mjs', 'dismantle_policy.mjs', 'objectives.mjs', 'card_contracts.mjs')


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'external work directory required')
    rules = dismantle_rules.evidence()
    parent = party_edition.build(work, PICKS)
    before = tree(parent)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        dest = Path(scratch)/'dismantle'
        shutil.copytree(parent, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        # Only the child offers an opt-in composition point before the original
        # IO is frozen/bound. Casting, source membership and rest stay with Party.
        path = adv/'party_source.mjs'
        raw = once(path.read_bytes(), b'currentTurn=null}){', b'currentTurn=null,extendPayment=null}){')
        raw = once(raw, b'const publicIO=Object.freeze({snapshot:io.snapshot,enumerate:io.enumerate,commit:io.commit,plan:io.plan});',
                   b'''const payment=extendPayment?.({id,actor,io}) ?? io;
    const publicIO=Object.freeze({snapshot:payment.snapshot,enumerate:payment.enumerate,commit:payment.commit,plan:io.plan});''')
        path.write_bytes(raw)
        path = dest/'packet.json'
        packet = json.loads(path.read_bytes())
        refs = {(r['sourceId'], r['path'], r['pointer']): r for r in packet['sources']}
        for data in rules['rules'].values():
            r = data['ref']
            key = r['sourceId'], r['path'], r['pointer']
            party_edition.require(key not in refs or refs[key] == r, 'changed source alias')
            refs[key] = r
        packet['sources'] = list(refs.values())
        # Preserve producer key order, including for embedded selection witnesses.
        path.write_text(json.dumps(packet, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
        for name in FILES:
            shutil.copyfile(HERE/name, adv/name)
        write(adv/'dismantle-rules.json', encode(rules))
        write(adv/'dismantle-origin.json', encode(dict(parent=parent.name, picks=PICKS,
            producers={name:sha((HERE/name).read_bytes()) for name in
                       ('dismantle_edition.py', 'dismantle_rules.py', 'dismantle_sources.json')})))
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'damaged dismantle edition')
        else:
            dest.rename(out)
    party_edition.require(tree(parent) == before, 'changed parent edition')
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--run', action='store_true', help='run the declared conditional episode after building')
    p.add_argument('--order', default='1,2,3')
    p.add_argument('--seed', type=int, default=2)
    p.add_argument('--rod-charges', type=int, default=2)
    p.add_argument('--chime-uses', type=int, choices=(0, 1), default=1)
    p.add_argument('--table-mode', choices=('blind', 'open-hp'), default='blind',
                   help='open-hp announces current HP (development control only)')
    a = p.parse_args()
    edition = build(a.work)
    if a.run:
        subprocess.run(['node', '--v8-pool-size=1', str(edition/'adventure/dismantle_policy.mjs'),
                        str(a.seed), a.order, str(a.rod_charges), str(a.chime_uses), a.table_mode], check=True)
    else:
        print(edition)
