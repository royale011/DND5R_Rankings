"""Recheck two historically high routes and independent treaty obligations.

The input conditions in route_trials.mjs are fixed, not tuned by this runner.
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


def summarize(rows):
    if not rows or len(set(r['seed'] for r in rows)) != len(rows):
        raise ValueError('missing or duplicate trial')
    valid = [row['observed'] for row in rows if row['observed'] is not None]
    if any(row['faults'] or bool(row['gaps']) != (row['observed'] is None) for row in rows):
        raise ValueError('inconsistent trial status')
    if any(observation.keys() != valid[0].keys() or any(type(v) is not bool for v in observation.values())
           for observation in valid):
        raise ValueError('inconsistent observation')
    counts = {k:sum(v[k] for v in valid) for k in valid[0]} if valid else {}
    return dict(conditions=rows[0]['world'], trials=len(rows), gaps=len(rows)-len(valid),
                observedCounts=counts, allObserved=sum(all(v.values()) for v in valid),
                fractions={k:n/len(rows) for k,n in counts.items()} if len(rows)==len(valid) else None,
                trialDigest=digest(rows))


def execute(study, work, first, count):
    if work.exists() or work.is_relative_to(ROOT):
        raise ValueError('use a new external directory per study')
    if first < 0 or count < 1 or first+count > 2**32:
        raise ValueError('invalid seed interval')
    work.mkdir(parents=True)
    cmd = [sys.executable, '-B', '-m', 'strength.adventure.'+MODULES[study]+'_edition', '--work', str(work)]
    folder = Path(subprocess.check_output(cmd, cwd=ROOT, text=True).strip().splitlines()[-1]).resolve()
    if folder.parent != work:
        raise ValueError('unexpected edition')
    def fingerprint():
        verify_bundle(folder, folder.name)
        return {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in (RUNNER,Path(__file__))}
    frozen = fingerprint()
    report = dict(study=study, edition=folder.name, runner=frozen, firstSeed=first, trialsPerWorld=count,
                  rankingEligible=False, purpose='local condition comparisons', cases=[])
    (work/'plan.json').write_bytes(encode(report))
    seen = set()
    for partition in ('development', 'confirmation'):
        if fingerprint()!=frozen:
            raise ValueError('trial program changed')
        command = ['node', '--v8-pool-size=1', str(RUNNER), str(folder), study, partition, str(first), str(count)]
        trace = work/(partition+'.jsonl')
        with trace.open('xb') as output:
            subprocess.run(command, cwd=ROOT, stdout=output, check=True)
        grouped = {}
        for line in trace.read_bytes().splitlines():
            row=json.loads(line)
            if (row['address'],row['study'],row['partition']) != (folder.name,study,partition):
                raise ValueError('unmatched trial')
            grouped.setdefault(digest(row['world']),[]).append(row)
        expected = 1 if partition=='development' else (3 if study=='4B' else 2)
        if len(grouped)!=expected or seen.intersection(grouped):
            raise ValueError('missing or duplicate condition')
        seen.update(grouped)
        for rows in grouped.values():
            if [r['seed'] for r in rows] != list(range(first,first+count)):
                raise ValueError('unpaired trial input')
            report['cases'].append(dict(partition=partition,**summarize(rows)))
    if fingerprint()!=frozen:
        raise ValueError('trial inputs changed')
    (work/'report.json').write_bytes(encode(report))
    return report


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('study', choices=MODULES)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--first',type=int,default=86241)
    p.add_argument('--count',type=int,default=16)
    a=p.parse_args()
    print(json.dumps(execute(a.study, a.work.resolve(), a.first, a.count), ensure_ascii=False,indent=2))
