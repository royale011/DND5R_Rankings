"""Build a separate, preparation-only edition for the projected EFA Maverick."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import inputs, maverick, native_edition, source_access
from .access_evidence import escape
from .card_evidence import AccessSources
from .live_pilot import HERE, ROOT, encode, sha, tree, write

EDITION = 'adventure-maverick-preparation-v1'
RULES_FILE = HERE / 'maverick_rest_rules.json'
LISTS = {('Artificer', 'EFA'), ('Cleric', 'XPHB'), ('Wizard', 'XPHB')}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def rule_sources(public):
    pins = json.loads(RULES_FILE.read_bytes())

    def at(group, key, suffix=''):
        pin = pins[group]
        value, ref = public.at(pin['path'], pin[key] + suffix)
        require(ref['sha256'] == pin['sha256'], 'changed reviewed source: ' + ref['sourceId'])
        return value, ref

    subject, subject_ref = maverick.pinned(public, 'book', 'subclass')
    entry = maverick.pinned(public, 'book', 'entry')[0]
    rules = {'subject': subject_ref}
    for key, name, level in [('spells', 'Maverick Spells', 3), ('prototype', 'Arcane Prototype', 3),
                             ('shortRest', 'Work in Progress', 9), ('finalBreakthrough', 'Final Breakthrough', 15)]:
        obj, ref = maverick.pinned(public, 'book', key)
        uid = f'{name}|Artificer|EFA|Maverick|ExploringEberron24|{level}'
        require((obj['name'], obj['level']) == (name, level), 'changed Maverick feature')
        if key in ('spells', 'prototype'):
            require({'type': 'refSubclassFeature', 'subclassFeature': uid} in entry['entries'], 'unowned level 3 feature')
        else:
            require(uid in subject['subclassFeatures'], 'unowned Maverick feature')
        rules[key] = dict(ref=ref, level=level)
    for key, suffix in pins['inheritedSections'].items():
        rules[key] = maverick.pinned(public, 'parent', 'spellcasting', suffix)[1]
    for key in ('short', 'long'):
        rules[key] = at('rest', key)[1]

    # New candidates come from exact public print + exact list membership, not
    # known, the prototype loadout, approximate names, or a hand-picked list.
    printings, _ = at('prints', 'rows')
    owners, _ = at('lists', 'current')
    menu = {}
    for i, obj in enumerate(printings):
        name = obj['name']
        memberships = []
        for j, row in enumerate(owners.get(name, {}).get('class', [])):
            if (row['name'], row['source']) in LISTS:
                _, ref = at('lists', 'current', f'/{escape(name)}/class/{j}')
                memberships.append(dict(owner=row['name'], ref=ref))
        if memberships:
            require(name not in menu and obj['source'] == 'XPHB', 'ambiguous spell print')
            menu[name] = dict(rank=obj['level'], print=at('prints', 'rows', f'/{i}')[1], lists=memberships)
    return rules, menu


def selection(raw, original, projection, rules):
    family, alt, level = (raw[k] for k in ('family', 'alternative', 'level'))
    row, projected = original['profiles'][family], projection['profiles'][family]
    p, a = row['alternatives'][alt], projected['alternatives'][alt]
    # The ancestor uses sorted JSON digests; source_access uses producer order.
    # Join each to the same untouched input in its own format, not to each hash.
    require(all(raw[k] == original[k] == projection[k]
                for k in ('identity', 'level', 'window', 'stock', 'variant', 'paid')) and
            original['identity'] == maverick.IDENTITY and
            raw['inputSha256'] == sha(encode(original)) and
            projection['input_sha256'] == source_access.stamp(original) and
            raw['familyWeight'] == row['weight'] == projected['weight'] and
            (family, alt, source_access.stamp(p)) == (a['family'], a['alternative'], a['profile_sha256']) and
            encode(raw['profile']) == encode(p) and encode(raw['world']) == encode(original['world']) and
            p['cls'] == 'Artificer' and a['status'] in ('projected', 'partial') and a['planner'] is not None,
            'does not match the approved current projection and alternative')
    proof = a.get('maverickPreparations')
    if level >= rules['spells']['level']:
        require(p['short'] == 'Maverick' and p['publication']['source'] == 'ExploringEberron24' and
                a['subjectRef'] == rules['subject'] and proof and proof['featureRef'] == rules['spells']['ref'] and
                a['sheetWitness'] is not None, 'no producer witness for the unlocked subclass')
        base, bonus = proof['baseSelections'], list(proof['bonusSelections'])
    else:
        require(proof is None, 'premature subclass preparation')
        base, bonus = a['planner']['profile']['releasable'], []
    require(sorted(base + bonus) == a['planner']['profile']['releasable'] and
            a['occupancy']['confirmedVacancies'] == 0 and
            not a['planner']['profile']['formulaBook'], 'not a represented two-lane selection')
    return dict(**raw, access=a, projectionSha256=source_access.stamp(projection),
                prepared=dict(base=base, bonus=bonus), ranks=[i for i, n in enumerate(p['slots'], 1) if n > 0])


def build(work, picks):
    """Picks are explicit LEVEL:FAMILY:ALTERNATIVE indices; never reselect a card."""
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), 'work must be outside the source tree')
    picks = tuple(picks)
    require(picks and len(set(picks)) == len(picks), 'select distinct cards explicitly')
    keys = {}
    for pick in picks:
        lv, fam, alt = map(int, pick.split(':'))
        require(1 <= lv <= 20 and min(fam, alt) >= 0 and pick == f'{lv}:{fam}:{alt}', 'invalid card indices')
        keys[pick] = f'{maverick.IDENTITY}:{lv}:0:0:{fam}:{alt}'
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        scratch = Path(scratch)
        parent = native_edition.build(scratch, list(keys.values()), variant='same', paid=False)
        before = tree(parent)
        native = json.loads((parent / 'packet.json').read_bytes())
        rules, menu = rule_sources(AccessSources())
        evidence, selections = {}, {}
        for pick, key in keys.items():
            row = native['selections'][key]
            lv = row['level']
            if lv not in evidence:
                evidence[lv] = (inputs.produce(maverick.IDENTITY, lv), source_access.build(maverick.IDENTITY, lv))
            original, projection = evidence[lv]
            selections[pick] = selection(row, original, projection, rules)

        dest = scratch / 'exercise'
        shutil.copytree(parent, dest, ignore=lambda folder, _: {'manifest.json', 'packet.json'} if Path(folder) == parent else set())
        for name in ('maverick_rest', 'session', 'information', 'casting_inventory'):
            shutil.copyfile(HERE / f'{name}.mjs', dest / 'adventure' / f'{name}.mjs')
        data = dict(edition=EDITION, parent=parent.name, selections=selections, rules=rules, menu=menu,
                    rulesSha256=sha(RULES_FILE.read_bytes()), producerSha256=sha(Path(__file__).read_bytes()))
        write(dest / 'packet.json', encode(data))
        manifest = encode(tree(dest))
        out = work / sha(manifest)
        write(dest / 'manifest.json', manifest)
        require(tree(parent) == before, 'changed ancestor edition')
        if out.exists():
            require(tree(out) == tree(dest), 'damaged exercise edition')
        else:
            dest.rename(out)
        return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--pick', action='append', required=True, metavar='LEVEL:FAMILY:ALTERNATIVE')
    args = parser.parse_args()
    print(build(args.work, args.pick))
