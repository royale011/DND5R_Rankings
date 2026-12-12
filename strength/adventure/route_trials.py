"""Recheck two historically high routes and independent treaty obligations.

The conditions are declared before constructing the first trial.
Only the measurements actually witnessed before the stated checkpoint count.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from .validation import verify_bundle, encode, digest

MODULES = {'1E': 'mountain_return', '3A': 'steading', '4B': 'parley'}
ROOT = Path(__file__).resolve().parents[2]
RUNNER = Path(__file__).with_suffix('.mjs')


def crossed_worlds(study):
    """Factorial structural checks. Do not infer a distribution of tables."""
    if study=='1E':
        return [dict(variant=v,returnFixture=f) for v in ('card','early','book')
                for f in ('expedition','light','heavy')]
    if study=='3A':
        return [dict(variant=v,arrowCount=13,access=a) for v in ('default','split')
                for a in ('hand','foot')]
    if study=='4B':
        return [dict(office='expires',release='renege',night=night,brief=brief,border=border,visitor=visitor,
                     attitude='friendly',tradeTruce='keep',hostageTruce='keep')
                for visitor in (None,'Wizard','Rogue') for night in ('quiet','alarm') for brief in ('lock','exchange')
                for border in ('outside','incursion')]
    raise ValueError('unknown study')


def paired_change(reference, changed):
    """Count actual discordant pairs. A missing outcome is never a loss."""
    if not reference or [r['seed'] for r in reference]!=[r['seed'] for r in changed]:
        raise ValueError('unpaired observations')
    comparable=[(a['observed'],b['observed']) for a,b in zip(reference,changed,strict=True)
                if a['observed'] is not None and b['observed'] is not None]
    if comparable and any(a.keys()!=comparable[0][0].keys() or a.keys()!=b.keys() for a,b in comparable):
        raise ValueError('unmatched observation fields')
    return dict(paired=len(comparable),unknown=len(reference)-len(comparable),
                changes={k:dict(gained=sum(not a[k] and b[k] for a,b in comparable),
                                lost=sum(a[k] and not b[k] for a,b in comparable))
                         for k in (comparable[0][0] if comparable else {})})


def summarize(rows):
    if not rows or len(set(r['seed'] for r in rows)) != len(rows):
        raise ValueError('missing or duplicate trial')
    valid = [row['observed'] for row in rows if row['observed'] is not None]
    if any(row['faults'] or bool(row['gaps']) != (row['observed'] is None) for row in rows):
        raise ValueError('inconsistent trial status')
    if any(not observation or observation.keys() != valid[0].keys() or any(type(v) is not bool for v in observation.values())
           for observation in valid):
        raise ValueError('inconsistent observation')
    counts = {k:sum(v[k] for v in valid) for k in valid[0]} if valid else {}
    if any(row['world']!=rows[0]['world'] for row in rows):
        raise ValueError('mixed trial worlds')
    return dict(conditions=rows[0]['world'], trials=len(rows), gaps=len(rows)-len(valid),
                unresolved=[dict(seed=r['seed'],reasons=r['gaps'],witnesses=r['witnesses']) for r in rows if r['gaps']],
                observedCounts=counts, allObserved=sum(all(v.values()) for v in valid),
                fractions={k:n/len(rows) for k,n in counts.items()} if len(rows)==len(valid) else None,
                trialDigest=digest(rows))


def execute(study, work, first, count, *, crossed=False):
    if work.exists() or work.is_relative_to(ROOT):
        raise ValueError('use a new external directory per study')
    if first < 0 or count < 1 or first+count > 2**32:
        raise ValueError('invalid seed interval')
    work.mkdir(parents=True)
    module = 'steading_guide' if crossed and study=='3A' else MODULES[study]
    cmd = [sys.executable, '-B', '-m', 'strength.adventure.'+module+'_edition', '--work', str(work)]
    folder = Path(subprocess.check_output(cmd, cwd=ROOT, text=True).strip().splitlines()[-1]).resolve()
    if folder.parent != work:
        raise ValueError('unexpected edition')
    def fingerprint():
        verify_bundle(folder, folder.name)
        return {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (RUNNER,Path(__file__))}
    frozen = fingerprint()
    report = dict(study=study, edition=folder.name, runner=frozen, firstSeed=first, trialsPerWorld=count,
                  rankingEligible=False, purpose='local condition comparisons', cases=[])
    worlds = crossed_worlds(study) if crossed else None
    plan = encode(dict(report, crossedWorlds=worlds))
    report['planSha256'] = hashlib.sha256(plan).hexdigest()
    (work/'plan.json').write_bytes(plan)
    seen = set()
    for partition in (('crossed',) if crossed else ('development', 'confirmation')):
        if fingerprint()!=frozen or (work/'plan.json').read_bytes()!=plan:
            raise ValueError('trial program changed')
        command = ['node', '--v8-pool-size=1', str(RUNNER), str(folder), study, partition, str(first), str(count)]
        if crossed:
            command.append(encode(worlds).decode())
        trace = work/(partition+'.jsonl')
        with trace.open('xb') as output:
            subprocess.run(command, cwd=ROOT, stdout=output, check=True)
        grouped = {}
        for line in trace.read_bytes().splitlines():
            row=json.loads(line)
            if (row['address'],row['study'],row['partition']) != (folder.name,study,partition):
                raise ValueError('unmatched trial')
            grouped.setdefault(digest(row['world']),[]).append(row)
        if crossed and list(grouped) != list(map(digest,worlds)):
            raise ValueError('changed structural comparison')
        expected = len(worlds) if crossed else (1 if partition=='development' else (3 if study=='4B' else 2))
        if len(grouped)!=expected or seen.intersection(grouped):
            raise ValueError('missing or duplicate condition')
        seen.update(grouped)
        for rows in grouped.values():
            if [r['seed'] for r in rows] != list(range(first,first+count)):
                raise ValueError('unpaired trial input')
            case = dict(partition=partition,**summarize(rows))
            if crossed:
                case['versusFirst']=paired_change(next(iter(grouped.values())),rows)
            report['cases'].append(case)
    if fingerprint()!=frozen or (work/'plan.json').read_bytes()!=plan:
        raise ValueError('trial inputs changed')
    (work/'report.json').write_bytes(encode(report))
    return report


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('study', choices=MODULES)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--first',type=int,default=86241)
    p.add_argument('--count',type=int,default=16)
    p.add_argument('--crossed',action='store_true',help='run the separate factorial design')
    a=p.parse_args()
    print(json.dumps(execute(a.study, a.work.resolve(), a.first, a.count, crossed=a.crossed), ensure_ascii=False,indent=2))
