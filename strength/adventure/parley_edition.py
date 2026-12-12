"""在外部目录生成独立的 4B 版本；不在父版本内就地安装。"""
import json
from pathlib import Path
import shutil
import tempfile
from . import party_edition, parley_rules
from .live_pilot import HERE, ROOT, encode, sha, tree, write, refresh_runtime_manifests

PICKS = tuple(f'{cls}:17:0:0:0:0' for cls in ('Wizard', 'Bard', 'Rogue', 'Sorcerer'))
MODULES = ('parley.mjs', 'parley_policy.mjs', 'objectives.mjs', 'card_contracts.mjs')


def lock_skill(selection):
    # The 13-column native skills projection has Tools but no Sleight. The
    # original paid build has BOTH; don't infer a negative from the projection.
    import cards
    path = 'docs/work-notes/base-class-trial/cards.py'
    fingerprint = sha((ROOT/path).read_bytes())
    party_edition.require(Path(cards.__file__).resolve() == ROOT/path and
                          fingerprint == '421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f',
                          'review changed character build')
    card = cards.Card(selection['identity'], selection['level'])
    profile = selection['profile']
    trained, expert = card.trained('Sleight'), card.expert('Sleight')
    party_edition.require(card.cls == 'Rogue' and trained and expert and not card.gear and not profile['gear'] and
                          (card.stat('dex'), card.prof) == (profile['stat'][1], profile['pb']) and
                          card.mod('Sleight', 'dex') == card.stat('dex') + 2*card.prof,
                          'unreviewed skill or equipment selection')
    return dict(selection=selection['sourceId'], trained=trained, expertise=expert, source=path,
                sourceSha256=fingerprint, symbol='SKILLS + Card.trained/expert/mod')


def build(work):
    work = Path(work).resolve()
    party_edition.require(not work.is_relative_to(ROOT), 'external work directory required')
    rules = parley_rules.evidence()
    base = party_edition.build(work, PICKS)
    parent = tree(base)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        dest = Path(tmp)/'parley'
        shutil.copytree(base, dest)
        (dest/'manifest.json').unlink()
        adv = dest/'adventure'
        packet = json.loads((dest/'packet.json').read_bytes())
        refs = {r['sourceId']: r for r in packet['sources']}
        for row in rules['rules'].values():
            r = row['ref']
            party_edition.require(refs.get(r['sourceId'], r) == r, 'changed source alias')
            refs[r['sourceId']] = r
        packet['sources'] = list(refs.values())
        (dest/'packet.json').write_bytes(encode(packet))
        for filename in MODULES:
            shutil.copyfile(HERE/filename, adv/filename)
        write(adv/'parley-rules.json', encode(rules))
        write(adv/'parley-origin.json', encode(dict(parent=base.name, picks=PICKS,
              lockSkill=lock_skill(packet['selections'][PICKS[2]]), criteria='4B-actual-hostage-release-v1',
              producers={f: sha((HERE/f).read_bytes()) for f in ('parley_rules.py', 'parley_edition.py')})))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        if out.exists():
            party_edition.require(tree(out) == tree(dest), 'damaged parley edition')
        else:
            dest.rename(out)
    party_edition.require(tree(base) == parent, 'changed parent edition')
    return out


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    print(build(parser.parse_args().work))
