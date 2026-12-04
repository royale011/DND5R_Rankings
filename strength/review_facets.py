"""Compose descriptive stage-level success rates and optional display grades without weighting a grade."""
from __future__ import annotations

from collections import defaultdict
from functools import cache
from statistics import fmean
import math
import runpy

from .contracts import LEVELS
from .function.core import AXES
from .storage import NOTES


@cache
def function_bands():
    # The provisional functional thresholds and their legacy report use the same presentation rule.
    return runpy.run_path(str(NOTES.parent / 'functional-pilot/measure.py'))['band']


def gap(value, baseline):
    if not 0 <= value <= 1 or not 0 <= baseline <= 1:
        raise ValueError(('Expected measured completion probabilities', value, baseline))
    if 1 - baseline < 1e-12:
        return None
    return 0. if math.isclose(value, baseline, rel_tol=0, abs_tol=1e-12) else 100 * (value - baseline) / (1 - baseline)


def controlled_stages(functions, identity, max_level, *, shelf='same', variant=None):
    collected = {}
    for stage, (lo, hi) in enumerate(LEVELS, 1):
        if lo > max_level:
            continue
        levels = defaultdict(list)
        for lv in range(lo, min(hi, max_level) + 1):
            if variant is None:
                source = functions.controlled_rates(identity, lv, edition='current', shelf=shelf)
            else:
                source = functions.build_controlled_rates(identity, variant, lv)
            rows = source['rows'] if isinstance(source, dict) else source
            if not isinstance(rows, list) or len(rows) != len(AXES):
                raise ValueError(('Missing controlled axes', identity, lv))
            axes = {r['axis']: r for r in rows}
            if set(axes) != set(AXES):
                raise ValueError(('Controlled axis names do not match the task bank', identity, lv))
            for axis, row in axes.items():
                levels[axis].append(tuple(row[k] for k in ('subject','ordinary','fixed_bard')))
        for axis in AXES:
            actual, ordinary, bard = map(fmean, zip(*levels[axis], strict=True))
            collected[stage,axis] = (actual, ordinary, bard, gap(actual, ordinary))
    return collected


def controlled_text(values, stage, axis, bands):
    if (stage, axis) not in values:
        return '—'
    value, baseline, _, filled = values[stage, axis]
    if filled is None:
        return f'替补已满 / {value:.1%}'
    label = (controlled_label(value,filled) + ' ') if bands is not None else ''
    return f'{label}{filled:.2f} / {value:.1%}'


def controlled_label(value,filled):
    if filled is None:return '对照已满'
    if filled==0 and value>0:return '本组零增量'
    return function_bands()(filled)
