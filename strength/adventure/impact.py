"""Plan local replays when a rule file does *or does not* change.

Tags are explicit, scoped facts from the reviewer. A plan is not evidence of
coverage. Validate the resulting decisions and receipts independently.
"""

from dataclasses import dataclass
from enum import Enum


class Cause(str, Enum):
    SOURCE = "source"
    ERROR = "correction"
    STRATEGY = "strategy"
    RULING = "ruling"
    SCORE = "score"


ORDER = (
    "build",
    "preparation",
    "assignment",
    "reserve",
    "action",
    "resolution",
    "aggregate",
)


@dataclass(frozen=True)
class Change:
    name: str
    cause: Cause
    facts: frozenset[str]
    # A scoring change that the in-world policy reads is not aggregation-only.
    policy_reads_score: bool = False


@dataclass(frozen=True)
class Decision:
    name: str
    stage: str
    reads: frozenset[str]
    writes: frozenset[str]
    # Include plausible alternative owners even if they never acted.
    participants: frozenset[str]


def plan(changes, decisions, *, complete=False):
    """Return connected interventions, earliest affected stage and roles.

    Follow data dependencies rather than time order. An action discovered
    late can invalidate an earlier reservation. Aggregate-only changes never
    erase evidence. Fail closed on unknown dependencies.
    """
    changes, decisions = tuple(changes), tuple(decisions)
    if (
        not changes
        or len({c.name for c in changes}) != len(changes)
        or len({d.name for d in decisions}) != len(decisions)
    ):
        raise ValueError("missing change or duplicate identifiers")
    if any(
        not d.name or d.stage not in ORDER or not d.reads or not d.participants
        for d in decisions
    ):
        raise ValueError("incomplete decision")
    if any(
        not c.name or not c.facts or not isinstance(c.cause, Cause) for c in changes
    ):
        raise ValueError("unidentified impact")
    scope = []
    for c in changes:
        terms = set(c.facts)
        touched = set()
        aggregate = c.cause == Cause.SCORE and not c.policy_reads_score
        if not aggregate:
            while True:
                prior = len(touched)
                for d in decisions:
                    if d.reads & terms and d.stage != "aggregate":
                        touched.add(d.name)
                        terms.update(d.writes)
                if len(touched) == prior:
                    break
        fallback = not aggregate and (
            not complete
            or not touched
            or any(
                not any(f in d.reads and d.stage != "aggregate" for d in decisions)
                for f in c.facts
            )
        )
        if fallback:
            touched = {d.name for d in decisions if d.stage != "aggregate"}
            terms.add("*")
        scope.append((c, touched, terms, fallback))
    groups = []
    # Connect changes that can alter the same decision or resource. Even
    # without a common actor, a shared objective can have substitute payers.
    while scope:
        cluster = [scope.pop(0)]
        touched = set(cluster[0][1])
        facts = set(cluster[0][2])
        while True:
            other = next(
                (
                    x
                    for x in scope
                    if "*" in facts or "*" in x[2] or x[1] & touched or x[2] & facts
                ),
                None,
            )
            if other is None:
                break
            scope.remove(other)
            cluster.append(other)
            touched.update(other[1])
            facts.update(other[2])
        active = [d for d in decisions if d.name in touched]
        fallback = any(r[3] for r in cluster)
        earliest = (
            "build"
            if fallback
            else min((v.stage for v in active), default="aggregate", key=ORDER.index)
        )
        kinds = {v[0].cause for v in cluster}
        groups.append(
            {
                "changes": sorted(r[0].name for r in cluster),
                "causes": sorted(v.value for v in kinds),
                "decisions": sorted(touched),
                "participants": sorted(set().union(*(d.participants for d in active))),
                "first": earliest,
                "wholeScope": fallback,
                "joint": len(cluster) > 1,
                "retainLegalObservations": kinds <= {Cause.STRATEGY, Cause.SCORE},
                "reopenAlternatives": any(k != Cause.SCORE for k in kinds)
                or any(r[0].policy_reads_score for r in cluster),
            }
        )
    return {"rankEligible": False, "groups": groups}
