"""Build a source Warlock recovery episode, retaining the real Party and turns."""
from pathlib import Path
import json
import os
import shutil
import tempfile
from . import party_edition, turn_rules
from .live_pilot import HERE, ROOT, encode, sha, tree, write, refresh_runtime_manifests

LEVELS = [1, 2, 10, 11, 16, 17, 19, 20]
PICKS = [f'Warlock:{level}:0:0:0:0' for level in LEVELS]


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'external recovery work required')
    base = party_edition.build(work, PICKS)
    original = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as temp:
        dest = Path(temp) / 'edition'
        shutil.copytree(base, dest); (dest / 'manifest.json').unlink()
        adv = dest / 'adventure'
        packet = json.loads((dest / 'packet.json').read_bytes())
        refs = turn_rules.evidence(dest, packet['nativePath'])
        rel = lambda p: os.path.relpath(dest / p, adv).replace(os.sep, '/')
        write(adv / 'cunning-own-turns.mjs', turn_rules.binding(rel(packet['nativePath']), rel(refs['healing']['path']), refs))
        shutil.copyfile(HERE / 'turn_authority.mjs', adv / 'turn_authority.mjs')
        write(adv / 'cunning-session.mjs', turn_rules.session((HERE / 'session.mjs').read_bytes()))
        shutil.copyfile(HERE / 'cunning_scene.mjs', adv / 'cunning_scene.mjs')
        write(adv / 'cunning-episode.json', encode(dict(levels=LEVELS, picks=PICKS,
            parentEdition=base.name, scope='Actual source recovery and casting transactions; no spell target effects, standard mixed-level party or ranked adventure')))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest)); out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'changed recovery edition')
        else:
            dest.rename(out)
        party_edition.require(tree(base) == original, 'changed parent party edition')
        return out
