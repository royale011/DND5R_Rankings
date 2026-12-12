"""Screen existing measurements without changing scores or penalizing high means."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
from strength.function.core import tier
from strength.function.store import FunctionStore


@dataclass
class Screen:
    count: int = 0
    total: float = 0.
    minimum: float = math.inf
    maximum: float = -math.inf
    high_count: int = 0
    zero_count: int = 0
    high_examples: list = field(default_factory=list)
    source_ids: set = field(default_factory=set)

    def add(self, value, identity, source, threshold):
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
            raise ValueError(('invalid delivery evidence', identity, value))
        if not -1e-9 <= value <= 1+1e-9:
            raise ValueError(('delivery outside fraction bounds', identity, value))
        self.count += 1
        self.total += value
        self.minimum = min(self.minimum, value)
        self.maximum = max(self.maximum, value)
        self.high_count += value >= threshold
        self.zero_count += abs(value) < 1e-12
        self.source_ids.add(source)
        if value >= threshold:
            self.high_examples = sorted(set(self.high_examples + [(value, identity)]), key=lambda x: (-x[0], x[1]))[:8]

    def result(self):
        if not self.count:
            return {'observations': 0, 'status': 'unmeasured'}
        return {'observations': self.count, 'mean_of_reported_observations': self.total/self.count,
                'minimum': self.minimum, 'maximum': self.maximum, 'high_observations': self.high_count,
                'zero_observations': self.zero_count, 'source_ids': sorted(self.source_ids),
                'high_examples': [{'identity': who, 'value': v} for v, who in self.high_examples],
                'status': 'requires_explanation' if self.high_count else 'requires_task_review'}


def check_coordinates(observations, level):
    """Never silently average incomplete batches, extra rows or wrong-level data."""
    start = (tier(level)-1)*5
    day_cells = {(i, team, rep) for i in range(start, start+5) for team in (0,1) for rep in (0,1)}
    field_cells = {(j, branch, lock) for j in range(17) for branch in (0,1)
                   for lock in ((0,1) if j < 6 else (0,))}
    for table, axes, expected in (
            ('days', ('di','team','rep'), day_cells),
            ('fields', ('job','branch','locked'), field_cells)):
        rows = observations[table]
        if any(row.get('lv') != level for row in rows):
            raise ValueError('mixed levels in '+table)
        positions = [tuple(row[k] for k in axes) for row in rows]
        if len(positions) != len(expected) or set(positions) != expected:
            raise ValueError(('missing, duplicate or wrong coordinate', table,
                              sorted(expected-set(positions)), sorted(set(positions)-expected)))


def delivery_rows(observations):
    for d in observations['days']:
        for metric in ('success','combat','civil','primary_rate','secondary_rate','both_rate'):
            yield f"day.{d['di']}", f"party={d['team']};batch={d['rep']};metric={metric}", d[metric], d['source']
    for d in observations['fields']:
        for rep in ('a','b'):
            yield f"field.{d['job']}.{d['branch']}", f"operator;locked={d['locked']};batch={rep}", d[rep], d['source']
    c = observations['controlled']
    if not c:
        raise ValueError('missing controlled observations; never substitute zeros')
    if len(c['panel']) != 11 or any(len(x) != 4 for x in c['panel']):
        raise ValueError('changed panel schema; review task units')
    for axis, row in enumerate(c['panel']):
        for branch, v in enumerate(row):
            yield f'control.{axis}.{branch}', 'operator;metric=delivery', v, c['source']
    if len(c['ward']) != 16 or len(c['alarm']) != 24 or len(c['civil']) != 6:
        raise ValueError('changed supporting schema; review task units')
    # These are the scored coordinates in FunctionStore._raw. Do not guess
    # units for unscored auxiliary columns or the joint qualification witnesses.
    for j in range(8):
        yield f'ward.{j}', 'operator;metric=delivery', c['ward'][2*j][0], c['source']
    for j in range(3):
        for wide in range(2):
            for active in (0,2):
                index = 8*j+4*wide+active
                yield f'alarm.{index}', 'operator;metric=delivery', c['alarm'][index], c['source']
    for j, v in enumerate(c['civil']):
        yield f'civil.{j}', 'operator;metric=delivery', v, c['source']


def audit(directory, *, levels=None, identities=None, high_threshold=.95):
    if not 0 < high_threshold <= 1:
        raise ValueError('review threshold must be in (0, 1]')
    levels = list(range(1,21)) if levels is None else list(levels)
    if not levels or len(set(levels)) != len(levels):
        raise ValueError('provide distinct actual levels')
    for lv in levels:
        tier(lv)
    screens, missing, measured = {}, [], set()
    with FunctionStore(directory) as store:
        wanted = sorted(identities if identities is not None else [k for k,v in store.names.items() if v['public']])
        if not wanted or len(set(wanted)) != len(wanted) or set(wanted)-set(store.names):
            raise ValueError('unknown, empty or duplicate identities')
        for who in wanted:
            for lv in levels:
                if lv > store.names[who]['cap']:
                    continue
                region, share = store._region(who, lv)
                for env in ['standard'] + ([region] if share and region != 'standard' else []):
                    try:
                        data = store.observations(who, lv, env, rules='current')
                        check_coordinates(data, lv)
                        rows = list(delivery_rows(data))
                    except (LookupError, ValueError) as exc:
                        missing.append({'identity':who, 'level':lv, 'environment':env, 'reason':str(exc)})
                        continue
                    measured.add((who,lv,env))
                    for task, condition, value, source in rows:
                        screens.setdefault((lv,env,task,condition),Screen()).add(value,who,source,high_threshold)
        cases = [{'level':lv, 'tier':tier(lv), 'environment':env, 'task':task,
                  'label':store._label(task,tier(lv)), 'condition':condition, 'unit':'delivery_fraction', **s.result()}
                 for (lv,env,task,condition),s in sorted(screens.items())]
        inventory = [{**dict(r), 'review_status':'pending'} for r in store.meta.execute('SELECT * FROM proposition ORDER BY kind,tier,idx,branch')]
    manifest = Path(directory)/'function-manifest.json'
    if not manifest.is_file():
        manifest = Path(directory)/'release.json'
    return {'schema':2, 'source_directory':Path(directory).name,
            'source_manifest':manifest.name if manifest.is_file() else None,
            'source_manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.exists() else None,
            'edition':'current', 'levels':levels, 'requested_identities':wanted,
            'subject_level_environments':len(measured), 'high_threshold':high_threshold,
            'screening_complete':not missing, 'semantic_review_complete':False,
            'inventory_counts':dict(Counter(r['kind'] for r in inventory)),
            'inventory':inventory, 'cases':cases, 'missing':missing,
            'interpretation':'Means across reported observations are not pooled win rates or campaign frequencies. High values require explanation, not penalties. Unscored auxiliary arms and joint witnesses require separate review.'}


def write_matrix(report, target):
    """One row per task, tier, environment group and measurement unit.

    Extrema refer to means WITHIN one level, named environment and arm. No
    mixing panels, complementary arm denominators or campaign frequencies.
    """
    if not report['screening_complete'] or report['missing']:
        raise ValueError('incomplete observations cannot form the review matrix')
    groups = defaultdict(list)
    for row in report['cases']:
        task, condition = row['task'], row['condition']
        # Components, trigger rates and joint witnesses are not extra days.
        if task.startswith('day.') and not condition.endswith(';metric=success'):
            continue
        if task.startswith('field.'):
            arm = condition.split(';')[1]
        elif task.startswith('day.'):
            arm = condition.split(';')[0]
        else:
            arm = 'single'
        group = 'standard' if row['environment']=='standard' else 'setting'
        groups[group, row['tier'], task, arm, row['label']].append(row)
    def coordinate(r):
        return f"{r['level']}|{r['environment']}|{r['condition']}"
    def value(r):
        return r['mean_of_reported_observations']
    threshold = report['high_threshold']
    with Path(target).open('w', encoding='utf8', newline='') as stream:
        w = csv.writer(stream, lineterminator='\n')
        w.writerow(['environment_group','tier','task','arm','label','cells','observations','zero_cells',
                    'mean_threshold','high_mean_cells','cells_with_high_identity','lowest_mean','lowest_at',
                    'highest_mean','highest_at','high_example_at_peak'])
        for keys, rows in sorted(groups.items()):
            low, high = min(rows, key=value), max(rows, key=value)
            examples = high['high_examples']
            w.writerow([*keys, len(rows), sum(r['observations'] for r in rows),
                        sum(r['maximum']==0 for r in rows), threshold, sum(value(r)>=threshold for r in rows),
                        sum(r['high_observations']>0 for r in rows), value(low), coordinate(low),
                        value(high), coordinate(high), examples[0]['identity'] if examples else ''])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--levels',type=int,nargs='+');p.add_argument('--identities',nargs='+')
    p.add_argument('--high-threshold',type=float,default=.95)
    p.add_argument('--matrix',type=Path,help='optional compact table for human review, with all actual tiers and arms kept separate')
    a=p.parse_args();result=audit(a.directory,levels=a.levels,identities=a.identities,high_threshold=a.high_threshold)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:result[k] for k in ('subject_level_environments','screening_complete','semantic_review_complete','inventory_counts')},ensure_ascii=False))
    if result['missing']:
        raise SystemExit(1)
    if a.matrix:
        if a.matrix.resolve()==a.output.resolve():
            raise ValueError('keep the original observations')
        a.matrix.parent.mkdir(parents=True,exist_ok=True)
        write_matrix(result, a.matrix)


if __name__=='__main__':
    main()
