"""Sensitivity of one spell payment to the information supplied at the decision."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess

from . import controlled_recheck
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

RUNNER=Path(__file__).with_suffix('.mjs')


def execute(work):
    if work.exists() or work.is_relative_to(ROOT):
        raise ValueError('new external work directory required')
    work.mkdir(parents=True)
    levels=(7,11,17)
    folder=controlled_recheck.build(work,levels,selected=('3.1','3.2'))
    plan=dict(edition=folder.name,levels=levels,actors=['Wizard','Cleric'],
              policies=['conserve','commit-high','record'],seeds=list(range(170341,170353)),
              program=sha(RUNNER.read_bytes()),rankingEligible=False)
    data=encode(plan)
    (work/'plan.json').write_bytes(data)
    results=subprocess.check_output(['node','--v8-pool-size=1',str(RUNNER),str(folder),data.decode()],timeout=240)
    (work/'receipts.jsonl').write_bytes(results)
    verify_bundle(folder,folder.name)
    if data!=(work/'plan.json').read_bytes() or sha(RUNNER.read_bytes())!=plan['program']:
        raise ValueError('changing dispel trial inputs')
    groups=defaultdict(list)
    for line in results.splitlines():
        r=json.loads(line)
        groups[r['level'],r['subject'],r['policy'],r['task']].append(r)
    rows=[]
    for level in levels:
        for actor in plan['actors']:
            for policy in plan['policies']:
                for branch in (1,2):
                    label=f'T{levels.index(level)+2}.control.3.{branch}'
                    group=groups.pop((level,actor,policy,label))
                    if [r['seed'] for r in group]!=plan['seeds']:
                        raise ValueError('missing or reordered trial')
                    fixed={(r['target'],r['paid'],r['successFaces'],digest(r['offer'])) for r in group}
                    if len(fixed)!=1:
                        raise ValueError('first offer or payment depends on future dice')
                    target,paid,faces,offer=fixed.pop()
                    rows.append(dict(level=level,actor=actor,policy=policy,task=label,
                                     spellLevel=target,slot=paid,successFaces=faces,offer=offer,
                                     delivered=sum(r['delivered'] for r in group),trials=len(group)))
    if groups:
        raise ValueError('unexpected task receipt')
    return dict(plan=plan,receipts=sha(results),rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    print(json.dumps(execute(parser.parse_args().work.resolve()),ensure_ascii=False,indent=2))
