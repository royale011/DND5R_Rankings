"""Audit published adventure-day tables independently against signed per-level observations."""
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from itertools import groupby
import json
import math
import re
import struct

from ..contracts import ENVIRONMENTS, LEVELS, tier
from ..storage import ROOT, read_only


@dataclass(frozen=True)
class Observations:
    levels: tuple[int, ...]
    mixed: tuple[float, ...]
    bard: tuple[float, ...]

    @property
    def average(self):
        return tuple(math.fsum(pair) / 2 for pair in zip(self.mixed, self.bard, strict=True))


def card_names():
    path = ROOT / 'docs/work-notes/tier-adventure-days/cards.json'
    cards = json.loads(path.read_bytes())['cards']
    names = {(c['tier'], c['id']): c['name'] for c in cards}
    expected = {(t, tag) for t in range(1, 5) for tag in 'ABCDE'}
    if len(cards) != len(names) or names.keys() != expected:
        raise ValueError('incomplete or repeated published adventure-day cards')
    return names


def _day_layouts(db):
    slots = defaultdict(dict)
    for row in db.execute("SELECT layout, term_id, slot, default_weight FROM coordinate WHERE group_id='days'"):
        layout, term, slot, weight = row
        if not re.fullmatch(r'day\.(0|[1-9]\d*)', term) or slot < 0 or not math.isfinite(weight) or weight < 0:
            raise ValueError(('invalid adventure-day coordinate', tuple(row)))
        slots[layout][int(term[4:])] = slot, weight
    return slots


def read_levels(bank, scores, identities):
    """Read each bank once; the writer uses tier aggregates, so we start one layer lower."""
    required = {s.id: s for s in bank.subjects.values() if s.identity_key in identities}
    result = {}
    found = set()
    with closing(read_only(bank.path)) as db:
        layouts = _day_layouts(db)
        rows = db.execute('SELECT subject, level, environment, team, layout, values_f64le '
                          'FROM level_basis ORDER BY subject, level, environment, team')
        for sid, entries in groupby(rows, lambda r: r[0]):
            if sid not in required:
                continue
            subject = required[sid]
            found.add(sid)
            grouped = defaultdict(dict)
            for _, lv, env, team, layout, payload in entries:
                if not (1 <= lv <= subject.level_limit and env in (0, 1) and team in (0, 1)):
                    raise ValueError(('day outside measured scope', subject.key, lv, env, team))
                t = tier(lv)
                coords = layouts[layout]
                ids = range(5 * (t - 1), 5 * t)
                if coords.keys() != set(ids):
                    raise ValueError(('missing or misassigned day', subject.key, lv, sorted(coords)))
                if len(payload) % 8 or any(8 * (coords[i][0] + 1) > len(payload) for i in ids):
                    raise ValueError(('truncated daily observations', subject.key, lv))
                values = tuple(struct.unpack_from('<d', payload, 8 * coords[i][0])[0] for i in ids)
                if not all(map(math.isfinite, values)):
                    raise ValueError(('nonfinite daily observations', subject.key, lv))
                wtotal = math.fsum(v * coords[i][1] for i, v in zip(ids, values, strict=True))
                by_level = grouped[t, env, team]
                if lv in by_level:
                    raise ValueError(('duplicate daily observations', subject.key, lv, env, team))
                by_level[lv] = values, wtotal
            for t, (low, high) in enumerate(LEVELS, 1):
                levels = tuple(range(low, min(high, subject.level_limit) + 1))
                if not levels:
                    if (subject.key, t) in scores:
                        raise ValueError(('score beyond the published progression', subject.key, t))
                    continue
                row = scores[subject.key, t]
                if row.levels != len(levels):
                    raise ValueError(('day coverage differs from tier coverage', subject.key, t))
                ends = {end.environment: end for end in (row.primary, row.alternate)}
                for e, environment in enumerate(ENVIRONMENTS):
                    values, funds = [], []
                    for j in (0, 1):
                        source = grouped[t, e, j]
                        if set(source) != set(levels):
                            raise ValueError(('unmeasured levels in a day table', subject.key, t,
                                              environment, j, sorted(source), levels))
                        values.append(tuple(math.fsum(v) / len(levels) for v in
                                            zip(*(source[lv][0] for lv in levels), strict=True)))
                        funds.append(math.fsum(source[lv][1] for lv in levels) / len(levels))
                    weighted = math.fsum(funds) / 2
                    expected = ends[environment].contributions['days']
                    if not math.isclose(weighted, expected, abs_tol=1e-8, rel_tol=0):
                        raise ValueError(('daily margins do not reconcile with the score', subject.key,
                                          t, environment, weighted, expected))
                    result[subject.key, t, environment] = Observations(levels, *values)
    if found != required.keys():
        raise ValueError(('missing careers in the adventure-day bank', sorted(required.keys() - found)))
    return result


def _pp(value):
    if abs(value) < 1e-10:
        return '0.00'
    for digits in (2, 4):
        rounded = f'{value:+.{digits}f}'
        if float(rounded):
            return rounded
    return '(0, 0.00005)' if value > 0 else '(-0.00005, 0)'


_ENV = {'standard': '标准', 'setting': '设定加权'}
_SHELF = {'related': '关联书目', 'Fighter2_turret': '战士 2 级变体'}
_BEGIN, _END = '<!-- adventure_days:start -->', '<!-- adventure_days:end -->'
_FOLD = re.compile(r'^<details>\n(.*?)^</details>[ \t]*$', re.M | re.S)


def check_tables(body, stages, alternatives, observations, names):
    """Check the actual rich-Markdown cells and stage boundaries in one manuscript."""
    if body.count(_BEGIN) != 1 or body.count(_END) != 1:
        raise ValueError('missing or duplicate adventure-day section')
    before, _, rest = body.partition(_BEGIN)
    block, sep, after = rest.partition(_END)
    heading = '### 五个冒险日的表现'
    if not sep or (heading in before.splitlines() or heading in after.splitlines() or
                   block.splitlines().count(heading) != 1):
        raise ValueError('misplaced adventure-day section')
    intros, _, _ = block.partition('<details>')
    environments = {r.primary.environment for r in stages}
    if len(environments) != 1:
        raise ValueError('a subject cannot switch primary environment by tier')
    if '主评采用' + _ENV[environments.pop()] + '环境' not in intros:
        raise ValueError('daily observations use the wrong primary environment')
    folds = _FOLD.findall(block)
    if (len(folds) != len(stages) or block.count('<details>') != len(folds) or
            block.count('</details>') != len(folds) or '```' in block):
        raise ValueError('missing, extra or non-rendering adventure-day folds')
    outside = _FOLD.sub('', block)
    if re.search(r'(?m)^\s*\||</?summary>', outside):
        raise ValueError('unexpected adventure-day cells outside a tier fold')
    stats = Counter()
    for r, fold in zip(stages, folds, strict=True):
        t, key, env = r.tier, r.subject.key, r.primary.environment
        main = observations[key, t, env]
        lo, hi = main.levels[0], main.levels[-1]
        covered = str(lo) if lo == hi else f'{lo}–{hi}'
        title = rf'<summary>T{t}（{covered} 级）｜([^<>\n]+)</summary>'
        summaries = [line for line in fold.splitlines() if '<summary>' in line or '</summary>' in line]
        match = re.fullmatch(title, summaries[0]) if len(summaries) == 1 else None
        if not match or not match[1].strip():
            raise ValueError(('day fold has an incorrect level range or lacks a selection reason', key, t))
        if re.search(r'[+−-]\d+\.\d+|\d+\.\d+\s*(?:pp|个百分点|%)', match[1], re.I):
            raise ValueError(('day selection reason repeats numerical measurements', key, t))
        heads = ['标准题卡', '混合队', '固定诗人队', '两队平均']
        cols = [main.mixed, main.bard, main.average]
        alt = observations[key, t, r.alternate.environment]
        if any(_pp(a) != _pp(b) for a, b in zip(alt.average, main.average, strict=True)):
            heads.append(_ENV[r.alternate.environment] + '环境平均')
            cols.append(alt.average)
            stats['alternate_environment_stages'] += 1
        for peer, peer_scores in sorted(alternatives, key=lambda item: item[0].shelf):
            alt_route = peer_scores.get((peer.key, t))
            if alt_route is None:
                continue
            peer_env = alt_route.primary.environment
            heads.append(_SHELF[peer.shelf] + '平均（' + _ENV[peer_env] + '）')
            other = observations[peer.key, t, peer_env]
            if other.levels != main.levels:
                raise ValueError(('alternative day column covers other levels', peer.key, t))
            cols.append(other.average)
            stats['alternate_route_stages'] += 1
        lines = [[v.strip() for v in line.strip()[1:-1].split('|')]
                 for line in fold.splitlines() if line.strip().startswith('|') and line.strip().endswith('|')]
        if len(lines) != 7 or lines[0] != heads or len(lines[1]) != len(heads) or not all(
                re.fullmatch(r':?-{3,}:?', sep) for sep in lines[1]):
            raise ValueError(('adventure-day column scope or row count', key, t, heads, lines[:1]))
        for i, tag in enumerate('ABCDE'):
            expected = [f'{t}{tag}　{names[t, tag]}', *(_pp(c[i]) for c in cols)]
            if lines[i + 2] != expected:
                raise ValueError(('adventure-day table differs from level observations', key, t,
                                  tag, lines[i + 2], expected))
        stats.update(stages=1, day_rows=5, displayed_margins=5 * len(cols))
    return stats
