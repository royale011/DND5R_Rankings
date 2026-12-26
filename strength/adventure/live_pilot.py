"""Build the isolated Cleric5/Rogue5 probe. Run in a fresh source-only process."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
EDITION = 'adventure-live-cr5-v1'
OLD = b'[this.arcanum,this.prepared]=preparedFormulas(p,day,window,planned(p,day,window,world));'
NEW = b'''const bindings=world.adventurePrepared;
    if(!bindings||!Object.hasOwn(bindings,p.adventureActorId))throw new Error('missing adventure preparation binding');
    const binding=bindings[p.adventureActorId];
    if(!Array.isArray(binding.prepared)||!Array.isArray(binding.arcanum))throw new Error('invalid adventure preparation binding');
    this.arcanum=new Set(binding.arcanum);this.prepared=new Set(binding.prepared);'''


def sha(b): return hashlib.sha256(b).hexdigest()

def encode(x): return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()

def write(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f: f.write(b)

def tree(root):
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}


def refresh_runtime_manifests(root):
    """A copied, modified runtime needs its OWN truthful inner manifest."""
    for path in Path(root).rglob('function-engine.json'):
        files={p.relative_to(path.parent).as_posix():sha(p.read_bytes())
               for p in sorted(path.parent.rglob('*')) if p.is_file() and p!=path}
        path.write_bytes(encode(files))


def ref(path, section, name):
    b = (ROOT / path).read_bytes()
    rows = json.loads(b)[section]
    [(i, row)] = [(i, r) for i, r in enumerate(rows) if r.get('name') == name and r.get('source') == 'XPHB' and
                 (section != 'classFeature' or (r.get('className') == 'Cleric' and r.get('classSource') == 'XPHB' and r.get('level') == 1))]
    pointer = f'/{section}/{i}'
    return {'path': path, 'pointer': pointer, 'sourceId': f'XPHB:{path}#{pointer}', 'sha256': sha(b), 'visibility': 'public'}, row


def materialize(cold, dest):
    # Apply the same reviewed corrections as the real current replay kernel.
    # Copy its immutable output; never patch that cache in place.
    from strength.function.kernel import materialize as current_kernel
    cold.ensure_program('standard')
    runtime = current_kernel(cold,'standard')
    shutil.copytree(runtime,dest/'runtime'/'standard')


def build(work):
    work = Path(work).resolve()
    if work == ROOT or work.is_relative_to(ROOT): raise ValueError('use a temporary workspace outside the source tree')
    os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
    from strength.function.cold_context import Cold
    from strength.adventure.inputs import produce
    work.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as t:
        tmp = Path(t); original = tmp/'original'; bundle = tmp/'edition'
        with Cold(tmp/'cold') as cold: materialize(cold,original)
        legacy = tree(original)
        shutil.copytree(original,bundle)
        [kernel] = [p for p in bundle.rglob('*.mjs') if OLD in p.read_bytes()]
        b = kernel.read_bytes()
        if b.count(OLD)!=1 or b.count(b'new Actor(p,w,day,3,policy)')!=1: raise ValueError('unreviewed Actor preparation/rest seam')
        kernel.write_bytes(b.replace(OLD,NEW))
        adv = bundle/'adventure'; adv.mkdir()
        [info] = [p for p in HERE.glob('*.mjs') if b'export function createInformationResolver(' in p.read_bytes() and b'export class KnowledgeLedger' in p.read_bytes()]
        for name in ('capabilities.mjs','preparation.mjs','session.mjs','rest.mjs','policy.mjs','dispatch_policy.mjs','casting.mjs','live_actor.mjs','live_pilot.mjs'):
            shutil.copyfile(HERE/name,adv/name)
        shutil.copyfile(info,adv/'information.mjs')
        write(adv/'native.mjs',('export {Actor,prepareProfiles,Dice} from '+json.dumps(os.path.relpath(kernel,adv).replace(os.sep,'/'))+';\n').encode())
        cast, spell = ref('5etools-src/data/spells/spells-xphb.json','spell','Speak with Dead')
        grant, feature = ref('5etools-src/data/class/class-cleric.json','classFeature','Spellcasting')
        evidence = json.dumps(feature['entries']).lower()
        if not all(s in evidence for s in ('long rest','prepared','holy symbol','spellcasting focus')): raise ValueError('review Cleric preparation/focus grant')
        if spell['level']!=3 or spell['time'][0]['unit']!='action' or spell['time'][0]['number']!=1: raise ValueError('review spell adapter')
        profiles = {}; selection = {}; world = None
        for cls in ('Cleric','Rogue'):
            input_ = produce(cls,5,window=0,stock=0,paid=False)
            raw = input_['profiles'][0]['alternatives'][0]
            if raw['cls']!=cls or raw['level']!=5 or raw.get('short') or raw.get('publication'): raise ValueError('not an ordinary base profile')
            if world is not None and world!=input_['world']: raise ValueError('cohort mismatch')
            world = input_['world']; profiles[cls] = raw
            selection[cls] = {'family':0,'alternative':0,'families':len(input_['profiles']),'input_sha256':sha(encode(input_)),
                              'profile_sha256':sha(encode(raw)),'source_spell_count':input_['source_spell_count'],
                              'generator_sha256':input_['producer_sha256'],'input_edition':input_['input_edition']}
        packet = {'edition':EDITION,'world':world,'profiles':profiles,'grant':grant,'spell':cast,'selection':selection,
                  'producer_sha256':sha(Path(__file__).read_bytes()),'controller_sha256':sha((adv/'live_pilot.mjs').read_bytes()),
                  'legacy_tree_sha256':sha(encode(legacy)),'legacy_actor_sha256':sha(b),'actor_path':kernel.relative_to(bundle).as_posix(),
                  'information_source':info.relative_to(ROOT).as_posix()}
        write(bundle/'packet.json',encode(packet))
        refresh_runtime_manifests(bundle)
        manifest = tree(bundle); address = sha(encode(manifest)); write(bundle/'manifest.json',encode(manifest))
        if tree(original)!=legacy: raise RuntimeError('original executable changed')
        dest = work/address
        if dest.exists():
            if tree(dest)!=tree(bundle): raise ValueError('content-address collision')
        else: bundle.rename(dest)
        return dest


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--work',type=Path,required=True)
    print(build(parser.parse_args().work))
