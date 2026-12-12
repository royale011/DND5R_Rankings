"""Opt-in matched courier. Materialize only into absolute, external scratch."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from . import matched_party_rules as rules, party_edition
from .field_edition import verify
from .live_pilot import ROOT, HERE, encode, sha, tree, write


class SnapshotMismatch(ValueError):
    """Never retry a changed published snapshot as smaller unpinned cohorts."""


def build(work, level, names):
    work = Path(work)
    if not work.is_absolute() or work.resolve().is_relative_to(ROOT):
        raise ValueError('absolute external scratch required')
    if level not in rules.LEVELS or not names or set(names)-set(rules.subjects()):
        raise ValueError('unregistered subject or level')
    evidence = rules.evidence()
    cohort = sorted(set(names) | set(rules.SUPPORT.values()))
    picks = [f'{n}:{level}:0:0:0:0' for n in cohort]
    parent = party_edition.build(work, picks, subclass_registry=True)
    verify(parent)
    packet = json.loads((parent/'packet.json').read_bytes())
    if packet['legacyTree'] != rules.LEGACY_TREE or (cohort == rules.subjects() and parent.name != rules.FULL_PARENT[level]):
        raise SnapshotMismatch('published runtime or full regular selection address changed: '+parent.name)
    selected = {n: rules.attest(packet['selections'][p], n, level) for n, p in zip(cohort, picks)}
    recipe = dict(**evidence, level=level, support=rules.SUPPORT, parent=parent.name, selections=selected,
                  legacyTree=packet['legacyTree'], nativeSha256=packet['originalNative'],
                  producer=sha(Path(__file__).read_bytes()), evidenceProducer=sha(Path(rules.__file__).read_bytes()))
    # Tiny addressed sibling; use unmodified parent exports and manifest checks.
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)/'child'
        for f in ('matched_party.mjs', 'matched_party_policy.mjs'):
            write(stage/f, (HERE/f).read_bytes())
        write(stage/'recipe.json', encode(recipe))
        manifest = encode(tree(stage))
        out = work/sha(manifest)
        write(stage/'manifest.json', manifest)
        if not out.exists():
            stage.rename(out)
        verify(out)
    return out, recipe


def run(work, level, requested, seed, count, *, deadline=180, consider_time=False):
    roster = rules.subjects()
    if type(deadline) is not int or not 6<=deadline<=180 or type(consider_time) is not bool:
        raise ValueError('invalid announcement')
    announcement=dict(deadline=deadline,considerTime=consider_time)
    if not (1 <= count <= 100 and 0 <= seed <= 2**32-count):
        raise ValueError('count must be 1..100 and seeds must fit uint32')
    names = requested or roster
    if len(set(names)) != len(names):
        raise ValueError('duplicate requested identity')
    result = dict(edition=rules.EDITION, snapshot='ddcc0e75', level=level, seed=seed, count=count, registered=roster,
                  support=rules.SUPPORT, announcement=announcement, rankEligible=False, rows=[], editions={}, unknownRoutes=[
                      'Other language proficiencies, document expertise, class/subclass, item, ally and spell routes not adjudicated.',
                      'Unquoted is not RAW prohibition. No retroactive growth/preparation. Ritual time exceeds the declared window.'])

    def diagnostic(identity, stage, error):
        result['rows'].append(dict(identity=identity, status='unsupported', stage=stage, reason=str(error)))

    def batch(group):
        try:
            out, recipe = build(work, level, group)
        except SnapshotMismatch as exc:
            for identity in group:
                diagnostic(identity, 'snapshot', exc)
            return
        except (ValueError, RuntimeError, KeyError, IndexError, TypeError, AssertionError) as exc:
            # A bad source join cannot suppress unrelated subjects. Never relax
            # the parent requirements or reconstruct a substitute Actor.
            if len(group) == 1:
                diagnostic(group[0], 'build', exc)
            else:
                mid = len(group)//2
                batch(group[:mid])
                batch(group[mid:])
            return
        result['editions'][out.name] = recipe
        for identity in group:
            cmd = ['node', '--v8-pool-size=1', str(out/'matched_party.mjs'), identity, str(seed), str(count),json.dumps(announcement)]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env={**os.environ, 'UV_THREADPOOL_SIZE':'1'})
                if proc.returncode:
                    raise RuntimeError(proc.stderr.strip()[:2000] or f'node exit {proc.returncode}')
                trials = json.loads(proc.stdout)
                if [t['seed'] for t in trials] != list(range(seed, seed+count)):
                    raise ValueError('incomplete trial set')
                result['rows'].append(dict(identity=identity, status='executed', edition=out.name, trials=trials))
            except (ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
                diagnostic(identity, 'native-session', exc)
        verify(out)
        verify(out.parent/recipe['parent'])

    for n in names:
        if n not in roster:
            diagnostic(n, 'select', 'not in pinned public native registry; no inferred ancestry')
    valid = [n for n in names if n in roster]
    if valid:
        batch(valid)
    result['completeRequested'] = all(row['status']=='executed' for row in result['rows']) and len(result['rows']) == len(names)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    p.add_argument('--level', type=int, choices=rules.LEVELS, default=7)
    p.add_argument('--subject', action='append', help='repeat exact focal identities; default: entire native registry')
    p.add_argument('--seed', type=int, default=55111)
    p.add_argument('--count', type=int, default=12)
    p.add_argument('--deadline', type=int, default=180, help='public closing time in seconds, 6 to 180')
    p.add_argument('--consider-time',action='store_true',help='choose Study if the declared reading route cannot finish in time')
    args = p.parse_args()
    if not args.work.is_absolute() or args.work.resolve().is_relative_to(ROOT):
        p.error('absolute external scratch required')
    if not (1 <= args.count <= 100 and 0 <= args.seed <= 2**32-args.count):
        p.error('count must be 1..100 and seeds must fit uint32')
    if os.environ.get('PYTHONHASHSEED') != '0' or os.environ.get('DND5R_SOURCE_ONLY_ROSTER') != '1':
        os.execve(sys.executable, [sys.executable, '-B', '-m', 'strength.adventure.matched_party', *sys.argv[1:]],
                  {**os.environ, 'PYTHONHASHSEED':'0', 'DND5R_SOURCE_ONLY_ROSTER':'1'})
    result = run(args.work, args.level, args.subject, args.seed, args.count,
                 deadline=args.deadline,consider_time=args.consider_time)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    return 0 if result['completeRequested'] else 1


if __name__ == '__main__':
    sys.exit(main())
