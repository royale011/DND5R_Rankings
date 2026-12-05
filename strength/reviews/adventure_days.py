"""Publish whole-day seat margins from the signed stage vectors, without replaying an encounter."""
from collections import defaultdict
from functools import cache
from html import escape
import json
import math
import os
from pathlib import Path
from urllib.parse import quote

from ..contracts import ENVIRONMENTS, LEVELS, TEAMS
from ..report import ENV_LABELS, table
from ..storage import ROOT


START = '<!-- adventure_days:start -->'
END = '<!-- adventure_days:end -->'
TITLE = '### 五个冒险日的表现'
CARD_FILE = ROOT/'docs/work-notes/tier-adventure-days/cards.json'
CARD_GUIDE = CARD_FILE.with_suffix('.md')
ROUTE_LABELS = {'related': '关联书目', 'Fighter2_turret': '战士 2 级变体'}
EK, BERSERKER = 'Fighter/Eldritch Knight/XPHB', 'Barbarian/Path of the Berserker/XPHB'
# Two recurring reader comparisons. Otherwise prefer the matched public chassis.
COMPARATORS = {EK: BERSERKER, BERSERKER: EK, 'Rogue': 'Paladin', 'Paladin': 'Rogue'}


@cache
def cards_by_tier():
    by = defaultdict(list)
    for c in json.loads(CARD_FILE.read_bytes())['cards']:
        by[c['tier']].append(c)
    if set(by) != {1, 2, 3, 4} or any([c['id'] for c in by[t]] != list('ABCDE') for t in by):
        raise ValueError('Expected five identified adventure days at every published tier')
    return {t: tuple(items) for t, items in by.items()}


def signed_pp(v):
    if not math.isfinite(v):
        raise ValueError('Unmeasured adventure-day margin')
    if abs(v) < 1e-10:
        return '0.00'  # exact zero or floating-point cancellation
    if float(f'{v:.2f}') != 0:
        return f'{v:+.2f}'
    if float(f'{v:.4f}') != 0:
        return f'{v:+.4f}'
    return '(0, 0.00005)' if v > 0 else '(-0.00005, 0)'


def half(pair):
    return math.fsum(pair) / 2


class DayTables:
    def __init__(self, bank, results, rules, labels):
        self.bank, self.results, self.rules = bank, results, rules
        self.cards = cards_by_tier()
        self.coordinates, self.cache, self.permissions = {}, {}, {}
        self.shelves = defaultdict(list)
        for subj in bank.subjects.values():
            if subj.shelf != 'same':
                self.shelves[subj.identity_key].append(subj)
        for lid, layout in bank.layouts.items():
            terms = [(k, i, weight) for i, (k, group, weight) in enumerate(layout) if group == 'days']
            if len(terms) != 5 or any(not k.startswith('day.') for k, _, _ in terms):
                raise ValueError(('Missing signed day coordinates', lid))
            terms.sort(key=lambda item: int(item[0][4:]))
            nums = tuple(int(key[4:]) for key, _, _ in terms)
            t = nums[0] // 5 + 1
            if nums != tuple(range(5*(t-1), 5*t)) or t not in self.cards:
                raise ValueError(('Wrong day order or tier', lid, nums))
            for card, (key, _, _) in zip(self.cards[t], terms, strict=True):
                if card['name'] != labels.get(key):
                    raise ValueError(('Day card differs from the measured task', key, card['name'], labels.get(key)))
            self.coordinates[lid] = t, terms

    @property
    def witnesses(self):
        from ..independent import votes_by_stage
        if not hasattr(self,"_witnesses"):self._witnesses=votes_by_stage(self.bank)
        return self._witnesses

    def readings(self, result, endpoint):
        sid, t, env = result.subject.id, result.tier, endpoint.environment
        key = sid, t, env
        if key in self.cache:
            return self.cache[key]
        lo, hi = LEVELS[t-1]
        if result.levels != min(hi, result.subject.level_limit)-lo+1 or result.levels <= 0:
            raise ValueError(('Wrong published level coverage', result.subject.key, t, result.levels))
        seats, weighted = [], []
        for j in range(len(TEAMS)):
            vectors = self.bank.tier_vectors.get((sid, t, ENVIRONMENTS.index(env), j))
            if not vectors:
                raise ValueError(('No measured team for the published day', key, j))
            pieces = [[] for _ in range(5)]
            for lid, vec in vectors:
                measured_tier, coords = self.coordinates[lid]
                if measured_tier != t:
                    raise ValueError(('Wrong day layout', key, lid))
                for di, (_, slot, weight) in enumerate(coords):
                    # Each layout already contains its sum divided by ALL covered levels.
                    # It is valid for levels in the same tier to use different layouts.
                    pieces[di].append(vec[slot])
                    weighted.append(vec[slot]*weight/2)
            seats.append(tuple(map(math.fsum, pieces)))
        if not math.isclose(math.fsum(weighted), endpoint.contributions['days'], abs_tol=1e-9, rel_tol=0):
            raise ValueError(('Five days do not reconcile with the published contribution', key))
        pairs = tuple(zip(*seats, strict=True))
        self.cache[key] = pairs
        return pairs

    def _books(self, subject):
        """Class features are not the same as permission to take options from another book."""
        k = subject.key
        if k not in self.permissions:
            books = self.rules.shelf(subject.identity_key, 1, subject.shelf)
            self.permissions[k] = frozenset(
                (r['source'], 'open' if r['permission'] in ('full', 'official_pool') else r['permission'])
                for r in books if r['category'] != 'model')
        return self.permissions[k]

    def _peer(self, subject, parent):
        if subject.kind == 'build':
            return None
        peer = self.bank.by_key.get(COMPARATORS.get(subject.key)) or parent
        if peer and self._books(subject) == self._books(peer):
            return peer
        return None

    def render(self, stages, parent, path):
        from .day_choice import choice_note

        subject = stages[0].subject
        modes = {r.primary.environment for r in stages}
        if len(modes) != 1:
            raise ValueError(('Day environment changed inside the selected career', subject.key))
        env = modes.pop()
        guide = quote(os.path.relpath(CARD_GUIDE, (ROOT/Path(path)).parent).replace('\\', '/'), safe='/-._')
        intro = (f'主评采用{ENV_LABELS[env]}环境。下表是完整队伍换下普通替补后多完成的目标分，单位为百分点。'
                 '同阶内已测等级等权，混合队与固定诗人队各占一半。表中未乘冒险日权重。'
                 f'[题卡和部分成功条件]({guide})')
        result, alternatives = [START, TITLE, intro], []
        peer = self._peer(subject, parent)
        for r in stages:
            t = r.tier
            cards = self.cards[t]
            pairs = self.readings(r, r.primary)
            other = self.readings(r, r.alternate)
            compare = any(signed_pp(half(a)) != signed_pp(half(b)) for a, b in zip(pairs, other, strict=True))
            alternatives.append(compare)
            extra = []
            if compare:
                extra.append((ENV_LABELS[r.alternate.environment]+'环境平均', other))
            for route in sorted(self.shelves[subject.identity_key], key=lambda s: s.shelf):
                rr = self.results.get((route.key, t))
                if rr is None:
                    continue
                if rr.levels != r.levels:
                    raise ValueError(('Route needs its own covered level range', route.key, t))
                extra.append((f'{ROUTE_LABELS[route.shelf]}平均（{ENV_LABELS[rr.primary.environment]}）',
                              self.readings(rr, rr.primary)))
            comparison, name = None, None
            # A setting-weighted career can mix different local tasks for different characters.
            # Only use a cross-character comparison when both rows really refer to the standard tasks.
            if env == 'standard' and peer is not None and (pr := self.results.get((peer.key, t))) and pr.levels == r.levels:
                pe = pr.primary if pr.primary.environment == env else pr.alternate
                comparison = self.readings(pr, pe)
                name = peer.zh + ('本职' if peer is parent else '')
            reason = choice_note(cards, pairs, setting=(env == 'setting'), alternative=other if compare else None,
                                 peer=comparison, peer_name=name, peer_is_base=(peer is not None and peer is parent))
            lo = LEVELS[t-1][0]; hi = lo+r.levels-1
            levels = str(lo) if lo == hi else f'{lo}–{hi}'
            header = ('标准题卡', '混合队', '固定诗人队', '两队平均', *(k for k, _ in extra))
            rows = [(f"{t}{c['id']}　{c['name']}", signed_pp(p[0]), signed_pp(p[1]), signed_pp(half(p)),
                     *(signed_pp(half(data[i])) for _, data in extra))
                    for i, (c, p) in enumerate(zip(cards, pairs, strict=True))]
            result.append('\n'.join(['<details>', f'<summary>T{t}（{levels} 级）｜{escape(reason)}</summary>',
                                     '', *table(header, rows), '', '</details>']))
        if env == 'setting' or any(alternatives):
            result[2] += ' 首列题名指标准题。设定加权的读数还包含同一位置的当地任务，不能单独解读为所列章节的成绩。'
        result.append(END)
        return '\n\n'.join(result)
