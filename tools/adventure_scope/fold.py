"""A separate established-policy call. Fold deployments only after the shared prelude."""

import sys
import time
from pathlib import Path

import batch
import dependencies as dep
import meeting
import observations as obs
import openings
import play
import reconcile as back
import schedule as sched

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def view(i, card, fingerprint, effects, declarations):
    return [i, list(card), fingerprint, *effects, declarations]


def apply(f, program, root, dest):
    clock = time.perf_counter()
    cards = dep.cards(root, "3A")
    binding = play.read(program / "setup.json")
    require(
        sched.contract("3A", digest(binding), digest(cards)).compatible(),
        "unsupported action set",
    )
    sheets = dep.compile_cards(cards, "3A")
    ids = sched.partition("3A", sheets)
    starts = {k: v for k, v in ids.items() if k[0][0] < 516}
    offers = play.read(f / "catalog.json")
    manifest = play.read(root / "reports/manifest.json")
    # Each dispatch always carries the same full party at both world branches.
    need = list(starts)
    info = batch.execute(f, program, dest, "3A", "team", need, 4)
    cost = time.perf_counter() - clock
    calls = {}
    evidence = {}
    for (pair, lead), members in starts.items():
        for index in pair:
            file = batch.file(dest, index, lead)
            original = play.data(file)
            part = obs.measure(original, index, lead, "3A", "team", offers)
            value = original["value"]
            journal = value["journal"]
            target = offers[index + 56]["request"]
            opening = journal["tests"][0] if journal["tests"] else None
            new = meeting.after_order(
                value["q"], target, opening, journal["initial"], journal["mode"]
            )
            require(
                new and original["policy"] == new[3]["team"],
                "cannot share this order; keep the separate-deployment run",
            )
            alternate = meeting.own_plan(value, target, new)
            evidence[index, lead] = [
                part[3],
                digest(
                    [
                        alternate,
                        original["identity"],
                        original["labels"],
                        new[3]["team"],
                    ]
                ),
            ]
            for c, _ in members:
                made = openings.expand(
                    openings.own(manifest, index, c),
                    original["identity"],
                    original["labels"],
                )
                for j, doc in ((index, value), (index + 56, alternate)):
                    require((j, c) not in calls, "duplicate")
                    calls[j, c] = [
                        j,
                        list(c),
                        digest(made),
                        *part[5:7],
                        digest([doc["journal"], doc["record"]["treatment"]["fees"]]),
                        part[8],
                    ]
    timing = time.perf_counter() - clock
    results = [calls[k] for k in sorted(calls)]
    require(len(results) == 6912 and len(evidence) == 576, "lost holders")
    # No oracle used during dispatch, prelude decisions or restoration.
    ref = back.unpack(root / "3A-original.xz")
    checks = play.read(root / "meeting.json")
    witness = {(i, tuple(c)): key for i, c, key in checks["cases"]}
    index = {(q[0], tuple(q[1])): q for q in ref}
    for k, v in evidence.items():
        require(
            v == [index[k][3], witness[k]],
            "different executed route or alternate proof",
        )
    compare(ref, results)
    meta = {
        "seconds": timing,
        "launch": cost,
        "evidence": digest(results),
        "replays": digest([evidence[k] for k in sorted(evidence)]),
        "count": len(evidence),
        "records": info,
        "rankEligible": False,
    }
    (root / "shared.json").write_bytes(encode(meta))
    print(meta["count"], cost, timing, flush=True)


def compare(reference, results):
    for a, b in zip(reference, results, strict=True):
        require([*a[:2], *a[4:]] == b, ("different member or resource", a[:2]))


def verify(sheets, reference, table):
    saved, meta = table
    proof = {(q[0], tuple(q[1])): q for q in reference}
    checks = {(i, tuple(c)): key for i, c, key in saved["cases"]}
    require(
        len(checks) == len(saved["cases"]) == 3456
        and len(reference) == 6912
        and not saved["rankEligible"]
        and not meta["rankEligible"],
        "missing comparison",
    )
    expected = {(i, c) for i, c in proof if i < 516}
    require(expected == set(checks), "wrong deployments")
    episodes = []
    for pair, lead in sched.partition("3A", sheets):
        if pair[0] >= 516:
            continue
        for i in pair:
            episodes.append([(i, lead), [proof[i, lead][3], checks[i, lead]]])
    require(
        len(episodes) == meta["count"] == 576
        and digest([v for k, v in sorted(episodes)]) == meta["replays"],
        "missing first actions",
    )
    require(
        digest([[*r[:2], *r[4:]] for r in reference]) == meta["evidence"]
        and meta["seconds"] >= meta["launch"] > 0,
        "incompatible numerical return",
    )
    return {
        "day": "3A",
        "positions": len(reference),
        "paired": len(checks),
        "executed": len(episodes),
        "wall": round(meta["seconds"], 4),
        "startupAndRun": round(meta["launch"], 4),
        "rankEligible": False,
    }


if __name__ == "__main__":
    apply(*map(Path, sys.argv[1:]))
