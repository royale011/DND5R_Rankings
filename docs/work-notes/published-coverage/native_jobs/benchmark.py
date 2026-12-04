"""Compare complete production lanes on the existing rolls and on a fresh in-memory dice cache."""
import argparse
import ctypes
import hashlib
import json
import os
import random
import sqlite3
import subprocess
import sys
import sysconfig
import time
from contextlib import nullcontext
from pathlib import Path
from statistics import mean

PUB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PUB))
from native_jobs.encoding import PROOF, SOURCE, binary, build, digest, for_jobs, load_extension
from official_damage_barbs_inputs import SCRATCH
from official_damage_barbs_kernel_fast import cpu as node_cpu, selected
from official_damage_barbs_run import Store
from official_damage_barbs_kernel import program, Stream
from official_damage_barbs_full import funded_scopes
from official_damage_barbs_actions import patched
from official_damage_barbs_reserved import portfolio
from official_dpr_paladin_effects import certified
from official_dpr_party_policies import trace
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.retained_support import registered, REGISTRY, witnesses


# Confirmed full-resource cards. "cold" actually rerolls every uncached job, into RAM.
CASES = {
    'shield': ('Paladin', 'Paladin', 20, 'ordinary@shield', 'close_burst', False),
    'dual': ('Paladin', 'Paladin', 9, 'evocation@early_dual', 'close_sustained', False),
    'vengeance': ('Paladin', 'Paladin/Oath of Vengeance/XPHB', 20, 'evocation@early_dual+simulacrum', 'close_sustained', False),
    'sorcerer': ('Sorcerer', 'Sorcerer', 6, 'ordinary', 'ranged_aoe', False),
    'blood': ('Blood Hunter', 'Blood Hunter/Order of the Profane Soul/BH2022/The Hexblade', 5,
              'int/弓|标准|0|printed|ordinary', 'ranged_sustained', False),
    'cold': ('Paladin', 'Paladin', 5, 'ordinary@shield', 'close_burst', True),
}


def check_encoding(module):
    rng = random.Random(449)
    keys = [f'key{i}' for i in range(24)] + ['é', '法术', '😀', '\ud800', '\x7f', '\x00', 'a\n\t', '"/']
    scalars = [None, True, False, -0.0, 2**100, -2**100, 5e-324, 1e23, -1.1e-8, '"\\\x01', *keys]

    def tree(depth):
        if not depth or rng.random() < .62:
            return rng.choice(scalars)
        if rng.random() < .5:
            return {key: tree(depth-1) for key in rng.sample(keys, rng.randrange(15))}
        return [tree(depth-1) for _ in range(rng.randrange(6))]

    for i in range(6000):
        child = tree(4)
        job = {'value': child, 'repeated': [child, child], 'scalar': tuple(scalars[:i % 22])}
        if module.dumps(job) != json.dumps(job, sort_keys=True, separators=(',', ':')):
            raise ValueError(f'canonical JSON differs for generated case {i}')
    cycle = []
    cycle.append(cycle)
    if any(module.dumps(item) is not NotImplemented for item in (cycle, {1: 2}, float('nan'))):
        raise ValueError('unsupported input did not return to the original encoder')


def measured_lane(case, mode):
    from official_damage_barbs_extension import combined, context, external_program, WORK as native_work
    from extension_damage_sources import cohort
    from extension_damage_engine import portfolios, scopes
    cls, identity, lv, card, lane, cold = CASES[case]
    expanded = cls == 'Blood Hunter'
    path, physics = (combined if expanded else program)()
    stream = None
    fresh = 0

    def new_draws(jobs, samples, seed):
        nonlocal fresh
        if stream is None:
            raise ValueError(('missing read-only dice ticket', cls, lv, card, lane, samples, len(jobs)))
        fresh += len(jobs)
        return stream(jobs, samples, seed)

    if cold:
        stream = Stream(selected(path, physics))
        store = Store.__new__(Store)
        store.db = sqlite3.connect(':memory:')
        store.db.execute('CREATE TABLE dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID')
        store.priors = [store.db]
        store.values, store.stream, store.pre_guard, store.alias_stream = {}, new_draws, [], None
    else:
        if not (SCRATCH / ('dice-'+physics[:16]) / f'{cls}-{lv}.sqlite3').is_file():
            raise ValueError(('missing read-only dice database', cls, lv))
        store = Store(cls, lv, new_draws, physics)
        store.stream = new_draws
        if expanded:
            prefix = hashlib.sha256(cls.encode()).hexdigest()[:12]
            matching = native_work / ('dice-'+external_program()[1][:16]) / f'{prefix}-{lv}.sqlite3'
            if matching.is_file():
                store.priors.append(sqlite3.connect(matching.as_uri()+'?mode=ro', uri=True))
        for db in store.priors + store.pre_guard:
            db.execute('PRAGMA query_only=ON')
    adapter = nullcontext(None) if mode == 'reference' else for_jobs(load_extension(binary()), verify=mode == 'check')
    enc = None
    try:
        tick, host = time.perf_counter(), time.process_time()
        rolls = node_cpu(stream) if stream and os.name == 'nt' else None
        with adapter as enc, certified(cls):
            if expanded:
                sheet = next(v for _, v in cohort(identity, lv, False) if v.label == card)
                actions = portfolios(sheet)
                world = funded_scopes(scopes(sheet), cls, lv, None, sheet.career)
                rules = context(sheet)
            else:
                spec = next((s for s in catalog() if s.key == identity), None)
                if identity != cls and spec is None:
                    raise ValueError(identity)
                base = {l: engine.native(cls, lv, l) for l in LANES}
                actions = portfolio(identity, lv, measure.make_portfolios(cls, lv, spec, card, base))
                keep = registered(REGISTRY.stat().st_mtime_ns).get((cls, lv), {}) if REGISTRY.is_file() else {}
                for l in LANES:
                    tags = keep.get((identity, card, l))
                    if tags:
                        actions[l] = [*actions[l], *witnesses(cls, lv, l, actions[l], tags)]
                world = funded_scopes(preparation(cls, lv, spec, card), cls, lv, spec, card)
                rules = patched(cls, lv, False, '', True)
            with rules, trace(True):
                result = engine.solve_class_level(cls, lv, 256, 8192, engine.SEED, portfolios=actions,
                                                  lanes=[lane], party=True, simulation=store, deployments=world)[2][lane]
        wall = time.perf_counter() - tick
        host_time = time.process_time() - host
        dice_time = node_cpu(stream) - rolls if rolls is not None else (None if stream else 0.)
    finally:
        store.close()
        if stream:
            stream.close()
    payload = json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
    return dict(case=case, identity=identity, level=lv, card=card, lane=lane, cold=cold, backend=mode,
                checked_jobs=enc.checked if enc else 0, fresh_jobs=fresh, python_cpu_s=host_time,
                node_cpu_s=dice_time, wall_s=wall, result_sha256=hashlib.sha256(payload).hexdigest())


def run_suite(cases, activate=False):
    target = build()
    check_encoding(load_extension(target))
    rows = []
    for case in cases:
        tested = []
        for mode in ('check', 'reference', 'native', 'native', 'reference'):
            packet = subprocess.check_output([sys.executable, '-B', '-X', 'utf8', __file__, '--case', case, '--mode', mode], encoding='utf8')
            record = json.loads(packet)
            tested.append(record)
            print(case, mode, f"{record['wall_s']:.3f}s", flush=True)
        if (len({(row['result_sha256'],row['fresh_jobs']) for row in tested}) != 1
                or tested[0]['checked_jobs'] == 0 or (CASES[case][-1] and not tested[0]['fresh_jobs'])):
            raise ValueError(('inconsistent whole-lane evidence', case))
        rows.extend(tested)
    data = dict(source=digest(SOURCE), python=sys.version.split()[0], platform=sysconfig.get_platform(),
                precision={'coarse':256,'confirmation':8192,'party':2048,'seed':engine.SEED},
                generated_checks=6000, cases=list(cases), measurements=rows)
    # Each case contributes its absolute time; a short lane cannot outweigh a long one just by its ratio.
    costs = {mode: sum(mean(r['wall_s'] for r in rows if r['case']==case and r['backend']==mode) for case in cases)
             for mode in ('reference','native')}
    data['paired_case_wall_s'] = costs
    if activate:
        if costs['native'] >= costs['reference'] or not any(CASES[c][-1] for c in cases):
            raise ValueError('the tested workloads do not support activating the native encoder')
        from library import write_bytes
        write_bytes(PROOF, (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode())
        receipt = {'source':digest(SOURCE),'binary':digest(target),'evidence':digest(PROOF)}
        write_bytes(target.parent/'enabled.json', (json.dumps(receipt,indent=2)+'\n').encode())
    return data


if __name__ == '__main__':
    if os.name == 'nt':
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass.argtypes = (ctypes.c_void_p,ctypes.c_ulong)
        if not kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000):
            raise ctypes.WinError(ctypes.get_last_error())
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--case', choices=CASES)
    cli.add_argument('--cases', nargs='+', choices=CASES, default=list(CASES))
    cli.add_argument('--mode', choices=('reference','native','check'), default='reference')
    cli.add_argument('--activate', action='store_true')
    args = cli.parse_args()
    if args.case:
        print(json.dumps(measured_lane(args.case,args.mode), ensure_ascii=False))
    else:
        print(run_suite(args.cases,args.activate)['paired_case_wall_s'])
