"""Run frozen development/confirmation cases on one thread per physical core.

This validates a particular executable and policy, not optimal character strength.
Changing dice seeds alone does not create a new structural confirmation case.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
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


def check_parameters(entry, world, policy):
    """Only actual world inputs can distinguish cases. Do not treat an ignored
    flag, policy override or a diagnostic fork as a structural change."""
    if entry == 'adventure/live_pilot.mjs':
        if (set(world) - {'changed', 'report', 'rest', 'checkDC', 'witnessKnowsWord', 'clueExpiresAt'}
                or type(world.get('clueExpiresAt', 30000)) is not int or not 60 <= world.get('clueExpiresAt', 30000) <= 30000
                or type(world.get('changed', False)) is not bool
                or type(world.get('witnessKnowsWord', True)) is not bool
                or world.get('report', 'return') not in ('return', 'remote')
                or world.get('rest', 'complete') not in ('complete', 'incomplete', 'none')
                or type(world.get('checkDC', 12)) is not int or not 5 <= world.get('checkDC', 12) <= 30):
            raise ValueError('invalid dispatch world')
        if (set(policy) - {'controller', 'nodeBudget'} or policy.get('controller') not in ('search', 'selected')
                or type(policy.get('nodeBudget', 4000)) is not int or policy.get('nodeBudget', 4000) < 100
                or policy['controller'] == 'search' and world.get('report', 'return') != 'return'):
            raise ValueError('invalid dispatch policy')
    elif entry == 'evacuation.mjs':
        if (policy or set(world) - {'forks', 'receiver', 'horizon'}
                or world.get('forks', 'both') not in ('both', 'none', 'outward-only', 'unheld-return', 'cheap-return')
                or world.get('receiver', 'open') not in ('open', 'refusing', 'five-places', 'late-diversion')
                or type(world.get('horizon', 86400)) is not int or not 0 < world.get('horizon', 86400) <= 86400):
            raise ValueError('invalid evacuation conditions')
    else:
        raise ValueError('entry has no reviewed world parameter contract')


def verify_bundle(bundle, expected_address):
    manifest = bundle / 'manifest.json'
    if (manifest.is_symlink() or hashlib.sha256(manifest.read_bytes()).hexdigest() != expected_address
            or bundle.name != expected_address):
        raise ValueError('bundle does not match the frozen experiment')
    files = json.loads(manifest.read_bytes())
    for name, expected in files.items():
        relative = PurePosixPath(name)
        path = bundle / relative
        if (relative.is_absolute() or relative.as_posix() != name or '..' in relative.parts
                or path.resolve() != path or not path.is_file()
                or hashlib.sha256(path.read_bytes()).hexdigest() != expected):
            raise ValueError(('changed bundle input', name))
    if any(p.is_symlink() or (p.is_file() and p != manifest and p.relative_to(bundle).as_posix() not in files)
           for p in bundle.rglob('*')):
        raise ValueError('unlisted bundle input')
    return files


def validate_plan(plan):
    if plan.get('schema') != 1 or plan.get('purpose') != 'regression-scope' or plan.get('ranking_eligible') is not False:
        raise ValueError('this runner must not publish character strength scores')
    if plan.get('runner_sha256') != runner_fingerprint() or type(plan.get('private_scope')) is not bool:
        raise ValueError('runner or privacy scope is not frozen')
    bundle = Path(plan['bundle']).resolve()
    files = verify_bundle(bundle, plan['bundle_sha256'])
    entry = plan['entry']
    if entry not in files or not entry.endswith('.mjs'):
        raise ValueError('entry is not a hashed bundle module')
    if entry == 'evacuation.mjs':
        if 'card.json' not in files:
            raise ValueError('missing evacuation roster')
        native = json.loads((bundle / 'card.json').read_bytes())['native']
        if not isinstance(native, str) or len(native) != 64 or set(native) - set('0123456789abcdef'):
            raise ValueError('invalid native bundle address')
        verify_bundle((bundle.parent / native).resolve(), native)
    keys = set(plan['world_defaults'])
    if keys & {'seed', 'controller', 'nodeBudget', 'boundary'} or keys & set(plan['policy']):
        raise ValueError('world conditions and policy choices must be distinct')
    ids, worlds, stages = set(), {}, set()
    for case in plan['cases']:
        if (not isinstance(case['id'], str) or not case['id'].strip() or case['id'] in ids or
                case['stage'] not in {'development', 'confirmation'} or
                not isinstance(case.get('sourceRef'), str) or not case['sourceRef'].strip()):
            raise ValueError('invalid case identity, partition or source')
        if set(case['world']) - keys:
            raise ValueError('undeclared world parameter')
        world = {**plan['world_defaults'], **case['world']}
        check_parameters(entry, world, plan['policy'])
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
    if any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in values):
        raise ValueError('invalid executed measurement')
    if len({(r['measurement']['unit'],r['measurement']['scope']) for r in rows if r.get('status')=='complete'})>1:
        raise ValueError('mixed measurement units or scopes')
    mean = sum(values)/len(values) if valid else None
    return {'trials':len(rows), 'valid_trials':len(values), 'mean':mean,
            'complete':valid, 'review_required':True,
            'high_value_trigger':mean is not None and mean >= threshold,
            'interpretation':'Performance of this frozen policy in these authored conditions, not optimal class strength.'}


def trials_for(plan, stage):
    serial = 0
    for case in plan['cases']:
        if case['stage'] != stage:
            continue
        for i in range(plan['trials']):
            parameters = {**plan['world_defaults'], **case['world'], **plan['policy'],
                          'seed': plan['first_seed'] + i}
            yield f'{serial:06d}', case['id'], parameters
            serial += 1


def observation_at(plan, folder, key, case_id, parameters):
    summary = json.loads((folder / (key+'.summary.json')).read_bytes())
    raw = (folder / (key+'.raw.json')).read_bytes()
    if (summary.get('case_id') != case_id or summary.get('bundle_sha256') != plan['bundle_sha256']
            or encode(summary.get('parameters')) != encode(parameters)
            or summary.get('raw_sha256') != hashlib.sha256(raw).hexdigest()
            or summary.get('measurement', {}).get('ranking_eligible') is not False):
        raise ValueError('inconsistent raw trial evidence: '+key)
    return summary


def validate_development(plan, development):
    """Check every frozen input, output and aggregate, not just a completion flag."""
    report_path = Path(development).resolve()
    earlier = json.loads(report_path.read_bytes())
    folder = report_path.parent
    if (earlier.get('plan_sha256') != digest(plan) or earlier.get('runner_sha256') != plan['runner_sha256']
            or earlier.get('bundle_sha256') != plan['bundle_sha256'] or earlier.get('stage') != 'development'
            or earlier.get('complete') is not True or earlier.get('ranking_eligible') is not False
            or (folder/'plan.json').read_bytes() != encode(plan)):
        raise ValueError('development record does not match the frozen candidate')
    observed = {}
    for (key, case_id, params), row in zip(trials_for(plan, 'development'), earlier['execution'], strict=True):
        if (row.get('key') != key or row.get('exitcode') != 0 or row.get('timed_out') is not False
                or row.get('error') is not None):
            raise ValueError('missing or unsuccessful development trial: '+key)
        inp = folder / (key+'.input.json')
        expected = {'case_id':case_id,'entry':plan['entry'],'bundle':str(Path(plan['bundle']).resolve()),
                    'bundle_sha256':plan['bundle_sha256'],'output':str(folder/key),'parameters':params}
        if inp.read_bytes() != encode(expected):
            raise ValueError('changed development request: '+key)
        summary = observation_at(plan, folder, key, case_id, params)
        if row.get('summary_sha256') != digest(summary):
            raise ValueError('changed development observation: '+key)
        observed.setdefault(case_id, []).append(summary)
    recomputed = {key: summarize(rows) for key, rows in observed.items()}
    if (not recomputed or not all(c['complete'] for c in recomputed.values())
            or encode(recomputed) != encode(earlier.get('cases'))):
        raise ValueError('development aggregate differs from trials')
    return digest(earlier)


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
    development_digest = None
    if stage == 'confirmation':
        if development is None:
            raise ValueError('confirmation requires the completed frozen development record')
        development_digest = validate_development(plan, development)
    cases = [c for c in plan['cases'] if c['stage'] == stage]
    if not cases:
        raise ValueError('no cases in requested stage')
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(encode(plan))
    jobs, trials = [], list(trials_for(plan, stage))
    for key, case_id, params in trials:
        request = {'bundle':str(Path(plan['bundle']).resolve()),'entry':plan['entry'],
                   'parameters':params,'output':str(output/key),'case_id':case_id,'bundle_sha256':plan['bundle_sha256']}
        inp = output/(key+'.input.json'); inp.write_bytes(encode(request))
        jobs.append(Job(key, ['node', '--v8-pool-size=1', str(HERE/'validation_worker.mjs'), str(inp)],
                        cwd=HERE.parents[1], env={'UV_THREADPOOL_SIZE':'1'}, timeout=120))
    result = run_jobs(jobs)
    by_case = {c['id']:[] for c in cases}
    execution = []
    for (key,case_id,params), executed in zip(trials,result,strict=True):
        row = {'key':key,'cpu':executed.cpu,'host':executed.host,'exitcode':executed.exitcode,
               'elapsed':executed.elapsed,'timed_out':executed.timed_out,'error':executed.error}
        execution.append(row)
        if executed.exitcode != 0 or executed.timed_out or executed.error:
            by_case[case_id].append({'status':'execution-error','reason':executed.stderr.decode(errors='replace')[:2000]})
        else:
            observation=observation_at(plan, output, key, case_id, params)
            row['summary_sha256'] = digest(observation)
            by_case[case_id].append(observation)
    results = {k:summarize(v) for k,v in by_case.items()}
    report = {'schema':1,'purpose':plan['purpose'],'ranking_eligible':False,'stage':stage,'plan_sha256':plan_hash,
              'bundle_sha256':plan['bundle_sha256'],'runner_sha256':plan['runner_sha256'],'physical_cpus':list(physical_cpus()),'cases':results,
              'execution':execution,'complete':all(v['complete'] for v in results.values()),
              'development_sha256':development_digest,'semantic_review_complete':False}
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
