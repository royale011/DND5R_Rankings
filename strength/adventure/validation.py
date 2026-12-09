"""Run frozen development/confirmation cases on one thread per physical core.

This validates a particular executable and policy, not optimal character strength.
Changing dice seeds alone does not create a new structural confirmation case.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

from strength.physical_workers import Job, physical_cpus, run_jobs

HERE = Path(__file__).resolve().parent


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def runner_fingerprint():
    files=[Path(__file__),HERE/'validation_worker.mjs',HERE.parent/'physical_workers.py']
    return digest({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})


def validate_plan(plan):
    if plan.get('schema') != 1 or plan.get('purpose') != 'regression-scope' or plan.get('ranking_eligible') is not False:
        raise ValueError('this runner must not publish character strength scores')
    if plan.get('runner_sha256') != runner_fingerprint() or type(plan.get('private_scope')) is not bool:
        raise ValueError('runner or privacy scope is not frozen')
    bundle = Path(plan['bundle']).resolve()
    manifest = bundle / 'manifest.json'
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != plan['bundle_sha256'] or bundle.name != plan['bundle_sha256']:
        raise ValueError('bundle does not match the frozen experiment')
    files = json.loads(manifest.read_bytes())
    for name, expected in files.items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(('changed bundle input', name))
    entry = plan['entry']
    if entry not in files or not entry.endswith('.mjs'):
        raise ValueError('entry is not a hashed bundle module')
    keys = set(plan['world_defaults'])
    if keys & {'seed', 'controller', 'nodeBudget', 'boundary'} or keys & set(plan['policy']):
        raise ValueError('world conditions and policy choices must be distinct')
    ids, worlds, stages = set(), {}, set()
    for case in plan['cases']:
        if (not isinstance(case['id'], str) or not case['id'] or case['id'] in ids or
                case['stage'] not in {'development', 'confirmation'} or not case.get('sourceRef')):
            raise ValueError('invalid case identity, partition or source')
        if set(case['world']) - keys:
            raise ValueError('undeclared world parameter')
        world = {**plan['world_defaults'], **case['world']}
        condition = digest(world)
        if condition in worlds:
            raise ValueError('repeated conditions are not a new structural case, even with new seeds')
        worlds[condition] = case['id']
        ids.add(case['id']); stages.add(case['stage'])
    if stages != {'development', 'confirmation'}:
        raise ValueError('need separate development and structural confirmation cases')
    for key in ('trials', 'first_seed'):
        if type(plan[key]) is not int or plan[key] < (1 if key == 'trials' else 0):
            raise ValueError('invalid trial count or seed')
    if plan['first_seed'] + plan['trials'] > 2**32:
        raise ValueError('seed range exceeds executable domain')
    encode(plan)
    return plan


def summarize(rows, threshold=.95):
    values = [r['measurement']['value'] for r in rows if r.get('status') == 'complete' and
              r.get('measurement', {}).get('scorable') is True]
    valid = len(values) == len(rows) and bool(rows)
    if any(type(v) not in (int, float, bool) or not math.isfinite(v) or not 0 <= v <= 1 for v in values):
        raise ValueError('invalid executed measurement')
    if len({(r['measurement']['unit'],r['measurement']['scope']) for r in rows if r.get('status')=='complete'})>1:
        raise ValueError('mixed measurement units or scopes')
    mean = sum(values)/len(values) if valid else None
    return {'trials':len(rows), 'valid_trials':len(values), 'mean':mean,
            'complete':valid, 'review_required':True,
            'high_value_trigger':mean is not None and mean >= threshold,
            'interpretation':'Performance of this frozen policy in these authored conditions, not optimal class strength.'}


def run(plan, output, stage, development=None):
    validate_plan(plan)
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('use a fresh result directory; do not overwrite prior evidence')
    if plan.get('private_scope'):
        private_root = (Path(plan['project_root']).resolve() / 'homebrews').resolve()
        if not output.is_relative_to(private_root):
            raise ValueError('private resource results belong under homebrews/')
    plan_hash = digest(plan)
    if stage == 'confirmation':
        if development is None:
            raise ValueError('confirmation requires the completed frozen development record')
        earlier = json.loads(Path(development).read_bytes())
        if earlier.get('plan_sha256') != plan_hash or earlier.get('runner_sha256') != plan['runner_sha256'] or earlier.get('stage') != 'development' or not earlier.get('complete'):
            raise ValueError('development record does not match the frozen candidate')
    cases = [c for c in plan['cases'] if c['stage'] == stage]
    if not cases:
        raise ValueError('no cases in requested stage')
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(encode(plan))
    jobs, trials = [], []
    for case in cases:
        for i in range(plan['trials']):
            key = f'{len(trials):06d}'
            request = {'bundle':str(Path(plan['bundle']).resolve()),'entry':plan['entry'],
                       'parameters':{**plan['world_defaults'],**case['world'],**plan['policy'],'seed':plan['first_seed']+i},
                       'output':str(output/key),'case_id':case['id'],'bundle_sha256':plan['bundle_sha256']}
            inp = output/(key+'.input.json'); inp.write_bytes(encode(request))
            jobs.append(Job(key, ['node', str(HERE/'validation_worker.mjs'), str(inp)], cwd=HERE.parents[1], timeout=120))
            trials.append((key,case['id']))
    result = run_jobs(jobs)
    by_case = {c['id']:[] for c in cases}
    execution = []
    for (key,case_id), executed in zip(trials,result,strict=True):
        row = {'key':key,'cpu':executed.cpu,'host':executed.host,'exitcode':executed.exitcode,
               'elapsed':executed.elapsed,'timed_out':executed.timed_out,'error':executed.error}
        execution.append(row)
        if executed.exitcode != 0 or executed.timed_out or executed.error:
            by_case[case_id].append({'status':'execution-error','reason':executed.stderr.decode(errors='replace')[:2000]})
        else:
            observation=json.loads((output/(key+'.summary.json')).read_bytes())
            if observation['case_id'] != case_id or observation['bundle_sha256'] != plan['bundle_sha256']:
                raise ValueError('worker result belongs to another frozen case')
            if hashlib.sha256((output/(key+'.raw.json')).read_bytes()).hexdigest()!=observation['raw_sha256']:
                raise ValueError('changed raw trial evidence')
            by_case[case_id].append(observation)
    results = {k:summarize(v) for k,v in by_case.items()}
    report = {'schema':1,'purpose':plan['purpose'],'ranking_eligible':False,'stage':stage,'plan_sha256':plan_hash,
              'bundle_sha256':plan['bundle_sha256'],'runner_sha256':plan['runner_sha256'],'physical_cpus':list(physical_cpus()),'cases':results,
              'execution':execution,'complete':all(v['complete'] for v in results.values()),
              'semantic_review_complete':False}
    (output/'report.json').write_bytes(encode(report))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--stage',choices=['development','confirmation'],required=True)
    p.add_argument('--development',type=Path)
    a=p.parse_args(); report=run(json.loads(a.plan.read_bytes()),a.output,a.stage,a.development)
    print(json.dumps({k:v for k,v in report.items() if k!='execution'},ensure_ascii=False))
    if not report['complete']:sys.exit(1)


if __name__=='__main__':main()
