"""Two ready lanes. Use service times observed in the same resource configuration."""

from collections import deque
from threading import Lock
from math import isfinite


class Queue:
    # A visit always owns one entire request group. Jobs within it retain
    # their salts, preparation and output slots. No partial state migrates.
    def __init__(self, tasks, policy, cost):
        if not tasks or policy not in (
            "cpu",
            "gpu",
            "half",
            "pull",
            "predict",
            "specialize",
        ):
            raise ValueError("bad queue")
        self.policy = policy
        self.cost = {d: dict(v) for d, v in cost.items()}
        self.types = tuple(dict.fromkeys(tasks))
        if policy in ("predict", "specialize"):
            for d in ("cpu", "gpu"):
                for k in self.types:
                    n = cost.get(d, {}).get(k)
                    if not n or not isfinite(n) or n < 0:
                        raise ValueError("missing joint measurement")
        self.wait = {k: deque() for k in self.types}
        self.fifo = deque()
        self.owner = {"cpu": deque(), "gpu": deque()}
        for i, q in enumerate(tasks):
            if policy in ("cpu", "gpu"):
                self.owner[policy].append(i)
            elif policy == "half":
                self.owner[("cpu", "gpu")[i % 2]].append(i)
            elif policy == "specialize":
                winner = min(("cpu", "gpu"), key=lambda d: self.cost[d][q])
                self.owner[winner].append(i)
            elif policy == "pull":
                self.fifo.append(i)
            else:
                self.wait[q].append(i)
        self.preview = {"cpu": 0, "gpu": 0}
        self.lock = Lock()
        self.retired = set()

    def issue(self, lane, now, done=None):
        other = "cpu" if lane == "gpu" else "gpu"
        with self.lock:
            if self.policy == "pull":
                return self.fifo.popleft() if self.fifo else None
            if self.policy != "predict":
                return self.owner[lane].popleft() if self.owner[lane] else None
            if done:
                kind, elapsed = done
                prior = self.cost[lane][kind]
                # Bound sensitivity to a single delayed callback.
                self.cost[lane][kind] = 0.8 * prior + 0.2 * min(
                    2 * prior, max(0.5 * prior, elapsed)
                )
            self.preview[lane] = now
            choices = [k for k, q in self.wait.items() if q]
            if not choices:
                return None
            mine = self.cost[lane]
            other_cost = self.cost[other]
            task = min(choices, key=lambda k: mine[k] / other_cost[k])
            with_me = now + mine[task]
            without = max(now, self.preview[other]) + sum(
                len(self.wait[k]) * other_cost[k] for k in choices
            )
            # Prefer an idle lane to handing it a chunk that would extend
            # the critical path even if the other lane handled everything.
            if with_me > without and other not in self.retired:
                self.retired.add(lane)
                return None
            self.preview[lane] = with_me
            return self.wait[task].popleft()
