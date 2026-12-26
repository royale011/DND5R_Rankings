"""Reconstruct the published named careers without executing or authorizing play."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from ..release import hydrate

from .roster_review import ROOT, Snapshot, current_authorities, decode, level_number, require
from ..damage.store import digest as canonical

BASE = '4e48da25'
ROSTER = 'docs/work-notes/adventure-policy-evidence/reassessment-20261212/roster.json'
MANUSCRIPTS = 'data/strength/inputs/build-manuscripts/'
EN = '5etools-src/data/'
CN = '5etools-cn/data/'
DROPS = '5etools-homebrew/collection/D&D Beyond; D&D Beyond Drops.json'
PINS = {
    ROSTER: '42abc0d13a07c3d741b106398fd1638c894017715604305e1fe830f747936f62',
    MANUSCRIPTS + 'sources.json': 'dfece2a01967eb8bad3b6698721a29aa258d796c61f34ff85979ad698b6b1586',
}
PRINT_SHA = '37af121efea3117862a83a2e7eaeebacb6074fc7d5ad47bc4db8b88628f00886'
PRODUCER_SHA = 'ad90ec27a8e17af63877a7c1dc0438f78d096cd1ffad26df4ee21cc8f178ac0f'
PRODUCERS = (
    'strength/reviews/original.py', 'strength/reviews/index.py', 'strength/reviews/builds.py',
    'strength/damage/named_cards.py', 'strength/damage/named_rules.py', 'strength/damage/named_features.py',
    'dpr/resource_matrix/model.py', 'dpr/published_sources.py',
    'strength/function/named_loadout.py', 'strength/function/named_profiles.py', 'strength/function/named_runtime.mjs',
)


def _pinned(snap, path):
    sha, doc = snap.document(path)
    require(sha == PINS[path], f'public fingerprint mismatch: {path}')
    return doc


def _authority(snap):
    roster = _pinned(snap, ROSTER)
    sources = _pinned(snap, MANUSCRIPTS + 'sources.json')
    pub, _, _, published, _, proof = current_authorities(snap, archive=True)
    require(pub['edition'] == roster['edition'] and all(roster['proof'][k] == v for k, v in proof.items()),
            'publication does not match the pinned reassessment')
    require(sorted(published) == sorted(roster['formal_only']) == sorted(sources) and len(published) == 15,
            'named identities disagree')
    refs = {}
    for key, row in sorted(sources.items()):
        path = MANUSCRIPTS + row['file']
        require(row['file'] == row['sha256'] + '.md' and pub['verified_files'][key] == row['original_path'],
                f'foreign manuscript: {key}')
        require(snap.document(path)[0] == row['sha256'], f'manuscript fingerprint mismatch: {key}')
        refs[key] = dict(path=path, sha256=row['sha256'], published_path=row['original_path'])
    return published, refs, dict(base=BASE, edition=pub['edition'], authority=proof, registries=PINS.copy())


def _prints(snap):
    from ..reviews.builds import PLANS
    index = EN + 'spells/index.json'
    spell_files = {EN + 'spells/' + name for name in snap.document(index)[1].values()}
    spell_files.update(p.relative_to(ROOT).as_posix() for p in (ROOT / EN / 'spells').glob('spells-*.json'))
    mirrors = {p: CN + p.removeprefix(EN) for p in spell_files if (ROOT / (CN + p.removeprefix(EN))).is_file()}
    paths = spell_files | set(mirrors.values()) | {index, DROPS, EN + 'generated/gendata-spell-source-lookup.json'}
    paths.update(EN + f'class/class-{cls.lower()}.json' for _, trajectory in PLANS for cls, _ in trajectory)
    hashes = {p: snap.file_hash(snap.public(p)) for p in sorted(paths)}
    require(canonical(hashes) == PRINT_SHA, 'named print corpus fingerprint mismatch')
    return spell_files, mirrors, hashes


def _printed_spells(snap, spell_files):
    """Resolve only exact printed bodies, independently of the live catalog."""
    refs = {}
    for path in sorted(spell_files | {DROPS}):
        for i, row in enumerate(snap.document(path)[1]['spell']):
            key = row['name'], row['source']
            if key in refs:
                prior, ptr=refs[key]
                require(snap.document(prior)[1]['spell'][int(ptr.split('/')[-1])]==row, 'ambiguous printed spell')
            refs[key]=(path, f'/spell/{i}')
    return refs


def _spell_prints(profile, game_spells, refs, hashes, snap):
    out = {}
    for name in sorted(set(profile['known']) | set(profile['written'])):
        record = game_spells.get(name)
        ref = refs.get((name, record[0]['source'])) if record else None
        if not ref:
            out[name] = None
            continue
        path, pointer = ref
        raw = record[0]
        require(snap.document(path)[1]['spell'][int(pointer.split('/')[-1])] == raw, 'spell pointer differs')
        out[name] = dict(path=path, pointer=pointer, sha256=hashes[path], source=raw['source'],
                         rules={k: raw[k] for k in ('level', 'time', 'range', 'components', 'duration', 'meta') if k in raw})
    return out


def _initial_counters(rows):
    # Only named_runtime.init, not a turn, spell payment, or full actor admission.
    script = """
        import fs from 'node:fs';
        import {init} from './strength/function/named_runtime.mjs';
        const inputs = JSON.parse(fs.readFileSync(0, 'utf8'));
        console.log(JSON.stringify(inputs.map(named => {
            const a = {p: {named}};
            init(a);
            delete a.p;
            return a;
        })));
    """
    inputs = []
    for row in rows:
        card, q = row['typed_build'], row['opening_runtime']['profile']
        dc = {n: card['spellcasting'][c]['dc'] for n, c in q['spell_owners'].items() if c in card['spellcasting']}
        inputs.append(dict(q, owner_dc=dc, economy=card['action_economy']))
        row['opening_runtime']['spell_owner_dc'] = dc
    process = subprocess.run(['node', '--input-type=module', '-e', script], input=json.dumps(inputs), text=True,
                             cwd=ROOT, capture_output=True, timeout=120)
    require(process.returncode == 0, 'named opening initialization failed')
    for row, counters in zip(rows, decode(process.stdout), strict=True):
        row['opening_runtime']['named_counters'] = counters


def _outside(path):
    path = Path(path).absolute()
    require(path.resolve() == path and not path.is_relative_to(ROOT), 'use a non-symlink path outside the repository')
    return path


def _work(identity=None, level=None, archive=True):
    # Confined to a fresh interpreter: no legacy sys.path/roster side effects,
    # no persistent caches, and no prior card/score input.
    snap = Snapshot()
    published, manuscripts, provenance = _authority(snap)
    if identity is not None and identity not in published:
        raise KeyError(identity)
    producers = {p: snap.file_hash(snap.public(p)) for p in PRODUCERS}
    require(canonical(producers) == PRODUCER_SHA, 'named producer fingerprint mismatch')
    spell_files, mirrors, hashes = _prints(snap)
    provenance.update(print_corpus_sha256=PRINT_SHA, producers=producers)
    spell_refs = _printed_spells(snap, spell_files)

    from ..damage import named_cards as cards
    from ..function.named_profiles import inputs
    from ..reviews.builds import manuscript_index

    with closing(manuscript_index()) as db:
        advancement = {(r['identity'], r['variant'], r['level']): r['added_class'] for r in db.execute('SELECT * FROM build_level')}
    expected = {(key, variant, lv) for key, variants in published.items() for variant in variants for lv in range(1, 21)}
    require(advancement.keys() == expected, 'published career coverage differs from source producer')
    wanted = {k for k in expected if identity is None or k[0] == identity}

    rows = defaultdict(list)
    final_levels = {}
    with TemporaryDirectory(prefix='named-selection-') as td:
        # Restore only the three signed rule-index files. No measured outcomes
        # or existing cards participate in the construction of these builds.
        names=('resource-manifest.json','resource-index.sqlite3','public-scope.csv')
        index=hydrate(patterns=names,destination=Path(td)/'rules',deep=True)
        expected_hashes=_pinned(snap,ROSTER)['index']['verified_hashes']
        actual={k:canonical((index/k).read_bytes()) for k in names}
        require(actual==expected_hashes,'resource-index fingerprint mismatch')
        provenance['index']=actual
        cards.build_cards(td, only=() if identity is None else (identity,), original_inputs=True,source_dir=index)
        with closing(cards.connection(Path(td) / cards.PERSONAL_ARCHIVE)) as db:
            proofs = {(r['id'], r['variant'], r['level']): r['proof'] for r in db.execute('SELECT id,variant,level,proof FROM build')}
        require(proofs.keys() == wanted, 'card producer omitted or substituted a career')
        for key, variant, lv in sorted(wanted):
            card = cards.card(td, key, lv, variant)
            manuscript = manuscripts[key]
            require((card['id'], card['variant'], card['level'], card['source_sha256'], card['source_path']) ==
                    (key, variant, lv, manuscript['sha256'], manuscript['published_path']), 'card manuscript binding differs')
            require(card['levels'] == Counter(advancement[key, variant, n] for n in range(1, lv + 1)),
                    'card class trajectory differs')
            proof = proofs[key, variant, lv]
            if lv == 1:
                require(proof == published[key][variant]['card_proof'], 'generated starting card differs from published witness')
            if identity is None:
                rows[key, variant].append(dict(level=lv, added_class=advancement[key, variant, lv],
                                                progression_line=card['progression_line'], card_sha256=proof))
                final_levels[key, variant] = card['levels']
            elif lv == level:
                profile = inputs(card, historical=archive)
                rows[key].append(dict(variant=variant, card_sha256=proof, typed_build=card,
                                      opening_runtime=dict(profile=profile),
                                      spell_prints=_spell_prints(profile, cards.game_spells(), spell_refs, hashes, snap)))
    if identity is not None:
        _initial_counters(rows[identity])
    snap.verify()
    result = dict(schema=1, scope='named-source-reconstruction', ranking_eligible=False,
                  authorization=dict(status='unimplemented', native_party_admitted=False), provenance=provenance)
    if identity is not None:
        return dict(result, identity=identity, level=level, manuscript=manuscripts[identity], variants=rows[identity])
    return dict(result, summary=dict(identities=len(published), trajectories=len(rows), level_cards=len(wanted)),
                identities=[dict(identity=key, manuscript=manuscripts[key], trajectories=[
                    dict(variant=v, final_class_levels=final_levels[key, v], levels=rows[key, v]) for v in sorted(variants)
                ]) for key, variants in sorted(published.items())])


def _isolated(identity=None, level=None, *, archive=True):
    process = subprocess.run([sys.executable, '-B', '-c',
                              'import json,sys; from strength.adventure.named_selection import _work; '
                              'print(json.dumps(_work(*json.loads(sys.argv[1])), ensure_ascii=True, allow_nan=False))',
                              json.dumps([identity, level, archive])], cwd=ROOT, capture_output=True, timeout=120)
    if process.returncode:
        error = process.stderr.decode('utf-8', errors='replace').strip().splitlines()
        if error and error[-1] == f'KeyError: {identity!r}' and identity is not None:
            raise KeyError(identity)
        raise ValueError(error[-1] if error else 'named source reconstruction failed')
    return decode(process.stdout)


def active_selection(identity=None, level=None):
    """Filter only after authenticating all original sources and starting cards."""
    snap = Snapshot()
    pub, _, _, active, _, proof = current_authorities(snap)
    if identity is not None and identity not in active:
        raise KeyError(identity)
    result = _isolated(identity, level, archive=False)
    if identity is not None:
        result['variants'] = [v for v in result['variants'] if v['variant'] in active[identity]]
        if {v['variant'] for v in result['variants']} != set(active[identity]):
            raise ValueError('missing fixed subclass variant')
    else:
        rows = [s for s in result['identities'] if s['identity'] in active]
        for row in rows:
            row['trajectories'] = [t for t in row['trajectories'] if t['variant'] in active[row['identity']]]
        require({r['identity']:set(t['variant'] for t in r['trajectories']) for r in rows} ==
                {k:set(v) for k,v in active.items()}, 'incomplete active selections')
        result['identities'] = rows
        routes = [t for r in rows for t in r['trajectories']]
        result['summary'] = dict(identities=len(rows), trajectories=len(routes),
                                 level_cards=sum(len(t['levels']) for t in routes))
    result['provenance']['current_publication'] = proof['formal_sha256']
    snap.verify()
    return result


def selection(identity, level):
    """Return all printed variants of an exact named identity at this level."""
    require(type(identity) is str and identity.startswith('build:') and level_number(level), 'expected a named identity and level 1–20')
    return active_selection(identity, level)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path, help='new JSON file outside this repository')
    parser.add_argument('--archive', action='store_true', help='reconstruct the pre-filter source audit')
    args = parser.parse_args(argv)
    try:
        path = _outside(args.out)
        require(not path.exists() and path.parent.is_dir(), 'output must be a new file in an existing directory')
        contents = json.dumps(_isolated() if args.archive else active_selection(), ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n'
        with _outside(path).open('x', encoding='utf-8') as stream:
            stream.write(contents)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
