"""Build the addressed 3E prisoner-lane child of ritual_edition."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import ritual_edition as parent, ritual_escape_rules as rules
from .live_pilot import HERE, ROOT, encode, refresh_runtime_manifests, sha, tree
from .native_edition import once


def evidence():
    pins = json.loads((HERE/'ritual_escape_sources.json').read_bytes())
    docs = {}
    for name, pin in pins.items():
        path, pointer = pin['ref'].split('#')
        if path not in docs:
            docs[path] = json.loads((ROOT/path).read_bytes())
        obj = docs[path]
        for key in pointer.split('/')[1:]:
            obj = obj[int(key)] if isinstance(obj, list) else obj[key]
        if sha(encode(obj)) != pin['sha256']:
            raise ValueError(f'changed 3E escape source: {name}: {pin["ref"]}')
    return pins


def install_lanes(adv):
    # In this child only, the 3E registry can return a native participant list.
    # There is still one native generator, one Day, and one Session.
    path = adv/'battle_clock.mjs'
    data = once(path.read_bytes(), b'const o=options(input,ids);', b'''const combatIds=npc?.participants??ids;
      must(combatIds.length && new Set(combatIds).size===combatIds.length && combatIds.every(i=>ids.includes(i)),
        'invalid local initiative roster');
      const o=options(input,combatIds);''')
    data = once(data, b'roster.every(m=>!m.actor.away&&positions.find(p=>p.id===m.id)?.at===zone)',
                b'combatIds.every(i=>!roster[i].actor.away&&positions.find(p=>p.id===roster[i].id)?.at===zone)')
    path.write_bytes(once(data, b'{timingRef:arena.sourceRef,get due()', b'''{timingRef:arena.sourceRef,
        freeOutside:Object.freeze(ids.filter(i=>!combatIds.includes(i)).map(i=>roster[i].id)),get due()'''))

    path = adv/'session.mjs'
    data = once(path.read_bytes(), b'if(this.#nativeLane || this.#nativeClock.resting(actorId))return true; // full-party exclusive lease',
                b'if(this.#nativeLane&&!this.#nativeLane.freeOutside.includes(actorId)||this.#nativeClock.resting(actorId))return true;')
    # Keep an already-active winch action when people in a separate room enter.
    # No action of anyone in the encounter (including NPCs) can overlap it.
    data = once(data, b"        // The source reaction and aura helpers can inspect the whole party. No\n        // partial lease, and no silently cancelling or duplicating a scene job.\n        for(const id of this.#actors.keys())requireThat(!this.#occupiedBy(id,'exclusive'),'joint action timing not bound');", b'''        for(const id of this.#actors.keys()){
          const rear=spec.npcOperationId==='3e-temple'&&this.#verification?.groups.party.includes(id)&&this.position(id).at==='winch';
          requireThat(rear||!this.#occupiedBy(id,'exclusive'),'joint action timing not bound');
        }''')
    path.write_bytes(once(data, b'actors:[...this.#actors.keys()],channel:',
                          b'actors:[...this.#actors.keys()].filter(id=>!lane.freeOutside.includes(id)),channel:'))


def build(work, picks=None):
    base = parent.build(work, picks)
    work = base.parent
    frozen = tree(base)
    if frozen['manifest.json'] != base.name or json.loads((base/'manifest.json').read_bytes()) != {
            k: v for k, v in frozen.items() if k != 'manifest.json'}:
        raise ValueError('damaged 3E parent')
    pins = evidence()
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'edition'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        rules.install(adv)
        install_lanes(adv)
        for name in ('ritual_escape.mjs', 'ritual_escape_policy.mjs'):
            shutil.copyfile(HERE/name, adv/name)
        (adv/'ritual-escape-binding.json').write_bytes(encode(dict(
            parent=base.name, refs=pins, producers={p.name: sha(p.read_bytes()) for p in (
                Path(__file__), Path(rules.__file__))})))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        (dest/'manifest.json').write_bytes(manifest)
        if tree(base) != frozen:
            raise RuntimeError('changed 3E parent')
        if not out.exists():
            dest.rename(out)
        elif tree(out) != tree(dest):
            raise ValueError('damaged addressed 3E escape edition')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--pick', action='append')
    args = parser.parse_args()
    print(build(args.work, args.pick))
