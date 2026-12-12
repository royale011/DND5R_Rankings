"""Build and run the opt-in field medical duties; leave the field parent intact."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import field_edition, fieldcare_rules
from .live_pilot import ROOT, HERE, encode, sha, tree, write

TIERS = {1: 3, 2: 5, 3: 11, 4: 17}
CELLS = ('1.0', '1.1', '11.0', '11.1')
ENVIRONMENTS = ('standard', 'obscured', 'bound', 'bound-medic', 'late', 'relapse', 'dispersing')


def roster(tier):
    return tuple(f'{cls}:{TIERS[tier]}:0:0:0:0' for cls in ('Cleric', 'Rogue', 'Fighter', 'Barbarian'))


def build(work, rosters):
    """One addressed child for an explicit tier -> four Cold picks mapping."""
    work = Path(work).resolve()
    if work.is_relative_to(ROOT):
        raise ValueError('external work directory required')
    rosters = {tier: tuple(picks) for tier, picks in rosters.items()}
    if not rosters:
        raise ValueError('select at least one tier')
    for tier, picks in rosters.items():
        if tier not in TIERS or len(picks) != 4:
            raise ValueError('each tier needs four picks (medic, then three patients)')
        levels = range((1, 5, 11, 17)[tier-1], (5, 11, 17, 21)[tier-1])
        for pick in picks:
            fields = pick.split(':')
            if (len(fields) != 6 or not all(f.isdecimal() for f in fields[1:]) or
                    int(fields[1]) not in levels or fields[2] != '0'):
                raise ValueError('picks must be same-tier Cold selections at pre-briefing window 0')
            if fields[:2] == ['Cleric', '20']:
                raise ValueError('Cleric 20 requires intervention history not supplied by this runner')
    evidence = fieldcare_rules.evidence()
    parent = field_edition.build(work, tuple(dict.fromkeys(p for picks in rosters.values() for p in picks)))
    field_edition.verify(parent)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)/'fieldcare'
        shutil.copytree(parent, stage)
        (stage/'manifest.json').unlink()
        for name in ('fieldcare.mjs', 'fieldcare_policy.mjs'):
            write(stage/'adventure'/name, (HERE/name).read_bytes())
        write(stage/'adventure/fieldcare.json', encode(dict(
            edition='fieldcare-v1', parent=parent.name, rosters=rosters,
            rankEligible=False, evidence=evidence, producer=sha(Path(__file__).read_bytes()))))
        # Nothing in runtime/ changed, so its own inner manifests are copied intact.
        manifest = encode(tree(stage))
        out = work/sha(manifest)
        write(stage/'manifest.json', manifest)
        if not out.exists():
            stage.rename(out)
        field_edition.verify(out)
        field_edition.verify(parent)
    return out


def execute(work, *, tier='1', picks=None, cells=CELLS, environment='standard',
            stock='none', priority='potion', prior=False, lock_main=False, seed=41):
    tiers = list(TIERS) if tier == 'all' else [int(tier)]
    if picks and len(tiers) != 1:
        raise ValueError('an explicit roster requires a single tier')
    out = build(work, {n: picks or roster(n) for n in tiers})
    spec = dict(tiers=tiers, cells=cells, environment=environment, stock=stock,
                priority=priority, prior=prior, lockMain=lock_main, seed=seed)
    env = dict(os.environ, NODE_OPTIONS='--v8-pool-size=1', UV_THREADPOOL_SIZE='1')
    return json.loads(subprocess.check_output(
        ['node', '--v8-pool-size=1', str(out/'adventure/fieldcare.mjs'), json.dumps(spec)],
        text=True, timeout=90, env=env))


def main():
    parser = argparse.ArgumentParser(description='单人岗位：实际治疗、起身与撤离（不计分）')
    parser.add_argument('--work', help='外部工作目录；省略时用临时目录')
    parser.add_argument('--tier', choices=('1', '2', '3', '4', 'all'), default='1')
    parser.add_argument('--pick', action='append', help='依次指定治疗者和三名同伴；可重复四次')
    parser.add_argument('--cell', action='append', choices=CELLS, help='默认跑四个岗位分支')
    parser.add_argument('--environment', choices=ENVIRONMENTS, default='standard')
    parser.add_argument('--stock', choices=('none', 'held', 'packed'), default='none')
    parser.add_argument('--priority', choices=('potion','spell'), default='potion', help='同一伤员同时有两种可用办法时的优先次序')
    parser.add_argument('--prior', action='store_true', help='岗位前先尝试用已有普通法术位治疗真实伤势')
    parser.add_argument('--lock-main', action='store_true', help='占用救醒岗位的治疗者主动作')
    parser.add_argument('--seed', type=int, default=41)
    args = parser.parse_args()
    kwargs = dict(tier=args.tier, picks=args.pick, cells=args.cell or CELLS,
                  environment=args.environment, stock=args.stock, priority=args.priority, prior=args.prior,
                  lock_main=args.lock_main, seed=args.seed)
    try:
        if args.work:
            report = execute(args.work, **kwargs)
        else:
            with tempfile.TemporaryDirectory(prefix='fieldcare-') as work:
                report = execute(work, **kwargs)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
