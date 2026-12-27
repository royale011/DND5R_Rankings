"""Census of public editions and pre-encounter options. Count full families once."""

import json
import sys
from collections import defaultdict
from itertools import product
from math import prod
from pathlib import Path

from strength import range_check
from strength.adventure import current_openings as cards
from strength.adventure import inputs, local_mix, watch_teams
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.resources.cold_cards import options

CONDITIONS = tuple(product(range(4), repeat=2))


def roster():
    editions = {
        row["身份"] for row in data(range_check.BASELINE) if row["书目"] == "related"
    }
    primary = [
        (row["identity"], int(row["level"]), row["digest"])
        for row in data(cards.FAMILIES)
        if row["role"] != "build"
    ]
    require(
        len(primary) == 10940
        and len(editions) == 29
        and editions <= {k for k, l, h in primary},
        "scope changed",
    )
    return [
        (key, l, s, h)
        for key, l, h in primary
        for s in (("same", "related") if key in editions else ("same",))
    ]


def families(bundles):
    # Multiple prepared bodies of a single paid choice are a single family.
    # Preserve order as well as the mass. Bind singleton keys exactly as in
    # the existing 0/0 roster. No individual body is an extra lottery ticket.
    require(bundles and all(bodies for _, bodies in bundles), "empty selection")
    declared = local_mix.shares(
        (digest(bodies[0]) if len(bodies) == 1 else digest(["forms", bodies]), weight)
        for weight, bodies in bundles
    )
    return [
        len(declared),
        digest([[k, str(m)] for k, m in declared]),
        sum(1 for _, bodies in bundles if len(bodies) > 1),
        sum(len(bodies) - 1 for _, bodies in bundles),
    ]


def scan(item):
    key, level, variant, known = item
    series = []
    for w, s in CONDITIONS:
        bundles = options(key, level, w, s, variant=variant)
        entry = families(bundles)
        stamp = entry[1]
        if variant == "same" and (w, s) == (0, 0):
            require(known == stamp, "unmatched baseline " + str((key, level)))
        series.append(entry)
    return [key, level, variant, series]


def part(folder, i, n):
    target = folder / f"{i}.jsonl"
    with inputs.full_vocabulary(), target.open("xb") as stream:
        for row in roster()[i::n]:
            stream.write(encode(scan(row)) + b"\n")


def summarize(records):
    by = defaultdict(dict)
    for key, l, s, series in records:
        require(
            (key, s) not in by[l] and len(series) == 16,
            "duplicate or incomplete series",
        )
        by[l][key, s] = series
    expected = roster()
    require(
        sum(map(len, by.values())) == len(expected)
        and all((k, s) in by[l] for k, l, s, h in expected),
        "missing public version",
    )
    fixed = defaultdict(dict)
    for r in data(cards.FAMILIES):
        if r["role"] == "build":
            require(int(r["families"]) == 1, "new build split")
            fixed[int(r["level"])][r["identity"], r["variant"]] = r["digest"]
    output = []
    for l in range(1, 21):
        table = by[l]
        require(len(fixed[l]) == 10, "changed named roster")
        for i, (w, s) in enumerate(CONDITIONS):
            parties = {k: table[k, "same"][i][0] for k in watch_teams.CLASSES}
            extra = {k: v[i] for (k, b), v in table.items() if b == "related"}
            same = sum(v[i][0] for (k, b), v in table.items() if b == "same") + len(
                fixed[l]
            )
            copies = sum(v[0] for k, v in extra.items() if table[k, "same"][i] == v)
            output.append(
                {
                    "level": l,
                    "window": w,
                    "stock": s,
                    "routes": len(table) + len(fixed[l]),
                    "related": len(extra),
                    "same": same,
                    "profiles": same + sum(t[0] for t in extra.values()),
                    "multiFamily": sum(t[i][2] for t in table.values()),
                    "extraForms": sum(t[i][3] for t in table.values()),
                    "identicalMenus": copies,
                    "companionProfiles": sum(
                        prod(parties[k] for k in t) for t in watch_teams.TRIOS
                    ),
                    "menu": digest(
                        [
                            [[k, b, *table[k, b][i]] for k, b in sorted(table)],
                            sorted(fixed[l].items()),
                        ]
                    ),
                    "rankEligible": False,
                }
            )
    return output


def build(folder, n):
    require(
        1 <= n <= 16
        and not folder.exists()
        and not folder.resolve().is_relative_to(ROOT.resolve()),
        "fresh external output",
    )
    folder.mkdir(parents=True)
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(folder), str(n), str(i)],
            timeout=1800,
        )
        for i in range(n)
    ]
    for response in run_jobs(jobs, n):
        require(
            response.exitcode == 0 and not response.timed_out and not response.error,
            response.stderr.decode(errors="replace")[-700:],
        )
    records = [
        json.loads(s)
        for i in range(n)
        for s in (folder / f"{i}.jsonl").read_bytes().splitlines()
    ]
    print(save(folder, "shelves", summarize(records)))


if __name__ == "__main__":
    work = Path(sys.argv[1]).resolve()
    require(not work.is_relative_to(ROOT.resolve()), "external only")
    width = int(sys.argv[2])
    if len(sys.argv) > 3:
        part(work, int(sys.argv[3]), width)
    else:
        build(work, width)
