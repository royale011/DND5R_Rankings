"""Paired selector checks on ten independently rebuilt adventure programs."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import field_edition_choices as sites
from .chain_catalog import require
from .ritual_trials import record
from .stone_days import NODE, jobs
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
BATCH = {"1A": 48, "1C": 32, "1D": 32, "1E": 48, "2A": 12, "2B": 32, "2E": 16, "3A": 8, "3B": 16, "4E19": 48}


def cases(site):
    seeds = [n + i for n in (111734001, 113074001) for i in range(BATCH[site])]
    for seed in seeds:
        if site == "1A":
            for level in (1, 2):
                yield {"level": level, "seed": seed}
        elif site in ("1C", "2B"):
            yield {"seed": seed}
            yield {
                "seed": seed,
                "stress": True,
                **({"postedGuard": True, "staged": True} if site == "2B" else {}),
            }
        elif site == "2E":
            yield {"seed": seed, "approach": "full"}
        else:
            yield {"seed": seed}


def run(root, n, subset):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16
        and set(subset) <= sites.CONFIG.keys(),
        "external workspace and known cases",
    )
    root.mkdir(exist_ok=True)
    for site in subset or sites.CONFIG:
        parent, child = sites.episode(root, site)
        sub = "adventure" if sites.CONFIG[site][1].startswith("adventure/") else ""
        qs = list(cases(site))
        rows = jobs(
            [*NODE, str(HERE / "field_compare.mjs"), site, str(parent / sub), str(child / sub)],
            qs,
            n,
            1 if site in ("2A", "3A", "2E") else 2,
        )
        require([x["q"] for x in rows] == qs, "different question")
        for p in (child, parent):
            verify_bundle(p, p.name)
        record(root, site, {"program": child.name, "parent": parent.name, "rows": rows})
        print(
            site,
            len(rows),
            sum(bool(x["rolls"]) for x in rows),
            sum(x["old"] != x["result"] for x in rows),
            digest(rows),
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
