"""Paired structural checks of two frozen, non-ranking mechanisms."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from . import validation


def plan_for(edition, study):
    if study == 'dispatch':
        entry = 'adventure/live_pilot.mjs'
        world = dict(changed=False, rest='complete', witnessKnowsWord=True, checkDC=12, clueExpiresAt=30000)
        policy = dict(controller='search', nodeBudget=4000)
        trials = 24
        conditions = [
            ('regular', 'development', {}),
            ('interrupted', 'development', dict(rest='incomplete')),
            ('unknown-to-witness', 'confirmation', dict(witnessKnowsWord=False)),
            ('obsolete-word', 'confirmation', dict(changed=True)),
            ('harder-search', 'confirmation', dict(checkDC=19)),
            ('tracks-lost', 'confirmation', dict(clueExpiresAt=73)),
            ('tracks-lost-harder', 'confirmation', dict(clueExpiresAt=73, checkDC=19)),
            ('two-searches', 'confirmation', dict(clueExpiresAt=133, checkDC=19)),
            ('no-window', 'confirmation', dict(rest='none')),
        ]
    elif study == 'shuttle':
        entry = 'evacuation.mjs'
        world = dict(forks='both', receiver='open', horizon=86400)
        policy = {}
        # The selected manifest has deterministic costs and no random opposition.
        trials = 1
        conditions = [
            ('regular', 'development', {}),
            ('one-way', 'development', dict(forks='outward-only')),
            ('later-loss', 'confirmation', dict(receiver='late-diversion')),
            ('miss-last-second', 'confirmation', dict(horizon=18)),
            ('just-in-time', 'confirmation', dict(horizon=19)),
            ('no-forks', 'confirmation', dict(forks='none')),
        ]
    else:
        raise ValueError('unregistered study')
    return dict(schema=1, purpose='regression-scope', ranking_eligible=False, private_scope=False,
                bundle=str(edition.resolve()), bundle_sha256=edition.name, entry=entry,
                runner_sha256=validation.runner_fingerprint(), world_defaults=world, policy=policy,
                first_seed=62021, trials=trials,
                cases=[dict(id=k, stage=s, world=delta, sourceRef=f'authored:paired-{study}-v1#{k}')
                       for k, s, delta in conditions])


def review(plan, directory):
    """Create a portable digest from the raw outputs, without host or path names."""
    rows = {}
    dev = validation.validate_development(plan, directory/'development'/'report.json')
    for stage in ('development', 'confirmation'):
        folder = directory/stage
        report = json.loads((folder/'report.json').read_bytes())
        if (report['plan_sha256'] != validation.digest(plan) or not report['complete']
                or stage == 'confirmation' and report['development_sha256'] != dev):
            raise ValueError('changed trial records')
        for (key, label, params), execution in zip(validation.trials_for(plan, stage), report['execution'], strict=True):
            meta = validation.observation_at(plan, folder, key, label, params)
            if execution['key'] != key or execution['summary_sha256'] != validation.digest(meta):
                raise ValueError('trial hashes differ')
            raw = json.loads((folder/(key+'.raw.json')).read_bytes())
            rows.setdefault(label, []).append((meta, raw))
    conditions = []
    for case in plan['cases']:
        label = case['id']
        samples = rows[label]
        stats = validation.summarize([m for m,_ in samples])
        if not stats['complete']:
            raise ValueError('incomplete case')
        row = {**case, 'mean':stats['mean'], 'high':stats['high_value_trigger'],
               'trials':len(samples), 'rawSeriesSha256':validation.digest([m['raw_sha256'] for m,_ in samples])}
        if plan['entry']=='adventure/live_pilot.mjs':
            row['delivered'] = sum(r['end']['handoff'] for _,r in samples)
            row['investigationAttempts'] = dict(sorted(Counter(len(r['checks']) for _,r in samples).items()))
            row['prepared'] = sum(r['preparation'] is not None for _,r in samples)
            row['cast'] = sum(any(a['method']=='Speak with Dead' and a['result']['status']=='resolved'
                                  for a in r['receipts']) for _,r in samples)
            row['forecastFullySearched'] = sum(r['search']['completeForecastSearch'] for _,r in samples)
            anchor = {'unknown-to-witness':'cleric:question', 'obsolete-word':'cleric:word',
                      'harder-search':'rogue:search', 'interrupted':'cleric:prepare'}.get(label)
            if anchor:
                for (_, base), (_, alt) in zip(rows['regular'], samples, strict=True):
                    choices = base['search']['decisions']
                    end = next(i+1 for i,x in enumerate(choices) if x['actionId']==anchor)
                    if base['seed'] != alt['seed'] or choices[:end] != alt['search']['decisions'][:end]:
                        raise ValueError('decision changed before observation: '+label)
                row['identicalDecisionsThrough'] = anchor
        else:
            [(meta, raw)] = samples
            row['admitted'] = meta['admitted']
            row['castRoutes'] = [a['cost']['route'] for a in raw['actions']
                                 if a['method']=='spell:Plane Shift' and a['paid']]
            row['acceptedPerArrival'] = [len(b['accepted']) for b in raw['receipts']]
            row['elapsedSeconds'] = raw['elapsed']
        conditions.append(row)
    return {**{k:v for k,v in plan.items() if k not in ('bundle','cases')}, 'cases':conditions}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('study', choices=('dispatch','shuttle'))
    p.add_argument('stage', choices=('development','confirmation','review'))
    p.add_argument('--edition', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    plan = plan_for(args.edition, args.study)
    directory = args.out / args.study
    if args.stage == 'review':
        validation.validate_plan(plan)
        print(json.dumps(review(plan, directory), ensure_ascii=False, indent=2))
        return
    prior = directory / 'development' / 'report.json' if args.stage == 'confirmation' else None
    report = validation.run(plan, directory / args.stage, args.stage, prior)
    print(json.dumps({'study':args.study, 'stage':args.stage, 'cases':report['cases']}, indent=2))
    if not report['complete']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
