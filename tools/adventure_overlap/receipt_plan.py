"""Online experiments on discardable results. No access to future execution order."""

import heapq
import sys
from collections import Counter, OrderedDict
from dataclasses import dataclass

METHODS = ("none", "lru", "gdsf", "demand", "net")


@dataclass(frozen=True, slots=True)
class Price:
    size: int
    compressed: int
    expanded: int
    verify: int
    # Index/update charge from prior measurements, not this request's outcome.
    upkeep: int = 0

    @property
    def retrieve(self):
        return min(self.compressed, self.expanded or self.compressed)


def charge(name, length):
    # Allow for token, digest, value, ranked entry and bounded heap slack.
    # The immutable source ledger and demand graph are required without a cache too.
    return sys.getsizeof(name) + sys.getsizeof(b"") + length + 1024


class Plan:
    """Single owner. One group shares one physical read among all its consumers.

    A token includes scope, revision, member and receipt. Identity is checked at
    the read boundary even on hits. Never enqueue an uncommitted/unique value.
    """

    def __init__(self, kind, limit):
        if kind not in METHODS or type(limit) is not int or limit < 0:
            raise ValueError("cache policy")
        self.kind = kind
        self.limit = 0 if kind == "none" else limit
        self.live = OrderedDict()
        self.pending = {}
        self.refs = Counter()
        self.counts = Counter()
        self.age = self.clock = self.used = self.peak = 0
        self.heap = []
        self.current = {}
        self.closed = set()

    def announce(self, group, token):
        if group in self.pending or token in self.closed:
            raise ValueError("duplicate consumer or retired version")
        self.pending[group] = token
        self.refs[token] += 1
        self._update(token)

    def cancel(self, group):
        token = self.pending.pop(group)
        self.refs[token] -= 1
        self._update(token)

    def invalidate(self, token):
        if self.refs[token]:
            raise ValueError("resolve outstanding consumers before invalidation")
        self._drop(token)
        self.closed.add(token)
        self.counts.pop(token, None)
        self.refs.pop(token, None)

    def _drop(self, token):
        self.current.pop(token, None)
        if token in self.live:
            self.used -= self.live.pop(token)[1].size
        self._bound()

    def _bound(self):
        if len(self.heap) > 2 * len(self.current) + 4:
            self.heap = list(self.current.values())
            heapq.heapify(self.heap)

    def _update(self, token):
        if self.kind in ("none", "lru") or token not in self.live:
            return
        price = self.live[token][1]
        remaining = self.refs[token]
        if self.kind == "gdsf":
            score = (
                self.age
                + self.counts[token] * (price.retrieve + price.verify) / price.size
            )
        elif not remaining:
            # This experiment declares the entire current batch. Unknown
            # future waves supply no guaranteed reuse.
            self._drop(token)
            return
        elif self.kind == "demand":
            score = remaining * (price.retrieve + price.verify) / price.size
        else:
            # Verify on every hit. An extant decoded copy is a real option.
            score = (remaining * price.retrieve - price.upkeep) / price.size
            if score <= 0:
                self._drop(token)
                return
        self.clock += 1
        entry = (score, self.clock, token)
        self.current[token] = entry
        heapq.heappush(self.heap, entry)
        self._bound()

    def take(self, group):
        token = self.pending.pop(group)
        self.refs[token] -= 1
        self.counts[token] += 1
        row = self.live.get(token)
        return token, None if row is None else row[0]

    def settle(self, token, verified, price):
        if token in self.closed or price.size <= 0 or verified is None:
            raise ValueError("bad admission")
        if price.size > self.limit:
            return
        if token in self.live:
            self.live.move_to_end(token)
            self._update(token)
            return
        # This value is still owned by the executing request until the
        # pressure decision is complete. Never report it as a resident hit.
        self.live[token] = (verified, price)
        self.used += price.size
        self._update(token)
        while self.used > self.limit:
            if self.kind == "lru":
                victim = next(iter(self.live))
            else:
                while True:
                    entry = heapq.heappop(self.heap)
                    score, _, victim = entry
                    if self.current.get(victim) == entry:
                        break
                if self.kind == "gdsf":
                    self.age = score
            self._drop(victim)
        self.peak = max(self.peak, self.used)
