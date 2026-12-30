"""Cold child of the 4C T5 episode; never modify either addressed ancestor."""
import argparse
import json
from pathlib import Path
import tempfile

from . import evacuation_t5_edition
from .live_pilot import HERE, ROOT, encode, sha, tree
from .module_loot_review import Sources, at


def rules(parent_rules):
    spec = json.loads((HERE/'evacuation_column_sources.json').read_bytes())
    src = Sources(ROOT, parent_rules['sourceCommit'])
    chapter = parent_rules['path']
    refs, rows = {}, {}
    documents = {chapter: dict(sha256=parent_rules['fileSha256'], pins=spec['extraChapter']), **spec['documents']}
    for path, doc in documents.items():
        parsed = src.read(path)
        if src.document_hashes[path] != doc['sha256']:
            raise ValueError('changed column source: ' + path)
        for key, pointer, digest in doc['pins']:
            row = at(parsed, pointer)
            if sha(encode(row)) != digest:
                raise ValueError('changed column object: ' + pointer)
            refs[key] = ('ToFW:' if path == chapter else 'XPHB:') + path + '#' + pointer
            rows[key] = row
    shift = rows['shift']
    material = shift['components']['m']
    if shift['name'] != 'Plane Shift' or shift['level'] != 7 or material['cost'] != 25000 or material.get('consume'):
        raise ValueError('changed Plane Shift cost')
    return dict(refs=refs, forkText=material['text'], sourceCommit=src.commit)


def build(work):
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external workspace required')
    parent = evacuation_t5_edition.build(work)
    pin = rules(evacuation_t5_edition.rules())
    files = {n: (HERE/n).read_bytes() for n in ('evacuation_column.mjs', 'evacuation_column_policy.mjs',
                                                'evacuation_column_sources.json')}
    files['column.json'] = encode(dict(**pin, parent=parent.name, rankingEligible=False,
                                       producer=sha(Path(__file__).read_bytes())))
    manifest = encode({n: sha(b) for n, b in files.items()})
    files['manifest.json'] = manifest
    dest = work/sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'episode'
            stage.mkdir()
            for n, b in files.items():
                (stage/n).write_bytes(b)
            stage.rename(dest)
    if tree(dest) != {n: sha(b) for n, b in files.items()}:
        raise ValueError('damaged addressed column episode')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True)
    print(build(parser.parse_args().work))
