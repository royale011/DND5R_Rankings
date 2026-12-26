"""Materialize source-qualified relocation beside its native party, not in it.

python -m strength.adventure.relocation_edition --work /tmp/relocation
Optional --pick and --growth-choices use the same contract as party_edition.
"""
import argparse
from pathlib import Path
import tempfile

from . import party_edition
from .live_pilot import HERE, encode, sha, tree

SPELLS = 'spells/spells-xphb'
BOOK = 'book/book-xphb'
CLERIC = 'class/class-cleric'
RULES = (
    (SPELLS, '/spell/99', 'Dimension Door', '15b4889caf4d9360e662431bfd36698fec60222841fa7048c153fe62e309eb8a'),
    (SPELLS, '/spell/350', 'Teleport', '97247c2523e710db51eed7ee2d7b964cf242d6d48506cc05c12cee175e45e1bc'),
    (SPELLS, '/spell/387', 'Word of Recall', '69632101eca24e4067dc2d9bddaf198f5bc1176b340e4247e85a9c0e2d8da8d1'),
    (SPELLS, '/spell/384', 'Wish', 'e4ec2d1164e5b6d5d0d049ecd2ac2c2977c8dc9b8134ce83ca4c31bb380b8d61'),
    ('variantrules', '/variantrule/220', 'Teleportation', 'a95a2c24218c6bd5996edb75cbfb2d5c7054befef0b495ecd5184a39c6cb5927'),
    ('variantrules', '/variantrule/200', 'Size', '35e431369596e1cb52b90be58bd7552cd7cf84c99f110cf326d5899b96195b24'),
    ('variantrules', '/variantrule/147', 'Long Rest', '8e4401307279c9fdaa94916ce964a32b34a8b4008edcd7ea3f6ac96fb2a85052'),
    (BOOK, '/bookData/0/data/7/entries/3/entries/4/entries/1', 'One Spell with a Spell Slot per Turn', 'b79ea9119c79f1287ca850bf353d285d89e26366169176c06e59c8956e9f9ba7'),
    (BOOK, '/bookData/0/data/7/entries/3/entries/5', 'Range', '6c64accd57c143ae327fb2ab287a791d891c83758bd12ed2af200bb457587423'),
    (BOOK, '/bookData/0/data/7/entries/3/entries/8/entries/1', 'Targets', '12e28c9100ce0ead70f245193857678f5c5411d9b2d8609aeaed3f75295eb405'),
    (BOOK, '/bookData/0/data/1/entries/17', 'Damage and Healing', '624af2b43538b74caa98a62e7ad0bc0a1851a7060bd5b8cd4abd7faf2cd022e0'),
    (CLERIC, '/classFeature/26', 'Spellcasting', '0eef7e729201ec88281e2642fd0442b5c0af7c5e2e12e481234401eacdd77ad5'),
    (CLERIC, '/classFeature/39', 'Divine Intervention', '81475432e6f87cfffaf98869c590aadaf01f4d8d12fd40c5d6b2a0e43f4a8c3d'),
    (CLERIC, '/classFeature/45', 'Greater Divine Intervention', 'c4ff1e7e4a3f2726cdadf46de364f358cbfbca9c7a5e5780b9e65f79ef969738'),
    ('items', '/item/390', 'Cape of the Mountebank', '13df614b7e3ae065f01800bae4be68935205300e5e40476619bf3ab987fff120'),
    ('items', '/item/1033', 'Helm of Teleportation', '21effc9486f4b85ff91ab23f347d4d31d4a56334d558ad93c98cd223144a18f3'),
)
WIZARD = 'Wizard:17:0:0:0:0'
CLERIC_PICK = 'Cleric:17:0:0:0:0'
# One complete initial build, not a universal Wizard book. These decisions
# happen before the scene; no gear/profiles or retroactive copying is injected.
BOOK_CHOICES = (
    ('Mage Armor', 'Magic Missile', 'Shield', 'Detect Magic', 'Alarm', 'Sleep'),
    ('Feather Fall', 'Find Familiar'), ('Web', 'Misty Step'), ('Knock', 'Invisibility'),
    ('Counterspell', 'Dispel Magic'), ('Haste', 'Hypnotic Pattern'), ('Dimension Door', 'Arcane Eye'),
    ('Polymorph', 'Greater Invisibility'), ('Passwall', 'Wall of Force'), ('Telekinesis', 'Scrying'),
    ('Contingency', 'Disintegrate'), ('Globe of Invulnerability', 'True Seeing'), ('Teleport', 'Forcecage'),
    ('Plane Shift', 'Project Image'), ('Maze', 'Mind Blank'), ('Demiplane', 'Antimagic Field'), ('Wish', 'Foresight'),
)


def wizard_choices(book=BOOK_CHOICES):
    names = [n for row in book for n in row]
    # Exactly 22 ordinary preparations; Dimension Door is already in names[:19].
    return dict(growth=[[n + '|XPHB' for n in row] for row in book],
                prepared=names[:19] + [book[i][0] for i in (11, 12, 16)])


def sources():
    result = {}
    for stem, pointer, name, reviewed in RULES:
        path = f'5etools-src/data/{stem}.json'
        ref = dict(path=path, pointer=pointer, sha256=party_edition.document(path)[0],
                   visibility='public', name=name)
        row = party_edition.read_ref(ref)
        if row['name'] != name or sha(encode(row)) != reviewed:
            raise ValueError('review changed relocation rule: ' + name)
        ref['sourceId'] = f'{row.get("source", "XPHB")}:{path}#{pointer}'
        result[name] = dict(ref=ref, row=row, rowSha256=reviewed)
    return result


def build(work, picks=None, *, growth_choices=None):
    work = Path(work).resolve()
    if picks is None:
        picks = [WIZARD, CLERIC_PICK]
        if growth_choices is None:
            growth_choices = {WIZARD: wizard_choices()}
    rules = sources()
    native = party_edition.build(work, picks, growth_choices=growth_choices)
    if sha((native/'manifest.json').read_bytes()) != native.name:
        raise ValueError('wrong native party address')
    files = {n: (HERE/n).read_bytes() for n in ('relocation.mjs', 'session.mjs')}
    files['relocation.json'] = encode(dict(edition='source-relocation-v1', rankEligible=False, picks=picks,
                                           native=native.name, rules=rules, producerSha256=sha(Path(__file__).read_bytes())))
    hashes = {n: sha(b) for n, b in files.items()}
    files['manifest.json'] = encode(hashes)
    address = sha(files['manifest.json'])
    dst = work/address
    if not dst.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            stage = Path(tmp)/'relocation'
            stage.mkdir()
            for n, data in files.items():
                (stage/n).write_bytes(data)
            stage.rename(dst)
    if tree(dst) != dict(hashes, **{'manifest.json': address}):
        raise ValueError('damaged relocation edition')
    return dst


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--pick', action='append')
    parser.add_argument('--growth-choices', type=Path)
    args = parser.parse_args()
    print(build(args.work, args.pick, growth_choices=party_edition.growth_file(args.growth_choices) if args.growth_choices else None))
