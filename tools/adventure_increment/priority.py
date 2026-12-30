"""Predeclared turn-independent permutations. No game dice or outcome inputs."""

from __future__ import annotations
from functools import lru_cache
from strength.adventure.validation import digest
from strength.adventure.volunteer_confirm import fresh
from strength.adventure.chain_catalog import require

SEEDS = (730019, 730031, 730043, 730061)
BASE = "original"
STRATEGIES = (
    BASE,
    *(f"{name}-{s}" for name in ("independent", "balanced") for s in SEEDS),
)


@lru_cache(1)
def panels():
    cases = fresh()
    proof = []
    for i, (_, order, trio) in enumerate(cases):
        peers = tuple(sorted(trio))
        actors = tuple("@candidate" if n == 0 else trio[n - 1] for n in order)
        require(
            len(set(actors)) == 4 and set(actors) == {"@candidate", *trio},
            "unstable seats",
        )
        proof.append(dict(peers=peers, actors=actors, batch=i // 286))
    first, second = (
        {row["peers"]: row["actors"] for row in proof[286 * k : 286 * (k + 1)]}
        for k in range(2)
    )
    require(
        len(first) == 286
        and first.keys() == second.keys()
        and sum(first[k] == second[k] for k in first) == 11,
        "changed paired rotation",
    )
    return tuple(proof)


def priority(arm, assignment, site, owner, candidates):
    if arm == BASE or len(candidates) < 2:
        return list(candidates)
    if arm == "rev":
        return list(reversed(candidates))
    model, n = arm.split("-")
    require(model in ("independent", "balanced") and int(n) in SEEDS, "unknown policy")
    require(len(set(candidates)) == len(candidates), "unstable candidate")
    rank = ordering(
        int(n),
        tuple(assignment["peers"]),
        site,
        owner,
        int(model == "independent" and assignment["batch"] == 1),
        tuple(sorted(candidates)),
    )
    return (
        list(reversed(rank))
        if model == "balanced" and assignment["batch"]
        else list(rank)
    )


@lru_cache(24576)
def ordering(seed, peers, site, owner, extra, units):
    # A different action count never advances this stream. A legal subset
    # keeps its relative order even if the other party lacks one option.
    score = {
        name: digest(["adv-priority-1", seed, peers, site, owner, extra, name])
        for name in units
    }
    require(len(set(score.values())) == len(units), "ambiguous ticket")
    return tuple(sorted(units, key=score.get))


def conditions():
    result = panels()
    pairs = {}
    for meta in result:
        pairs.setdefault(meta["peers"], []).append(meta)
    for peers, (a, b) in pairs.items():
        for actor in a["actors"]:
            eligible = [h for h in a["actors"] if h != actor]
            for seed in SEEDS:
                x = priority("balanced-" + str(seed), a, "word", actor, eligible)
                y = priority(
                    "balanced-" + str(seed), b, "word", actor, list(reversed(eligible))
                )
                require(
                    x == y[::-1]
                    and x
                    == priority("independent-" + str(seed), a, "word", actor, eligible),
                    "bad complement",
                )
    return dict(
        pairs=len(pairs),
        samePositions=sum(a["actors"] == b["actors"] for a, b in pairs.values()),
        seeds=SEEDS,
        stamp=digest(result),
    )
