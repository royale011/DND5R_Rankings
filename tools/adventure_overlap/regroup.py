"""Change physical batch sizes only. Preserve payload bytes and runnable identity."""

from collections import defaultdict
from dataclasses import replace
import json
from itertools import batched
from strength.adventure.validation import encode


def commands(work, width, reverse=False):
    # Only ordered arrays of mutually independent requests from a sealed
    # script. Equal file paths by themselves do not establish equivalence.
    if not work or type(width) is not int or width < 1:
        raise ValueError("invalid batch")
    pools = defaultdict(list)
    for job in work:
        group = json.loads(job.argv[-1])
        if (
            not isinstance(group, list)
            or not group
            or encode(group).decode() != job.argv[-1]
        ):
            raise ValueError("noncanonical input")
        key = encode([job.argv[:-1], job.env, str(job.cwd), job.timeout])
        pools[key].extend((job, x) for x in group)
    count = 0
    dest = []
    for items in pools.values():
        stream = items[::-1] if reverse else items
        for block in batched(stream, width):
            j = block[0][0]
            argv = encode([x for _, x in block])
            if len(argv) > 112000:
                raise ValueError("split the batch")
            dest.append(
                replace(j, key=str(len(dest)), argv=[*j.argv[:-1], argv.decode()])
            )
            count += len(block)
    if count != sum(map(len, pools.values())):
        raise ValueError("lost requests")
    return dest


from strength.adventure.chain_catalog import require

LATE = {"bed", "aid", "searchAfter"}


def groups(jobs, cap):
    require(jobs and type(cap) is int and cap > 0, "invalid split")
    out = defaultdict(list)
    for j in jobs:
        [t] = json.loads(j.argv[-1])
        q = t["q"]
        require(
            t["resume"] is True
            and len(t["modes"]) == 2
            and set(t["modes"]) == {"parent", "team"}
            and LATE <= q.keys(),
            "not a paired run",
        )
        for mode in t["modes"]:
            key = encode(
                [
                    j.argv[:-1],
                    j.env,
                    str(j.cwd),
                    j.timeout,
                    mode,
                    {k: v for k, v in q.items() if k not in LATE},
                ]
            )
            out[key].append((j, dict(t, modes=[mode])))
    tasks = []
    for values in out.values():
        for first in range(0, len(values), cap):
            sub = values[first : first + cap]
            a = sub[0][0]
            tasks.append(
                (
                    len(sub),
                    replace(
                        a,
                        key=str(len(tasks)),
                        argv=[*a.argv[:-1], encode([v for j, v in sub]).decode()],
                    ),
                )
            )
    return [j for _, j in sorted(tasks, key=lambda z: -z[0])]
