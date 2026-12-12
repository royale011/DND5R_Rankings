"""Build a separately addressed, noncasting XPHB party expansion."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from strength.function.core import packed
from . import inputs, source_access, party_edition as party, matched_party_rules as courier
from .field_edition import verify
from .live_pilot import ROOT, HERE, encode, sha, tree, write
from .native_edition import once

EDITION = 'adventure-party-expansion-v1'
LEVELS = (3, 7, 11, 17)
CLASSES = {
    'Fighter': ('00ade2185686e9bb289b06071bd9cd2bff33c9565bfa6f71f176b2f2c51a2fa3',
                ('Battle Master', 'Champion')),
    'Rogue': ('a58cad58bb99170a89e98d460c7cf429a7e5ce7ce1eb6587f61617c1cd5459fb',
              ('Assassin', 'Soulknife', 'Thief')),
    'Barbarian': ('62e28af3b409568a6cbf067e228052f38d4815c3bf20584eaaf407c2df0ba6c0',
                  ('Path of the Berserker', 'Path of the World Tree', 'Path of the Zealot')),
    'Monk': ('cadfc1b35e4fa44a11cc2a0bc054a139e4f1262ba8a7acb3b806783d3db7c8fb',
             ('Warrior of Mercy', 'Warrior of the Open Hand')),
}
PINS = {
    'party_edition.py': 'fa771fc64d2ff66f71a17238305a3c18f037951ab40412fbcc9d4278edfb9a0f',
    'party_source.mjs': '7eafdfbcc510104d2832a8ab0c1695e5f3081352bee2d0adca3a1a3d9312d152',
    'inputs.py': 'be6134255750e4f91280a3d416f58f1923d22738613f40e88d7f6e01e61c549e',
    'source_access.py': '340c7d7cd2ecfe2cf2fe778b40bb82602ecb041eb1ddbbabe439fb995bdd7c12',
}
require = party.require


def subjects():
    """Additional identities only. Existing seats are not re-registered."""
    return sorted(f'{cls}/{name}/XPHB' for cls, (_, names) in CLASSES.items() for name in names)


def _picks(picks):
    added, old = set(subjects()), set(courier.subjects())
    picks = tuple(picks)
    require(not (added & old) and picks and len(set(picks)) == len(picks), 'expected distinct explicit picks')
    for pick in picks:
        parts = pick.split(':')
        require(len(parts) == 6 and parts[0] in added | old and
                all(re.fullmatch(r'0|[1-9][0-9]*', n) for n in parts[1:]) and
                int(parts[1]) in LEVELS and max(map(int, parts[2:4])) < 4,
                'unregistered identity, level or selection: '+pick)
    require(any(p.split(':')[0] in added for p in picks), 'select at least one additional subject')
    return picks


def _refs(node, kind):
    if isinstance(node, list):
        for child in node:
            yield from _refs(child, kind)
    elif isinstance(node, dict):
        if node.get('type') == 'ref'+kind[0].upper()+kind[1:]:
            yield node[kind]
        else:
            for child in node.values():
                yield from _refs(child, kind)


def _ancestry(sel):
    cls, name, src = sel['identity'].split('/')
    a, p, lv = sel['access'], sel['profile'], sel['level']
    path = f'5etools-src/data/class/class-{cls.lower()}.json'
    h, doc = party.document(path)
    require(h == CLASSES[cls][0], 'unreviewed class printing: '+cls)

    def unique(section, predicate):
        ((i, row),) = [(i, r) for i, r in enumerate(doc[section]) if r['source'] == src and predicate(r)]
        require('_copy' not in row, 'expected a direct XPHB row')
        return row, party.source_ref(path, f'/{section}/{i}', row)

    base, bref = unique('class', lambda r: r['name'] == cls)
    sub, sref = unique('subclass', lambda r: (r['className'], r['classSource'], r['name']) == (cls, src, name))
    short = sub['shortName']
    require(base['edition'] == sub['edition'] == 'one' and (p['cls'], p['short'], p['level']) == (cls, short, lv)
            and not (p.get('publication') or p.get('named')) and
            not any(r.get(k) for r in (base, sub) for k in ('casterProgression', 'additionalSpells', 'classSpells', 'subclassSpells'))
            and not any(k in a for k in ('mapping', 'subjectComposition', 'classComposition')) and
            all(party.same(a[k], ref) and a[k]['visibility'] == 'public'
                for k, ref in (('classRef', bref), ('subjectRef', sref))), 'not an exact noncasting XPHB selection')
    bref, sref = a['classRef'], a['subjectRef']
    markers = {int(r['classFeature'].split('|')[3]): r['classFeature'] for r in base['classFeatures']
               if isinstance(r, dict) and r.get('gainSubclassFeature') is True}
    require(min(markers) == 3 and markers[3] == f'{cls} Subclass|{cls}|{src}|3', 'unexpected subclass acquisition')

    def collect(kind, uids, prefix, parent):
        rows, seen = [], set()

        def visit(uid, parent_ref, within=None):
            n, *rest = uid.split('|')
            tags, level = rest[:len(prefix)], rest[len(prefix)]
            rank = int(level)
            row_source = rest[len(prefix)+1:]
            require(tags == prefix and len(row_source) <= 1 and (1 <= rank <= 20) and
                    (within is None or rank == within), 'foreign feature UID: '+uid)
            if kind == 'classFeature' and row_source == ['WoW'] and (cls, n, rank) == ('Barbarian', 'Totems', 3):
                return  # separate optional printing, not part of this XPHB build
            require(row_source in ([], [src]) and (n, rank) not in seen and
                    (kind == 'classFeature' or within is not None or rank in markers), 'unreviewed feature UID: '+uid)
            seen.add((n, rank))
            row, ref = unique(kind, lambda r: (r['name'], r['className'], r['classSource'], r['level']) ==
                              (n, cls, src, rank) and (kind == 'classFeature' or
                              (r['subclassShortName'], r['subclassSource']) == (short, src)))
            require(n != 'Spellcasting' and not row.get('additionalSpells'), 'unreviewed casting feature')
            if rank <= lv:
                rows.append(dict(ref=ref, level=rank, parentRef=parent_ref))
            for child in _refs(row['entries'], kind):
                visit(child, ref, rank)

        for uid in uids:
            visit(uid, parent)
        return rows

    inherited = collect('classFeature', (r if isinstance(r, str) else r['classFeature'] for r in base['classFeatures']),
                        [cls, src], bref)
    (acquisition,) = [r['ref'] for r in inherited if r['level'] == 3 and r['ref']['name'] == cls+' Subclass']
    require(any(f"gain each of your subclass's features that are of your {cls} level or lower" in t
                for t in party.read_ref(acquisition)['entries'] if isinstance(t, str)), 'changed acquisition rule')
    features = collect('subclassFeature', sub['subclassFeatures'], [cls, src, short, src], sref)
    require(any(r['ref']['name'] == name and r['level'] == 3 for r in features), 'missing subclass feature root')
    sel.update(subclass=dict(subjectRef=sref, baseRef=bref, acquiredAt=3, acquisitionRef=acquisition,
                             active=True, activeSubclassLevel=lv, features=features, casting=dict(featureRef=None)),
               expansion=dict(short=short, classAcquisitions=inherited), classFeatures=[r['ref'] for r in inherited],
               rules={}, direct=[], bindingGaps=[])
    return [bref, sref, *(r['ref'] for r in inherited+features)]


def _selection(pick, inp, projection):
    identity, *indices = pick.split(':')
    lv, win, stock, family, alt = map(int, indices)
    stamp = source_access.stamp
    require(all(inp[k] == projection[k] == v for k, v in dict(identity=identity, level=lv, window=win, stock=stock,
            variant='same', paid=False, cohort=0, input_edition=inputs.VERSION, producer_sha256=PINS['inputs.py']).items()) and
            projection['edition'] == source_access.EDITION and projection['projection_sha256'] == PINS['source_access.py'] and
            projection['source_spell_count'] == inp['source_spell_count'] and projection['input_sha256'] == stamp(inp),
            'different input and projection')
    row, other = inp['profiles'][family], projection['profiles'][family]
    p, a = row['alternatives'][alt], other['alternatives'][alt]
    plan = a['planner']
    require((a['family'], a['alternative'], a['profile_sha256'], a['status'], other['weight']) ==
            (family, alt, stamp(p), 'projected', row['weight']) and plan and
            (plan['profile']['cls'], plan['profile']['level']) == (p['cls'], lv) and
            not (plan['grants'] or plan['alwaysPrepared']) and
            not any(v for k, v in plan['profile'].items() if k not in ('cls', 'level')) and
            not any(p.get(k) for k in ('slots', 'known', 'arcanum', 'ritual', 'free', 'mastery')), 'not an empty spell projection')
    ptr, h = f'/profiles/{family}/alternatives/{alt}', projection['input_sha256']
    sel = dict(identity=identity, level=lv, window=win, stock=stock, family=family, alternative=alt, variant='same', paid=False,
               cohort=0, familyWeight=row['weight'], inputSha256=h, producerSha256=inp['producer_sha256'], pointer=ptr,
               sourceId=f'{inputs.VERSION}:{h}#{ptr}', accessPointer=ptr, projectionSha256=stamp(projection),
               accessSha256=stamp(a), profile=p, access=a)
    return sel, [*projection['sources'], *_ancestry(sel)]


def _install(stage):
    host = stage/'adventure/party_source.mjs'
    b = host.read_bytes()
    require(sha(b) == PINS['party_source.mjs'], 'unreviewed party host')
    b = once(b, b"import {loadEdition}", b"import {bindExpansion} from './party_expansion.mjs';\nimport {loadEdition}")
    b = once(b, party.EDITION.encode(), EDITION.encode())
    b = once(b, b'const planner=sel.martial?null:', b'const planner=(sel.expansion || sel.martial)?null:')
    b = once(b, b'const baseIO=binding?.io??nativePayments', b'''const expansion=sel.expansion?bindExpansion({actor,sel,catalog,inventory:m.inventory}):null;
    const baseIO=expansion??binding?.io??nativePayments''')
    b = once(b, b'    check(!r?.scribing?.busy()', b"    check(!r?.sel.expansion,'expansion has no rest recovery binding');\n    check(!r?.scribing?.busy()")
    b = once(b, b'    inventoryRow(a.subjectRef,sel.identity,null);', b'''    inventoryRow(a.subjectRef,sel.identity,null);
    if(sel.expansion)missing('expansion has no rest recovery binding',null,a.subjectRef);''')
    host.write_bytes(b)
    shutil.copyfile(HERE/'party_expansion.mjs', stage/'adventure/party_expansion.mjs')


def _seal(stage, work):
    manifest = encode(tree(stage))
    out = work/sha(manifest)
    write(stage/'manifest.json', manifest)
    if not out.exists():
        stage.rename(out)
    verify(out)
    return out


def _assemble(work, picks):
    for f, h in PINS.items():
        require(sha((HERE/f).read_bytes()) == h, 'unreviewed producer: '+f)
    legacy = [p for p in picks if p.split(':')[0] not in subjects()]
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        tmp = Path(tmp)
        # A runtime seed is not a seat. Only explicit picks are exported.
        parent = party.build(tmp/'parent', legacy or [f"Fighter:{picks[0].split(':')[1]}:0:0:0:0"], subclass_registry=True)
        verify(parent)
        packet = json.loads((parent/'packet.json').read_bytes())
        require(packet['legacyTree'] == courier.LEGACY_TREE, 'unreviewed native runtime')
        world = encode(packet['world'])
        selections, refs, cache = {}, {}, {}
        for pick in picks:
            if pick in legacy:
                selections[pick] = packet['selections'][pick]
                continue
            identity, lv, win, stock, _, _ = pick.split(':')
            key = identity, int(lv), int(win), int(stock)
            if key not in cache:
                opts = dict(window=key[2], stock=key[3])
                cache[key] = (inputs.produce(identity, key[1], **opts), source_access.build(identity, key[1], **opts))
            inp, projection = cache[key]
            require(encode(inp['world']) == world, 'different native world')
            selections[pick], new = _selection(pick, inp, projection)
            for ref in new:
                require(ref['visibility'] == 'public', 'nonpublic reference')
                party.read_ref(ref)
                refs[(ref['sourceId'], ref['path'], ref['pointer'])] = ref
        stage = tmp/'expansion'
        shutil.copytree(parent, stage, ignore=shutil.ignore_patterns('manifest.json', 'packet.json'))
        _install(stage)
        packet.update(edition=EDITION, selections=selections, sources=[*packet['sources'], *refs.values()],
                      runtimeParent=parent.name, expansionProducerSha256=sha(Path(__file__).read_bytes()))
        write(stage/'packet.json', packed(packet).encode())
        verify(parent)
        return _seal(stage, work)


def _work(work):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), 'use scratch outside the repository')
    work.mkdir(parents=True, exist_ok=True)
    return work


def build(work, picks):
    """Materialize once in a fresh process; no caller environment/cache edits."""
    picks, work = _picks(picks), _work(work)
    run = subprocess.run([sys.executable, '-B', '-m', __spec__.name, str(work), *picks], cwd=ROOT,
                         env={**os.environ, 'PYTHONHASHSEED': '0', 'DND5R_SOURCE_ONLY_ROSTER': '1'},
                         check=False, capture_output=True, text=True, timeout=180)
    if run.returncode:
        raise ValueError('expansion build refused: '+run.stderr.strip())
    out = Path(run.stdout.strip())
    require(out.parent == work, 'expected an addressed expansion')
    verify(out)
    return out


def build_courier(work, level, names):
    """Install the unchanged courier fixture beside one combined party."""
    work = _work(work)
    names = tuple(names)
    require(type(level) is int and level in LEVELS and len(set(names)) == len(names) and
            set(names) <= set(subjects()) | set(courier.subjects()), 'invalid courier roster or level')
    evidence = courier.evidence()
    picks = {n: f'{n}:{level}:0:0:0:0' for n in sorted(set(names) | set(courier.SUPPORT.values()))}
    parent = build(work, picks.values())
    packet = json.loads((parent/'packet.json').read_bytes())
    selected = {n: courier.attest(packet['selections'][pick], n, level) for n, pick in picks.items()}
    for n in selected.keys() & set(subjects()):
        selected[n]['featureScope'] = 'Native movement and Study statistics only; no dedicated effects or recovery.'
    recipe = dict(evidence, version='matched-signed-courier-expansion-v1', snapshot='4e48da25', parent=parent.name,
                  level=level, support=courier.SUPPORT, selections=selected, rankEligible=False)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)/'courier'
        for f, expected in (
            ('matched_party.mjs', '3a318cb1c0982f7d94f3d009c256c01a62d7c609cd2b8545fee82aff8a55288e'),
            ('matched_party_policy.mjs', 'c5857b598cf57a9701f67e3917b23a7c4761343ec05cae9eb0a8fb8cfc32590c'),
        ):
            b = (HERE/f).read_bytes()
            require(sha(b) == expected, 'changed courier fixture: '+f)
            write(stage/f, b)
        write(stage/'recipe.json', encode(recipe))
        return _seal(stage, work), recipe


if __name__ == '__main__':
    print(_assemble(_work(sys.argv[1]), _picks(sys.argv[2:])))
