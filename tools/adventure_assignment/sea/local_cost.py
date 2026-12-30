"""Time only the shared discovery and transaction over the incumbent cache misses."""

import resource
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns as clock

from court import attempt, budget, panel, speaker

from strength.adventure import nightsea_terms as sea
from strength.adventure.chain_catalog import require
from strength.adventure.field_challenges import probability
from strength.adventure.validation import encode
from tools.adventure_assignment.flash import options, pay


def run(data, out):
    rows = panel(data)
    teams = dict.fromkeys(crew for _, _, row in rows for crew, w in row)
    jobs = []
    for party in teams:
        stats = tuple(q for q, n, mod in party)
        check, wind = sea.lead(stats, (0,), "mean")
        if probability(check, 14) == 1:
            continue
        subject = speaker(check, wind, stats)
        jobs.append(
            (
                subject,
                tuple(budget(party, subject, "flash")),
                attempt(party, "flash")[2],
            )
        )
    timings = []
    for _ in range(12):
        start = clock()
        settled = [pay(i, options(i, items, failed=True)) for i, items, _ in jobs]
        timings.append(clock() - start)
        require(
            all(
                (None if x is None else x[2:4]) == receipt
                for (_, _, x), receipt in zip(jobs, settled, strict=True)
            ),
            "allocation mismatch",
        )
    result = dict(
        eligible=False,
        distinct=len(teams),
        attempts=len(jobs),
        transactions=sum(q is not None for q in settled),
        wallNS=timings,
        medianNS=median(timings),
        processPeakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    with out.open("xb") as f:
        f.write(encode(result))
    print(result["attempts"], result["transactions"], result["medianNS"])


if __name__ == "__main__":
    run(*(Path(k) for k in sys.argv[1:]))
