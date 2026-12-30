"""Bounded CPU admission. A low-memory fallback runs the same signed jobs in order."""

from __future__ import annotations
from strength.physical_workers import physical_cpus, run_jobs
from strength.node_memory import Budget, load, MiB


class NoCapacity(RuntimeError):
    pass


def execute(
    jobs, upper, *, unit, minimum, account=None, runner=run_jobs, release_cache=None
):
    """A unit is a complete, otherwise isolated process, not one attempt.
    Callers must provide a measured conservative standalone envelope and a
    no-larger minimum. Never change the number of attempts or the job graph.
    """
    if not 0 < minimum <= unit or not 0 < upper <= len(physical_cpus()):
        raise ValueError("lane scope")
    account = account if account is not None else Budget(load(), recover=128 * MiB)
    results = []
    work = list(jobs)
    while len(results) < len(work):
        begin = len(results)
        tickets = []
        try:
            for i in range(begin, min(len(work), begin + upper)):
                if not account.claim(("task", i), unit, upper):
                    break
                tickets.append(("task", i))
            if not tickets:
                key = ("minimal", begin)
                if not account.claim_minimum(key, minimum, release_cache=release_cache):
                    raise NoCapacity("no complete CPU unit fits safely")
                tickets.append(key)
            payload = work[begin : begin + len(tickets)]
            returned = runner(payload, len(tickets))
            if len(returned) != len(payload):
                raise ValueError("lost work")
            results.extend(returned)
        finally:
            for key in tickets:
                account.release(key)
    return results
