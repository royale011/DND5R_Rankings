"""Build the bounded 4C Gate regression beside (not in) its native party.

python -m strength.adventure.gate_edition --work /tmp/gate
node <printed-directory>/gate_transport.mjs
"""
import argparse
from pathlib import Path
import tempfile

from . import party_edition
from .live_pilot import HERE, encode, sha, tree

# Review the complete objects, not just extracted speeds/numbers. Book sections
# include round/turn, five-foot grid, size and occupied-space movement rules.
BOOK = '/bookData/0/data/1/entries/16/entries/'
RULES = [
    ('spells/spells-xphb', '/spell/157', 'Gate', '28d99f69572c29ed55c8ae0e85dd8c7fcb21dc1484e9b3c8b09a7246f7b8ef4a'),
    ('bestiary/bestiary-xmm', '/monster/101', 'Commoner', '76fde1ba78627fbdc26a1118a630784b3a63e5b24d28f6762d946f3816891064'),
    ('actions', '/action/6', 'Dash', '321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc'),
    ('conditionsdiseases', '/status/2', 'Concentration', 'be5b2601e1c4b4464bdf2ffcf825626788e928f80252afdb6fb35e704df02bef'),
    ('conditionsdiseases', '/condition/13', 'Incapacitated', 'df82dcac74cf85647cb27c56180bbe7d5f3e36b4136e88717b4a1473727b1c9f'),
    ('book/book-xphb', BOOK+'2', 'The Order of Combat', 'ed6421d513d600c56dc4648600d2ab8280218473154d51fcb77685198d7297ff'),
    ('book/book-xphb', BOOK+'3', 'Movement and Position', 'b0799c41b6b10736715e93e7bbb64fee5eaddeb027c5e9589b357886613f26b1'),
    ('variantrules', '/variantrule/205', 'Speed', 'b37fbe272077360a241018848d044481890b5e19bc1d125cade5889a93e62571'),
]


def sources():
    result = {}
    for stem, pointer, name, reviewed in RULES:
        path = f'5etools-src/data/{stem}.json'
        ref = dict(path=path, pointer=pointer, sha256=party_edition.document(path)[0], name=name,
                   visibility='public', sourceId=f'{path}#{pointer}')
        row = party_edition.read_ref(ref)
        if row['name'] != name or sha(encode(row)) != reviewed:
            raise ValueError('review changed rule: '+name)
        result[name] = dict(ref=ref, rowSha256=reviewed, row=row)
    return result


def build(work):
    work = Path(work).resolve()
    rules = sources()
    pick = 'Cleric:17:0:0:0:0'
    native = party_edition.build(work, [pick])
    if sha((native/'manifest.json').read_bytes()) != native.name:
        raise ValueError('invalid native party address')
    files = {n: (HERE/n).read_bytes() for n in ('gate_transport.mjs', 'gate_geometry.mjs', 'session.mjs')}
    files['gate.json'] = encode(dict(card='4C', rankEligible=False, pick=pick, native=native.name,
                                     rules=rules, producerSha256=sha(Path(__file__).read_bytes())))
    hashes = {n: sha(b) for n, b in files.items()}
    files['manifest.json'] = encode(hashes)
    address = sha(files['manifest.json'])
    dest = work/address
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'gate'
            stage.mkdir()
            for n, b in files.items():
                (stage/n).write_bytes(b)
            stage.rename(dest)
    if tree(dest) != dict(hashes, **{'manifest.json': address}):
        raise ValueError('damaged Gate edition')
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    print(build(parser.parse_args().work))
