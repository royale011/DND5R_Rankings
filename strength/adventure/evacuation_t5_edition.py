"""Cold, unranked T5 episode. Never patch the installed Party edition."""
import argparse
import json
from pathlib import Path
import tempfile

from . import party_edition, turn_rules
from .live_pilot import HERE, ROOT, encode, sha
from .module_loot_review import Sources, at

PICKS = [c + ':17:0:0:0:0' for c in ('Wizard', 'Cleric', 'Warlock', 'Rogue')]


def rules():
    spec = json.loads((HERE/'evacuation_t5_sources.json').read_bytes())
    src = Sources(ROOT, spec['sourceCommit'])
    path = spec['path']
    doc = src.read(path)
    if src.document_hashes[path] != spec['fileSha256']:
        raise ValueError('changed ToFW file')
    for key, ptr, expected, claim in spec['pins']:
        row = at(doc, ptr)
        if not claim or row['id'] != key or sha(encode(row)) != expected:
            raise ValueError('changed ToFW object: ' + ptr)
    c = spec['contract']
    raw = (ROOT/c['path']).read_bytes()
    if sha(raw) != c['fileSha256'] or sha(encode(at(json.loads(raw), c['pointer']))) != c['objectSha256']:
        raise ValueError('review changed 4C contract')
    for name,h in spec['sharedSha256'].items():
        if sha((HERE/name).read_bytes()) != h:
            raise ValueError('review changed shared binding: ' + name)
    return spec


def build(work):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external workspace required')
    rules()
    native = party_edition.build(work, PICKS)
    if sha((native/'manifest.json').read_bytes()) != native.name:
        raise ValueError('invalid party address')
    actors = json.loads((native/'packet.json').read_bytes())['nativePath']
    turns = turn_rules.evidence(native, actors, parent=native.name)
    files = {n:(HERE/n).read_bytes() for n in ('evacuation_t5.mjs', 'evacuation_t5_geometry.mjs', 'evacuation_t5_policy.mjs', 'evacuation_t5_sources.json', 'objectives.mjs', 'card_contracts.mjs', 'transport.mjs', 'turn_authority.mjs')}
    files['session.mjs'] = turn_rules.session((HERE/'session.mjs').read_bytes(), standalone=True)
    files['own-turn-binding.mjs'] = turn_rules.binding(f'../{native.name}/{actors}', f"../{native.name}/{turns['healing']['path']}", turns)
    files['t5.json'] = encode(dict(base=native.name, picks=PICKS, turns=turns, rankEligible=False, producer=sha(Path(__file__).read_bytes())))
    manifest = encode({n:sha(b) for n,b in files.items()})
    files['manifest.json'] = manifest
    dest = work/sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'episode'
            stage.mkdir()
            for n,b in files.items():
                (stage/n).write_bytes(b)
            stage.rename(dest)
    if set(dest.iterdir()) != {dest/n for n in files} or any((dest/n).read_bytes()!=b for n,b in files.items()):
        raise ValueError('damaged addressed T5 episode')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    print(build(parser.parse_args().work))
